(() => {
  const viewer = document.querySelector('#diagram-viewer');
  const viewport = viewer.querySelector('.diagram-viewport');
  const zoomIn = viewer.querySelector('[data-zoom="in"]');
  const zoomOut = viewer.querySelector('[data-zoom="out"]');
  const pointers = new Map();
  let preview, scale, x, y;

  // 도식이 보이는 범위 안에서 포인터 아래의 지점을 기준으로 확대합니다.
  function position(zoom, dx = 0, dy = 0, originX = 0, originY = 0) {
    const svg = viewport.firstElementChild;
    const box = svg.viewBox.baseVal;
    const width = viewport.clientWidth;
    const height = viewport.clientHeight;
    const fit = Math.min(width / box.width, height / box.height);
    const next = Math.min(6, Math.max(1, zoom));
    const clamp = (value, limit) => Math.sign(value) * Math.min(Math.abs(value), Math.max(0, limit));
    x = clamp(originX + (x - originX) * next / scale + dx, (box.width * fit * next - width) / 2);
    y = clamp(originY + (y - originY) * next / scale + dy, (box.height * fit * next - height) / 2);
    scale = next;
    svg.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + scale + ')';
    viewer.querySelector('output').value = Math.round(scale * 100) + '%';
    if ((scale === 1 && document.activeElement === zoomOut) ||
        (scale === 6 && document.activeElement === zoomIn)) {
      viewport.focus({ preventScroll: true });
    }
    zoomOut.disabled = scale === 1;
    zoomIn.disabled = scale === 6;
    viewport.classList.toggle('zoomed', scale > 1);
  }

  function open(diagram) {
    preview = diagram.querySelector('.diagram-preview');
    // 같은 SVG를 이동해서 화살표·스타일에 쓰이는 ID가 중복되지 않도록 합니다.
    preview.style.height = preview.offsetHeight + 'px';
    viewport.append(preview.firstElementChild);
    diagram.querySelector('.diagram-open').focus({ preventScroll: true });
    viewer.showModal();
    scale = 1;
    x = y = 0;
    position(1);
  }

  viewer.addEventListener('close', () => {
    pointers.clear();
    const svg = viewport.firstElementChild;
    svg.style.transform = '';
    if (!preview.hidden) preview.replaceChildren(svg);
    preview.style.height = '';
    preview = null;
  });
  viewer.addEventListener('click', event => {
    if (event.target === viewer) viewer.close();
  });
  zoomIn.onclick = () => position(scale * 1.25);
  zoomOut.onclick = () => position(scale / 1.25);
  viewer.querySelector('[data-zoom="fit"]').onclick = () => position(1);
  viewer.addEventListener('keydown', event => {
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    switch (event.key) {
      case '+': case '=': position(scale * 1.25); break;
      case '-': position(scale / 1.25); break;
      case '0': position(1); break;
      case 'ArrowLeft': position(scale, 50, 0); break;
      case 'ArrowRight': position(scale, -50, 0); break;
      case 'ArrowUp': position(scale, 0, 50); break;
      case 'ArrowDown': position(scale, 0, -50); break;
      default: return;
    }
    event.preventDefault();
  });
  window.addEventListener('resize', () => { if (viewer.open) position(1); });

  function point(event) {
    const bounds = viewport.getBoundingClientRect();
    return { x: event.clientX - bounds.left - bounds.width / 2, y: event.clientY - bounds.top - bounds.height / 2 };
  }
  viewport.addEventListener('wheel', event => {
    if (event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    const origin = point(event);
    position(scale * Math.exp(-event.deltaY * 0.002), 0, 0, origin.x, origin.y);
  }, { passive: false });
  viewport.addEventListener('pointerdown', event => {
    if (event.button !== 0 || pointers.size >= 2) return;
    viewport.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, point(event));
  });
  viewport.addEventListener('lostpointercapture', event => pointers.delete(event.pointerId));
  viewport.addEventListener('pointermove', event => {
    const previous = pointers.get(event.pointerId);
    if (!previous) return;
    const next = point(event);
    pointers.set(event.pointerId, next);
    const dx = next.x - previous.x;
    const dy = next.y - previous.y;
    if (pointers.size === 1) {
      position(scale, dx, dy);
    } else {
      const other = [...pointers.values()].find(p => p !== next);
      const distance = p => Math.hypot(p.x - other.x, p.y - other.y);
      const zoom = scale * distance(next) / Math.max(1, distance(previous));
      position(zoom, dx / 2, dy / 2, (previous.x + other.x) / 2, (previous.y + other.y) / 2);
    }
  });

  const diagrams = document.querySelectorAll('.diagram');
  for (const diagram of diagrams) {
    const button = diagram.querySelector('.diagram-open');
    button.onclick = () => open(diagram);
    diagram.querySelector('.diagram-preview').onclick = () => button.click();
  }

  let generation = 0;
  async function render() {
    const current = ++generation;
    const style = getComputedStyle(document.documentElement);
    const color = key => style.getPropertyValue('--' + key).trim();
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      suppressErrorRendering: true,
      theme: 'base',
      fontFamily: getComputedStyle(document.body).fontFamily,
      themeVariables: {
        dropShadow: 'none',
        useGradient: false,
        nodeShadow: false,
        darkMode: document.documentElement.classList.contains('dark'),
        background: color('diagram-bg'),
        primaryColor: color('diagram-node'),
        primaryBorderColor: color('diagram-stroke'),
        primaryTextColor: color('ink'),
        secondaryColor: color('accent-soft'),
        tertiaryColor: color('tint'),
        lineColor: color('diagram-line'),
        textColor: color('ink'),
        edgeLabelBackground: color('diagram-bg'),
      },
      flowchart: { nodeSpacing: 32, rankSpacing: 64, padding: 18, wrappingWidth: 180, diagramPadding: 16 },
    });
    for (const [index, diagram] of diagrams.entries()) {
      const source = diagram.querySelector('details');
      const image = diagram.querySelector('.diagram-preview');
      const button = diagram.querySelector('.diagram-open');
      try {
        const id = 'diagram-' + current + '-' + index;
        const { svg } = await mermaid.render(id, source.querySelector('code').textContent);
        if (current !== generation) return;
        if (image.hidden) source.open = false;
        source.querySelector('summary').textContent = '도식 원문';
        // 테마 전환 직후 렌더링이 끝나기 전에 확대할 수도 있습니다.
        if (preview === image) {
          viewport.innerHTML = svg;
          position(1);
        } else {
          image.innerHTML = svg;
        }
        image.hidden = button.hidden = false;
      } catch {
        if (current !== generation) return;
        if (preview === image) viewer.close();
        image.replaceChildren();
        image.hidden = button.hidden = true;
        source.open = true;
        source.querySelector('summary').textContent = '도식을 표시할 수 없어 원문을 보여 드립니다.';
      }
    }
  }
  document.addEventListener('appearancechange', render);
  render();
})();
