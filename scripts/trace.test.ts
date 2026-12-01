import { afterAll, beforeAll, describe, expect, test } from 'vitest';
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync, appendFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { InputError, render, sliceStories, trace } from './trace';

// Each case builds a small git repository from the real PRD (v7) and the real shared readers, so the trace is tested
// with the same ac_tests.py and test_report.py the skills use. The tests and reports in it are invented fixtures.
const ROOT = resolve(__dirname, '..');
const PRD = 'docs/travel/01-prd.md';
const NAMES = ['AC-11.1 opens a room', 'AC-11.2 shows the invite', 'AC-11.2 PM-20 only the org leader invites', 'AC-11.3 no org-leader seat by link',
  'AC-11.4 closed room', 'AC-11.4 NL-09 closes after 30 days', 'AC-11.5 copy link', 'AC-11.6 copy refused'];
const dirs: string[] = [];

function git(cwd: string, ...args: string[]) {
  return execFileSync('git', ['-C', cwd, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com', ...args], { encoding: 'utf8' });
}
function report(names: string[], failed: string[] = [], skipped: string[] = []) {
  return JSON.stringify({ success: !failed.length, numFailedTestSuites: 0, numRuntimeErrorTestSuites: 0,
    testResults: [{ name: 'app/st11.test.ts', assertionResults: names.map((t) => ({ title: t, ancestorTitles: [], status: failed.includes(t) ? 'failed' : skipped.includes(t) ? 'skipped' : 'passed' })) }] });
}
function repo(o: { names?: string[]; failed?: string[]; skipped?: string[]; subject?: string; deferred?: unknown[]; commitRecord?: boolean } = {}) {
  const d = mkdtempSync(join(tmpdir(), 'trace-'));
  dirs.push(d);
  for (const f of [PRD, PRD.replace('.md', '.json'), 'docs/travel/03-mvp-slice.md']) {
    mkdirSync(join(d, f, '..'), { recursive: true });
    cpSync(join(ROOT, f), join(d, f));
  }
  mkdirSync(join(d, 'sdlc'));                          // prd.py finds the repository root by its sdlc/ folder
  writeFileSync(join(d, 'sdlc/README.md'), 'fixture\n');
  cpSync(join(ROOT, '.claude/skills/_shared'), join(d, '.claude/skills/_shared'), { recursive: true, filter: (s) => !s.includes('__pycache__') });
  git(d, 'init', '-q', '-b', 'main');
  git(d, 'add', '-A');
  git(d, 'commit', '-qm', 'Stage 4: slice ST-11, ST-10, ST-01');
  mkdirSync(join(d, 'app'), { recursive: true });
  const names = o.names ?? NAMES;
  writeFileSync(join(d, 'app/st11.test.ts'), `import { test } from 'vitest';\n${names.map((n) => `test('${n}', () => {});`).join('\n')}\n`);
  mkdirSync(join(d, 'docs/travel/build/ST-11'), { recursive: true });
  writeFileSync(join(d, 'docs/travel/build/ST-11/vitest.json'), report(names, o.failed, o.skipped));
  git(d, 'add', '-A');
  git(d, 'commit', '-qm', o.subject ?? 'ST-11: tests and code');
  writeFileSync(join(d, 'docs/travel/build/ST-11.build.json'), JSON.stringify({ story: 'ST-11', deferred: o.deferred ?? [] }));
  if (o.commitRecord !== false) { git(d, 'add', '-A'); git(d, 'commit', '-qm', 'ST-11: build record'); }
  return d;
}
afterAll(() => dirs.forEach((d) => rmSync(d, { recursive: true, force: true })));

describe('trace', () => {
  let full: string;
  beforeAll(() => { full = repo(); });

  test('a built story with every criterion and row tested, passing and committed is traced', () => {
    const t = trace({ prd: PRD, cwd: full });
    expect(t.scope).toBe('built');
    expect(t.stories.map((s) => [s.story, s.traced, s.problems])).toEqual([['ST-11', true, []]]);
    expect(t.stories[0].requirements).toEqual(['REQ-10']);
    expect(render(t)).toContain('1 of 1 built stories traced');
    expect(render(t)).toContain('criteria 6 of 6 tested and passing');
  });
  test('a row with no test named for it breaks the trace', () => {
    const t = trace({ prd: PRD, cwd: repo({ names: NAMES.filter((n) => !n.includes('PM-20')) }) });
    expect(t.stories[0].traced).toBe(false);
    expect(t.stories[0].problems).toContain('AC-11.2 PM-20 has no test named for it');
  });
  test('a criterion that fails in the saved report breaks the trace', () => {
    const t = trace({ prd: PRD, cwd: repo({ failed: ['AC-11.5 copy link'] }) });
    expect(t.stories[0].problems.join('\n')).toMatch(/AC-11.5 is not passing/);
  });
  test('only a commit whose subject starts with the story id counts', () => {
    const t = trace({ prd: PRD, cwd: repo({ subject: 'Build: work for ST-11' }) });
    expect(t.stories[0].commits).toEqual([expect.stringContaining('ST-11: build record')]);
    const d = repo({ subject: 'Build: work for ST-11', commitRecord: false });
    expect(trace({ prd: PRD, cwd: d, stories: ['ST-11'] }).stories[0].problems).toContain('no commit cites it');
  });
  test('a criterion the record defers is shown, not counted missing, until its closing story is in scope', () => {
    const d = repo({ names: NAMES.filter((n) => !n.startsWith('AC-11.6')), deferred: [{ ac: 'AC-11.6', closes_with: 'ST-03' }] });
    const t = trace({ prd: PRD, cwd: d });
    expect(t.stories[0].traced).toBe(true);
    expect(render(t)).toContain('AC-11.6 deferred: closes with ST-03');
    expect(trace({ prd: PRD, cwd: d, stories: ['ST-11', 'ST-03'] }).stories.find((s) => s.story === 'ST-11')!.problems)
      .toContain('AC-11.6 has no test named for it');
  });
  test('once its closing story is built, a deferred criterion is read in the closing story\'s reports', () => {
    // ST-04's AC-04.3, written skipped with ST-04 and passing in ST-03's reports (found on main, 2026-11-30)
    const d = repo({ deferred: [{ ac: 'AC-11.6', closes_with: 'ST-10' }], skipped: ['AC-11.6 copy refused'] });
    mkdirSync(join(d, 'docs/travel/build/ST-10'), { recursive: true });
    writeFileSync(join(d, 'docs/travel/build/ST-10/vitest.json'), report(['AC-11.6 copy refused']));
    writeFileSync(join(d, 'docs/travel/build/ST-10.build.json'), JSON.stringify({ story: 'ST-10', deferred: [] }));
    git(d, 'add', '-A');
    git(d, 'commit', '-qm', 'ST-10: build record');
    const st11 = trace({ prd: PRD, cwd: d }).stories.find((s) => s.story === 'ST-11')!;
    expect(st11.problems).toEqual([]);
    expect(st11.traced).toBe(true);
    expect(st11.criteria.find((c) => c.id === 'AC-11.6')?.result).toBe('passed');
  });
  test('an uncommitted build record does not put a story in scope', () => {
    const t = trace({ prd: PRD, cwd: repo({ commitRecord: false }) });
    expect(t.stories).toEqual([]);
    expect(render(t)).toContain('0 of 0 built stories traced');
  });
  test('a stale PRD JSON is an input error, not a pass', () => {
    const d = repo();
    appendFileSync(join(d, PRD), '\n');
    expect(() => trace({ prd: PRD, cwd: d })).toThrow(InputError);
  });
  test('an unknown story id is an input error', () => {
    expect(() => trace({ prd: PRD, cwd: full, stories: ['ST-99'] })).toThrow(/ST-99 is not a story/);
  });
  test('the slice build order is read from its table', () => {
    expect(sliceStories(join(ROOT, 'docs/travel/03-mvp-slice.md')).slice(0, 3)).toEqual(['ST-11', 'ST-10', 'ST-01']);
  });
});
