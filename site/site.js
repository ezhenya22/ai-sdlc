// Page behavior for the generated site. No library. Nothing moves unless a person asks for it.
(function () {
  const root = document.documentElement;
  // Theme: Auto follows the system, Day and Night are fixed. The choice is kept on this device.
  const saved = (() => { try { return localStorage.getItem('aisdlc.theme'); } catch (e) { return null; } })() || 'light';
  const setTheme = (m) => {
    if (m === 'auto') root.removeAttribute('data-theme'); else root.dataset.theme = m;
    document.querySelectorAll('.theme button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.t === m)));
    try { localStorage.setItem('aisdlc.theme', m); } catch (e) { /* private mode */ }
  };
  setTheme(saved);
  document.addEventListener('click', (e) => { const b = e.target.closest('.theme button'); if (b) setTheme(b.dataset.t); });

  // Documents: reading progress, the section you are in, filter the contents list, copy a heading's link.
  const prog = document.getElementById('prog');
  if (prog) addEventListener('scroll', () => { const h = document.documentElement; prog.style.width = (100 * h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) + '%'; }, { passive: true });
  const toc = document.querySelector('.toc');
  if (toc) {
    // In a narrow window the contents list is a bar on top: closed until tapped, and it closes again after a jump.
    const fold = toc.querySelector('details'), narrow = () => matchMedia('(max-width: 980px)').matches;
    if (fold && narrow()) fold.removeAttribute('open');
    toc.addEventListener('click', (e) => { if (fold && narrow() && e.target.closest('a')) fold.removeAttribute('open'); });
    const links = [...toc.querySelectorAll('a')], byId = new Map(links.map((a) => [a.getAttribute('href').slice(1), a]));
    const heads = [...byId.keys()].map((id) => document.getElementById(id)).filter(Boolean);
    const spy = () => { let cur = heads[0]; for (const h of heads) { if (h.getBoundingClientRect().top < 130) cur = h; else break; } links.forEach((a) => a.classList.remove('on')); const a = cur && byId.get(cur.id); if (a) { a.classList.add('on'); if (a.offsetTop < toc.scrollTop || a.offsetTop > toc.scrollTop + toc.clientHeight - 40) toc.scrollTop = a.offsetTop - 80; } };
    addEventListener('scroll', spy, { passive: true }); spy();
    const box = toc.querySelector('input');
    if (box) box.addEventListener('input', () => { const q = box.value.trim().toLowerCase(); links.forEach((a) => { a.hidden = !!q && !a.textContent.toLowerCase().includes(q); }); });
  }
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a.anchor'); if (!a) return;
    const url = location.href.split('#')[0] + a.getAttribute('href');
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => { a.textContent = '✓'; setTimeout(() => { a.textContent = '#'; }, 900); });
  });

  // Tables: click a head to sort; one filter per table; the count says "showing" or "filtered".
  document.querySelectorAll('table[data-sort]').forEach((t) => {
    const body = t.tBodies[0]; let key = -1, dir = 1;
    t.querySelectorAll('th[data-k]').forEach((th) => th.addEventListener('click', () => {
      const i = th.cellIndex; dir = key === i ? -dir : 1; key = i;
      t.querySelectorAll('th').forEach((x) => x.classList.remove('asc', 'desc')); th.classList.add(dir > 0 ? 'asc' : 'desc');
      const val = (r) => { const c = r.cells[i]; const v = c.dataset.v ?? c.textContent.trim(); const n = parseFloat(v); return v === '' ? null : (isNaN(n) || th.dataset.k === 's' ? v.toLowerCase() : n); };
      [...body.rows].sort((a, b) => { const x = val(a), y = val(b); if (x === null) return 1; if (y === null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * dir; }).forEach((r) => body.appendChild(r));
    }));
  });
  document.querySelectorAll('.fbar[data-for]').forEach((bar) => {
    const t = document.getElementById(bar.dataset.for); if (!t) return;
    const rows = [...t.tBodies[0].rows], box = bar.querySelector('input'), count = bar.querySelector('.count'); let seg = '';
    const apply = () => { const q = (box ? box.value : '').trim().toLowerCase(); let n = 0; rows.forEach((r) => { const ok = (!seg || r.dataset.seg === seg) && (!q || r.textContent.toLowerCase().includes(q)); r.hidden = !ok; n += ok ? 1 : 0; }); const f = !!(seg || q); if (count) { count.textContent = (f ? 'filtered: ' : 'showing ') + n + ' of ' + rows.length; count.classList.toggle('on', f); } };
    if (box) box.addEventListener('input', apply);
    bar.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => { seg = b.dataset.seg || ''; bar.querySelectorAll('.seg button').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); apply(); }));
    apply();
  });

  // The app showcase: pick a step, the phone shows that screen.
  document.querySelectorAll('.stagebox').forEach((box) => {
    const img = box.querySelector('.ph-front img'), cap = box.querySelector('.cap');
    const pick = (b) => { box.querySelectorAll('.film button').forEach((x) => x.setAttribute('aria-current', String(x === b))); if (img) { img.src = b.dataset.src; img.alt = b.dataset.alt || ''; } if (cap) cap.textContent = b.dataset.cap || ''; };
    box.querySelectorAll('.film button').forEach((b) => b.addEventListener('click', () => pick(b)));
  });
})();
