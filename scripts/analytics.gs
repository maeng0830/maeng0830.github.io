/**
 * @OnlyCurrentDoc
 * 비공개 스프레드시트에서 실행합니다. 인증 정보는 프로젝트 설정의 스크립트 속성에만 등록합니다.
 */
const HOST = 'maeng0830.github.io';
const DAY = 86400000;
const HEADER = ['날짜(서울)', '구분', '경로 또는 유입 도메인', '글 ID', '조회수', '방문 횟수'];

function cloudflare_(fields) {
  const config = PropertiesService.getScriptProperties();
  const account = (config.getProperty('CF_ACCOUNT_ID') || '').trim();
  const token = (config.getProperty('CF_API_TOKEN') || '').trim();
  if (!account) throw new Error('CF_ACCOUNT_ID 속성이 없거나 값이 비어 있습니다.');
  if (!/^[a-f0-9]{32}$/i.test(account)) {
    throw new Error('CF_ACCOUNT_ID 형식 오류입니다. Cloudflare의 Copy account ID에서 32자리 계정 ID만 복사하세요.');
  }
  if (!token) throw new Error('CF_API_TOKEN 속성이 없거나 값이 비어 있습니다.');
  const response = UrlFetchApp.fetch('https://api.cloudflare.com/client/v4/graphql', {
    method: 'post',
    contentType: 'application/json',
    headers: {Authorization: 'Bearer ' + token},
    payload: JSON.stringify({
      query: 'query($id: String!) { viewer { accounts(filter:{accountTag:$id}) { ' + fields + ' } } }',
      variables: {id: account},
    }),
    followRedirects: false,
    muteHttpExceptions: true,
  });
  if (response.getResponseCode() !== 200) {
    throw new Error('Cloudflare 요청 실패 (HTTP ' + response.getResponseCode() + ')');
  }
  const result = JSON.parse(response.getContentText());
  const accounts = result.data?.viewer?.accounts;
  if (result.errors?.length || accounts?.length !== 1 || !accounts[0]) {
    throw new Error('Cloudflare에서 통계를 읽지 못했습니다. 계정과 Account Analytics 읽기 권한을 확인하세요.');
  }
  return accounts[0];
}

function limits_() {
  const result = cloudflare_('settings { rumPageloadEventsAdaptiveGroups { enabled maxPageSize notOlderThan maxDuration } }');
  const limits = result.settings?.rumPageloadEventsAdaptiveGroups;
  if (!limits?.enabled || !(limits.maxPageSize > 0) || !(limits.maxDuration >= 86400) || !(limits.notOlderThan >= 86400)) {
    throw new Error('이 계정의 Web Analytics 조회 범위를 확인하세요.');
  }
  return limits;
}

// 최초 설정 때 권한과 조회 가능 기간을 확인합니다. 시트는 변경하지 않습니다.
function checkConnection() {
  const limits = limits_();
  const data = daily_(dayKey_(Date.now() - DAY), limits.maxPageSize);
  console.log('연결 성공 · 조회 가능 기간 ' + Math.floor(limits.notOlderThan / 86400)
    + '일 · 어제 조회한 경로 ' + data.pages.length + '개');
}

function dayKey_(time) {
  return Utilities.formatDate(new Date(time), 'Asia/Seoul', 'yyyy-MM-dd');
}

function daily_(day, limit) {
  const start = Date.parse(day + 'T00:00:00+09:00');
  const iso = time => new Date(time).toISOString().replace('.000Z', 'Z');
  const group = 'rumPageloadEventsAdaptiveGroups(limit: ' + limit + ', filter: {'
    + ' requestHost: "' + HOST + '", datetime_geq: "' + iso(start) + '", datetime_lt: "' + iso(start + DAY) + '" })';
  const result = cloudflare_(
    'pages: ' + group + ' { dimensions { requestPath } count sum { visits } } '
    + 'sources: ' + group + ' { dimensions { refererHost } sum { visits } }'
  );
  for (const rows of [result.pages, result.sources]) {
    if (!Array.isArray(rows) || rows.length >= limit) {
      throw new Error(day + ' 통계가 불완전하거나 조회 한도에 도달했습니다.');
    }
  }
  return result;
}

function summarize_(day, data, ids) {
  const rows = [];
  let views = 0, visits = 0;
  for (const page of data.pages) {
    const path = page.dimensions.requestPath;
    if (typeof path !== 'string' || !Number.isFinite(page.count) || page.count < 0
        || !Number.isFinite(page.sum.visits) || page.sum.visits < 0) {
      throw new Error(day + ' 페이지 통계가 올바르지 않습니다.');
    }
    views += page.count;
    visits += page.sum.visits;
    // 임의의 요청 경로나 검색어는 저장하지 않습니다. 공개된 주소와 일치하는 글만 구분합니다.
    if (ids.has(path)) rows.push([day, '글', path, ids.get(path), page.count, page.sum.visits]);
  }
  for (const source of data.sources) {
    const host = source.dimensions.refererHost;
    const count = source.sum.visits;
    if (!Number.isFinite(count) || count < 0) throw new Error(day + ' 유입 통계가 올바르지 않습니다.');
    if (!count || host === HOST) continue;
    const label = !host ? '직접 또는 알 수 없음'
      : /^[a-z0-9][a-z0-9.-]*\.[a-z]{2,63}$/i.test(host) ? host : '기타';
    rows.push([day, '유입', label, '', '', count]);
  }
  rows.unshift([day, '전체', '', '', views, visits]);
  return rows;
}

function readYear_(book, year) {
  const sheet = book.getSheetByName('방문 통계 ' + year);
  if (!sheet || !sheet.getLastRow()) return [];
  const [header, ...rows] = sheet.getDataRange().getValues();
  if (JSON.stringify(header) !== JSON.stringify(HEADER)
      || rows.some(row => typeof row[0] !== 'string' || !row[0].startsWith(year + '-'))) {
    throw new Error(year + '년 통계 시트의 열과 날짜 형식을 확인하세요.');
  }
  return rows;
}

function writeYear_(book, year, previous, changes) {
  const records = previous.filter(row => !changes.has(row[0]));
  for (const rows of changes.values()) records.push(...rows);
  records.sort((a, b) => a[0].localeCompare(b[0]));
  const name = '방문 통계 ' + year;
  const sheet = book.getSheetByName(name) || book.insertSheet(name);
  const values = [HEADER, ...records];
  // 이전 집계보다 행이 줄어들면 같은 쓰기 요청에서 남은 부분도 비웁니다.
  while (values.length < previous.length + 1) values.push(HEADER.map(() => ''));
  if (values.length > sheet.getMaxRows()) {
    sheet.insertRowsAfter(sheet.getMaxRows(), values.length - sheet.getMaxRows());
  }
  sheet.getRange(1, 1, values.length, 4).setNumberFormat('@');
  sheet.getRange(1, 1, values.length, HEADER.length).setValues(values);
  sheet.setFrozenRows(1);
}

function syncAnalytics() {
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const now = Date.now();
    const props = PropertiesService.getScriptProperties();
    // 첫 요청이 실패하더라도 다음 실행에서 복구할 시작일은 고정합니다.
    const recent = dayKey_(now - 3 * DAY);
    const savedFirst = props.getProperty('FIRST_DAY');
    if (!savedFirst) props.setProperty('FIRST_DAY', recent);
    const first = savedFirst || recent;
    const limits = limits_();
    const book = SpreadsheetApp.getActiveSpreadsheet();
    const catalog = JSON.parse(UrlFetchApp.fetch('https://' + HOST + '/post-ids.json', {
      followRedirects: false,
    }).getContentText());
    const ids = new Map(Object.entries(catalog));
    for (const [path, id] of ids) {
      if (!path.startsWith('/posts/') || !/^post-[a-f0-9]{32}$/.test(id)) {
        throw new Error('공개 글 ID 목록의 형식이 올바르지 않습니다.');
      }
    }
    const years = new Map();
    const complete = new Set();
    const pending = [];
    const earliest = now - limits.notOlderThan * 1000;
    // 매일 최근 3일을 다시 받아 지연 반영분을 보충하고, 여유 범위에서 누락일도 복구합니다.
    for (let offset = 1; ; offset++) {
      const day = dayKey_(now - offset * DAY);
      if (day < first || Date.parse(day + 'T00:00:00+09:00') < earliest) break;
      const year = day.slice(0, 4);
      if (!years.has(year)) {
        const previous = readYear_(book, year);
        years.set(year, {previous, changes: new Map()});
        for (const [date, type, path, id] of previous) {
          if (type === '전체') complete.add(date);
          if (type === '글' && !ids.has(path)) ids.set(path, id);
        }
      }
      if (offset <= 3 || !complete.has(day)) pending.push(day);
    }
    // 긴 중단 뒤에는 조회 기한이 가까운 날짜부터 복구합니다.
    const days = pending.filter(day => day >= recent)
      .concat(pending.filter(day => day < recent).reverse()).slice(0, 10);
    for (const day of days) {
      const year = years.get(day.slice(0, 4));
      // 공개 목록은 현재 주소만 알기 때문에 재집계 시에는 해당 날짜에 저장한 ID가 우선합니다.
      const dayIds = new Map(ids);
      for (const [date, type, path, id] of year.previous) {
        if (date === day && type === '글') dayIds.set(path, id);
      }
      const rows = summarize_(day, daily_(day, limits.maxPageSize), dayIds);
      if (rows[0][4] === 0 && year.previous.some(row => row[0] === day && row[1] === '전체' && row[4] > 0)) {
        throw new Error(day + ' 기존 조회수가 있으나 응답은 0건입니다. 기존 기록을 유지합니다.');
      }
      year.changes.set(day, rows);
    }
    for (const [year, {previous, changes}] of years) {
      if (changes.size) writeYear_(book, year, previous, changes);
    }
    SpreadsheetApp.flush();
    console.log('저장한 날짜 ' + days.length + '개 · 남은 날짜 ' + (pending.length - days.length) + '개');
  } finally {
    lock.releaseLock();
  }
}
