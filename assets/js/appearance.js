// Blowfish가 본문을 읽기 전에 실행하는 스크립트입니다.
function readPreference(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function savePreference(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // 저장이 차단된 경우에도 이 페이지에서는 선택을 유지합니다.
  }
}

const root = document.documentElement;
const appearance = readPreference('appearance') || root.dataset.defaultAppearance;
root.classList.toggle('dark', appearance === 'dark');
root.classList.toggle('grid-view', readPreference('view') === 'grid');

document.addEventListener('DOMContentLoaded', () => {
  const switches = document.querySelectorAll('#appearance-switcher, #appearance-switcher-mobile');
  function syncTheme() {
    const dark = root.classList.contains('dark');
    const label = dark ? {{ i18n "footer.light_appearance" | jsonify }} : {{ i18n "footer.dark_appearance" | jsonify }};
    for (const button of switches) {
      button.title = label;
      button.setAttribute('aria-label', label);
    }
    document.querySelector('meta[name="theme-color"]').content = getComputedStyle(document.body).backgroundColor;
  }
  syncTheme();
  for (const button of switches) {
    button.addEventListener('click', () => {
      const dark = root.classList.toggle('dark');
      syncTheme();
      savePreference('appearance', dark ? 'dark' : 'light');
      document.dispatchEvent(new Event('appearancechange'));
    });
    button.addEventListener('contextmenu', event => {
      event.preventDefault();
      savePreference('appearance', null);
    });
  }
});
