# Brain Gains

Hugo와 Blowfish로 만드는 한국어 기술 블로그입니다. 첫 화면에서는 글을 최신순으로, 시리즈에서는 읽는 순서대로 보여 줍니다. 유형 필터와 태그는 각각 고유 주소를 갖습니다.

## 로컬 시안 보기

Linux x86_64 또는 WSL에서 Bash, curl, tar, sha256sum을 사용합니다. 처음 설치하거나 기존 단일 글꼴에서 분할 글꼴로 전환할 때는 설치 스크립트를 실행한 뒤 미리보기를 시작합니다.

```bash
bash scripts/setup.sh
bash scripts/preview.sh
```

[로컬 시안 열기](http://localhost:1313/) · 종료는 실행한 터미널에서 Ctrl+C를 누릅니다. 서버는 루프백에만 연결되며 미리보기 결과를 메모리에만 보관합니다.

예제 글 5편과 그림은 `examples/`에 있습니다. 가상의 프로젝트와 회고를 포함하며 `demo.toml`을 추가한 빌드에서만 노출됩니다. 예제 빌드는 실제 게시글을 제외하고, 기본 빌드는 `content/posts/`의 공개 글을 사용합니다. 비공개 원고와 검토 기록은 이 저장소에 두지 않습니다.

## 글과 화면 구성

- 글 주소는 `/posts/<slug>/`입니다. 공개 글은 승인 후 내보낸 `content/posts/<slug>/index.md`와 본문에 쓴 `images/`의 그림만 사용합니다. [검색 기능 개발기](examples/posts/books-search/index.md)는 테마 미리보기용 예제입니다.
- 글에는 발행일(`date`)과 고유한 `post_id`가 필요합니다. Vault가 발급한 ID(`post-`와 소문자 16진수 32자리)를 그대로 사용하세요. 발행일 누락, ID 누락·형식 오류·중복은 빌드 단계에서 차단합니다.
- 서로 다른 글이나 태그의 출력 경로가 겹치면 빌드가 실패합니다. `Duplicate target paths`에 나온 경로를 확인하고 중복된 `slug` 또는 태그 표기를 조정하세요. 예를 들어 `C`와 `C#`을 함께 사용하면 두 태그가 모두 `/tags/c/`로 연결되므로 `C#`에 `CSharp` 같은 별도 이름을 사용합니다.
- 글 유형은 `knowledge`, `project`, `reflection` 중 하나입니다. 태그는 여러 개를 지정할 수 있습니다.
- 시리즈는 최대 하나입니다. `series_order`에는 시리즈 내에서 겹치지 않는 양의 정수를 넣습니다. 예를 들어 100과 200 사이에 150을 추가하면 화면에서 1·2·3편으로 표시합니다. 주소와 `post_id`는 바뀌지 않습니다.
- 목록과 본문은 `layouts/`, 색상과 글꼴은 `assets/css/custom.css`에서 조정합니다. 메뉴와 목차는 Blowfish를 사용합니다. 목차의 현재 위치 표시와 화면 모드 전환, 코드 복사는 `assets/js/`에서 처리합니다.
- `mermaid` 코드 블록은 해당 글에서만 로컬 Mermaid를 비동기로 불러와 표시합니다. 흐름도의 사각형 노드에 `:::accent`를 붙이면 강조됩니다. 도식을 클릭하면 버튼·휠·두 손가락으로 확대하고 드래그·방향키로 이동할 수 있습니다. `0`으로 화면에 맞추고 `Esc`로 닫습니다. ‘도식 원문’을 열면 원래 코드를 확인하고 복사할 수 있습니다.
- 목록 이미지는 8:5 영역에 맞춰 가운데를 기준으로 잘라 표시합니다. 첫 세 글 이후의 이미지는 브라우저가 필요할 때 불러옵니다.
- [Hugo 0.172.3](https://github.com/gohugoio/hugo/releases/tag/v0.172.3), [Blowfish 3.13.0](https://github.com/nunocoracao/blowfish/tree/v3.13.0), [Pretendard 1.3.9](https://github.com/orioncactus/pretendard/tree/v1.3.9)를 사용합니다. 설치 스크립트가 내려받은 파일의 SHA-256을 대조합니다. 글꼴은 페이지에 필요한 문자 범위만 받아오며 분할 파일과 이용 조건은 사이트의 `/fonts/`에 함께 제공합니다.

## 검증

```bash
python3 -B tests/build.py
.tools/hugo --panicOnWarning --cleanDestinationDir
.tools/hugo --config hugo.toml,demo.toml --destination .tools/demo --cleanDestinationDir --panicOnWarning
python3 -B tests/browser.py .tools/demo
```

### 게시글 공개 검사

공개 저장소에서는 브랜치에 푸시하면 파일이 보입니다. **푸시 전에** 공개 요청과 승인본을 대조하고 전체 변경 파일을 검토한 뒤 `python3 -B tests/build.py`를 실행하세요. PR 검사로 이미 노출된 파일을 회수할 수는 없습니다.

- 글 폴더에는 내보내기가 생성한 단일 행 속성(`title`, `summary`, `slug`, `category`, `tags`, `post_id`, `date`)만 사용합니다. 수정판은 `lastmod`를, 시리즈는 `series`와 `series_order`를 함께 쓸 수 있습니다. 폴더 이름과 `slug`가 같아야 합니다.
- 초안 표시, 검토 기록, 그 밖의 파일이나 심볼릭 링크가 있으면 중단합니다. 본문과 속성의 개인 경로·연락처·인증 정보 의심 패턴, 내부 메모와 Wiki 링크도 확인합니다. Mermaid나 HTML 코드 예제의 주석은 허용하며, 코드에 있는 인증 정보와 개인 경로는 계속 검사합니다.
- PNG·JPEG·WebP·GIF의 파일 형식과 대표적인 메타데이터 흔적을 살핍니다. GIF는 각 프레임 전후의 설명과 공개 대상이 아닌 확장 블록도 검사합니다. 빌드된 본문에서 사용하는 그림과 첨부 목록이 다르거나 원본·축소본·화면 크기별 이미지가 외부 주소를 가리키면 중단합니다. 검사 실패 시 원고와 자산을 확인하고 공개 내용이 달라지면 다시 승인받습니다.
- 패턴 검사에는 오탐과 누락이 있을 수 있습니다. 공개 CI에서는 비공개 승인 이력을 읽지 않습니다. 이미지에 찍힌 내용과 이용 권한은 사람이 확인하세요.

빌드 검사는 임시 복사본에서 공개용 HTML의 내부 링크와 소제목, 본문 이미지와 썸네일의 존재 여부를 확인합니다. 주소에 HTTP 기본 포트 80이나 HTTPS 기본 포트 443을 적어도 같은 사이트의 링크는 검사합니다. 외부 사이트에는 접속하지 않습니다. 별도 표본으로 글 ID와 발행일, 줄 번호를 제외한 복사 원문, 실제 글과 예제 분리, 주소 충돌, 도메인 변경, RSS, 시리즈 순서를 검사합니다.

브라우저 검사에는 Python Playwright와 Chromium이 필요합니다. 예제 HTML을 로컬에서 열어 화면 폭, 링크, 필터, 키보드 조작, 코드 복사·실패 안내, 목차의 마지막 항목 강조, 도식 로딩 중 테마 전환, 확대·이동과 초점 유지, 저장소 차단, 분할 글꼴, 격자 배치와 시리즈 이동을 검사하며 외부 요청이 발생하면 실패합니다.

## GitHub Pages 배포

[Hugo Pages 워크플로](.github/workflows/pages.yml)는 `main` 대상 PR에서 공개용 빌드와 예제 브라우저 검사를 실행합니다. PR의 파일과 예제는 공개 저장소에서 누구나 볼 수 있으므로 공개를 승인한 자료만 푸시하세요.

`main`은 직접 푸시, 강제 푸시와 삭제를 차단합니다. 병합하려면 최신 `main`을 반영하고 GitHub Actions의 `Build and test`를 통과해야 합니다. 사이트 코드 변경은 리뷰를 확인한 뒤 운영자가 직접 병합합니다.

`main`에 병합하면 같은 검사를 다시 실행합니다. 모두 통과하면 `public/`만 [Brain Gains](https://maeng0830.github.io/)에 배포합니다. `.tools/demo/`는 브라우저 검사에만 사용합니다. 검사에 실패하면 기존 배포가 유지됩니다.

저장소 설정의 **Pages → Build and deployment → Source**는 **GitHub Actions**로 두고, **Environments → github-pages**에서는 `main` 브랜치만 허용합니다.

검사 실패 시 해당 실행의 배포 단계가 건너뛰어졌는지 확인하세요. 배포 단계에서 실패했거나 결과가 모호하면 [배포 실행 기록](https://github.com/maeng0830/maeng0830.github.io/actions/workflows/pages.yml)에서 마지막 성공 커밋과 실패한 단계를 구분하고 실제 글 주소와 이미지를 확인합니다. 확인 전에는 새 버전을 게시 완료로 기록하거나 중복 배포하지 않습니다.
