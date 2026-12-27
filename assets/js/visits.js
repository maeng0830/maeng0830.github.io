(() => {
  const canonical = document.querySelector('link[rel="canonical"]');
  if (!canonical || new URL(canonical.href).origin !== location.origin) return;

  const key = 'exclude-visits';
  const box = document.querySelector('.visit-info input');
  const status = document.querySelector('.visit-info [role="status"]');
  if (navigator.globalPrivacyControl || navigator.doNotTrack === '1' || window.doNotTrack === '1') {
    status.textContent = '브라우저의 추적 거부 설정에 따라 집계에서 제외됩니다.';
    return;
  }
  try {
    box.checked = localStorage.getItem(key) === 'yes';
  } catch {
    status.textContent = '브라우저 설정을 확인할 수 없어 집계에서 제외됩니다.';
    return;
  }
  box.parentElement.hidden = false;
  box.addEventListener('change', () => {
    savePreference(key, box.checked ? 'yes' : null);
    if (readPreference(key) !== (box.checked ? 'yes' : null)) {
      box.checked = !box.checked;
      status.textContent = '선택을 저장하지 못했습니다. 브라우저의 사이트 저장 권한을 확인해 주세요.';
      return;
    }
    status.textContent = '다음 페이지부터 적용됩니다. 이전 집계는 유지됩니다.';
  });

  // 댓글 로그인 복귀 주소와 쿼리가 있는 유입 주소는 통계 스크립트에 노출하지 않습니다.
  if (box.checked || location.search || document.documentElement.dataset.skipVisits || document.referrer.includes('?')) return;
  const beacon = document.createElement('script');
  beacon.src = 'https://static.cloudflareinsights.com/beacon.min.js';
  beacon.async = true;
  beacon.referrerPolicy = 'no-referrer';
  beacon.dataset.cfBeacon = JSON.stringify({token: document.currentScript.dataset.site, spa: false});
  document.head.append(beacon);
})();
