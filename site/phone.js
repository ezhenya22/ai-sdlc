// Turn the phones by hand: drag (mouse, touch or pen) or use the arrow keys while a phone has focus.
// It coasts a little after you let go and then stays where you left it; double-click (or press Home) to put it back.
// No auto-rotation: nothing moves on a shared screen unless the presenter moves it.
(function () {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function setup(el) {
    const home = { rx: parseFloat(el.dataset.rx || '6'), ry: parseFloat(el.dataset.ry || '-24') };
    let rx = home.rx, ry = home.ry, vx = 0, vy = 0, drag = null, raf = 0;
    if (!el.querySelector('.ph-rim')) {                         // the rim: thin layers between the front and the back
      const depth = 16, n = 8;
      for (let i = 1; i < n; i++) { const r = document.createElement('div'); r.className = 'ph-rim'; r.style.setProperty('--z', (depth / 2 - (depth * i) / n) + 'px'); el.insertBefore(r, el.firstChild); }
    }
    const paint = () => { el.style.setProperty('--rx', rx.toFixed(2) + 'deg'); el.style.setProperty('--ry', ry.toFixed(2) + 'deg'); el.style.setProperty('--glare', String(Math.min(1, Math.abs(Math.sin((ry * Math.PI) / 180)) * 1.2))); };
    const clamp = () => { rx = Math.max(-35, Math.min(35, rx)); };
    const coast = () => { cancelAnimationFrame(raf); if (still) return; const step = () => { vx *= 0.93; vy *= 0.93; ry += vx; rx += vy; clamp(); paint(); if (Math.abs(vx) + Math.abs(vy) > 0.05) raf = requestAnimationFrame(step); }; raf = requestAnimationFrame(step); };
    const reset = () => { cancelAnimationFrame(raf); rx = home.rx; ry = home.ry; vx = vy = 0; paint(); };
    el.addEventListener('pointerdown', (e) => { cancelAnimationFrame(raf); drag = { x: e.clientX, y: e.clientY }; vx = vy = 0; el.setPointerCapture(e.pointerId); });
    el.addEventListener('pointermove', (e) => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag = { x: e.clientX, y: e.clientY }; vx = dx * 0.45; vy = -dy * 0.3; ry += vx; rx += vy; clamp(); paint(); });
    const up = () => { if (!drag) return; drag = null; coast(); };
    el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
    el.addEventListener('dblclick', reset);
    el.addEventListener('keydown', (e) => { const k = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key]; if (k) { e.preventDefault(); e.stopPropagation(); ry += k[0]; rx += k[1]; clamp(); paint(); } else if (e.key === 'Home') { e.preventDefault(); reset(); } });
    paint();
  }
  const init = () => document.querySelectorAll('.phone').forEach(setup);
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', init); else init();
  window.setupPhone = setup;
})();
