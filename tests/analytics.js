// 실제 Google 계정·Cloudflare API 없이 Apps Script의 날짜 경계와 갱신을 검사합니다.
const check = (value, reason) => { if (!value) throw Error(reason); };
const sheets = new Map();
const props = new Map([['CF_ACCOUNT_ID', 'a'.repeat(32)], ['CF_API_TOKEN', 'test']]);
const PropertiesService = {getScriptProperties: () => ({
  getProperty: key => props.get(key),
  setProperty: (key, val) => props.set(key, val),
})};
const LockService = {getScriptLock: () => ({waitLock() {}, releaseLock() {}})};
const Utilities = {formatDate: date => new Date(date.getTime() + 9 * 3600000).toISOString().slice(0, 10)};
const book = {
  getSheetByName: name => sheets.get(name),
  insertSheet(name) {
    const sheet = {
      rows: [], getLastRow: () => sheet.rows.length, getMaxRows: () => 1000,
      getDataRange: () => ({getValues: () => sheet.rows}),
      getRange: () => ({
        setNumberFormat() {},
        setValues: values => { sheet.rows = values.filter(row => row[0]); },
      }),
      setFrozenRows() {},
    };
    sheets.set(name, sheet);
    return sheet;
  },
};
const SpreadsheetApp = {getActiveSpreadsheet: () => book, flush() {}};
let id = 'post-' + 'a'.repeat(32);
let path = '/posts/original/', count = 4, failure = false;
const queries = [];
const UrlFetchApp = {
  fetch(url, options) {
    if (url.endsWith('/post-ids.json')) {
      check(!options.headers, '공개 URL 인증 정보');
      return {getContentText: () => JSON.stringify({[path]: id})};
    }
    check(url === 'https://api.cloudflare.com/client/v4/graphql' && options.followRedirects === false, 'API 주소');
    const query = JSON.parse(options.payload).query;
    const limits = {enabled: true, maxPageSize: 1000, notOlderThan: DAY * 180 / 1000, maxDuration: 86400};
    let result = {settings: {rumPageloadEventsAdaptiveGroups: limits}};
    if (query.includes('datetime_geq')) {
      queries.push(query);
      result = {
        pages: [{dimensions: {requestPath: path}, sum: {visits: 1}, count}],
        sources: [{dimensions: {refererHost: '=UNSAFE()'}, sum: {visits: 1}}],
      };
    }
    return {getResponseCode: () => 200, getContentText: () =>
      JSON.stringify({data: {viewer: {accounts: [result]}}, errors: failure && result.pages ? [{}] : []})};
  },
};
let now = Date.parse('2026-01-01T16:00:00Z');
Date.now = () => now;
for (const key of ['CF_ACCOUNT_ID', 'CF_API_TOKEN']) {
  const value = props.get(key);
  props.set(key, ' ');
  let message = '';
  try { checkConnection(); } catch (err) { message = err.message; }
  check(message.includes(key) && !message.includes('test'), '누락된 속성만 안내');
  props.set(key, ' ' + value + '\n');
}
// 최초 실행이 실패한 뒤에도 최초 수집일을 잊지 않아야 합니다.
failure = true;
let failedFirst = false;
try { syncAnalytics(); } catch { failedFirst = true; }
check(failedFirst && !sheets.size && props.get('FIRST_DAY') === '2025-12-30', '최초 조회 실패 후 복구 기준');
queries.length = 0;
failure = false;
syncAnalytics();
check(queries.length === 3 && queries[0].includes('2025-12-31T15:00:00Z')
  && queries[0].includes('2026-01-01T15:00:00Z'), '서울 날짜 범위');
const year = sheets.get('방문 통계 2026');
check(year.rows.length === 4 && sheets.get('방문 통계 2025').rows.length === 7, '연도 경계');
check(year.rows[2][3] === id && year.rows[3][2] === '기타', '글 매핑과 수식 차단');
count = 7;
syncAnalytics();
check(year.rows.length === 4 && year.rows[1][4] === 7, '중복 없는 갱신');
for (const empty of [true, false]) {
  count = 0;
  failure = !empty;
  let failed = false;
  try { syncAnalytics(); } catch { failed = true; }
  check(failed && year.rows[1][4] === 7, '조회 실패 시 기존 기록 보존');
}
failure = false;
count = 2;
path = '/posts/new/';
now += DAY * 5;
syncAnalytics();
check(year.rows.length === 19 && year.rows[17][3] === id && year.rows[2][2] !== path, '누락 복구와 주소 변경');

// 같은 주소로 다른 글을 발행해도 이전 날짜의 통계를 새 글에 넘기지 않습니다.
const previousId = id;
id = 'post-' + 'b'.repeat(32);
now += DAY;
syncAnalytics();
const posts = year.rows.filter(row => row[1] === '글');
check(posts.length === 7 && posts.slice(0, 6).every(row => row[3] === previousId)
  && posts[6][3] === id, '주소 재사용 전후의 글 ID 분리');
