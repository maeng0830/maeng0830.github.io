(() => {
  const labels = document.getElementById('script-bundle').dataset;
  for (const wrapper of document.querySelectorAll('.highlight-wrapper')) {
    const code = wrapper.querySelector('pre code');
    if (!code) continue;

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'copy-button';
    button.setAttribute('aria-live', 'polite');
    button.textContent = labels.copy;
    let timer;
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      const text = wrapper.dataset.source ?? code.textContent;
      try {
        if (!text) throw new Error('Empty code block');
        await navigator.clipboard.writeText(text);
        button.textContent = labels.copied;
      } catch {
        button.textContent = '복사 실패 · 직접 선택해 주세요';
      }
      timer = setTimeout(() => { button.textContent = labels.copy; }, 2500);
    });
    wrapper.prepend(button);
  }
})();
