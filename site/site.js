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

  // "Open the live app" on a laptop: one fresh room in three tabs, like the panel launcher - Org leader on Invite (QR),
  // Manager on Team trips, Traveler on My trips. Site and app share an origin, so this page sees the room the Org leader
  // tab opened and seats the other two tabs. A browser lets one click open one tab: when it blocks the other two, a
  // button per tab appears (or allow pop-ups for the site once). Phones, and a modified click, get the one plain tab.
  const until = (test, then, ms = 30000) => { const t0 = Date.now(); const tick = () => { let v = null; try { v = test(); } catch (_) { /* page loading */ } if (v) then(v); else if (Date.now() - t0 < ms) setTimeout(tick, 300); }; tick(); };
  const nameTab = (w, title) => { try { const set = () => { if (w.document.title !== title) w.document.title = title; }; set(); new w.MutationObserver(set).observe(w.document.querySelector('title') || w.document.head, { childList: true, subtree: true, characterData: true }); } catch (_) { /* tab closed */ } };
  const roomCode = () => { try { const r = JSON.parse(localStorage.getItem('travel.openedRoom') || 'null'); return r && r.code; } catch (_) { return null; } };
  const seatTab = (w, who, app) => {   // w: a tab this page opened; it joins the new room and takes the seat
    try { w.document.write('<title>' + who + '</title><p style="font:16px system-ui;margin:24px">Opening the room as ' + who + '…</p>'); } catch (_) { /* ignore */ }
    until(roomCode, (code) => {
      w.location.href = app + '?r=' + encodeURIComponent(code);
      const btn = (d, label) => [...d.querySelectorAll('button')].find((b) => b.textContent.trim() === label && !b.disabled);
      until(() => w.location.search.includes(code) && btn(w.document, who), (b) => {
        b.click();
        until(() => btn(w.document, 'Not now'), (n) => n.click(), 8000);   // hide the install offer, as the launcher does
        nameTab(w, 'APP: ' + who);
      });
    });
  };
  document.querySelectorAll('a[data-launch]').forEach((a) => a.addEventListener('click', (e) => {
    if (matchMedia('(pointer: coarse)').matches || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const app = a.href.split('#')[0].split('?')[0], acts = a.parentElement;
    acts.querySelectorAll('.launch-more').forEach((x) => x.remove());
    try { localStorage.removeItem('travel.openedRoom'); } catch (_) { /* no storage: the app opens a new room anyway */ }
    const org = window.open(app + '#invite', '_blank');
    if (!org) { location.href = app; return; }
    until(() => roomCode() && org.document.querySelector('[data-testid="short-link"]'), () => nameTab(org, 'APP: Org leader (QR)'));
    const blocked = ['Manager', 'Traveler'].filter((who) => { const w = window.open('', '_blank'); if (w) seatTab(w, who, app); return !w; });
    if (!blocked.length) return;
    const more = document.createElement('div'); more.className = 'launch-more';
    more.innerHTML = '<span>The browser opened one tab. Open the others:</span>';
    blocked.forEach((who) => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'btn alt'; b.textContent = 'Open the ' + who + ' tab';
      b.addEventListener('click', () => { const w = window.open('', '_blank'); if (!w) return; seatTab(w, who, app); b.remove(); if (!more.querySelector('button')) more.remove(); });
      more.appendChild(b);
    });
    acts.appendChild(more);
  }));

  // The app showcase: pick a step, the phone shows that screen.
  document.querySelectorAll('.stagebox').forEach((box) => {
    const img = box.querySelector('.ph-front img'), cap = box.querySelector('.cap');
    const pick = (b) => { box.querySelectorAll('.film button').forEach((x) => x.setAttribute('aria-current', String(x === b))); if (img) { img.src = b.dataset.src; img.alt = b.dataset.alt || ''; } if (cap) cap.textContent = b.dataset.cap || ''; };
    box.querySelectorAll('.film button').forEach((b) => b.addEventListener('click', () => pick(b)));
  });
})();
