"""실제 글과 예제 분리, RSS, 출력 경로 충돌 및 시리즈 정렬을 임시 프로젝트에서 확인합니다."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
HUGO = ROOT / ".tools/hugo"
BASE = "https://example.invalid/"


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids = set()
        self.sources = []
        self.links = []
        self.feed(file.read_text())
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-source" in attrs:
            self.sources.append(attrs["data-source"])
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "img":
            self.links.append(attrs.get("src"))
        if tag in ("img", "source") and "srcset" in attrs:
            for entry in attrs["srcset"].split(","):
                if entry.strip():
                    self.links.append(entry.split()[0])


def broken_links(output):
    # RSS의 사이트 주소를 사용해 같은 도메인의 절대 링크도 로컬에서 확인합니다.
    base = ElementTree.parse(output / "index.xml").findtext("./channel/link")
    origin = urlsplit(base)
    pages = {path: Page(path) for path in output.rglob("*.html")}
    broken = []
    for page, html in pages.items():
        relative = page.relative_to(output).as_posix()
        for link in html.links:
            if not link:
                broken.append(f"{relative} → 빈 주소")
                continue
            url = urlsplit(urljoin(base + relative, link))
            if url.netloc != origin.netloc or url.scheme not in ("http", "https"):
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
    assert not broken, "내부 링크·이미지 오류\n" + "\n".join(broken)


def build(project, output, *, demo=False, error=None, base=BASE):
    cmd = [HUGO, "--destination", output]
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


with TemporaryDirectory() as temp:
    project = Path(temp)
    for folder in ("assets", "content", "examples", "layouts", "i18n", "static", "themes/blowfish"):
        shutil.copytree(ROOT / folder, project / folder)
    for config in ("hugo.toml", "demo.toml"):
        shutil.copyfile(ROOT / config, project / config)

    # 현재 공개 글도 실제로 빌드하고, 아래 고정된 개수·주소 검사는 별도 표본으로 실행합니다.
    check_links(build(project, "public", base=None))
    published = project / "content/posts"
    published.rename(project / "original-posts")
    published.mkdir()
    shutil.copyfile(project / "original-posts/_index.md", published / "_index.md")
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
    normal = build(project, "normal")
    check_links(normal)
    page = normal / "posts/first/index.html"
    assert Page(page).sources == [sample, sample]

    first.write_text(
        source.replace("+++\n", '+++\ncover = "missing-cover.svg"\n', 1)
        + "\n[글](/posts/lost/) [제목](/posts/first/#lost) ![그림](lost.svg)\n"
    )
    invalid = build(project, "broken")
    errors = "\n".join(broken_links(invalid))
    for missing in ("missing-cover.svg", "/posts/lost/", "#lost", "lost.svg"):
        assert missing in errors, errors
    first.write_text(source)
    assert rss_urls(normal) == [BASE + "posts/first/"]
    demo = build(project, "demo", demo=True)
    check_links(demo)
    assert not (demo / "posts/first").exists()
    posts = project / "examples/posts"
    assert sorted(rss_urls(demo)) == sorted(f"{BASE}posts/{entry.name}/" for entry in posts.iterdir())
    for file in demo.rglob("*"):
        if file.suffix in {".html", ".xml"}:
            assert "maeng0830.github.io" not in file.read_text(), file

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

print("빌드 검사 통과 · 발행일·글 ID, 내부 링크·이미지, 줄 번호 원문, 공개 글과 예제 분리, 주소 충돌 차단, 도메인 변경, RSS, 시리즈 순서")
