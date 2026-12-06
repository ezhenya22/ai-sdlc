// Screenshots of the generated pages and boards, in both themes, for a visual check before a change ships.
//   node scripts/site/preview-shots.mjs <out-dir> [pages|deck|all] [light|dark]
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
const out = process.argv[2] ?? 'test-results/site-shots', what = process.argv[3] ?? 'all', theme = process.argv[4] ?? 'light';
mkdirSync(out, { recursive: true });
const base = 'file://' + process.cwd() + '/';
const b = await chromium.launch();
const errs = [];
if (what !== 'deck') {
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } }); p.on('pageerror', (e) => errs.push(String(e)));
  await p.addInitScript((t) => { try { localStorage.setItem('aisdlc.theme', t); } catch (e) {} }, theme);
  for (const [f, n] of [['index.html', 'home'], ['site/app.html', 'app'], ['site/lifecycle.html', 'lifecycle'], ['site/skills.html', 'skills'], ['site/how-i-decide.html', 'decide'], ['site/architecture.html', 'arch'], ['site/docs/index.html', 'docs'], ['site/docs/prd.html', 'prd']]) {
    await p.goto(base + f); await p.waitForTimeout(250);
    await p.screenshot({ path: `${out}/${n}-${theme}.png`, fullPage: n !== 'prd' });
    const wide = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 2);
    console.log(n, 'height', await p.evaluate(() => document.documentElement.scrollHeight), wide ? 'OVERFLOWS SIDEWAYS' : '');
  }
}
if (what !== 'pages') {
  const p = await b.newPage({ viewport: { width: 1600, height: 900 } }); p.on('pageerror', (e) => errs.push(String(e)));
  await p.addInitScript((t) => { try { localStorage.setItem('aisdlc.theme', t); } catch (e) {} }, theme);
  await p.goto(base + 'site/present/index.html');
  const n = await p.locator('.board').count();
  for (let i = 1; i <= n; i++) {
    await p.evaluate((k) => show(k - 1), i); await p.waitForTimeout(120);
    const r = await p.evaluate((k) => { const s = document.getElementById('b' + k), body = s.querySelector('.body').getBoundingClientRect(); let max = 0, right = 0; for (const el of s.querySelectorAll('.body > *')) { const q = el.getBoundingClientRect(); max = Math.max(max, q.bottom); right = Math.max(right, q.right); } return { over: Math.round(max - body.bottom), wide: Math.round(right - body.right) }; }, i);
    if (r.over > 0 || r.wide > 2) console.log('board', i, 'OVERFLOW by', r.over, 'px down,', r.wide, 'px right');
    await p.screenshot({ path: `${out}/b${String(i).padStart(2, '0')}-${theme}.png` });
  }
  console.log('boards', n);
}
console.log('script errors:', errs.length ? errs : 'none');
await b.close();
