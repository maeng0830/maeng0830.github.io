(() => {
  const section = document.querySelector('.comments[data-post]');
  const backlink = document.querySelector('meta[name="giscus:backlink"]');
  if (!section || !backlink || location.origin !== new URL(backlink.content).origin) return;

  const container = section.querySelector('.giscus');
  const status = section.querySelector('[role="status"]');
  const origin = 'https://giscus.app';
  const theme = () => document.documentElement.classList.contains('dark') ? 'dark' : 'light';
  const login = document.documentElement.dataset.commentLogin;
  const unavailable = '댓글을 불러오지 못했습니다. 잠시 후 페이지를 새로고침해 주세요.';

  function load() {
    // Giscus는 backlink 외에 현재 주소도 iframe으로 전달합니다.
    if (location.search) {
      const url = new URL(location.href);
      url.search = '';
      try {
        history.replaceState(history.state, '', url);
      } catch {
        status.textContent = unavailable;
        return;
      }
    }

    // iframe의 load는 오류 페이지에서도 발생하므로 위젯의 첫 높이 응답을 기다립니다.
    function onMessage(event) {
      if (event.origin !== origin || event.source !== container.querySelector('iframe')?.contentWindow) return;
      const height = event.data?.giscus?.resizeHeight;
      if (!Number.isFinite(height) || height <= 0) return;
      finish('');
    }
    function finish(message) {
      clearTimeout(timer);
      window.removeEventListener('message', onMessage);
      status.textContent = message;
    }
    const timer = setTimeout(() => {
      status.textContent = '댓글 응답이 늦어지고 있습니다. 잠시 기다리거나 페이지를 새로고침해 주세요.';
    }, 10000);
    window.addEventListener('message', onMessage);

    const script = document.createElement('script');
    script.src = origin + '/client.js';
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.referrerPolicy = 'no-referrer';
    Object.assign(script.dataset, {
      repo: 'maeng0830/maeng0830.github.io',
      repoId: 'R_kgDOWiL9tA',
      category: 'Blog Comments',
      categoryId: 'DIC_kwDOWiL9tM4DOd8o',
      mapping: 'specific',
      term: section.dataset.post,
      strict: '1',
      reactionsEnabled: '1',
      lang: 'ko',
      theme: theme(),
    });
    script.onerror = () => finish(unavailable);
    script.onload = () => {
      const frame = container.querySelector('iframe');
      if (!frame) return finish(unavailable);
      function syncTheme() {
        frame.contentWindow?.postMessage({ giscus: { setConfig: { theme: theme() } } }, origin);
      }
      frame.addEventListener('load', syncTheme);
      document.addEventListener('appearancechange', syncTheme);
    };
    section.append(script);
  }

  if (login === 'failed') {
    status.textContent = '댓글 로그인 정보를 저장하지 못했습니다. 브라우저의 사이트 데이터 설정을 확인한 뒤 다시 로그인해 주세요.';
    return;
  }
  if (login === 'ready' || !('IntersectionObserver' in window)) {
    load();
    return;
  }
  const observer = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) {
      observer.disconnect();
      load();
    }
  }, { rootMargin: '240px 0px' });
  observer.observe(section);
})();
