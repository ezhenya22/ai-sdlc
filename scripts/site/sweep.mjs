// A sweep of the published site: every generated page plus the dashboard and the deck, at laptop and phone width.
// Reports script errors, failed requests, sideways overflow, and every same-site link that does not answer 200.
//   node scripts/site/sweep.mjs [base-url]
import { chromium } from 'playwright';
import { readdirSync } from 'node:fs';
const base = (process.argv[2] ?? 'https://eugenetarasov.com/ai-sdlc/').replace(/\/?$/, '/');
const pages = ['', 'site/app.html', 'site/lifecycle.html', 'site/skills.html', 'site/how-i-decide.html', 'site/architecture.html', 'site/present/index.html', 'program/dashboard/index.html',
  ...readdirSync('site/docs').filter((f) => f.endsWith('.html')).map((f) => 'site/docs/' + f)];
const b = await chromium.launch(); const links = new Map(); let bad = 0;
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h } });
  for (const path of pages) {
    const p = await ctx.newPage(); const errs = [], failed = [];
    p.on('pageerror', (e) => errs.push(String(e).slice(0, 140))); p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 140)); });
    p.on('response', (r) => { if (r.status() >= 400) failed.push(r.status() + ' ' + r.url().replace(base, '')); });
    await p.goto(base + (path || 'index.html'), { waitUntil: 'load' }); await p.waitForTimeout(150);
    const over = path.includes('present/') ? 0 : await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    const wideEl = over > 2 ? await p.evaluate(() => { let worst = null, max = 0; for (const el of document.querySelectorAll('body *')) { const r = el.getBoundingClientRect(); if (r.right - innerWidth > max && !el.closest('.tw')) { max = r.right - innerWidth; worst = el.tagName + '.' + el.className; } } return worst + ' +' + Math.round(max); }) : '';
    if (w === 1440) for (const href of await p.evaluate(() => [...document.querySelectorAll('a[href]')].map((a) => a.href))) { const u = href.split('#')[0]; if (u.startsWith(base)) links.set(u, path); }
    const band = await p.evaluate(() => { const b = document.querySelector('.band .in'); return b ? Math.round(b.getBoundingClientRect().width) : -1; });
    if (band >= 0 && band < Math.min(w, 1240) - 4) { bad++; console.log(`[${w}] ${path || 'index'}: HEADER SQUEEZED to ${band}px`); }
    if (errs.length || failed.length || over > 2) { bad++; console.log(`[${w}] ${path || 'index'}:`, errs.length ? 'ERR ' + errs.join(' | ') : '', failed.length ? 'FAILED ' + [...new Set(failed)].join(', ') : '', over > 2 ? `OVERFLOW ${over}px (${wideEl})` : ''); }
    await p.close();
  }
  await ctx.close();
}
const ctx = await b.newContext(); let dead = 0;
if (base.startsWith('file:')) links.clear();          // a local run checks the pages only
for (const [u, from] of links) { const r = await ctx.request.get(u, { maxRedirects: 5 }).catch(() => null); if (!r || r.status() !== 200) { dead++; console.log('DEAD LINK', r ? r.status() : 'x', u.replace(base, ''), '← from', from); } }
console.log(`pages ${pages.length} x 2 widths · pages with a problem ${bad} · same-site links ${links.size} · dead ${dead}`);
await b.close();
