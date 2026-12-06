// The site generator's own test (ADR-004: "the generator is our code, so it needs its own test").
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { boards, build, FOOT, load, tableUnder } from './build-site';

const d = load();
const out = build(d);
const html = Object.entries(out).filter(([p]) => p.endsWith('.html'));

describe('build-site: pages from the repository in place', () => {
  it('every skill folder gets a card on the skills page', () => {
    const folders = readdirSync('.claude/skills', { withFileTypes: true }).filter((e) => e.isDirectory() && !e.name.startsWith('_')).map((e) => e.name);
    expect(folders.length).toBe(12);
    for (const f of folders) expect(out['site/skills.html']).toContain(`<code>${f}</code>`);
  });
  it('every ADR file is in the decision index', () => {
    const adrs = readdirSync('docs/travel/adr').filter((f) => /^ADR-\d{3}/.test(f));
    for (const f of adrs) expect(out['site/how-i-decide.html']).toContain(`docs/travel/adr/${f}`);
  });
  it('the lifecycle table is read from sdlc/LIFECYCLE.md: six stages and the program rail', () => {
    expect(d.lifecycle.filter((r) => /^\d$/.test(r['#'])).length).toBe(6);
    expect(tableUnder('## T\n| a | b |\n|---|---|\n| 1 | 2 |\n', '## T')).toEqual([{ a: '1', b: '2' }]);
  });
  it('every story of the slice is on the cut list, in or out', () => {
    expect(d.scope.stories_in.length + d.scope.stories_out.length).toBe(21);
    for (const s of [...d.scope.stories_in, ...d.scope.stories_out]) expect(out['site/cut-list.html']).toContain(s.id);
  });
  it('every page and every board carries the independence line, and no page names the licensed typeface', () => {
    for (const [p, h] of html) { expect(h, p).toContain(FOOT); expect(h, p).not.toMatch(/Everyday Sans/i); }
    for (const b of boards(d)) expect(b.title.length).toBeGreaterThan(5);
  });
  it('every local link on every page points at a file that exists', () => {
    for (const [p, h] of html) {
      const dir = p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '.';
      for (const m of h.matchAll(/(?:href|src)="([^"#]+)(?:#[^"]*)?"/g)) {
        const href = m[1];
        if (/^(https?:|mailto:)/.test(href)) continue;
        const target = join(dir, href);
        if (target === 'app' || target.startsWith('app/')) continue;          // the built app, added by the deploy workflow
        const file = href.endsWith('/') ? join(target, 'index.html') : target;
        expect(existsSync(file) || file in out, `${p} → ${href}`).toBe(true);
      }
    }
  });
  it('the numbers on the pages are the ones in the records', () => {
    const runs = JSON.parse(readFileSync('metrics/run_metrics.json', 'utf8')).length;
    expect(d.numbers.runs).toBe(runs);
    expect(out['index.html']).toContain(`<b>${runs}</b>`);
    expect(d.numbers.corrections).toBe(readFileSync('sdlc/corrections.jsonl', 'utf8').split('\n').filter((l) => l.trim()).length);
  });
  it('the presenter boards are at least twelve, one screen each', () => {
    expect(boards(d).length).toBeGreaterThanOrEqual(12);
    expect(out['site/present/index.html']).toContain('1600');
  });
  it('the pages committed to the repository are the ones the generator makes today', () => {
    for (const [p, h] of Object.entries(out)) expect(readFileSync(p, 'utf8'), `${p} is stale: run npm run site`).toBe(h);
  });
});
