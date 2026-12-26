const section = location.pathname.split('/')[1];
const current = ['series', 'tags', 'about'].includes(section) ? '/' + section + '/' : '/';
document.querySelectorAll('.main-menu nav a').forEach(link => {
  if (link.pathname === current) {
    link.setAttribute('aria-current', location.pathname === current ? 'page' : 'true');
  }
});

const controls = document.querySelector('.view');
if (controls) {
  const buttons = controls.querySelectorAll('button');
  function render(mode) {
    document.documentElement.classList.toggle('grid-view', mode === 'grid');
    buttons.forEach(button => button.setAttribute('aria-pressed', button.dataset.view === mode));
  }
  render(document.documentElement.classList.contains('grid-view') ? 'grid' : 'list');
  buttons.forEach(button => button.addEventListener('click', () => {
    render(button.dataset.view);
    savePreference('view', button.dataset.view);
  }));
  controls.hidden = false;
}

// 마지막 제목이 화면 위쪽까지 올라오지 못해도 끝에 닿으면 마지막 항목을 표시합니다.
const headings = Array.from(document.querySelectorAll('#TableOfContents a[href^="#"]'), link => ({
  link,
  anchor: document.getElementById(decodeURIComponent(link.hash.slice(1))),
})).filter(item => item.anchor);
if (headings.length) {
  let active;
  function updateTOC() {
    const limit = document.documentElement.scrollHeight - window.innerHeight;
    let current = headings[0];
    if (limit <= 1) {
      current = headings.find(item => item.link.hash === location.hash) || current;
    } else if (window.scrollY >= limit - 1) {
      current = headings[headings.length - 1];
    } else {
      for (const item of headings) {
        if (item.anchor.getBoundingClientRect().top > window.innerHeight / 3) break;
        current = item;
      }
    }
    if (active === current.link) return;
    active?.removeAttribute('aria-current');
    active = current.link;
    active.setAttribute('aria-current', 'location');
  }
  window.addEventListener('scroll', updateTOC, { passive: true });
  window.addEventListener('hashchange', updateTOC);
  window.addEventListener('resize', updateTOC);
  new ResizeObserver(updateTOC).observe(document.body);
  updateTOC();
}
