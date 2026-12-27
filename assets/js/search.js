(() => {
  const dialog = document.querySelector('dialog.post-search');
  if (!dialog) return;

  const input = dialog.querySelector('.search-bar input');
  const output = dialog.querySelector('.search-results');
  const status = dialog.querySelector('[role=status]');
  const retry = dialog.querySelector('.search-retry');
  const scroll = dialog.querySelector('.search-scroll');
  const more = dialog.querySelector('.search-more');
  const pageSize = 20;
  // 같은 문단 안에서만 띄어쓰기를 무시합니다.
  const compact = text => text.toLowerCase().replace(/[^\S\n]+/g, '');
  let index;
  let loading = false;

  async function load() {
    if (loading || index) return;
    loading = true;
    retry.hidden = true;
    status.textContent = '글 목록을 불러오고 있습니다.';
    try {
      const response = await fetch(dialog.dataset.index, {mode: 'same-origin', referrerPolicy: 'no-referrer'});
      if (!response.ok) throw new Error();
      const posts = await response.json();
      index = new Fuse(posts, {
        keys: ['title', 'tags', 'series', 'summary', 'body'],
        getFn(post, [field]) {
          const value = post[field];
          return Array.isArray(value) ? value.map(compact) : compact(value);
        },
        useTokenSearch: true, tokenize: /\S+/g, tokenMatch: 'all',
        threshold: 0, ignoreLocation: true, isCaseSensitive: true,
        includeMatches: true, shouldSort: false,
      });
    } catch {
      status.textContent = '글 목록을 불러오지 못했습니다.';
      retry.hidden = false;
    } finally {
      loading = false;
    }
    render();
  }

  // 검색용 문자열의 위치를 원문으로 되돌려 ‘바인드 마운트’의 공백까지 함께 강조합니다.
  function highlight(node, text, match, bodyTerm) {
    if (!match) {
      node.textContent = text;
      return;
    }
    // Fuse의 UTF-16 위치를 문자 단위로 바꿔 발췌 경계에서 이모지가 잘리지 않게 합니다.
    const chars = Array.from(text);
    const offsets = [];
    for (let i = 0; i < chars.length; i++) {
      if (chars[i] !== '\n' && /\s/.test(chars[i])) continue;
      for (let j = 0; j < chars[i].toLowerCase().length; j++) offsets.push(i);
    }
    let cursor = 0;
    let end = chars.length;
    let truncated = false;
    if (bodyTerm) {
      const first = offsets[match.value.indexOf(bodyTerm)];
      const startLine = chars.lastIndexOf('\n', first) + 1;
      const nextLine = chars.indexOf('\n', first);
      cursor = Math.max(startLine, first - 42);
      const leading = cursor > startLine;
      if (leading) node.append('…');
      if (nextLine >= 0) end = nextLine;
      const limit = cursor + 120 - (leading ? 1 : 0);
      truncated = end > limit;
      if (truncated) end = limit - 1;
    }
    for (const [left, right] of match.indices) {
      const start = Math.max(cursor, offsets[left]);
      const stop = Math.min(end, offsets[right] + 1);
      if (start >= end) break;
      if (stop <= start) continue;
      node.append(chars.slice(cursor, start).join(''));
      const mark = document.createElement('mark');
      mark.textContent = chars.slice(start, stop).join('');
      node.append(mark);
      cursor = stop;
    }
    node.append(chars.slice(cursor, end).join(''));
    if (truncated) node.append('…');
  }

  function result({item, matches}, terms) {
    const row = document.createElement('li');
    const link = document.createElement('a');
    link.href = item.url;
    const title = document.createElement('strong');
    const find = key => matches.find(m => m.key === key);
    highlight(title, item.title, find('title'));
    link.append(title);
    for (const m of matches) {
      if (m.key !== 'tags' && m.key !== 'series') continue;
      const label = document.createElement('small');
      highlight(label, item[m.key][m.refIndex], m);
      label.prepend(m.key === 'tags' ? '#' : '시리즈 · ');
      link.append(label);
    }
    const snippet = document.createElement('p');
    // 제목·태그·시리즈와 요약으로 설명되지 않는 단어가 있을 때만 본문을 발췌합니다.
    const bodyTerm = terms.find(term => !matches.some(m => m.key !== 'body' && m.value.includes(term)));
    const match = find(bodyTerm ? 'body' : 'summary');
    highlight(snippet, match ? item[match.key] : item.summary, match, bodyTerm);
    link.append(snippet);
    row.append(link);
    return row;
  }

  function render() {
    if (!index || !dialog.open) return;
    output.replaceChildren();
    scroll.scrollTop = 0;
    more.hidden = true;
    more.onclick = null;
    const terms = [...new Set(input.value.toLowerCase().match(/\S+/g))];
    if (!terms.length) {
      status.textContent = '여러 단어를 입력하면 모두 포함한 글을 찾습니다.';
      return;
    }
    const hits = index.search(terms.join(' '));
    // 긴 단어를 Fuse가 나눠 찾더라도 한 필드 안에서 전체 단어가 일치해야 합니다.
    const results = hits.filter(hit => terms.every(term => hit.matches.some(m => m.value.includes(term))));
    for (const hit of results) {
      const primary = hit.matches.filter(m => m.key === 'title' || m.key === 'tags');
      hit.rank = terms.filter(term => primary.some(m => m.value.includes(term))).length;
    }
    results.sort((a, b) => b.rank - a.rank);
    if (!results.length) {
      status.textContent = '모든 단어가 들어간 글이 없습니다.';
      return;
    }

    function showNext() {
      const start = output.childElementCount;
      const batch = results.slice(start, start + pageSize);
      output.append(...batch.map(hit => result(hit, terms)));
      const shown = output.childElementCount;
      more.hidden = shown === results.length;
      status.textContent = '검색 결과 ' + results.length + '편' + (more.hidden ? '' : ' 중 ' + shown + '편 표시');
      if (start) output.children[start].querySelector('a').focus();
    }
    more.onclick = showNext;
    showNext();
  }

  function open() {
    input.value = '';
    dialog.showModal();
    input.focus();
    if (index) render();
    else load();
  }

  for (const button of document.querySelectorAll('button#search-button, button#search-button-mobile')) {
    button.addEventListener('click', open);
    button.setAttribute('aria-haspopup', 'dialog');
  }
  const hint = document.querySelector('kbd#search-shortcut-hint');
  if (hint && !/Mac|iPhone|iPad/.test(navigator.platform)) hint.textContent = 'Ctrl K';
  retry.addEventListener('click', () => {
    input.focus();
    load();
  });
  dialog.querySelector('.search-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
  });
  input.addEventListener('input', render);
  document.addEventListener('keydown', event => {
    if (event.isComposing || event.keyCode === 229 || event.defaultPrevented) return;
    const toggle = (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k';
    if (!dialog.open) {
      if (document.querySelector('dialog[open], #mobile-menu-toggle:checked')) return;
      if (event.target.matches('input, textarea, select') || event.target.isContentEditable) return;
      if (!toggle && (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey)) return;
      event.preventDefault();
      open();
    } else if (toggle || event.key === 'Escape') {
      event.preventDefault();
      dialog.close();
    } else if (event.key === 'Enter' && event.target === input) {
      event.preventDefault();
      output.querySelector('a')?.click();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (event.target !== input && !scroll.contains(event.target)) return;
      event.preventDefault();
      const links = [...output.querySelectorAll('a')];
      if (!more.hidden) links.push(more);
      const current = links.indexOf(event.target);
      if (event.key === 'ArrowDown') links[current + 1]?.focus();
      else (links[current - 1] || input).focus();
    }
  });
})();
