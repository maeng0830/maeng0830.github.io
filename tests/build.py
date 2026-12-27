"""실제 글과 예제 분리, RSS, 출력 경로 충돌 및 시리즈 정렬을 임시 프로젝트에서 확인합니다."""
from base64 import b64decode
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import json
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from public_posts import check_image, check_posts, require

ROOT = Path(__file__).resolve().parents[1]
HUGO = ROOT / ".tools/hugo"
BASE = "https://example.invalid/"


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids = set()
        self.sources = []
        self.links = []
        self.images = set()
        self.feed(file.read_text())
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-source" in attrs:
            self.sources.append(attrs["data-source"])
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(("a", attrs["href"]))
        if tag == "img":
            self.links.append((tag, attrs.get("src")))
            if "data-zoom-src" in attrs:
                self.links.append((tag, attrs["data-zoom-src"]))
            self.images.add(attrs.get("data-zoom-src") or attrs.get("src"))
        if tag in ("img", "source") and "srcset" in attrs:
            for entry in (attrs["srcset"] or "").split(","):
                if entry.strip():
                    self.links.append((tag, entry.split()[0]))


def site_url(base, link):
    if not link or link.strip().startswith("//") or "\\" in link:
        raise ValueError
    url = urlsplit(urljoin(base, link))
    if url.scheme not in ("http", "https") or not url.hostname or url.username is not None:
        raise ValueError
    # 기본 포트를 명시한 절대 주소와 같은 사이트의 상대 주소를 동일하게 비교합니다.
    netloc = url.netloc.lower()
    if url.port == (443 if url.scheme == "https" else 80):
        netloc = netloc.rsplit(":", 1)[0]
    return url._replace(netloc=netloc)


def broken_links(output):
    # RSS의 사이트 주소를 사용해 같은 도메인의 절대 링크도 로컬에서 확인합니다.
    base = ElementTree.parse(output / "index.xml").findtext("./channel/link")
    origin = site_url(base, base)
    pages = {path: Page(path) for path in output.rglob("*.html")}
    broken = []
    for page, html in pages.items():
        relative = page.relative_to(output).as_posix()
        for tag, link in html.links:
            try:
                url = site_url(base + relative, link)
            except ValueError:
                broken.append(f"{relative} → 지원하지 않는 주소")
                continue
            if tag != "a" and (url.scheme != origin.scheme or url.netloc != origin.netloc):
                broken.append(f"{relative} → 외부 이미지")
                continue
            if url.netloc != origin.netloc:
                continue
            path = unquote(url.path).removeprefix(unquote(origin.path))
            target = (output / path).resolve()
            if not target.is_relative_to(output):
                broken.append(f"{relative} → {link}")
                continue
            if target.is_dir():
                target /= "index.html"
            if not target.is_file():
                broken.append(f"{relative} → {link}")
            elif url.fragment and target in pages and unquote(url.fragment) not in pages[target].ids:
                broken.append(f"{relative} → {link}")
    return broken


def check_links(output):
    broken = broken_links(output)
    if broken:
        raise SystemExit("내부 링크·이미지 오류\n" + "\n".join(broken))


def check_rendered(output, bundles):
    base = ElementTree.parse(output / "index.xml").findtext("./channel/link")
    for slug, names in bundles.items():
        page = output / "posts" / slug / "index.html"
        require(page.is_file(), "공개 주소에 글이 없습니다")
        address = urljoin(base, f"posts/{slug}/")
        # Blowfish는 큰 그림의 src에 축소본을 넣으므로 원본 주소와 대조합니다.
        try:
            shown = {site_url(address, src) for src in Page(page).images}
        except ValueError:
            raise ValueError("지원하지 않는 이미지 주소") from None
        expected = {site_url(address, "images/" + name) for name in names}
        require(shown == expected, "본문 이미지와 공개 파일 불일치")
        require(all((page.parent / "images" / name).is_file() for name in names), "원본 이미지 누락")


def build(project, output, *, demo=False, error=None, base=BASE, environment="production"):
    cmd = [HUGO, "--destination", output, "--environment", environment]
    if base:
        cmd.extend(["--baseURL", base])
    if demo:
        cmd.extend(["--config", "hugo.toml,demo.toml"])
    run = subprocess.run(cmd, cwd=project, text=True, capture_output=True)
    log = run.stdout + run.stderr
    if error:
        assert run.returncode != 0 and error in log, log
    else:
        assert run.returncode == 0, log
    return project / output


def rss_urls(output):
    return [item.text for item in ElementTree.parse(output / "index.xml").findall("./channel/item/link")]


def rejected(action, reason):
    try:
        action()
    except ValueError as error:
        assert reason in str(error), error
    else:
        raise AssertionError(f"차단되지 않은 게시글 · {reason}")


def check_gifs(images):
    path = images / "pixel.gif"
    # 1×1 GIF의 전역 색상표에도 주석 시작 바이트를 넣어 데이터 오탐을 검사합니다.
    header = bytes.fromhex("474946383961 01000100 800000 21fe00 ffffff")
    frame = bytes.fromhex("2c 0000000001000100 00 02 02440100")
    control = bytes.fromhex("21f9 04 000a0000 00")
    loop = b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    note = b"\x21\xfe\x02ab\x02cd\x00"
    path.write_bytes(header + loop + control + frame + control + frame + b";")
    check_image(path)
    for blocks in (note + frame, frame + note + frame, frame + note, b"\x21\xff\x0bXMP DataXMP\x00" + frame):
        path.write_bytes(header + blocks + b";")
        rejected(lambda: check_image(path), "메타데이터")
    path.write_bytes(header + frame[:-2])
    rejected(lambda: check_image(path), "GIF")
    path.unlink()


def check_sample_post(project):
    content = project / "content"
    folder = content / "posts/sample"
    images = folder / "images"
    images.mkdir(parents=True)
    source = """+++
title = "그림과 링크 확인"
summary = "본문과 이미지를 확인합니다."
slug = "sample"
category = "project"
tags = ["확인"]
post_id = "post-00000000000000000000000000000003"
date = 2025-01-01
lastmod = 2025-01-02
series = ["테스트"]
series_order = 100
+++

## 본문

[시작](#본문) [소개](/about/) [외부 자료](https://example.org/)

![점](images/dot.png)

```mermaid
flowchart LR
    %% 설명
    A --> B
```

~~~html
<!-- 예제 -->
<p>예제</p>
~~~

`%%` 기호와 `<!-- 예제 -->`를 설명합니다.
"""
    check_gifs(images)
    article = folder / "index.md"
    article.write_text(source)
    image = images / "dot.png"
    image.write_bytes(b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGM4wPMfAANbAcww66l3AAAAAElFTkSuQmCC"))
    bundles = check_posts(content)
    output = build(project, "sample-site")
    check_rendered(output, bundles)
    check_links(output)
    assert rss_urls(output) == [BASE + "posts/sample/"]
    assert (output / "posts/sample/images/dot.png").read_bytes() == image.read_bytes()

    for before, after, reason in (
        ("sample", "other", "주소"),
        ("category =", "draft = true\ncategory =", "속성"),
        ("summary =", 'proof = "memo"\nsummary =', "속성"),
        ("2025-01-02", "2024-01-01", "수정일"),
        ("100", "false", "시리즈"),
        ("확인합니다", "obsidian://open", "개인 경로"),
        ("그림과 링크", "[[내부 링크]]", "내부 링크"),
        ("[시작]", "%% 메모 %%", "메모"),
        ("[시작]", "1%%메모2%%", "메모"),
        ("[시작]", "<!-- 본문 메모 -->", "메모"),
        ("[시작]", "%3C%21--메모--%3E", "메모"),
        ("%% 설명", "token = placeholder", "인증 정보"),
        ("<!-- 예제 -->", "obsidian://open", "개인 경로"),
        ("~~~html", "~~~dataview", "플러그인"),
        ("[시작]", "token = placeholder", "인증 정보"),
        ("[시작]", "file%3A%2F%2Fexample", "개인 경로"),
    ):
        article.write_text(source.replace(before, after))
        rejected(lambda: check_posts(content), reason)
    article.write_text(source)
    extra = folder / "review.json"
    extra.write_text("{}")
    rejected(lambda: check_posts(content), "미허용")
    extra.unlink()
    extra = images / "extra.png"
    extra.symlink_to(image)
    rejected(lambda: check_posts(content), "이미지 경로")
    extra.unlink()
    extra.write_bytes(image.read_bytes())
    rejected(lambda: check_rendered(output, check_posts(content)), "불일치")
    extra.write_bytes(b"not a picture")
    rejected(lambda: check_posts(content), "이미지 형식")
    extra.write_bytes(image.read_bytes() + b"tEXt")
    rejected(lambda: check_posts(content), "메타데이터")
    extra.unlink()
    article.write_text(source.replace("images/dot.png", "https://example.org/dot.png"))
    rejected(lambda: check_rendered(build(project, "remote-image"), bundles), "불일치")
    shutil.rmtree(folder)


# 복사나 Hugo 실행 전에 원본 경로와 공개 대상을 확인합니다.
try:
    bundles = check_posts(ROOT / "content")
except ValueError as error:
    raise SystemExit(f"게시글 공개 검사 실패 · {error}") from None

with TemporaryDirectory() as temp:
    project = Path(temp)
    for folder in ("assets", "content", "examples", "layouts", "i18n", "static", "themes/blowfish"):
        shutil.copytree(ROOT / folder, project / folder)
    for config in ("hugo.toml", "demo.toml"):
        shutil.copyfile(ROOT / config, project / config)

    # 현재 공개 글도 실제로 빌드하고, 아래 고정된 개수·주소 검사는 별도 표본으로 실행합니다.
    public = build(project, "public", base=None)
    check_rendered(public, bundles)
    catalog = json.loads((public / "index.json").read_text())
    assert {post["url"] for post in catalog} == {f"/posts/{slug}/" for slug in bundles}
    assert all(set(post) == {"url", "title", "tags", "series", "summary", "body"} for post in catalog)
    check_links(public)
    verification = 'name="google-site-verification"'
    assert (public / "index.html").read_text().count(verification) == 1
    for path in ("index.html", "posts/index.html", "about/index.html"):
        assert (public / path).read_text().count("/js/visits.") == 1
    assert "/js/visits." not in (public / "404.html").read_text()
    for path in public.rglob("*.html"):
        if path != public / "index.html":
            assert verification not in path.read_text()
    published = project / "content/posts"
    published.rename(project / "original-posts")
    published.mkdir()
    shutil.copyfile(project / "original-posts/_index.md", published / "_index.md")
    check_sample_post(project)
    first = published / "first.md"
    first_id = 'post_id = "post-00000000000000000000000000000001"'
    second_id = 'post_id = "post-00000000000000000000000000000002"'
    source = (
        f'+++\ntitle = "첫 글"\ndate = 2025-01-01\n{first_id}\ncategory = "knowledge"\ntags = ["C"]\n+++\n'
        '## 시작\n\n[본문](#시작) [소개](/about/) ![로고](/bg.svg)\n'
    )
    for field, replacement, error in (
        ("date = 2025-01-01", "", "발행일"),
        (first_id, "", "post_id 형식"),
        (first_id, 'post_id = "post-invalid"', "post_id 형식"),
    ):
        first.write_text(source.replace(field, replacement))
        build(project, "bad-meta", error=error)
    first.write_text(source)
    second = published / "second.md"
    second.write_text(source.replace("첫 글", "두 번째 글"))
    build(project, "bad-id", error="post_id 중복")
    second.unlink()

    sample = 'if a < b:\n    print("a & b")'
    numbered = "\n".join(f"```python {{linenos={mode}}}\n{sample}\n```\n" for mode in ("inline", "table"))
    first.write_text(source + "\n" + numbered)
    draft = published / "draft.md"
    draft.write_text(source.replace("첫 글", "비공개 원고").replace(first_id, second_id + "\ndraft = true"))
    normal = build(project, "normal")
    draft.unlink()
    indexed, = json.loads((normal / "index.json").read_text())
    assert indexed["title"] == "첫 글" and indexed["url"] == "/posts/first/"
    assert "본문" in indexed["body"] and indexed["tags"] == ["C"]

    check_links(normal)
    assert verification not in (normal / "index.html").read_text()
    assert json.loads((normal / "post-ids.json").read_text()) == {"/posts/first/": first_id.split('"')[1]}
    page = normal / "posts/first/index.html"
    assert Page(page).sources == [sample, sample]
    for html in normal.rglob("*.html"):
        assert "/js/visits." not in html.read_text() and "data-site=" not in html.read_text()

    # 주소와 제목이 바뀌어도 댓글은 post_id로 연결하고 같은 제목의 다른 글은 구분합니다.
    assert 'data-post="post-00000000000000000000000000000001"' in page.read_text()
    assert "/js/comments." in page.read_text()
    assert f'name="giscus:backlink" content="{BASE}posts/first/"' in page.read_text()
    for path in ("index.html", "posts/index.html", "about/index.html", "index.xml"):
        assert "/js/comments." not in (normal / path).read_text()
        assert "giscus:backlink" not in (normal / path).read_text()
    first.write_text(source.replace("첫 글", "같은 제목").replace("+++", '+++\nslug = "renamed"', 1))
    second.write_text(source.replace("첫 글", "같은 제목").replace(first_id, second_id))
    moved = build(project, "moved", base="https://another.invalid/")
    mapping = json.loads((moved / "post-ids.json").read_text())
    assert "/posts/first/" not in mapping
    for slug, field in (("renamed", first_id), ("second", second_id)):
        assert mapping[f"/posts/{slug}/"] == field.split('"')[1]
        text = (moved / "posts" / slug / "index.html").read_text()
        assert "data-post=" + field.split(" = ")[1] in text
        assert f'name="giscus:backlink" content="https://another.invalid/posts/{slug}/"' in text
    private = build(project, "private", environment="development", base="http://127.0.0.1:1313/preview/")
    assert verification not in (private / "index.html").read_text()
    assert not (private / "post-ids.json").exists()
    assert json.loads((private / "index.json").read_text()) == []
    assert 'class="post-search"' not in (private / "index.html").read_text()
    for path in private.rglob("*.html"):
        assert "/js/comments." not in path.read_text() and "giscus" not in path.read_text()
        assert "/js/visits." not in path.read_text() and "data-site=" not in path.read_text()
    second.unlink()

    first.write_text(
        source.replace("+++\n", '+++\ncover = "missing-cover.svg"\n', 1)
        + "\n[글](/posts/lost/) [제목](/posts/first/#lost) ![그림](lost.svg)\n"
    )
    invalid = build(project, "broken")
    errors = "\n".join(broken_links(invalid))
    for missing in ("missing-cover.svg", "/posts/lost/", "#lost", "lost.svg"):
        assert missing in errors, errors
    local = "/bg.svg"
    remote = "https://cdn.example.org/bg.svg"
    probes = [
        '<a href="https://EXAMPLE.INVALID/posts/gone/">검사</a>',
        '<a href="https://example.invalid:443/missing/">검사</a>',
        '<a href="http://example.invalid:80/posts/first/#lost">검사</a>',
        '<a href="file:///invalid">검사</a>',
        '<a href="//example.org/path">검사</a>',
        f'<img src="{remote}" data-zoom-src="{local}">',
        f'<img src="{local}" srcset="{local} 1x, {remote} 2x">',
        f'<picture><source srcset="{remote} 2x"><img src="{local}"></picture>',
        f'<img src="{local}" data-zoom-src="{remote}">',
    ]
    for i, markup in enumerate(probes):
        (invalid / f"probe-{i}.html").write_text(markup)
    (invalid / "probe-ok.html").write_text(
        f'<a href="{remote}">외부 자료</a><img src="https://example.invalid:443/bg.svg">'
    )
    failures = {line.split(" → ")[0] for line in broken_links(invalid) if line.startswith("probe-")}
    assert failures == {f"probe-{i}.html" for i in range(len(probes))}, failures
    first.write_text(source)
    assert rss_urls(normal) == [BASE + "posts/first/"]
    demo = build(project, "demo", demo=True)
    check_links(demo)
    assert verification not in (demo / "index.html").read_text()
    assert not (demo / "post-ids.json").exists()
    assert not (demo / "posts/first").exists()
    posts = project / "examples/posts"
    examples = json.loads((demo / "index.json").read_text())
    assert {post["url"] for post in examples} == {f"/posts/{entry.name}/" for entry in posts.iterdir()}
    bodies = {post["url"]: post["body"] for post in examples}
    code = bodies["/posts/books-search/"]
    assert 'return "".join(text.split())' in code and "-->" in code
    assert "확대" not in code and "도식 원문" not in code
    assert "파일은 볼륨에\n볼륨은" in bodies["/posts/docker-storage/"]
    assert sorted(rss_urls(demo)) == sorted(f"{BASE}posts/{entry.name}/" for entry in posts.iterdir())
    for file in demo.rglob("*"):
        if file.suffix in {".html", ".xml"}:
            assert "maeng0830.github.io" not in file.read_text(), file
            assert "/js/comments." not in file.read_text() and "giscus" not in file.read_text()
            assert "/js/visits." not in file.read_text() and "data-site=" not in file.read_text()

    for entry in posts.iterdir():
        assert not (normal / "posts" / entry.name).exists()
        for file in normal.rglob("*"):
            if file.suffix in {".html", ".xml"}:
                assert f"/posts/{entry.name}/" not in file.read_text(), file
    for asset in (project / "examples/art").glob("*.svg"):
        assert not (normal / "art" / asset.name).exists()

    # 글 주소가 같거나 서로 다른 태그가 한 경로로 변환되면 빌드가 실패해야 합니다.
    for field, target in [('slug = "first"', 'posts/first'), ('tags = ["C#"]', 'tags/c')]:
        second.write_text(
            f'+++\ntitle = "두 번째 글"\ndate = 2025-01-02\ncategory = "project"\n{second_id}\n{field}\n+++\n본문\n'
        )
        build(project, "duplicate", error=f"Duplicate target paths: {target}/index.html")

    # 발행일이 가장 늦은 편을 제외하고 다시 넣을 때 다른 두 편의 주소를 유지합니다.
    middle = posts / "books-search/index.md"
    original = middle.read_text()
    middle.write_text(original.replace("+++\n", "+++\ndraft = true\n", 1))
    build(project, "two", demo=True)
    for folder, number in (("two", 2), ("demo", 3)):
        start = project / folder / "posts/books-start/index.html"
        last = project / folder / "posts/books-compose/index.html"
        assert "작은 책장 만들기 · 1편" in start.read_text()
        assert f"작은 책장 만들기 · {number}편" in last.read_text()
    assert not (project / "two/posts/books-search").exists()
    for bad in ("series_order = 200", "series_order = 0", ""):
        middle.write_text(original.replace("series_order = 150", bad))
        build(project, "bad", demo=True, error="시리즈 순서")

print("빌드 검사 통과 · 게시글 공개 범위, 발행일·글 ID, 내부 링크·이미지, 줄 번호 원문, 공개 글과 예제 분리, 주소 충돌 차단, 도메인 변경, RSS, 시리즈 순서")
