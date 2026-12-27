# 블로그 방문 통계 운영

공개 블로그는 Cloudflare Web Analytics로 조회수와 유입을 집계합니다. Cloudflare에서 볼 수 있는 [최근 6개월](https://developers.cloudflare.com/web-analytics/faq/)보다 긴 기간을 비교하려고, 매일 Google Apps Script가 집계 결과를 비공개 Google Sheets에 저장합니다. GitHub Pages와 별개로 실행하므로 PC가 꺼져도 동작합니다.

## 공개 사이트

1. [Web Analytics](https://developers.cloudflare.com/web-analytics/get-started/)에 호스트 이름을 등록합니다. GitHub Pages에서는 수동 설치를 선택합니다. 설치 코드의 공개 식별자만 `hugo.toml`의 `params.webAnalyticsToken`에 넣습니다. 테마의 다른 통계 기능과 함께 사용하지 않습니다.
2. 운영 호스트를 바꾸면 `baseURL`, `params.webAnalyticsURL`, Web Analytics 호스트, [수집 코드](analytics.gs)의 `HOST`와 실제 Apps Script를 함께 갱신합니다. 게시글의 `post_id`는 유지합니다. 공개 빌드의 `/post-ids.json`은 글 경로와 ID만 제공합니다.
3. 배포 후 추적 거부가 꺼진 브라우저에서 쿼리 없는 공개 글을 열고 네트워크와 Cloudflare 대시보드를 확인합니다. 하단에서 집계 제외를 선택한 뒤 새 페이지에서 통계 요청이 없어야 합니다.

공개 페이지에서 기본 집계합니다. 제외 선택은 해당 브라우저의 로컬 저장소에만 기록하며 다음 페이지부터 적용합니다. 브라우저의 GPC 또는 DNT 신호가 켜졌거나 저장소 접근이 차단되면 집계하지 않습니다. 예제, 로컬 서버, 미리보기, 404 화면, 댓글 로그인 복귀, 쿼리가 붙은 주소나 유입 URL도 제외합니다. 광고 차단과 표본 추출을 포함해 실제 열람 횟수와 차이가 생길 수 있습니다. 사전 동의가 필요한 환경에서는 동의 전에 외부 스크립트를 막는 절차를 먼저 준비합니다.

## 검색 유입

Search Console의 URL 접두어 속성을 사용합니다. 소유권 확인 메타 태그는 등록한 공개 주소의 홈에만 넣습니다. 배포 후 HTML 태그로 소유권을 확인하고 [사이트맵](https://maeng0830.github.io/sitemap.xml)을 제출합니다. 소유권 유지를 위해 태그를 유지합니다. 도메인 이전 시 새 속성의 URL과 확인 태그를 함께 갱신하세요. Google의 검색어·노출·클릭 보고서와 사이트 방문 통계는 각각 확인합니다.

## 비공개 시트 연결

1. 본인만 접근하는 새 Google Sheets 파일에서 **확장 프로그램 → Apps Script**를 엽니다. [analytics.gs](analytics.gs) 내용을 붙여 넣고 저장합니다. 웹 앱으로 배포하지 않습니다.
2. Cloudflare에서 [Account Analytics 읽기 권한](https://developers.cloudflare.com/analytics/graphql-api/getting-started/authentication/api-token-auth/)만 허용한 토큰을 만듭니다. 이 권한은 해당 계정의 다른 사이트 통계에도 접근할 수 있습니다. 만료 날짜를 정했다면 그 전에 교체합니다.
3. Apps Script의 **프로젝트 설정 → 스크립트 속성**에 계정 ID를 `CF_ACCOUNT_ID`로, 조회 토큰을 `CF_API_TOKEN`으로 저장합니다. 시트 셀이나 소스, 빌드 설정에는 기록하지 않습니다. [스크립트 속성](https://developers.google.com/apps-script/guides/properties)은 프로젝트 사용자 사이에 공유되므로 시트와 편집 권한은 비공개로 유지합니다.
4. `checkConnection`을 실행합니다. 직접 만든 프로젝트인지, 요청 범위가 현재 시트와 외부 요청인지 확인합니다. 연결 성공과 조회 가능 기간이 표시되어야 합니다. 어제 데이터가 0건이어도 실제 수집이 시작됐는지는 별도 확인합니다.
5. 공개 사이트에서 `/post-ids.json`이 배포되고 첫날이 지난 뒤 `syncAnalytics`를 실행합니다. `방문 통계 YYYY` 시트에서 날짜와 수치를 확인합니다. 같은 날 재실행해도 일자가 중복으로 쌓이지 않아야 합니다.
6. 프로젝트 시간대를 서울로 지정하고 **트리거 → 트리거 추가**에서 `syncAnalytics`, 시간 기반, 일 단위, 오전 3~4시를 선택합니다. 트리거는 하나만 등록하고 실패 알림을 켭니다.

## 읽는 방법과 복구

- 날짜는 서울 기준입니다. ‘전체’는 블로그 전체의 조회수와 방문 횟수, ‘글’은 글별 조회수와 그 글로 시작한 방문 횟수, ‘유입’은 도메인별 방문 횟수입니다. [방문 횟수](https://developers.cloudflare.com/web-analytics/data-metrics/high-level-metrics/)에는 같은 사람이 여러 번 방문한 경우가 포함됩니다.
- 연간 합계를 구할 때는 ‘전체’ 행만 사용합니다. 글별 비교에는 ‘글’ 행만 골라 ID로 묶습니다. 원본 시트는 수집 전용입니다. 피벗 테이블과 차트는 별도 탭에 만듭니다.
- 주소를 재사용하면 이미 집계된 날짜는 당시 글 ID를 유지합니다. 하루 안에 같은 주소로 글이 바뀌거나 기록이 없는 날은 방문 시점의 글을 구분할 수 없으므로 다른 글에 기존 주소를 재사용하지 마세요.
- 최초 실행은 어제까지 3일을 대상으로 합니다. 첫 조회가 실패해도 시작일은 유지합니다. 이후 매일 같은 기간을 갱신하고 최초 수집일(`FIRST_DAY`) 이후 빠진 날짜도 조회 가능한 범위에서 오래된 순으로 보충합니다. 한 번에 최대 10일을 처리합니다. 실행 로그에 남은 날짜가 있으면 다시 실행합니다.
- 실패 시 Apps Script 실행 기록에서 오류를 확인합니다. 토큰 만료, 조회 범위, 응답 행 제한, 글 목록 배포 상태를 확인한 뒤 재실행합니다. 기존 조회수가 양수인 날짜에 0건이 반환되면 저장을 중단합니다. Cloudflare에서 이미 조회할 수 없는 기간은 복구할 수 없습니다.
