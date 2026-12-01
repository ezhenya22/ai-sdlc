/**
 * trace: requirement → story → acceptance criterion → test name → passing result → commit, N of N (CLAUDE.md "Ids").
 *
 *   npx tsx scripts/trace.ts [--prd docs/travel/01-prd.md] [--stories ST-11,ST-10] [--tests app,supabase,scripts] [--json]
 *
 * Stories in scope: the ones named with --stories, else every story whose build record docs/<app>/build/ST-nn.build.json
 * is committed at HEAD (built stories). A story is traced when
 *   1. it names a requirement that exists in the PRD;
 *   2. every criterion, and every table row a criterion cites, has a test named for it (read by _shared/ac_tests.py,
 *      the same reader build-story, review-code and release-gate use, so the four never disagree on a name);
 *   3. the story's saved reports (docs/<app>/build/ST-nn/*.json, read by _shared/test_report.py) show each criterion
 *      and row passing;
 *   4. at least one commit reachable from HEAD starts its subject with the story id (`ST-11: …`).
 * A criterion the build record lists under `deferred` ({ac, closes_with}) is shown as deferred, not counted missing,
 * until the closing story is in scope too; from then on its result is read in the closing story's reports, where its
 * test was run unskipped (ST-04's AC-04.3 closes with ST-03). The PRD is read from docs/<app>/01-prd.json, which must be fresh.
 * Exit code: 0 every story in scope traced (0 of 0 passes) · 1 a link is missing · 2 an input can't be read.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';

const SHARED = '.claude/skills/_shared';

export type Criterion = { id: string; tests: number; rowsMissing: string[]; result: string; deferredTo?: string };
export type StoryTrace = {
  story: string; requirements: string[]; requirementsMissing: string[]; criteria: Criterion[];
  commits: string[]; reports: string[]; traced: boolean; problems: string[];
};
export type Trace = { app: string; scope: 'built' | 'named'; stories: StoryTrace[]; traced: number; slice: string[] };

export class InputError extends Error {}

type Run = (cmd: string, args: string[], cwd: string) => { code: number; stdout: string; stderr: string };
const defaultRun: Run = (cmd, args, cwd) => {
  try {
    return { code: 0, stdout: execFileSync(cmd, args, { cwd, encoding: 'utf8', maxBuffer: 64 << 20, stdio: ['ignore', 'pipe', 'pipe'] }), stderr: '' };
  } catch (e) {
    const x = e as { status?: number; stdout?: string; stderr?: string };
    return { code: x.status ?? 2, stdout: x.stdout ?? '', stderr: x.stderr ?? String(e) };
  }
};

function json<T>(r: { code: number; stdout: string; stderr: string }, what: string): T {
  if (r.code === 2 || !r.stdout.trim()) throw new InputError(`${what} could not read its inputs: ${r.stderr.trim().split('\n').pop()}`);
  try {
    return JSON.parse(r.stdout) as T;
  } catch {
    throw new InputError(`${what} printed something that is not JSON`);
  }
}

export function sliceStories(slicePath: string): string[] {
  if (!existsSync(slicePath)) return [];
  const text = readFileSync(slicePath, 'utf8');
  const sec = text.split(/^## Build order\s*$/m)[1]?.split(/^## /m)[0] ?? '';
  return [...sec.matchAll(/^\|\s*\d+\s*\|\s*(ST-\d{2})\s*\|/gm)].map((m) => m[1]);
}

export function trace(opts: { prd: string; stories?: string[]; tests?: string[]; cwd?: string; run?: Run }): Trace {
  const run = opts.run ?? defaultRun;
  const cwd = opts.cwd ?? '.';
  const appDir = dirname(opts.prd);
  const app = appDir.split('/').pop() ?? '';
  const prdJsonPath = join(cwd, opts.prd.replace(/\.md$/, '.json'));
  // Every tool runs inside the repository with relative paths: prd_json records the PRD's path as given.
  const check = run('python3', ['-I', join(SHARED, 'prd_json.py'), opts.prd, '--check'], cwd);
  if (check.code !== 0) throw new InputError(`${opts.prd.replace(/\.md$/, '.json')} is missing or stale: run ${SHARED}/prd_json.py ${opts.prd}`);
  const prd = JSON.parse(readFileSync(prdJsonPath, 'utf8')) as {
    requirements: Record<string, unknown>; stories: Record<string, { requirements: string[] }>;
  };

  const git = (args: string[]) => {
    const r = run('git', ['-c', 'core.quotePath=false', ...args], cwd);
    if (r.code !== 0) throw new InputError(`git ${args[0]} failed: ${r.stderr.trim()}`);
    return r.stdout;
  };
  const recordRx = new RegExp(`^${appDir.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}/build/(ST-\\d{2})\\.build\\.json$`);
  const built = git(['ls-files', '--', `${appDir}/build`]).split('\n').map((f) => recordRx.exec(f)?.[1]).filter(Boolean) as string[];
  const scope: Trace['scope'] = opts.stories?.length ? 'named' : 'built';
  const stories = [...new Set(opts.stories?.length ? opts.stories : built)].sort();
  for (const s of stories) if (!prd.stories[s]) throw new InputError(`${s} is not a story in ${opts.prd}`);

  const subjects = git(['log', '--format=%h %s', 'HEAD']).split('\n').filter(Boolean);
  const testsPaths = (opts.tests ?? ['app', 'supabase', 'scripts']).filter((p) => existsSync(join(cwd, p)));

  const out: StoryTrace[] = [];
  if (stories.length) {
    const ac = json<{ by_criterion: Record<string, { story: string; tests: unknown[]; rows: Record<string, number> }> }>(
      run('python3', ['-I', join(SHARED, 'ac_tests.py'), '--prd', opts.prd, '--stories', stories.join(','),
        '--json', '--tests', ...(testsPaths.length ? testsPaths : [appDir])], cwd), 'ac_tests.py');
    for (const st of stories) {
      const problems: string[] = [];
      const reqs = prd.stories[st].requirements ?? [];
      const reqMissing = reqs.filter((r) => !prd.requirements[r]);
      if (!reqs.length) problems.push('names no requirement');
      if (reqMissing.length) problems.push(`names ${reqMissing.join(', ')}, which the PRD does not have`);

      const recPath = join(cwd, appDir, 'build', `${st}.build.json`);
      const deferred = new Map<string, string>();      // still open: its closing story is not in scope
      const closedBy = new Map<string, string>();      // closed: read its result in the closing story's reports
      if (existsSync(recPath)) {
        try {
          const rec = JSON.parse(readFileSync(recPath, 'utf8')) as { deferred?: { ac: string; closes_with: string }[] };
          for (const d of rec.deferred ?? []) (stories.includes(d.closes_with) ? closedBy : deferred).set(d.ac, d.closes_with);
        } catch {
          throw new InputError(`${appDir}/build/${st}.build.json is not valid JSON`);
        }
      }

      const repDir = join(cwd, appDir, 'build', st);
      const reports = existsSync(repDir) ? readdirSync(repDir).filter((f) => f.endsWith('.json')).sort().map((f) => join(appDir, 'build', st, f)) : [];
      let results: { criteria: Record<string, string>; rows: Record<string, string> } = { criteria: {}, rows: {} };
      if (reports.length) {
        results = json(run('python3', ['-I', join(SHARED, 'test_report.py'), ...reports, '--prd', opts.prd, '--stories', st, '--json'], cwd), 'test_report.py');
      } else problems.push(`has no saved test report under ${appDir}/build/${st}/`);
      for (const [acId, closer] of closedBy) {
        const dir = join(cwd, appDir, 'build', closer);
        const theirs = existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith('.json')).sort().map((f) => join(appDir, 'build', closer, f)) : [];
        const r = theirs.length
          ? json<{ criteria: Record<string, string>; rows: Record<string, string> }>(run('python3', ['-I', join(SHARED, 'test_report.py'), ...theirs, '--prd', opts.prd, '--stories', st, '--json'], cwd), 'test_report.py')
          : { criteria: {}, rows: {} };
        results.criteria[acId] = r.criteria[acId] ?? 'no result';
        for (const [k, v] of Object.entries(r.rows)) if (k.startsWith(`${acId} `)) results.rows[k] = v;
      }

      const criteria: Criterion[] = Object.entries(ac.by_criterion).filter(([, v]) => v.story === st).map(([id, v]) => {
        const rowsMissing = Object.entries(v.rows).filter(([, n]) => n === 0).map(([r]) => r);
        const failedRows = Object.entries(results.rows).filter(([k, s]) => k.startsWith(`${id} `) && s !== 'passed').map(([k]) => k.split(' ')[1]);
        const c: Criterion = { id, tests: v.tests.length, rowsMissing, result: results.criteria[id] ?? 'no result' };
        if (deferred.has(id)) { c.deferredTo = deferred.get(id); return c; }
        if (!v.tests.length) problems.push(`${id} has no test named for it`);
        for (const r of rowsMissing) problems.push(`${id} ${r} has no test named for it`);
        if (reports.length && c.result !== 'passed') problems.push(`${id} is not passing in the saved reports (${c.result})`);
        for (const r of failedRows) problems.push(`${id} ${r} is not passing in the saved reports`);
        return c;
      });
      if (!criteria.length) problems.push('has no acceptance criteria in the PRD');
      // A story's commit starts its subject with the id (`ST-12: manager inbox`, sdlc/ids.md), so lifecycle commits that
      // only list story ids in passing ("Stage 4: slice ST-01 to ST-07") do not count as code for the story.
      const idRx = new RegExp(`^${st}(?![\\w.-]*\\d)`);
      const commits = subjects.filter((s) => idRx.test(s.slice(s.indexOf(' ') + 1)));
      if (!commits.length) problems.push('no commit cites it');
      out.push({ story: st, requirements: reqs, requirementsMissing: reqMissing, criteria, commits, reports, traced: !problems.length, problems });
    }
  }
  return { app, scope, stories: out, traced: out.filter((s) => s.traced).length, slice: sliceStories(join(cwd, appDir, '03-mvp-slice.md')) };
}

export function render(t: Trace): string {
  const lines = [`trace (${t.app}): ${t.traced} of ${t.stories.length} ${t.scope === 'built' ? 'built ' : ''}stories traced` +
    (t.slice.length ? ` · slice: ${t.stories.filter((s) => t.slice.includes(s.story)).length} of ${t.slice.length} in scope` : '')];
  for (const s of t.stories) {
    const ok = s.criteria.filter((c) => !c.deferredTo && c.tests && !c.rowsMissing.length && c.result === 'passed').length;
    const n = s.criteria.filter((c) => !c.deferredTo).length;
    lines.push(`  ${s.traced ? 'OK  ' : 'FAIL'} ${s.requirements.join(',') || '—'} → ${s.story} → criteria ${ok} of ${n} tested and passing → ${s.commits.length} commits`);
    for (const c of s.criteria.filter((x) => x.deferredTo)) lines.push(`       ${c.id} deferred: closes with ${c.deferredTo}`);
    for (const p of s.problems) lines.push(`       ${s.story} ${p}`);
  }
  if (!t.stories.length) lines.push('  no story is built yet: nothing to trace');
  return lines.join('\n');
}

function arg(name: string): string | undefined {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : undefined;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try {
    const t = trace({
      prd: arg('--prd') ?? 'docs/travel/01-prd.md',
      stories: arg('--stories')?.split(',').map((s) => s.trim()).filter(Boolean),
      tests: arg('--tests')?.split(',').map((s) => s.trim()).filter(Boolean),
    });
    console.log(process.argv.includes('--json') ? JSON.stringify(t, null, 1) : render(t));
    process.exit(t.traced === t.stories.length ? 0 : 1);
  } catch (e) {
    console.error(`trace: ${(e as Error).message}`);
    process.exit(2);
  }
}
