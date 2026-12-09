// Daryna Datsenko: personal site. Plays looping clips only while visible, and draws the
// localization chart. No dependencies.

(() => {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Looping clips: play while on screen, pause when off screen. With reduced motion,
  // show the poster and let the reader start the clip.
  const clips = document.querySelectorAll('video.autoplay');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    clips.forEach(v => { v.controls = true; v.preload = 'none'; });
  } else {
    const io = new IntersectionObserver(entries => {
      for (const e of entries) {
        const v = e.target;
        if (e.isIntersecting) {
          if (v.preload === 'none') v.preload = 'auto';
          v.play().catch(() => { v.controls = true; });
        } else {
          v.pause();
        }
      }
    }, { threshold: 0.25 });
    clips.forEach(v => io.observe(v));
  }

  // Localization chart: mean position error (cm) after a closed 10 m loop, four robots.
  const data = [
    { mode: 'wheels', robots: [51, 22, 39, 91] },
    { mode: 'camera + wheels', robots: [1, 11, 6, 14] },
    { mode: 'camera', robots: [5, 8, 3, 2] },
    { mode: 'camera + lidar + wheels', robots: [2, 5, 4, 5] },
    { mode: 'camera + IMU + lidar + wheels', robots: [6, 3, 3, 4] },
    { mode: 'lidar + wheels', robots: [3, 2, 3, 7] },
    { mode: 'camera + IMU', robots: [9, 2, 2, 0] },
    { mode: 'lidar', robots: [1, 1, 2, 1] },
  ].map(d => ({ ...d, mean: d.robots.reduce((a, b) => a + b, 0) / d.robots.length }))
   .sort((a, b) => b.mean - a.mean);
  const robotNames = ['simple_ugv', 'Husky', 'Jackal', 'TurtleBot3'];
  const fmt = v => (v >= 10 ? Math.round(v).toString() : v.toFixed(1));

  const card = document.getElementById('loc-chart');
  const host = card && card.querySelector('.chart');
  const tip = card && card.querySelector('.chart-tip');
  if (!host) return;

  const ns = 'http://www.w3.org/2000/svg';
  const el = (name, attrs, parent) => {
    const n = document.createElementNS(ns, name);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  };
  const max = 60;                       // cm, a round axis end just above the largest mean

  // Drawn in real pixels (viewBox = rendered width) so text stays legible at any width.
  // Wide: names left of the bars. Narrow: each name sits above its bar.
  function draw() {
    const W = Math.max(280, Math.round(host.clientWidth));
    const narrow = W < 560;
    const labelW = narrow ? 0 : Math.min(230, Math.round(W * 0.32));
    const rightPad = 46, barH = narrow ? 14 : 18, axisH = 26, top = 6;
    const rowH = narrow ? 46 : 34;
    const left = narrow ? 2 : labelW;
    const plotW = W - left - rightPad;
    const H = top + data.length * rowH + axisH;
    const x = v => left + (v / max) * plotW;

    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, 'aria-hidden': 'true' });
    // recessive grid + ticks
    const step = narrow ? 20 : 10;
    for (let t = 0; t <= max; t += step) {
      el('line', { class: t === 0 ? 'axis' : 'grid', x1: x(t), x2: x(t), y1: top - 2, y2: top + data.length * rowH }, svg);
      const label = el('text', { class: 'tick', x: x(t), y: H - 6, 'text-anchor': t === 0 ? 'start' : 'middle' }, svg);
      label.textContent = t === max ? `${t} cm` : t;
    }

    data.forEach((d, i) => {
      const y = top + i * rowH;
      const g = el('g', { class: 'row' }, svg);
      const by = narrow ? y + rowH - barH - 6 : y + (rowH - barH) / 2;
      const name = narrow
        ? el('text', { class: 'row-label', x: left + 2, y: by - 6 }, g)
        : el('text', { class: 'row-label', x: labelW - 12, y: by + barH / 2 + 4.5, 'text-anchor': 'end' }, g);
      name.textContent = d.mode;
      // bar: square at the baseline, 4px rounded data end
      const w = Math.max(2, x(d.mean) - left);
      const r = Math.min(4, w / 2, barH / 2);
      el('path', {
        class: 'bar',
        d: `M${left},${by} h${w - r} a${r},${r} 0 0 1 ${r},${r} v${barH - 2 * r} a${r},${r} 0 0 1 ${-r},${r} h${-(w - r)} z`,
      }, g);
      const val = el('text', { class: 'value', x: left + w + 7, y: by + barH / 2 + 4.5 }, g);
      val.textContent = fmt(d.mean);
      // hit target: the whole row, larger than the bar
      const detail = robotNames.map((n, k) => `${n} ${d.robots[k]}`).join(' · ');
      const hit = el('rect', { class: 'hit', x: 0, y, width: W, height: rowH, tabindex: 0,
        'aria-label': `${d.mode}: ${fmt(d.mean)} cm mean (${detail})` }, g);
      const show = (evt) => {
        tip.innerHTML = `<strong>${d.mode}</strong><br>${fmt(d.mean)} cm mean<br><span style="opacity:.8">${detail}</span>`;
        tip.hidden = false;
        const box = card.getBoundingClientRect();
        const svgBox = svg.getBoundingClientRect();
        let l = svgBox.left - box.left + left + w + 12;
        if (evt && evt.clientX) l = evt.clientX - box.left + 14;
        l = Math.max(8, Math.min(l, box.width - tip.offsetWidth - 8));
        tip.style.left = `${l}px`;
        tip.style.top = `${svgBox.top - box.top + by + barH + 8}px`;
      };
      const hide = () => { tip.hidden = true; };
      hit.addEventListener('pointermove', show);
      hit.addEventListener('pointerleave', hide);
      hit.addEventListener('focus', () => show());
      hit.addEventListener('blur', hide);
    });
    host.replaceChildren(svg);
  }

  draw();
  let lastW = host.clientWidth;
  new ResizeObserver(() => {
    if (Math.abs(host.clientWidth - lastW) < 2) return;
    lastW = host.clientWidth;
    tip.hidden = true;
    draw();
  }).observe(host);
})();
