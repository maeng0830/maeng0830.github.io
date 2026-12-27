"""예제 빌드와 모의 댓글·방문 통계 연동을 확인합니다. Python Playwright와 Chromium이 필요합니다."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urlsplit
import shutil
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def check_viewer(page, diagram):
    viewer = page.locator("#diagram-viewer")
    button = diagram.locator(".diagram-open")
    button.press("Enter")
    chart = viewer.locator(".diagram-viewport > svg")
    chart.wait_for()
    page.keyboard.press("+")
    assert viewer.locator("output").inner_text() == "125%"
    before = chart.evaluate("el => el.style.transform")
    page.mouse.move(640, 420)
    page.mouse.down()
    page.mouse.move(550, 420)
    page.mouse.up()
    assert chart.evaluate("el => el.style.transform") != before
    viewer.locator('[data-zoom="out"]').press("Enter")
    assert viewer.locator(".diagram-viewport").evaluate("el => document.activeElement === el")
    page.keyboard.press("+")
    assert viewer.locator("output").inner_text() == "125%"
    zoom_in = viewer.locator('[data-zoom="in"]')
    zoom_in.focus()
    for _ in range(8):
        page.keyboard.press("Enter")
    assert zoom_in.is_disabled()
    page.keyboard.press("-")
    assert viewer.locator("output").inner_text() == "480%"
    page.keyboard.press("0")
    assert viewer.locator("output").inner_text() == "100%"
    page.keyboard.press("Escape")
    diagram.locator(".diagram-preview > svg").wait_for()
    assert button.evaluate("el => document.activeElement === el")

    diagram.locator(".diagram-preview").click()
    chart.wait_for()
    page.mouse.move(640, 420)
    page.mouse.wheel(0, -200)
    viewer.locator(".diagram-viewport.zoomed").wait_for()
    viewer.locator('[data-zoom="fit"]').click()
    assert viewer.locator("output").inner_text() == "100%"
    viewer.get_by_role("button", name="닫기").click()
    diagram.locator(".diagram-preview > svg").wait_for()


def check_reading(page, base):
    # 도식이 도착하지 않아도 테마 전환과 원문 확인이 가능해야 합니다.
    bundle = "**/js/diagrams.bundle.*.js"
    pending = []
    page.route(bundle, lambda route: pending.append(route))
    with page.expect_request(bundle):
        page.goto(base + "/posts/books-search/", wait_until="domcontentloaded")
    diagram = page.locator(".diagram")
    assert diagram.locator("code").is_visible()
    page.locator("#appearance-switcher").click()
    assert not page.locator("html.dark").count()
    pending.pop().fallback()
    page.unroute(bundle)
    svg = diagram.locator(".diagram-preview > svg")
    svg.wait_for()
    previous_id = svg.get_attribute("id")
    check_viewer(page, diagram)
    assert svg.get_attribute("id") == previous_id
    page.locator("#appearance-switcher").click()
    diagram.locator(f'.diagram-preview > svg:not([id="{previous_id}"])').wait_for()
    diagram.locator("summary").click()
    source = diagram.locator("code").text_content()
    assert source.startswith("flowchart LR") and "-->" in source
    diagram.locator(".copy-button").click()
    diagram.get_by_text("복사되었습니다", exact=True).wait_for()
    assert page.evaluate("navigator.clipboard.readText()") == source

    # 강조 표시가 없는 언어와 들여쓰기가 있는 코드에서도 표시 내용을 그대로 복사합니다.
    code = diagram.locator("code")
    sample = "    key: value\n    other: true"
    code.evaluate("(node, text) => node.textContent = text", sample)
    diagram.locator(".copy-button").click()
    page.wait_for_function("async text => await navigator.clipboard.readText() === text", arg=sample)
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw new Error('denied') } }")
    diagram.locator(".copy-button").click()
    diagram.get_by_text("복사 실패", exact=False).wait_for()

    # 다시 렌더링할 때 도식 문법이 잘못되면 이전 그림 대신 원문이 보입니다.
    page.locator("#appearance-switcher").click()
    diagram.get_by_text("도식을 표시할 수 없어", exact=False).wait_for()
    assert code.is_visible() and code.text_content() == sample and not svg.count()
    assert diagram.locator(".diagram-open").is_hidden()


def check_toc(page, base):
    page.set_viewport_size({"width": 1440, "height": 1080})
    for slug in ("books-search", "books-compose", "docker-storage", "review-notes"):
        page.goto(base + "/posts/" + slug + "/")
        links = page.locator("#TableOfContents a")
        links.last.click()
        page.wait_for_function("scrollY + innerHeight >= document.documentElement.scrollHeight - 1")
        expect(links.last).to_have_attribute("aria-current", "location")
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        expect(links.first).to_have_attribute("aria-current", "location")
        assert page.locator("#TableOfContents a[aria-current]").count() == 1
    page.set_viewport_size({"width": 1280, "height": 850})


def check_search(page, base):
    requests = []

    def record(request):
        requests.append(request.url)

    page.on('request', record)
    page.set_viewport_size({"width": 1280, "height": 840})
    page.goto(base + "/about/")
    assert base + "/index.json" not in requests
    page.route("**/index.json", lambda route: route.abort(), times=1)
    page.locator("#search-button").click()
    dialog = page.locator("dialog.post-search")
    query = dialog.get_by_role("searchbox")
    links = dialog.locator(".search-results a")
    expect(query).to_be_focused()
    dialog.get_by_role("button", name="다시 시도").click()
    query.fill("바인드마운트")
    expect(links).to_have_count(2)
    expect(links.first).to_have_attribute("href", "/posts/docker-storage/")
    expect(links.first.locator("strong mark")).to_have_text("바인드 마운트")
    expect(links.last.locator("p mark")).to_have_text("바인드 마운트")
    query.fill("docker 바인드마운트")
    expect(links.last.locator("p mark")).to_have_text("바인드 마운트")
    query.fill("Compose DOCKER")
    expect(links.first).to_have_attribute("href", "/posts/books-compose/")
    query.fill("작은책장만들기 pYtHoN")
    expect(links).to_have_count(1)
    expect(links.locator("small mark")).to_have_text(["Python", "작은 책장 만들기"])
    query.fill("Python 작은 책장")
    expect(links).to_have_attribute("href", "/posts/books-search/")
    query.fill("두가지저장방식을")
    expect(links.first.locator("p mark")).to_have_text("두 가지 저장 방식을")
    for term in ('return ""', '-->'):
        query.fill(term)
        expect(links).to_have_attribute("href", "/posts/books-search/")
        expect(links.locator("p")).to_contain_text(term)
    for term in ("34", "확대", "도식 원문", "볼륨에볼륨은"):
        query.fill(term)
        expect(links).to_have_count(0)
    query.fill("볼륨에 볼륨은")
    expect(links.first).to_have_attribute("href", "/posts/docker-storage/")
    query.fill("Python Docker")
    expect(links).to_have_count(0)
    query.fill("docker 비밀검색어")
    expect(links).to_have_count(0)
    expect(dialog.get_by_role("status")).to_contain_text("없습니다")
    expect(dialog.get_by_text("태그 둘러보기")).to_have_attribute("href", "/tags/")
    query.press("Enter")
    assert page.url == base + "/about/"
    query.fill("Docker 볼륨")
    expect(links.first).to_have_attribute("href", "/posts/docker-storage/")
    query.dispatch_event("keydown", {"isComposing": True, "key": "Enter", "bubbles": True})
    expect(query).to_be_focused()
    query.press("ArrowDown")
    expect(links.first).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(query).to_be_focused()
    query.press("Escape")
    expect(page.locator("#search-button")).to_be_focused()
    page.keyboard.press("Control+k")
    expect(query).to_have_value("")
    page.locator(".search-close").click()
    assert requests.count(base + "/index.json") == 2
    assert all(not urlsplit(url).query for url in requests), requests
    assert not page.evaluate("location.search || location.hash")
    page.remove_listener('request', record)

    page.set_viewport_size({"width": 320, "height": 640})
    page.locator("#search-button-mobile").click()
    query.fill("스토리지")
    expect(links.first.locator("small mark")).to_have_text("스토리지")
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    query.press("Enter")
    page.wait_for_url(base + "/posts/docker-storage/")
    page.set_viewport_size({"width": 1280, "height": 840})
    print("검색 검사 통과 · 지연 로드, 재시도, 한글 공백, 코드 기호, 문단 구분, 키보드와 모바일")


def check_search_pages(page, base):
    posts = [
        {"url": f"/posts/sample-{n}/", "title": f"예시 {n}", "tags": [], "series": [],
         "summary": "글 소개", "body": "입력 " * 90}
        for n in range(41)
    ]
    posts[0]["body"] += '\n' + '앞' * 70 + '기호 <span>😀</span>' + '😀' * 90
    page.route("**/index.json", lambda route: route.fulfill(json=posts), times=1)
    page.goto(base + "/about/")
    page.locator("button#search-button").click()
    dialog = page.locator("dialog.post-search")
    query = dialog.get_by_role("searchbox")
    more = dialog.get_by_role("button", name="더 보기")
    links = dialog.locator(".search-results a")
    query.fill("입력")
    expect(links).to_have_count(20)
    expect(dialog.get_by_role("status")).to_contain_text("41편 중 20편")
    snippet = links.first.locator("p")
    excerpt = snippet.text_content()
    assert len(excerpt) <= 120 and excerpt.endswith("…")
    assert snippet.locator("mark").count()
    links.last.press("ArrowDown")
    expect(more).to_be_focused()
    more.press("Enter")
    expect(links).to_have_count(40)
    expect(links.nth(20)).to_be_focused()
    more.click()
    expect(links).to_have_count(41)
    expect(more).to_be_hidden()
    assert len(set(links.evaluate_all("links => links.map(link => link.href)"))) == 41
    query.fill("기호")
    expect(links).to_have_count(1)
    excerpt = snippet.text_content()
    assert len(excerpt) <= 120 and excerpt.startswith("…") and excerpt.endswith("…")
    assert "<span>😀</span>" in excerpt and "\ufffd" not in excerpt
    query.fill("예시")
    expect(links).to_have_count(20)
    expect(more).to_be_visible()
    query.fill("")
    expect(links).to_have_count(0)
    expect(more).to_be_hidden()
    query.press("Escape")
    print("검색 결과 검사 통과 · 120자 발췌, 20편씩 추가, 키보드 초점과 목록 초기화")


def check_feed(page, base):
    page.goto(base)
    page.evaluate("document.fonts.ready")
    fonts = page.evaluate("""performance.getEntriesByType("resource")
        .filter(e => e.name.endsWith(".woff2")).map(e => e.name)""")
    assert fonts and all("/woff2-dynamic-subset/" in url for url in fonts), fonts
    assert page.locator('#feed img[loading="lazy"]').count() == 2
    assert page.locator('#feed img').first.get_attribute('loading') is None
    page.locator('[data-view="grid"]').click()

    # 지연 스크립트가 도착하기 전에도 저장한 격자 레이아웃이 적용되어야 합니다.
    script = "**/js/notes.min.*.js"
    page.route(script, lambda route: route.fulfill(content_type="text/javascript", body=""))
    page.reload()
    page.unroute(script)
    feed = page.locator("#feed")
    assert feed.evaluate("el => getComputedStyle(el).display") == "grid"
    entry = feed.locator(".entry").first
    image = entry.locator("img")
    image.evaluate("""async img => {
        img.src = '/bg.svg';
        await img.decode();
    }""")
    for width in (1280, 768, 390):
        page.set_viewport_size({"width": width, "height": 850})
        box = image.bounding_box()
        assert box["y"] + box["height"] <= entry.locator(".meta").bounding_box()["y"], width

    page.add_init_script("""Object.defineProperty(window, "localStorage", {
        get() { throw new DOMException("blocked", "SecurityError"); }
    })""")
    page.reload()
    assert page.locator("html.dark").count() == 1
    page.locator("#appearance-switcher-mobile").click()
    assert page.locator("html.dark").count() == 0
    page.locator('[data-view="grid"]').click()
    assert feed.evaluate("el => getComputedStyle(el).display") == "grid"
    page.locator('[data-view="list"]').click()
    assert feed.evaluate("el => getComputedStyle(el).display") != "grid"


def check_integrations(browser, temp):
    # 공개 글 개수에 의존하지 않고 운영 템플릿과 압축된 JS를 함께 검사합니다.
    repo = Path(__file__).resolve().parents[1]
    content, output = temp / "content", temp / "public"
    shutil.copytree(repo / "content", content, ignore=shutil.ignore_patterns("posts"))
    shutil.copytree(repo / "examples/posts/docker-storage", content / "posts/docker-storage")
    with (content / "posts/docker-storage/index.md").open("a") as post:
        post.write("\n\n## Search Modal\n\n## Search Query\n\n## Search Button\n")
    base = "https://example.invalid/"
    url = base + "posts/docker-storage/"
    config = temp / "analytics.toml"
    config.write_text(f'[params]\nwebAnalyticsURL = "{base}"\nwebAnalyticsToken = "{"a" * 32}"\n')
    subprocess.run([repo / ".tools/hugo", "--environment", "production", "--baseURL", base,
                    "--config", f"hugo.toml,{config}",
                    "--contentDir", content, "--destination", output, "--noBuildLock", "--quiet"],
                   cwd=repo, check=True)
    # 예제 글의 목록 썸네일은 운영 정적 파일에 없으므로 임시 사이트에서만 제공합니다.
    (output / "art").mkdir(exist_ok=True)
    shutil.copyfile(repo / "examples/art/docker-storage.svg", output / "art/docker-storage.svg")

    page = browser.new_page(viewport={"width": 390, "height": 640})
    page.set_default_timeout(4000)
    page.clock.install()
    calls, beacons, errors = [], [], []
    page.on("pageerror", lambda err: errors.append(str(err)))
    block_client = False

    def intercept(route):
        request = route.request
        if request.url.startswith(base):
            path = (output / unquote(urlsplit(request.url).path).lstrip("/")).resolve()
            assert path.is_relative_to(output)
            if path.is_dir():
                path /= "index.html"
            route.fulfill(path=path)
        elif request.url == "https://static.cloudflareinsights.com/beacon.min.js":
            beacons.append(request)
            route.abort()
        elif request.url == "https://giscus.app/client.js":
            calls.append(request)
            if block_client:
                route.abort()
                return
            route.fulfill(content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"},
                          body="""const frame = document.createElement('iframe');
                                  frame.src = 'https://giscus.app/ko/widget';
                                  frame.dataset.url = location.href;
                                  document.querySelector('.giscus').append(frame);""")
        elif request.url == "https://giscus.app/ko/widget":
            route.fulfill(content_type="text/html", body="""<body><script>
                onmessage = e => document.body.textContent = e.data.giscus.setConfig.theme;
                </script></body>""")
        else:
            errors.append("허용하지 않은 외부 요청")
            route.abort()

    page.route("**/*", intercept)
    page.goto(base)
    if page.evaluate("navigator.doNotTrack === '1' || navigator.globalPrivacyControl"):
        raise AssertionError("기본 통계 동작 검사에는 추적 거부가 해제된 브라우저가 필요합니다.")
    assert len(beacons) == 1 and "referer" not in beacons[0].all_headers()
    config = page.locator("script[data-cf-beacon]").evaluate("s => JSON.parse(s.dataset.cfBeacon)")
    assert config == {"spa": False, "token": "a" * 32}
    expect(page.locator("main")).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 640})
    option = page.get_by_label("이 브라우저에서 집계 제외")
    info = page.locator(".visit-info summary")
    info.click()
    option.check()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.reload()
    info.click()
    expect(option).to_be_checked()
    assert len(beacons) == 1
    option.uncheck()
    page.goto(base + "about/")
    assert len(beacons) == 2
    page.set_viewport_size({"width": 390, "height": 640})
    page.goto(url + "?source=private#reading")
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    expect(page.locator(".anchor#search-modal")).to_have_count(1)
    expect(page.locator(".copy-button").first).to_be_attached()
    page.locator("button#search-button-mobile").click()
    query = page.locator("dialog.post-search").get_by_role("searchbox")
    query.fill("바인드마운트")
    expect(page.locator(".search-results a")).to_have_count(1)
    query.press("Escape")
    assert not calls and not page.locator("script[src*='giscus.app']").count()
    assert page.locator('meta[name="giscus:backlink"]').get_attribute("content") == url
    page.locator(".comments").scroll_into_view_if_needed()
    widget = page.frame_locator(".giscus iframe").locator("body")
    expect(widget).to_have_text("dark")
    assert page.locator(".giscus iframe").get_attribute("data-url") == url + "#reading"
    assert "referer" not in calls[0].all_headers()
    data = page.locator("script[src*='giscus.app']").evaluate("s => ({...s.dataset})")
    assert data["mapping"] == "specific" and data["term"] == page.locator(".comments").get_attribute("data-post")
    assert data["strict"] == "1" and data["category"] == "Blog Comments"
    assert data["lang"] == "ko" and data["theme"] == "dark" and data["reactionsEnabled"] == "1"
    page.locator("#appearance-switcher-mobile").click()
    expect(widget).to_have_text("light")
    assert len(calls) == 1

    # iframe의 load만으로는 정상 응답으로 보지 않습니다. 늦은 응답도 같은 프레임에서 받습니다.
    status = page.locator('.comments [role="status"]')
    page.clock.fast_forward(11000)
    expect(status).to_contain_text("댓글 응답이 늦어지고 있습니다")
    widget.evaluate("() => parent.postMessage({giscus:{resizeHeight: 380}}, 'https://example.invalid')")
    expect(status).to_be_empty()

    # 로그인 복귀 시 스크롤 없이 처리하고, 스크립트나 저장소가 막혀도 주소를 정리합니다.
    callback = url + "?source=private&giscus=fake-session#return"
    page.goto(callback)
    expect(widget).to_have_text("light")
    assert page.url == url + "#return"
    assert page.evaluate("JSON.parse(localStorage.getItem('giscus-session'))") == "fake-session"
    assert len(calls) == 2 and len(beacons) == 2
    block_client = True
    page.goto(callback)
    expect(status).to_contain_text("댓글을 불러오지 못했습니다")
    assert page.url == url + "#return"
    expect(page.locator(".article-content")).to_contain_text("볼륨")

    page.add_init_script("""Object.defineProperty(window, 'localStorage', {
        get() { throw new DOMException('blocked', 'SecurityError'); }
    })""")
    page.goto(callback)
    expect(status).to_contain_text("로그인 정보를 저장하지 못했습니다")
    assert "giscus" not in page.url and "fake-session" not in page.url
    page.goto(base)
    assert len(beacons) == 2
    assert len(calls) == 3 and not errors, errors
    for signal, value in (("globalPrivacyControl", "true"), ("doNotTrack", "'1'")):
        private = browser.new_page()
        private.add_init_script(f"Object.defineProperty(navigator, '{signal}', {{get: () => {value}}})")
        private.route("**/*", intercept)
        private.goto(base)
        assert not private.locator("script[data-cf-beacon]").count() and len(beacons) == 2
        private.close()
    assert not errors, errors
    print("통계 검사 통과 · 제외 설정, 추적 거부, 쿼리·로그인 보호, 외부 요청 실패")
    page.close()
    print("댓글 검사 통과 · 운영 빌드, 지연 로딩, 주소 정리, 로그인 복귀, 위젯 지연·실패")


def verify(page, base, root):
    problems = []
    page.on("pageerror", lambda err: problems.append(str(err)))
    page.on("response", lambda r: problems.append(r.url) if r.status >= 400 else None)

    def local_only(route):
        if route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            problems.append(route.request.url)
            route.abort()

    page.route("**/*", local_only)
    page.set_default_timeout(4000)
    pages = list(root.rglob("index.html"))
    for file in pages:
        url = "/" + file.relative_to(root).as_posix().removesuffix("index.html")
        page.goto(base + url)
        page.evaluate("document.fonts.ready")
        assert page.locator("h1").count() == 1, url
        if page.locator(".diagram").count():
            page.locator(".diagram-preview > svg").first.wait_for()
        else:
            assert not page.locator('script[src*="diagrams.bundle"]').count(), url
        for img in page.locator("img").all():
            if img.get_attribute("loading") == "lazy":
                img.scroll_into_view_if_needed()
            img.evaluate("el => el.decode()")
        for path in page.locator("a[href]").evaluate_all("els => els.map(el => el.getAttribute('href'))"):
            parsed = urlsplit(path)
            if parsed.scheme:
                assert parsed.scheme == "https", path
                continue
            if parsed.path:
                target = root / unquote(parsed.path).lstrip("/")
                assert (target / "index.html").is_file() or target.is_file(), (url, path)
            if parsed.fragment and not parsed.path:
                assert page.evaluate("id => !!document.getElementById(id)", unquote(parsed.fragment)), (url, path)
        for width in (1280, 390, 320):
            page.set_viewport_size({"width": width, "height": 860})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (url, width)
            assert page.locator(".toc-right:visible").evaluate_all(
                "tocs => tocs.every(toc => toc.scrollWidth <= toc.clientWidth)"
            ), (url, width)

    page.goto(base)
    assert page.locator("html.dark").count() == 1
    page.emulate_media(color_scheme="dark")
    page.emulate_media(color_scheme="light")
    assert page.locator("html.dark").count() == 1
    menu = page.locator(".mobile-header-row > label")
    menu.press("Enter")
    page.locator("#mobile-menu-dialog").wait_for()
    page.keyboard.press("Escape")
    page.locator("#mobile-menu-dialog").wait_for(state="hidden")
    assert menu.evaluate("el => document.activeElement === el")
    page.locator("#appearance-switcher-mobile").press("Space")
    page.reload()
    assert page.locator("html.dark").count() == 0
    page.locator('[data-view="grid"]').press("Enter")
    page.locator(".filters a", has_text="프로젝트").click()
    page.wait_for_url("**/category/project/", wait_until="load")
    assert page.locator(".grid-view #feed .entry").count() == 3
    page.locator('[data-view="list"]').click()
    assert page.locator(".filters [aria-current]").inner_text() == "프로젝트"
    page.goto(base + "/tags/docker/")
    assert page.locator(".entry").count() == 2
    page.goto(base + "/posts/docker-storage/")
    page.locator(".toc-inside summary").press("Enter")
    page.locator("#TableOfContentsMobile a").last.press("Enter")
    page.wait_for_url("**/posts/docker-storage/#*")
    assert unquote(urlsplit(page.url).fragment) == "선택-기준-정리"
    assert page.locator("table").count() == 1
    page.set_viewport_size({"width": 1280, "height": 850})
    assert page.locator("html.dark").count() == 0
    page.locator("#appearance-switcher").press("Enter")
    assert page.locator("html.dark").count() == 1
    page.locator(".copy-button").first.press("Enter")
    page.get_by_text("복사되었습니다", exact=True).wait_for()
    assert "records:/data" in page.evaluate("navigator.clipboard.readText()")
    # 줄 번호가 섞인 화면용 HTML보다 Hugo가 보존한 원문을 우선합니다.
    sample = 'if a < b:\n    print("a & b")'
    block = page.locator(".highlight-wrapper").last
    block.evaluate("(el, text) => el.dataset.source = text", sample)
    block.locator(".copy-button").click()
    page.wait_for_function("async text => await navigator.clipboard.readText() === text", arg=sample)
    page.goto(base)
    entries = page.locator("#feed .entry")
    assert entries.count() == 5
    dates = entries.locator("time").all_inner_texts()
    assert dates == sorted(dates, reverse=True)
    expected = ["/posts/books-" + slug + "/" for slug in ("start", "search", "compose")]
    page.locator(".series-link").first.click()
    page.wait_for_url("**/series/*/", wait_until="load")
    paths = page.locator("h2 a").evaluate_all("els => els.map(el => el.pathname)")
    assert paths == expected, paths
    for i, path in enumerate(expected):
        page.goto(base + path)
        assert f"{i+1}편" in page.locator(".series-link").inner_text()
        for label, n in (("이전 편", i-1), ("다음 편", i+1)):
            link = page.locator(".neighbors a", has_text=label)
            if 0 <= n < len(expected):
                assert link.get_attribute("href") == expected[n]
            else:
                assert link.count() == 0
    check_search(page, base)
    check_search_pages(page, base)
    check_toc(page, base)
    check_reading(page, base)
    check_feed(page, base)
    assert not problems, problems
    print(f"브라우저 검사 통과 · {len(pages)}페이지 · 320/390/1280px · 목차 1440px")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(root))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(color_scheme="light", permissions=["clipboard-read", "clipboard-write"])
            verify(page, f"http://127.0.0.1:{server.server_port}", root)
            with TemporaryDirectory() as temp:
                check_integrations(browser, Path(temp))
            repo = Path(__file__).resolve().parents[1]
            script = (repo / "scripts/analytics.gs").read_text()
            tests = (repo / "tests/analytics.js").read_text()
            browser.new_page().evaluate("() => {\n" + script + "\n" + tests + "\n}")
            print("통계 시트 검사 통과 · 연도 경계, 중복 방지, 누락 복구, 조회 실패")
            browser.close()
        server.shutdown()
