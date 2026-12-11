// The site generator's own test (ADR-004: "the generator is our code, so it needs its own test").
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { build, cut, dmy, docList, FOOT, load, tableUnder } from './build-site';
import { frontMatter, renderDoc, slug } from './site/docs';
import { hbars, timeline } from './site/charts';

const d = load();
const out = build(d);
const html = Object.entries(out).filter(([p]) => p.endsWith('.html'));

describe('build-site: pages from the repository in place', () => {
  it('every skill folder is on the skills page', () => {
    const folders = readdirSync('.claude/skills', { withFileTypes: true }).filter((e) => e.isDirectory() && !e.name.startsWith('_')).map((e) => e.name);
    expect(folders.length).toBe(12);
    for (const f of folders) expect(out['site/skills.html']).toContain(`<code>${f}</code>`);
  });
  it('every document in the list becomes a page, and every ADR is in the decision index', () => {
    for (const [, name] of docList()) expect(out[`site/docs/${name}.html`], name).toBeTruthy();
    for (const f of readdirSync('docs/travel/adr').filter((x) => /^ADR-\d{3}/.test(x))) expect(out['site/how-i-decide.html']).toContain(`site/docs/${f.slice(0, 7).toLowerCase()}.html`);
  });
  it('the lifecycle table is read from sdlc/LIFECYCLE.md: six stages', () => {
    expect(d.lifecycle.filter((r) => /^\d$/.test(r['#'])).length).toBe(6);
    expect(tableUnder('## T\n| a | b |\n|---|---|\n| 1 | 2 |\n', '## T')).toEqual([{ a: '1', b: '2' }]);
  });
  it('every story of the PRD is on the cut list or in the build order', () => {
    expect(d.scope.stories_in.length + d.scope.stories_out.length).toBe(21);
    for (const s of d.scope.stories_out) expect(out['site/how-i-decide.html']).toContain(`#${s.id}`);
  });
  it('every page and every board carries the independence line; none names the licensed typeface', () => {
    for (const [p, h] of html) { expect(h, p).toContain(FOOT); expect(h, p).not.toMatch(/Everyday Sans/i); }
    expect((out['site/present/index.html'].match(/class="board/g) ?? []).length).toBeGreaterThanOrEqual(12);
  });
  it('every local link and image on every page points at a file that exists', () => {
    for (const [p, h] of html) {
      const dir = p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '.';
      for (const m of h.matchAll(/(?:href|src)="([^"#]+)(?:#[^"]*)?"/g)) {
        const href = m[1].split('?')[0];                                      // ?v= on scripts and styles
        if (/^(https?:|mailto:|data:)/.test(href)) continue;
        const target = join(dir, href);
        if (target === 'app' || target.startsWith('app/')) continue;          // the built app, added by the deploy workflow
        const file = href.endsWith('/') ? join(target, 'index.html') : target;
        expect(existsSync(file) || file in out, `${p} → ${href}`).toBe(true);
      }
    }
  });
  it('the numbers on the pages are the ones in the records, and "as of" is a date from the records', () => {
    const runs = JSON.parse(readFileSync('metrics/run_metrics.json', 'utf8')).length;
    expect(d.numbers.runs).toBe(runs);
    expect(d.numbers.corrections).toBe(readFileSync('sdlc/corrections.jsonl', 'utf8').split('\n').filter((l) => l.trim()).length);
    expect(d.asof).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(out['index.html']).toContain(`As of ${dmy(d.asof)}`);
  });
  it('defects are counted by the lifecycle\'s own rule, the same one the program dashboard uses: checker runs only', () => {
    const runs: any[] = JSON.parse(readFileSync('metrics/run_metrics.json', 'utf8'));
    const checkers = runs.filter((r) => ['review-doc', 'review-code', 'release-gate', 'run-program'].includes(r.skill));
    expect(d.numbers.defects).toBe(checkers.reduce((a, r) => a + (typeof r.defects_caught === 'number' ? r.defects_caught : 0), 0));
    expect(d.numbers.checkerRuns).toBe(checkers.length);
    expect(readFileSync('program/dashboard/index.html', 'utf8')).toContain(`${d.numbers.defects} defects caught by checkers`);
  });
  it('no element carries two layout classes that fight: the header is never the document grid', () => {
    for (const [p, h] of html) expect(h, p).not.toMatch(/<header class="[^"]*\bdoc\b/);
    expect(out['site/docs/prd.html']).toContain('<aside class="toc" aria-label="Contents"><details open><summary>Contents');
  });
  it('the build is the same twice: nothing reads the clock', () => {
    expect(build(load())).toEqual(out);
  });
});

describe('the document renderer', () => {
  const prd = renderDoc('docs/travel/01-prd.md', 'site/docs/prd.html', 'x', { 'docs/travel/00-brief.md': 'site/docs/brief.html' }, 'https://example.test');
  it('gives every story and every criterion an anchor, and links other mentions to it', () => {
    expect(prd.ids).toContain('ST-04'); expect(prd.ids).toContain('AC-04.1'); expect(prd.ids).toContain('RF-05');
    expect(prd.html).toContain('<li id="AC-04.1" class="def">');
    expect(prd.html).toContain('<a class="idl" href="#PF-01">PF-01</a>');
    expect(prd.html).not.toMatch(/<li id="AC-04\.1" class="def">(<p>)?<strong><a/);   // a definition does not link to itself
  });
  it('builds the contents list from the headings and reads the front matter', () => {
    expect(prd.toc.find((t) => t.id === 'ST-04')?.level).toBe(3);
    expect(prd.meta).toContainEqual(['Status', 'approved']);
    expect(frontMatter('---\nversion: 7\n---\n# T\n').meta.version).toBe('7');
    expect(slug('Goals & measures!')).toBe('goals-measures');
  });
  it('points a link to another document at its page, from a link or from a path in code', () => {
    const x = renderDoc('docs/x.md', 'site/docs/x.html', 'k', { 'docs/a.md': 'site/docs/a.html' }, 'https://example.test', '# T\n\nSee [a](docs/a.md) and `docs/a.md`.\n');
    expect((x.html.match(/href="\.\.\/\.\.\/site\/docs\/a\.html"/g) ?? []).length).toBe(2);
    expect(x.title).toBe('T');
  });
});

describe('charts and helpers', () => {
  it('a bar chart labels every bar and has a title', () => {
    const svg = hbars('T', [{ label: 'A', value: 10 }, { label: 'B', value: 5 }], { unit: 'min' });
    expect(svg).toContain('role="img"'); expect(svg).toContain('10 min'); expect((svg.match(/<rect/g) ?? []).length).toBe(2);
  });
  it('a timeline draws one bar per lane and one mark per gate', () => {
    const svg = timeline('T', [{ label: 'Frame', from: '2026-11-23', to: '2026-11-23' }], [{ date: '2026-11-23', label: 'G1' }]);
    expect(svg).toContain('G1'); expect(svg).toContain('Frame');
  });
  it('cut ends on a word; dmy writes day-month-year', () => {
    expect(cut('one two three four', 9)).toBe('one two…');
    expect(cut('First sentence here. Then a much longer second sentence follows.', 40)).toBe('First sentence here.');
    expect(cut('A rule that holds everywhere: hosting, region, cost caps and the rest', 50)).toBe('A rule that holds everywhere.');
    expect(dmy('2026-12-05')).toBe('5 Dec 2026');
  });
});
