"""공개 저장소만으로 검사할 수 있는 글 폴더와 공개 필드를 확인합니다."""
from datetime import date
import json
import re
from urllib.parse import unquote

REQUIRED = {"title", "summary", "slug", "category", "tags", "post_id", "date"}
OPTIONAL = {"lastmod", "series", "series_order"}
IMAGE = re.compile(r"[A-Za-z0-9_-]+\.(?:png|jpe?g|webp|gif)")
PRIVATE = re.compile(
    r"(?:file|obsidian)://|[/\\](?:home|users|mnt|tmp)[/\\]|\b[a-z]:[/\\]|"
    r"(?:^|[\s(/\\])(?:notes|raw|wiki|learning|\.obsidian|blog/(?:drafts|published|manifests))[/\\]|"
    r"\.env\b|\b(?:localhost|[\w.-]+\.(?:internal|local))\b|https?://[^/?#\s]*@|@[\w.-]+\.[a-z]+|"
    r"\b\d{2,3}[- ]?\d{3,4}[- ]?\d{4}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|-----BEGIN .*PRIVATE KEY|gh[pousr]_|github_pat_|"
    r"sk-[a-z0-9_-]{16,}|bearer\s+\S+|"
    r"""(?:password|passphrase|passwd|token|secret|api[-_ ]?key|비밀번호|인증키)['"\s]*[:=]""",
    re.I | re.M,
)
INTERNAL = re.compile(r"\[\[|<\s*(?:img|script|iframe)\b|{{[<%]", re.I)
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
INLINE_CODE = re.compile(r"(?<![\\`])(`+)(?!`).*?(?<!`)\1(?!`)")
PLUGIN = re.compile(r"(?:`{3}|~{3})[ \t]*(?:dataview(?:js)?|tasks|query)\b", re.I)
NOTE = re.compile(r"<!--|%%")
PERCENT_LITERAL = re.compile(r"""(?<=\d)%%(?=["'])""")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def label(value):
    return isinstance(value, str) and value and value.strip() == value and value.isprintable()


def prose(body):
    """메모 검사에서만 코드 예제를 제외하고 플러그인 판별에 필요한 시작 줄은 남깁니다."""
    lines = []
    fence = None
    for line in body.split("\n"):
        match = FENCE.fullmatch(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = None
        elif match and (match[1][0] == "~" or "`" not in match[2]):
            fence = match[1]
            lines.append(line)
        else:
            lines.append(INLINE_CODE.sub(" ", line))
    text = "\n".join(lines)
    # printf "100%%" 같은 단일 이스케이프만 허용합니다.
    if text.count("%%") == 1:
        text = PERCENT_LITERAL.sub("%", text)
    return text


def check_article(text, slug):
    # 내보내기는 날짜 외의 값을 JSON 표현으로 한 줄씩 씁니다. 임의 TOML은 받지 않습니다.
    header, end, body = text.partition("\n+++\n")
    require(header.startswith("+++\n") and end and body.strip(), "원고 형식 또는 본문")
    fields = {}
    for line in header.splitlines()[1:]:
        key, sep, value = line.partition(" = ")
        require(sep and key in REQUIRED | OPTIONAL and key not in fields, "허용되지 않거나 중복된 속성")
        try:
            fields[key] = date.fromisoformat(value) if key in ("date", "lastmod") else json.loads(value)
        except ValueError:
            raise ValueError("공개 속성 값 형식") from None
    require(REQUIRED <= fields.keys(), "필수 속성 누락")
    require(fields["slug"] == slug, "폴더와 글 주소 불일치")
    require(fields["category"] in ("knowledge", "project", "reflection"), "글 유형")
    require(isinstance(fields["post_id"], str) and re.fullmatch(r"post-[0-9a-f]{32}", fields["post_id"]), "글 ID")
    require(fields.get("lastmod", fields["date"]) >= fields["date"], "수정일이 발행일보다 이릅니다")
    tags = fields["tags"]
    require(isinstance(tags, list) and tags and all(map(label, tags)), "태그 형식")
    require(len({" ".join(tag.casefold().split()) for tag in tags}) == len(tags), "중복 태그")
    series = fields.get("series", [])
    if "series" in fields or "series_order" in fields:
        order = fields.get("series_order")
        require(isinstance(series, list) and len(series) == 1 and type(order) is int and order > 0, "시리즈 형식")
    labels = [fields["title"], fields["summary"], *tags, *series]
    require(all(map(label, labels)), "제목·요약·태그·시리즈 형식")
    for value in [*labels, slug, body]:
        for text in (value, unquote(value)):
            require(not PRIVATE.search(text), "개인 경로·연락처 또는 인증 정보 의심")
            require(not INTERNAL.search(text), "내부 링크 또는 지원하지 않는 삽입")
    for value in [*labels, prose(body)]:
        for text in (value, unquote(value)):
            require(not NOTE.search(text) and not PLUGIN.search(text), "내부 메모 또는 플러그인 문법")


def check_gif(data):
    """색상표와 압축 데이터는 길이로 건너뛰고 프레임 사이의 확장 블록을 검사합니다."""
    def palette_size(flags):
        return 6 << (flags & 7) if flags & 0x80 else 0

    invalid = "GIF 블록 형식 오류"
    require(len(data) >= 13 and data[:6] in (b"GIF87a", b"GIF89a"), invalid)
    pos = 13 + palette_size(data[10])
    has_frame = False
    while pos < len(data):
        block = data[pos]
        if block == 0x3B:  # 종료
            require(has_frame and pos + 1 == len(data), invalid)
            return
        if block == 0x21:
            # 표시에 필요한 그래픽 제어와 반복 횟수만 허용합니다.
            if data.startswith(b"\x21\xf9\x04", pos):
                pos += 7
            elif data.startswith((b"\x21\xff\x0bNETSCAPE2.0", b"\x21\xff\x0bANIMEXTS1.0"), pos):
                require(data.startswith(b"\x03\x01", pos + 14), invalid)
                pos += 18
            else:
                raise ValueError("GIF 이미지 메타데이터 의심")
            require(pos < len(data) and data[pos] == 0, invalid)
            pos += 1
            continue
        require(block == 0x2C and pos + 10 <= len(data), invalid)
        has_frame = True
        pos += 10 + palette_size(data[pos + 9]) + 1  # 프레임 헤더, 지역 색상표, LZW 코드 크기
        require(pos < len(data) and data[pos] != 0, invalid)
        while pos < len(data) and data[pos]:
            pos += 1 + data[pos]
        pos += 1
    raise ValueError(invalid)


def check_image(path):
    data = path.read_bytes()
    if path.suffix == ".gif":
        check_gif(data)
        return
    signatures = {".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff",
                  ".jpeg": b"\xff\xd8\xff", ".webp": b"RIFF"}
    require(data.startswith(signatures[path.suffix]), "이미지 형식 불일치")
    if path.suffix == ".webp":
        require(data[8:12] == b"WEBP", "WebP 형식 불일치")
    # Vault에서 다시 인코딩한 그림에는 원본의 위치 정보나 설명이 남지 않아야 합니다.
    markers = {
        ".png": rb"eXIf|[iz]TXt|tEXt",
        ".webp": rb"EXIF|XMP ",
    }
    marker = markers.get(path.suffix, rb"Exif\x00\x00|xpacket|\xff\xfe")
    require(not re.search(marker, data), "이미지 메타데이터 의심")


def check_posts(content):
    posts = content / "posts"
    require(not content.is_symlink() and not posts.is_symlink(), "글 경로의 심볼릭 링크")
    bundles = {}
    for folder in posts.iterdir():
        require(not folder.is_symlink(), "글 폴더의 심볼릭 링크")
        if folder.name == "_index.md" and folder.is_file():
            continue
        slug = folder.name
        require(folder.is_dir() and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug), "글 폴더 형식")
        entries = list(folder.iterdir())
        require(all(not p.is_symlink() and p.name in ("index.md", "images") for p in entries), "미허용 파일 또는 링크")
        article = folder / "index.md"
        require(article.is_file(), "본문 파일 누락")
        check_article(article.read_text(encoding="utf-8"), slug)
        bundles[slug] = set()
        images = folder / "images"
        if images.exists():
            require(images.is_dir(), "이미지 디렉터리 형식")
            for image in images.iterdir():
                require(not image.is_symlink() and image.is_file() and IMAGE.fullmatch(image.name), "이미지 경로 형식")
                check_image(image)
                bundles[slug].add(image.name)
    return bundles
