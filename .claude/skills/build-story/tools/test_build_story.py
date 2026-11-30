#!/usr/bin/env python3
"""Self-test for build-story: builds each fixture as a real git repository in a temp folder (the base commit on
main, then the story's commits on a story branch, then the build record), runs check_story.py on it and fails if the
rules found drift from examples/expected.json. Then mutates the perfect branch one defect at a time to prove each rule
fires on its own (the repros of the 2026-11-30 review, E1–E9, among them), proves write_record.py refuses a bad record
and writes nothing, unit-tests the shared ADR-009 patterns in _shared/db_rules.py, and ends with a read-only smoke
run on the real travel PRD.

  python3 -I .claude/skills/build-story/tools/test_build_story.py      (exit 0 = all pass)

Fixtures are an invented room-booking app; demo data only. A secret in a fixture is written as @SECRET@ and made up
here at run time, so no file in the repository holds a key pattern.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import importlib.util, json, os, shutil, subprocess, tempfile, zlib, struct

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
EX = os.path.join(SKILL, 'examples')
CHECK = os.path.join(HERE, 'check_story.py')
WRITE = os.path.join(HERE, 'write_record.py')
PACK = os.path.join(SKILL, '..', '_shared', 'story_pack.py')
PRD = 'docs/rooms/01-prd.md'
SLICE = 'docs/rooms/03-mvp-slice.md'
ST = 'ST-02'
FAKE_KEY = 'sk-' + 'ant-' + 'api03-' + 'Z' * 40
GIT = ['git', '-c', 'user.name=Demo Builder', '-c', 'user.email=builder@example.invalid', '-c', 'commit.gpgsign=false',
       '-c', 'init.defaultBranch=main']


def sh(cmd, cwd=None, ok=True, env=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    if ok and p.returncode != 0:
        raise RuntimeError(f'{cmd}: {p.stderr or p.stdout}')
    return p


def overlay(src, dst):
    for root, _, files in os.walk(src):
        for f in files:
            s = os.path.join(root, f)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            if f.endswith('.png'):
                shutil.copyfile(s, d)
            else:
                open(d, 'w', encoding='utf-8').write(open(s, encoding='utf-8').read().replace('@SECRET@', FAKE_KEY))


def write(repo, rel, text):
    p = os.path.join(repo, rel)
    if text is None:
        if os.path.exists(p):
            os.remove(p)
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if isinstance(text, bytes):
        open(p, 'wb').write(text)
    else:
        open(p, 'w', encoding='utf-8').write(text)


def commit(repo, message, env=None):
    sh(GIT + ['add', '-A'], repo)
    sh(GIT + ['commit', '-q', '--allow-empty', '-m', message], repo, env=env)
    return sh(GIT + ['rev-parse', 'HEAD'], repo).stdout.strip()


def png(width, height=8):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b'\xff\xff\xff' * width for _ in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def init_base(tmp, name, fixture='perfect', base_edit=None):
    """A repo with the base commit on main, then on a story branch. Returns (repo, base sha)."""
    fx = os.path.join(EX, fixture)
    plan = json.load(open(os.path.join(fx, 'commits.json'), encoding='utf-8'))
    repo = os.path.join(tmp, name)
    shutil.rmtree(repo, ignore_errors=True)
    os.makedirs(repo)
    sh(GIT + ['init', '-q'], repo)
    for b in plan.get('base_from', []) + ['base']:
        overlay(os.path.join(EX, b) if b != 'base' else os.path.join(fx, 'base'), repo)
    for rel, text in (base_edit or {}).items():
        write(repo, rel, text)
    base = commit(repo, 'base: the repository before the story')
    sh(GIT + ['checkout', '-q', '-b', f'story/{ST}'], repo)
    return repo, base


def ov(repo, d, fixture='perfect'):
    overlay(os.path.join(EX, fixture, 'commits', d), repo)


def add_pack(repo):
    sh([sys.executable, '-I', PACK, os.path.join(repo, PRD), ST], repo)


def build_repo(tmp, name, record=True, base_edit=None, fixture=None):
    """The fixture as a git repo. Returns (repo, base sha, record spec)."""
    fixture = fixture or name
    fx = os.path.join(EX, fixture)
    plan = json.load(open(os.path.join(fx, 'commits.json'), encoding='utf-8'))
    repo, base = init_base(tmp, name, fixture, base_edit)
    for c in plan['commits']:
        if c.get('with_pack'):
            add_pack(repo)
        overlay(os.path.join(fx, c['dir']), repo)
        commit(repo, c['message'])
    spec = json.loads(open(os.path.join(fx, 'record.json'), encoding='utf-8').read().replace('@base', base))
    if record:
        if plan.get('record_direct'):       # a record typed by hand, never through the writer: B10 must catch it
            write(repo, f'docs/rooms/build/{ST}.build.json', json.dumps(spec, indent=1))
        else:
            p = write_record(tmp, repo, spec)
            if p.returncode != 0:
                raise RuntimeError(f'write_record refused the {name} record: {p.stdout}{p.stderr}')
        commit(repo, plan['record_message'])
    return repo, base, spec


def write_record(tmp, repo, spec, *extra):
    sp = os.path.join(tmp, 'spec.json')
    json.dump(spec, open(sp, 'w'))
    return sh([sys.executable, '-I', WRITE, sp, '--repo', repo, *extra], ok=False)


def run(repo, *extra):
    p = sh([sys.executable, '-I', CHECK, os.path.join(repo, PRD), ST, '--repo', repo, '--json', *extra], ok=False)
    rep = json.loads(p.stdout) if p.stdout.strip().startswith('{') else None
    return p.returncode, rep, p.stdout + p.stderr


def rules(rep, grade):
    return sorted({f['rule'] for f in rep['findings'] if f['grade'] == grade}) if rep else ['(no report)']


def load_db_rules():
    spec = importlib.util.spec_from_file_location('_shared_db_rules', os.path.join(SKILL, '..', '_shared', 'db_rules.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    tmp = tempfile.mkdtemp(prefix='build-story-')
    lines, failures = [], []

    def check(name, ok, detail=''):
        lines.append(f'{"PASS" if ok else "FAIL"}  {name}' + (f'  {detail}' if detail and not ok else ''))
        if not ok:
            failures.append(f'{name}: {detail}')

    expected = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))
    spec0 = json.load(open(os.path.join(EX, 'perfect', 'record.json'), encoding='utf-8'))
    TESTS = open(os.path.join(EX, 'perfect', 'commits', '1-tests', 'app', 'tests', 'book.test.ts')).read()

    # ── the two fixtures against expected.json ───────────────────────────────
    for name in ('perfect', 'broken'):
        want = expected[name]
        repo, base, _ = build_repo(tmp, name)
        rc, rep, out = run(repo)
        if rep is None:
            check(f'{name}: the check ran', False, out)
            continue
        check(f'{name}: exit code {want["exit"]}', rc == want['exit'], f'got {rc}')
        check(f'{name}: status "{want["status"]}"', rep['status'] == want['status'], rep['status'])
        check(f'{name}: Fix rules {want["fix"]}', rules(rep, 'fix') == sorted(want['fix']), str(rules(rep, 'fix')))
        check(f'{name}: Check rules {want["check"]}', rules(rep, 'check') == sorted(want['check']),
              str(rules(rep, 'check')))
        check(f'{name}: tests named {want["trace"]}', f'criteria {rep["trace"]["criteria"]}, rows {rep["trace"]["rows"]}'
              == want['trace'], str(rep['trace']))
        check(f'{name}: no secret in the output', FAKE_KEY not in out)
        check(f'{name}: base is the merge-base with main, not a typed value', rep['base'] == base)

    # ── the perfect branch, before and after the record; the writer ──────────
    repo, base, spec = build_repo(tmp, 'perfect', record=False)
    rc, rep, out = run(repo)
    check('no record yet: 0 Fix and one B10 Check (write the record next)',
          rc == 0 and rules(rep, 'fix') == [] and rules(rep, 'check') == ['B10'], out[-400:])
    rc, _, out = run(repo, '--main', 'trunk')
    check('no main branch: exit 2, says why', rc == 2 and 'pass --main' in out and 'Traceback' not in out)

    def refused(edit, needle, label, files=None):
        s = json.loads(json.dumps(spec))
        edit(s)
        for rel, text in (files or {}).items():
            write(repo, rel, text)
        p = write_record(tmp, repo, s)
        for rel in (files or {}):
            write(repo, rel, None)
        wrote = os.path.exists(os.path.join(repo, f'docs/rooms/build/{ST}.build.json'))
        check(f'writer refuses: {label}', p.returncode == 1 and needle in p.stdout and not wrote, p.stdout + p.stderr)

    refused(lambda s: s.update(status='done'), 'a builder writes only "ready for review"', 'status "done"')
    refused(lambda s: s.update(not_done=[]), '"not_done" is missing or empty', 'an empty "What I did NOT do"')
    refused(lambda s: s.update(commits=[{'sha': 'abc', 'subject': 'ST-02: typed'}]), 'leave it out', 'typed commits')
    refused(lambda s: s.update(prd_sha256='0' * 64), 'leave it out', 'a typed PRD hash')
    refused(lambda s: s.update(base=sh(GIT + ['rev-parse', 'HEAD~1'], repo).stdout.strip()), 'leave it out',
            'a typed base that is not the merge-base (F3)')
    refused(lambda s: s['screens'][0].update(prototype='docs/rooms/prototype/index.html#nowhere'),
            'no element with id "nowhere"', 'a prototype screen that does not exist')
    refused(lambda s: s['screens'][0].update(prototype=None, adr=None), 'no ADR covers the difference',
            'a screen with neither prototype nor ADR')
    refused(lambda s: s['screens'][0].update(screenshot='docs/rooms/build/ST-02/book-form.png'), '-360.png',
            'a screenshot not named -360')
    refused(lambda s: s.update(author={'agent': 'build-story'}), '"author"', 'no session id (review-code needs it)')
    refused(lambda s: s.update(measured={'minutes': 0, 'tokens': None}), 'MS-14', 'no measured minutes')
    refused(lambda s: s.update(measured={'minutes': True, 'tokens': True}), 'MS-14', 'booleans for minutes and tokens (C6)')
    refused(lambda s: s.update(verdict='Ready', merged=True), 'unknown keys merged, verdict', 'keys a record does not hold (C6)')
    refused(lambda s: s.update(tests=['app/src/book.ts']), 'is not what git gives', 'code listed as a test')
    refused(lambda s: s.update(tests=[]), '"tests" in the spec', 'R2 Check1 a typed empty tests list')
    refused(lambda s: s.update(migrations=['supabase/migrations/0001_rooms.sql']), '"migrations" in the spec',
            'R2 Check1 typed migrations that are not the story\'s (one from base)')
    refused(lambda s: s.update(tests=['app/tests/book.test.ts', 'app/tests/later.test.ts']), 'is not what git gives',
            'a test file that exists only in the working tree (F1)', files={'app/tests/later.test.ts': "test('x', () => {})\n"})
    refused(lambda s: s['screens'][0].update(prototype=None, adr='ADR-001'), 'at the story\'s base',
            'an ADR that does not exist at base (F6)')
    refused(lambda s: s.update(deferred=[{'ac': 'AC-02.2'}]), '"deferred" must be', 'a malformed deferral')
    p = write_record(tmp, repo, dict(spec, tests=['app/tests/book.test.ts'], migrations=['supabase/migrations/0002_book_room.sql']))
    check('R2 Check1 a spec that repeats tests and migrations with exactly the computed values is accepted',
          p.returncode == 0, p.stdout + p.stderr)
    p = write_record(tmp, repo, spec)
    md = os.path.join(repo, f'docs/rooms/build/{ST}.build.md')
    mdt = open(md, encoding='utf-8').read() if os.path.exists(md) else ''
    check('writer: a good spec writes the JSON and the .md', p.returncode == 0 and '**ready for review**' in mdt
          and '## What I did NOT do' in mdt and '{{' not in mdt, p.stdout + p.stderr)
    rec = json.load(open(os.path.join(repo, f'docs/rooms/build/{ST}.build.json')))
    check('R2 Check1 the writer computes tests and migrations from git (the spec has neither)',
          'tests' not in spec and 'migrations' not in spec and rec['tests'] == ['app/tests/book.test.ts']
          and rec['migrations'] == ['supabase/migrations/0002_book_room.sql'], str(rec.get('tests')) + str(rec.get('migrations')))
    check('writer: base, head and commits come from git, oldest first', rec['base'] == base and
          [c['subject'] for c in rec['commits']] == [c['message'] for c in
                                                     json.load(open(os.path.join(EX, 'perfect', 'commits.json')))['commits']])
    rc, rep, out = run(repo)
    check('a record written but not committed does not exist for the check (F1)',
          rc == 0 and rules(rep, 'check') == ['B10'] and 'committed' in json.dumps(rep['findings']), out[-400:])
    commit(repo, 'ST-02: build record')
    rc, rep, out = run(repo)
    check('record committed on top: 0 Fix 0 Check', rc == 0 and rep['counts'] == {'fix': 0, 'check': 0}, out[-500:])
    write(repo, 'app/src/book.ts', open(os.path.join(repo, 'app/src/book.ts')).read() + '\n// later\n')
    commit(repo, 'ST-02: one more change after the record')
    rc, rep, out = run(repo)
    check('a code commit after the record: B10 Fix, the record is stale',
          rc == 1 and any(f['rule'] == 'B10' and 'stale' in f['message'] for f in rep['findings']), out[-500:])

    # ── one defect at a time on a fresh perfect branch (no record: B10 is the expected Check) ──
    def mutant(label, rule, grade, files, message='ST-02: change', needle='', base_edit=None, also=()):
        r, b, _ = build_repo(tmp, 'mutant', fixture='perfect', record=False, base_edit=base_edit)
        for rel, text in files.items():
            write(r, rel, text)
        commit(r, message)
        rc, rep, out = run(r)
        hit = [f for f in rep['findings'] if f['rule'] == rule and f['grade'] == grade] if rep else []
        others = sorted(set(rules(rep, 'fix')) - {rule} - set(also))
        check(f'{rule} {grade}: {label}', bool(hit) and (not needle or any(needle in f['message'] for f in hit))
              and others == [], f'rc={rc} others={others} {[f["message"][:90] for f in hit]} {out[-300:]}')
        return rep

    A = 'app/src/x.ts'
    M = 'supabase/migrations/0003_x.sql'
    mutant('a direct insert split over two lines', 'B04', 'fix',
           {A: "export const save = (db) => db.from('bookings')\n  .insert({ room: '4A' })\n"}, needle='"bookings"')
    mutant('a direct delete', 'B04', 'fix', {A: "export const d = (db) => db.from(\"rooms\").delete().eq('id', 1)\n"})
    mutant('a comment between .from and .insert (F8)', 'B04', 'fix',
           {A: "export const f = (db) => db.from('trips') // write\n  .insert({a: 1})\n"})
    mutant('optional chaining (F8)', 'B04', 'fix', {A: "export const f = (db) => db?.from('trips')?.insert({a: 1})\n"})
    mutant('a generic .from<T>(…) (F8)', 'B04', 'fix', {A: "export const f = (db) => db.from<Trip>('trips').insert({a: 1})\n"})
    mutant('a bracket call [\'insert\'] (F8)', 'B04', 'fix', {A: "export const f = (db) => db.from('trips')['insert']({a: 1})\n"})
    mutant('\'trips\' as const (F8)', 'B04', 'fix', {A: "export const f = (db) => db.from('trips' as const).upsert({a: 1})\n"})
    mutant('a table name in a variable', 'B04', 'fix', {A: "const T = 'trips'\nexport const f = (db) => db.from(T).insert({a: 1})\n"},
           needle='not a literal')
    mutant('a .tsx file', 'B04', 'fix', {'app/src/Page.tsx': "export const f = (db) => db.from('trips').delete()\n"})
    mutant('code under app/src/e2e/ is code, not a test (C1)', 'B04', 'fix',
           {'app/src/e2e/save.ts': "export const f = (db) => db.from('trips').insert({})\n"})
    mutant('an edge function under supabase/functions (C1)', 'B04', 'fix',
           {'supabase/functions/x/index.ts': "export const f = (db) => db.from('trips').insert({})\n"})
    mutant('a query builder kept in a variable (C1)', 'B04', 'check',
           {A: "export const f = (db) => { const q = db.from('trips'); return q.insert({a: 1}) }\n"})
    mutant('a grant of insert to authenticated', 'B05', 'fix', {M: 'grant select, insert on table public.bookings to authenticated;\n'})
    mutant('a quoted role, upper case', 'B05', 'fix', {M: 'GRANT INSERT ON TABLE public.bookings TO "authenticated";\n'})
    mutant('a grant over four lines', 'B05', 'fix', {M: 'grant\n  update\n  on public.bookings\n  to authenticated;\n'})
    mutant('grant all on all tables in schema (F8)', 'B05', 'fix', {M: 'grant all on all tables in schema public to anon;\n'})
    mutant('grant all privileges (F8)', 'B05', 'fix', {M: 'grant all privileges on public.bookings to public;\n'})
    mutant('alter default privileges … grant (F8)', 'B05', 'fix',
           {M: 'alter default privileges in schema public grant insert on tables to authenticated;\n'})
    mutant('a role granted to authenticated (F8)', 'B05', 'fix',
           {M: 'create role writer;\ngrant insert on public.bookings to writer;\ngrant writer to authenticated;\n'}, needle='role writer')
    mutant('a policy that allows update for anon', 'B05', 'fix', {M: 'create policy p on public.bookings for update to anon using (true);\n'})
    mutant('a policy with no FOR clause is FOR ALL (F5)', 'B05', 'fix',
           {M: 'create policy p on public.bookings to authenticated using (true) with check (true);\n'}, needle='no FOR clause')
    mutant('a permissive policy, no FOR, to anon (F5)', 'B05', 'fix',
           {M: 'create policy "open" on public.bookings as permissive to anon using (true);\n'})
    mutant('a new table with no revoke (C2)', 'B05', 'fix',
           {M: 'create table public.notes (id int primary key);\nalter table public.notes enable row level security;\n'},
           needle='public.notes')
    m = mutant('a commented-out grant is not a finding (N1)', 'B10', 'check',
               {M: '/* grant insert on public.bookings to authenticated; */\n-- grant all on public.bookings to anon;\nselect 1;\n'})
    mutant('a commit that does not cite the story', 'B07', 'fix', {'app/src/note.ts': '// x\n'}, message='tidy up')
    mutant('a key in an added line', 'B09', 'fix', {'app/src/cfg.ts': f'export const k = "{FAKE_KEY}"\n'})
    mutant('the story writes its own review', 'B12', 'fix', {'docs/rooms/reviews/code/ST-02.review.json': '{"status": "Ready"}\n'})
    mutant('the story edits the prototype (F6)', 'B12', 'fix',
           {'docs/rooms/prototype/index.html': '<!doctype html><section id="fancy"></section>\n'})
    mutant('the story edits the checker (F6)', 'B12', 'fix', {'.claude/skills/build-story/tools/check_story.py': '# gutted\n'})
    mutant('the story writes an ADR (F6)', 'B12', 'fix', {'docs/rooms/adr/ADR-099-my-screen.md': '# ADR-099\n'})
    mutant('the story edits the lifecycle (F6)', 'B12', 'fix', {'sdlc/README.md': 'changed\n'})
    mutant('the story changes another story\'s build evidence (F6)', 'B12', 'fix', {'docs/rooms/build/ST-01/x.json': '{}\n'})
    mutant('the story changes a policy file that existed at base (F6)', 'B12', 'fix', {'policy/rules.yaml': 'rules: [changed]\n'},
           base_edit={'policy/rules.yaml': 'rules: []\n'})
    rep = mutant('a story may add a new policy file (F6): no B12', 'B10', 'check', {'policy/rules.yaml': 'rules: []\n'})
    check('B12 does not fire for a new policy file', 'B12' not in rules(rep, 'fix'))
    mutant('a failed test in the report', 'B11', 'fix', {'docs/rooms/build/ST-02/vitest.json': json.dumps(
        {'testResults': [{'name': 'app/tests/book.test.ts', 'assertionResults': [
            {'ancestorTitles': [], 'title': t, 'status': 'failed' if i == 0 else 'passed'}
            for i, t in enumerate(['AC-02.1 BF-01 a', 'AC-02.1 BF-02 b', 'AC-02.1 BF-03 c', 'AC-02.2 BF-01 d',
                                   'AC-02.2 BF-02 e', 'AC-02.2 BF-03 f'])]}]})}, needle='failed')
    mutant('no test report committed', 'B11', 'fix', {'docs/rooms/build/ST-02/vitest.json': None}, needle='No test report')
    mutant('a .only left in', 'B02', 'fix', {'app/tests/extra.test.ts': "test.only('AC-02.1 BF-01 again', () => {})\n"},
           needle='.only')
    mutant('a test that cites a criterion that does not exist', 'B02', 'fix',
           {'app/tests/extra.test.ts': "test('AC-02.9 nothing', () => {})\n"}, needle='AC-02.9')
    mutant('several rows in one test (C3)', 'B02', 'check', {'app/tests/extra.test.ts': "test('AC-02.1 BF-01 to BF-03 all', () => {})\n"},
           needle='several rows')
    mutant('a conditional test (C3)', 'B02', 'check',
           {'app/tests/extra.test.ts': "test.skipIf(process.env.CI)('AC-02.1 BF-01 again', () => {})\n"}, needle='condition')
    mutant('a name built at run time (C3)', 'B02', 'check',
           {'app/tests/extra.test.ts': "const x = 'a'\ntest(`AC-02.1 BF-01 ${x}`, () => {})\n"}, needle='run time')
    mutant('a name that is not a literal (C3)', 'B02', 'check',
           {'app/tests/extra.test.ts': "const n = 'AC-02.1 BF-01 again'\ntest(n, () => {})\n"}, needle='written string')
    mutant('a criterion id in the middle of a name (C3)', 'B02', 'check',
           {'app/tests/extra.test.ts': "test('checks AC-02.1 BF-01', () => {})\n"}, needle='not at the start')

    # F1: tests only in the working tree; F2: a placeholder in a tests folder first
    r, b = init_base(tmp, 'f1')
    add_pack(r)
    ov(r, '2-code')
    commit(r, 'ST-02: code only')
    ov(r, '1-tests')                                     # written, never committed
    rc, rep, out = run(r)
    check('F1 tests only in the working tree: B03 Fix (no test commit) and B02 Fix (no test at head)',
          'B03' in rules(rep, 'fix') and 'B02' in rules(rep, 'fix') and rep['trace']['criteria'] == '0 of 2', out[-400:])
    for placeholder in ('app/tests/.keep', 'supabase/tests/README.md'):
        r, b = init_base(tmp, 'f2')
        add_pack(r)
        write(r, placeholder, 'x\n')
        commit(r, 'ST-02: scaffold the tests folder')
        ov(r, '2-code')
        commit(r, 'ST-02: code')
        ov(r, '1-tests')
        commit(r, 'ST-02: tests')
        rc, rep, out = run(r)
        check(f'F2 a placeholder ({placeholder}) before the code does not count as tests: B03 Fix',
              'B03' in rules(rep, 'fix') and any('before the first commit' in f['message'] for f in rep['findings']), out[-400:])
    # tests and code in one commit: B03 Check
    r, b = init_base(tmp, 'onecommit')
    add_pack(r)
    ov(r, '1-tests')
    ov(r, '2-code')
    commit(r, 'ST-02: tests and code together')
    rc, rep, out = run(r)
    check('B03 check: tests and code in one commit', rules(rep, 'check') == ['B03', 'B10'] and rules(rep, 'fix') == [], out[-400:])
    # F3: a record whose base was typed later than the branch point
    r, b = init_base(tmp, 'f3')
    add_pack(r)
    ov(r, '2-code')
    c1 = commit(r, 'wip book a room')
    ov(r, '1-tests')
    commit(r, 'ST-02: tests')
    write(r, f'docs/rooms/build/{ST}.build.json', json.dumps(dict(spec0, base=c1)))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('F3 the check computes the base and never takes it from the record: B03, B07 and B10 fire',
          rep['base'] == b and {'B03', 'B07', 'B10'} <= set(rules(rep, 'fix'))
          and any('computed, never typed' in f['message'] for f in rep['findings']), out[-400:])
    # F4: a secret added in one commit and removed in the next
    r, b = init_base(tmp, 'f4')
    add_pack(r)
    ov(r, '1-tests')
    commit(r, 'ST-02: tests')
    ov(r, '2-code')
    write(r, 'app/src/cfg.ts', f'export const k = "{FAKE_KEY}"\n')
    commit(r, 'ST-02: code')
    write(r, 'app/src/cfg.ts', 'export const k = import.meta.env.VITE_K\n')
    commit(r, 'ST-02: read the key from the environment')
    rc, rep, out = run(r)
    check('F4 a key added and removed later is still a B09 Fix (history is scanned)',
          rules(rep, 'fix') == ['B09'] and FAKE_KEY not in out, out[-400:])
    # F6: the story writes its own ADR and cites it for a screen
    r, b, s = build_repo(tmp, 'f6', fixture='perfect', record=False)
    write(r, 'docs/rooms/adr/ADR-099-my-screen-differs.md', '# ADR-099\nThe screen differs. Accepted.\n')
    write(r, 'docs/rooms/build/ST-02/fancy-360.png', png(360))
    commit(r, 'ST-02: decision for the fancy screen')
    s2 = json.loads(json.dumps(s))
    s2['screens'].append({'screen': 'Fancy', 'prototype': None, 'adr': 'ADR-099',
                          'screenshot': 'docs/rooms/build/ST-02/fancy-360.png'})
    p = write_record(tmp, r, s2)
    check('F6 the writer refuses an ADR the story wrote itself', p.returncode == 1 and 'at the story\'s base' in p.stdout,
          p.stdout)
    # C4: screenshot width
    r, b, s = build_repo(tmp, 'c4', fixture='perfect', record=False)
    write(r, 'docs/rooms/build/ST-02/book-form-360.png', png(500))
    commit(r, 'ST-02: retake the screenshot')
    p = write_record(tmp, r, s)
    check('C4 the writer refuses a screenshot 500 pixels wide', p.returncode == 1 and '500 pixels wide' in p.stdout, p.stdout)
    r, b, s = build_repo(tmp, 'c4b', fixture='perfect', record=False)
    write(r, 'docs/rooms/build/ST-02/book-form-360.png', png(1080))
    commit(r, 'ST-02: retake the screenshot at 3x')
    p = write_record(tmp, r, s)
    check('C4 a 1080 pixel screenshot (360 CSS pixels at 3x) is accepted', p.returncode == 0, p.stdout)
    # B06 and C5: functions, any schema, case-insensitive
    r, b, s = build_repo(tmp, 'b06', fixture='perfect', record=False)
    p = write_record(tmp, r, dict(s, functions=['book_room', 'cancel_booking']))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('B06 fix: the record names a function no migration creates',
          any(f['rule'] == 'B06' and f['grade'] == 'fix' and 'cancel_booking' in f['message'] for f in rep['findings']), out[-400:])
    r, b, s = build_repo(tmp, 'b06b', fixture='perfect', record=False)
    write_record(tmp, r, dict(s, functions=[]))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('B06 check: a migration adds book_room and the record leaves it out', rc == 0 and rules(rep, 'check') == ['B06'], out[-400:])
    r, b, s = build_repo(tmp, 'c5', fixture='perfect', record=False)
    write(r, 'supabase/migrations/0003_api.sql', 'create schema api;\ncreate function API."Cancel_Booking"(p_id bigint) '
          'returns void language sql as $$ select 1 $$;\n')
    commit(r, 'ST-02: cancel')
    write_record(tmp, r, dict(s, functions=['book_room', 'cancel_booking']))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('C5 a function in schema api, mixed case, is found', rc == 0 and rep['counts'] == {'fix': 0, 'check': 0}, out[-400:])
    # F7 and C8: the build order, read at base
    REVIEW_OK = '{"schema": "review-code/1", "story": "ST-01", "status": "Ready", "counts": {"fix": 0, "check": 0, "note": 0}}\n'
    mutant('the dependency\'s review is missing at base', 'B08', 'fix', {}, base_edit={'docs/rooms/reviews/code/ST-01.review.json': None},
           needle='missing')
    r, b = init_base(tmp, 'f7', base_edit={'docs/rooms/reviews/code/ST-01.review.json': None})
    add_pack(r)
    ov(r, '1-tests')
    commit(r, 'ST-02: tests')
    ov(r, '2-code')
    commit(r, 'ST-02: code')
    write(r, 'docs/rooms/reviews/code/ST-01.review.json', REVIEW_OK)     # untracked: does not exist for the check
    rc, rep, out = run(r)
    check('F7 a Ready review only in the working tree does not count: B08 Fix', 'B08' in rules(rep, 'fix'), out[-400:])
    mutant('the dependency\'s review counts 1 Fix while saying Ready (F7)', 'B08', 'fix', {},
           base_edit={'docs/rooms/reviews/code/ST-01.review.json': REVIEW_OK.replace('"fix": 0', '"fix": 1')}, needle='Fix')
    mutant('the dependency\'s review is for another story (F7)', 'B08', 'fix', {},
           base_edit={'docs/rooms/reviews/code/ST-01.review.json': REVIEW_OK.replace('"story": "ST-01"', '"story": "ST-09"')},
           needle='ST-09')
    slice_text = open(os.path.join(EX, 'perfect', 'base', SLICE)).read()
    mutant('the Build order has no "Depends on" column (C8)', 'B08', 'fix', {},
           base_edit={SLICE: slice_text.replace('| Depends on |', '| Dependencies |')}, needle='Depends on')
    mutant('an earlier story, not a declared dependency, is not reviewed (C8)', 'B08', 'check', {},
           base_edit={SLICE: slice_text.replace('ST-01, DEP-01', 'DEP-01'),
                      'docs/rooms/reviews/code/ST-01.review.json': None})
    # N3: a merge commit in the range
    r, b = init_base(tmp, 'n3')
    add_pack(r)
    commit(r, 'ST-02: pack')
    sh(GIT + ['checkout', '-q', '-b', 'code'], r)
    ov(r, '2-code')
    commit(r, 'ST-02: code (written first)', env=dict(os.environ, GIT_COMMITTER_DATE='2030-01-01T00:00:00',
                                                      GIT_AUTHOR_DATE='2030-01-01T00:00:00'))
    sh(GIT + ['checkout', '-q', f'story/{ST}'], r)
    ov(r, '1-tests')
    commit(r, 'ST-02: tests (written after)', env=dict(os.environ, GIT_COMMITTER_DATE='2020-01-01T00:00:00',
                                                       GIT_AUTHOR_DATE='2020-01-01T00:00:00'))
    sh(GIT + ['merge', '-q', '--no-edit', '-m', 'ST-02: merge', 'code'], r)
    rc, rep, out = run(r)
    check('N3 a merge commit in the range is a B07 Fix', any(f['rule'] == 'B07' and 'merge commit' in f['message']
                                                            for f in rep['findings']), out[-400:])

    # C7: a deferral the slice names (Check), one it does not (Fix), and the closing story's obligation
    defer_slice = slice_text + ('\nAC-02.2 is tested with ST-02, and its trace reads it as open with AC-02.2 marked '
                                '"closes with ST-03" until ST-03 merges.\n')
    skipped_22 = TESTS.replace("test('AC-02.2", "test.skip('AC-02.2")
    r, b = init_base(tmp, 'c7', base_edit={SLICE: defer_slice})
    add_pack(r)
    write(r, 'app/tests/book.test.ts', skipped_22)
    commit(r, 'ST-02: tests for AC-02.1; AC-02.2 written and skipped until ST-03')
    ov(r, '2-code')
    write(r, 'app/tests/book.test.ts', skipped_22)
    rep_json = json.load(open(os.path.join(EX, 'perfect', 'commits', '2-code', 'docs', 'rooms', 'build', 'ST-02', 'vitest.json')))
    for a in rep_json['testResults'][0]['assertionResults']:
        if a['title'].startswith('AC-02.2'):
            a['status'] = 'skipped'
    write(r, 'docs/rooms/build/ST-02/vitest.json', json.dumps(rep_json))
    commit(r, 'ST-02: code')
    p = write_record(tmp, r, dict(spec0, deferred=[{'ac': 'AC-02.2', 'closes_with': 'ST-03'}]))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('C7 a deferral the slice names: B13 Check, no Fix, the skipped test is accepted',
          p.returncode == 0 and rc == 0 and rules(rep, 'check') == ['B13'] and rep['deferred'] == ['AC-02.2'], out[-500:])
    r, b = init_base(tmp, 'c7b')                          # the same branch on the slice WITHOUT the sentence
    add_pack(r)
    write(r, 'app/tests/book.test.ts', skipped_22)
    commit(r, 'ST-02: tests')
    ov(r, '2-code')
    write(r, 'app/tests/book.test.ts', skipped_22)
    write(r, 'docs/rooms/build/ST-02/vitest.json', json.dumps(rep_json))
    commit(r, 'ST-02: code')
    write_record(tmp, r, dict(spec0, deferred=[{'ac': 'AC-02.2', 'closes_with': 'ST-03'}]))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('C7 a deferral the slice does not name: B13 Fix, and the skipped tests are B02 and B11 Fixes',
          {'B13', 'B02', 'B11'} <= set(rules(rep, 'fix')), out[-500:])
    r, b = init_base(tmp, 'c7c', base_edit={SLICE: defer_slice})
    add_pack(r)
    commit(r, 'ST-02: pack')
    write_record(tmp, r, dict(spec0, deferred=[{'ac': 'AC-01.1', 'closes_with': 'ST-03'}]))
    write(r, f'docs/rooms/build/{ST}.build.json', json.dumps(dict(spec0, deferred=[{'ac': 'AC-01.1', 'closes_with': 'ST-03'}])))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('C7 a deferral of another story\'s criterion: B13 Fix', any(f['rule'] == 'B13' and f['grade'] == 'fix'
                                                                     and 'not a criterion of ST-02' in f['message']
                                                                     for f in rep['findings']), out[-400:])
    closes = slice_text + '\nAC-01.1 is written with ST-01 and marked "closes with ST-02".\n'
    rep = mutant('the closing story\'s reports must show the deferred criterion passing (C7)', 'B11', 'fix', {},
                 base_edit={SLICE: closes}, needle='closes with ST-02')
    check('C7 the closing obligation is listed', rep['closes_here'] == ['AC-01.1'])

    # B14: Playwright widths where release-gate reads them (metadata.viewportWidth)
    PW = 'app/playwright.config.ts'
    pw_text = open(os.path.join(EX, 'perfect', 'base', PW)).read()
    mutant('the laptop project declares no metadata.viewportWidth', 'B14', 'check', {},
           base_edit={PW: pw_text.replace(", metadata: { viewportWidth: 1280 }", '')}, needle='[360]')
    mutant('a width only in a comment does not count', 'B14', 'check', {},
           base_edit={PW: pw_text.replace("metadata: { viewportWidth: 360 }", "/* metadata: { viewportWidth: 360 } */")})
    mutant('no Playwright config committed', 'B14', 'check', {}, base_edit={PW: None}, needle='No Playwright config')

    # ── round 2 (R2): F7, F9, Fix 2, Fix 6, Fix 8, Check 1–4 ─────────────────
    # R2 Check1: a record typed with a tests list git does not give is a B10 Fix
    r, b, s = build_repo(tmp, 'r2c1', fixture='perfect', record=False)
    write_record(tmp, r, s)
    rec1 = json.load(open(os.path.join(r, f'docs/rooms/build/{ST}.build.json')))
    write(r, f'docs/rooms/build/{ST}.build.json', json.dumps(dict(rec1, tests=['app/tests/book.test.ts', 'app/tests/old.test.ts']), indent=1))
    commit(r, 'ST-02: build record')
    rc, rep, out = run(r)
    check('R2 Check1 B10 Fix: the record\'s tests are not the files the story\'s commits add or change',
          rc == 1 and any(f['rule'] == 'B10' and '"tests" is not the test files' in f['message'] for f in rep['findings']), out[-400:])

    # R2 F9: no --base on either tool; the base is always the merge-base
    p = sh([sys.executable, '-I', CHECK, os.path.join(r, PRD), ST, '--repo', r, '--base', 'HEAD~1'], ok=False)
    check('R2 F9 check_story.py has no --base: exit 2, never a typed base', p.returncode == 2
          and '--base' in p.stderr and 'Traceback' not in p.stderr, p.stderr[-200:])
    p = write_record(tmp, r, s, '--base', 'HEAD~1')
    check('R2 F9 write_record.py has no --base: exit 2', p.returncode == 2 and '--base' in p.stderr, p.stderr[-200:])
    q3 = '"' * 3
    check('R2 F9 the usage text of both tools no longer offers --base',
          '--base' not in open(CHECK).read().split(q3)[1] and '--base' not in open(WRITE).read().split(q3)[1])
    docs = ''.join(open(os.path.join(SKILL, f), encoding='utf-8').read() for f in ('SKILL.md', 'HOWTO.md', 'reference/review_rules.md'))
    check('R2 F9 SKILL.md, HOWTO and review_rules no longer offer --base', '--base' not in docs)

    # R2 F7: the run report waits for the merge and is named per story
    skill_md = open(os.path.join(SKILL, 'SKILL.md'), encoding='utf-8').read()
    step10 = skill_md.split('10. **Hand off**')[1].split('11. ')[0]
    step11 = skill_md.split('11. **After the merge**')[1].split('## ')[0] if '11. **After the merge**' in skill_md else ''
    check('R2 F7 SKILL.md: step 10 (before the merge) runs no run report; step 11 runs it after the merge, per story',
          'run_report.py' not in step10 and 'run_report.py' in step11 and '-ST-nn-build-story.md' in step11, step10[-200:])
    step11_flat = ' '.join(step11.split())
    check('R3b Check1 SKILL.md: step 11 commits the run report and metrics on main ("ST-nn: run report")',
          '`ST-nn: run report`' in step11_flat and 'metrics/run_metrics.json' in step11_flat and 'on `main`' in step11_flat
          and 'Commit' in step11_flat, step11[:300])
    howto_bs = open(os.path.join(SKILL, 'HOWTO.md'), encoding='utf-8').read()
    check('R3b Check1 HOWTO.md says the run report is committed on main', 'committed there alone (`ST-nn: run report`)' in howto_bs)
    rr_root = os.path.join(tmp, 'rr')
    os.makedirs(os.path.join(rr_root, '.claude', 'skills', '_shared'))
    os.makedirs(os.path.join(rr_root, 'metrics'))
    shutil.copy(os.path.join(SKILL, '..', '_shared', 'run_report.py'), os.path.join(rr_root, '.claude', 'skills', '_shared'))
    rr = os.path.join(rr_root, '.claude', 'skills', '_shared', 'run_report.py')
    rr_spec = {'app': 'rooms', 'skill': 'build-story', 'stage': '5 Build', 'title': 'ST-02 built', 'yours': ['Merge'],
               'not_done': ['Playwright not run'], 'metrics': {'minutes': 18}}
    for sid in ('ST-02', 'ST-03'):
        json.dump(dict(rr_spec, story=sid), open(os.path.join(tmp, 'rr.json'), 'w'))
        p = sh([sys.executable, '-I', rr, os.path.join(tmp, 'rr.json')], ok=False)
    rr_dir = os.path.join(rr_root, 'docs', 'rooms', 'run-reports')
    made = sorted(os.listdir(rr_dir)) if os.path.isdir(rr_dir) else []
    mp = os.path.join(rr_root, 'metrics', 'run_metrics.json')
    metrics = json.load(open(mp)) if os.path.exists(mp) else []
    check('R2 F7 run_report.py names the report per story (two stories on one day keep two reports)',
          len(made) == 2 and made[0].endswith('-ST-02-build-story.md') and made[1].endswith('-ST-03-build-story.md')
          and [m.get('story') for m in metrics] == ['ST-02', 'ST-03'], str(made) + p.stderr)
    json.dump(dict(rr_spec, story='story two'), open(os.path.join(tmp, 'rr.json'), 'w'))
    p = sh([sys.executable, '-I', rr, os.path.join(tmp, 'rr.json')], ok=False)
    check('R2 F7 run_report.py refuses a story that is not ST-nn', p.returncode != 0 and 'ST-nn' in p.stderr, p.stderr)
    r, b, s = build_repo(tmp, 'r2f7', fixture='perfect')
    write(r, f'docs/rooms/run-reports/2026-12-01-{ST}-build-story.md', '# Run report\n')
    commit(r, 'ST-02: run report')
    rc, rep, out = run(r)
    check('R2 F7 a run report committed on the story branch after the record is a B10 Fix: it waits for the merge',
          rc == 1 and any(f['rule'] == 'B10' and 'stale' in f['message'] for f in rep['findings']), out[-400:])

    # R2 Fix6: a test marked to fail is not proof
    for label, new in (('test.fails (Vitest)', "test.fails('AC-02.1 BF-01"), ('it.fails', "it.fails('AC-02.1 BF-01"),
                       ('it.failing (Jest)', "it.failing('AC-02.1 BF-01")):
        rep = mutant(f'R2 Fix6 {label} is not counted', 'B02', 'fix',
                     {'app/tests/book.test.ts': TESTS.replace("test('AC-02.1 BF-01", new)}, needle='AC-02.1 BF-01', also=('B11',))
        check(f'R2 Fix6 {label}: B11 Fix for AC-02.1 BF-01 although the report says passed, and a B02 Check says why',
              any(f['rule'] == 'B11' and f['where'] == 'AC-02.1 BF-01' for f in rep['findings'])
              and any(f['rule'] == 'B02' and f['grade'] == 'check' and 'expected to fail' in f['message'] for f in rep['findings']))
    mutant('R2 Fix6 Playwright test.fail() inside the body is not counted', 'B02', 'fix',
           {'app/tests/book.test.ts': TESTS.replace("test('AC-02.1 BF-01 a room is picked', async () => {",
                                                    "test('AC-02.1 BF-01 a room is picked', async () => {\n    test.fail()")},
           needle='AC-02.1 BF-01', also=('B11',))

    # R3b Check3: a conditional Playwright test.fail(cond, …) in a body is still expected to fail: its "passed" is no proof
    rep = mutant('R3b Check3 Playwright test.fail(cond, …) inside the body: its "passed" result is dropped', 'B11', 'fix',
                 {'app/tests/book.test.ts': TESTS.replace("test('AC-02.1 BF-01 a room is picked', async () => {",
                  "test('AC-02.1 BF-01 a room is picked', async ({ browserName }) => {\n    test.fail(browserName === 'webkit', 'known bug')")},
                 needle='AC-02.1 BF-01')
    check('R3b Check3 the same test keeps its B02 conditional Check',
          rep is not None and any(f['rule'] == 'B02' and f['grade'] == 'check' and 'condition' in f['message']
                                  and 'BF-01' in f['message'] for f in rep['findings']))
    rep = mutant('R3b Check3 control: test.skip(cond, …) in a body stays a B02 Check only, its pass is kept', 'B02', 'check',
                 {'app/tests/book.test.ts': TESTS.replace("test('AC-02.1 BF-01 a room is picked', async () => {",
                  "test('AC-02.1 BF-01 a room is picked', async ({ browserName }) => {\n    test.skip(browserName === 'webkit', 'flaky')")},
                 needle='BF-01')
    check('R3b Check3 control: no B11 Fix for test.skip(cond, …)', rep is not None and 'B11' not in rules(rep, 'fix'))

    # R3b Check4: git quotes non-ASCII paths unless core.quotePath=false; a quoted path never matched a path rule
    W4 = "export const save = (db) => db.from('bookings').insert({ room: '4A' })\n"
    mutant('R3b Check4 a direct write in a non-ASCII file name (app/src/caf\u00e9.ts)', 'B04', 'fix',
           {'app/src/caf\u00e9.ts': W4}, needle='"bookings"')
    mutant('R3b Check4 a write grant in a non-ASCII migration name', 'B05', 'fix',
           {'supabase/migrations/0003_r\u00e9servation.sql': 'grant insert on public.bookings to anon;\n'})
    mutant('R3b Check4 a non-ASCII file under .claude/ is guarded', 'B12', 'fix',
           {'.claude/skills/caf\u00e9.md': '# loosened rule\n'})

    # R2 Fix2: B04 reads every changed JS/TS/HTML file, and a test file other code imports
    W = "export const save = (db) => db.from('bookings').insert({ room: '4A' })\n"
    mutant('R2 Fix2 a direct write under lib/', 'B04', 'fix', {'lib/save.ts': W}, needle='"bookings"')
    mutant('R2 Fix2 a direct write in an HTML page', 'B04', 'fix',
           {'app/public/admin.html': "<script>const f = (db) => db.from('bookings').delete()</script>\n"}, needle='"bookings"')
    mutant('R2 Fix2 a helper under __tests__/ that app code imports', 'B04', 'fix',
           {'app/src/__tests__/helpers.ts': W, 'app/src/use.ts': "import { save } from './__tests__/helpers'\nexport const go = save\n"},
           needle='"bookings"')
    mutant('R2 Fix2 a *.spec.ts that app code imports (with a .js extension)', 'B04', 'fix',
           {'app/src/save.spec.ts': W, 'app/src/use.ts': "export { save } from './save.spec.js'\n"}, needle='"bookings"')
    rep = mutant('R2 Fix2 an attack test that tries a direct write and nothing imports', 'B10', 'check',
                 {'app/tests/rls.test.ts': "test('rls blocks a direct insert', async () => {\n  await db.from('bookings').insert({})\n})\n"})
    check('R2 Fix2 an unimported test file is not read by B04', 'B04' not in rules(rep, 'fix') + rules(rep, 'check'))

    # R2 Fix8: B12 guards CLAUDE.md, all of .claude/, .github/, .gitattributes
    for path in ('CLAUDE.md', 'app/CLAUDE.md', '.claude/settings.json', '.claude/agents/helper.md',
                 '.github/workflows/ci.yml', '.gitattributes', 'app/.gitattributes'):
        mutant(f'R2 Fix8 the story changes {path}', 'B12', 'fix', {path: 'changed\n'}, needle=path)

    # R2 Check2: a symbolic link out of the repository is exit 2 with a message, never a traceback
    for target in ('/etc/hosts', '../../../outside.ts'):
        r, b, s = build_repo(tmp, 'r2c2', fixture='perfect', record=False)
        os.symlink(target, os.path.join(r, 'app', 'src', 'outside.ts'))
        commit(r, 'ST-02: a link')
        p = sh([sys.executable, '-I', CHECK, os.path.join(r, PRD), ST, '--repo', r], ok=False)
        check(f'R2 Check2 check_story: a link to {target} exits 2 with "can\'t read", no traceback',
              p.returncode == 2 and 'can\'t read' in p.stderr and 'outside.ts' in p.stderr and 'Traceback' not in p.stderr,
              p.stderr[-300:])
        p = write_record(tmp, r, s)
        check(f'R2 Check2 write_record: a link to {target} exits 2 with "can\'t read", no traceback, nothing written',
              p.returncode == 2 and 'can\'t read' in p.stderr and 'Traceback' not in p.stderr
              and not os.path.exists(os.path.join(r, f'docs/rooms/build/{ST}.build.json')), p.stderr[-300:])
    r, b, s = build_repo(tmp, 'r2c2b', fixture='perfect', record=False)
    os.symlink('book.ts', os.path.join(r, 'app', 'src', 'alias.ts'))
    commit(r, 'ST-02: a link inside the tree')
    rc, rep, out = run(r)
    check('R2 Check2 a link that stays inside the tree is read as usual', rc == 0 and rules(rep, 'check') == ['B10'], out[-300:])

    # R2 Check3: B14 reads the config after D.strip_js_comments
    mutant('R2 Check3 a project commented out with // does not count', 'B14', 'check', {},
           base_edit={PW: pw_text.replace("    { name: 'phone-360'", "    // { name: 'phone-360'")}, needle='[1280]')
    rep = mutant('R2 Check3 a URL with // in a string does not hide the project after it', 'B10', 'check', {},
                 base_edit={PW: pw_text.replace("{ name: 'phone-360', use: {", "{ name: 'phone-360', use: { baseURL: 'http://localhost:5173',")})
    check('R2 Check3 no B14 when the 360 project follows a URL on its line', 'B14' not in rules(rep, 'check'))

    # R2 Check4: a key in a commit message is a B09 Fix and is never printed
    r, b, s = build_repo(tmp, 'r2c4', fixture='perfect', record=False)
    write(r, 'app/src/note.ts', '// note\n')
    commit(r, f'ST-02: wire the client\n\nused key {FAKE_KEY} while testing')
    rc, rep, out = run(r)
    check('R2 Check4 a key in a commit message body is a B09 Fix, masked',
          rc == 1 and rules(rep, 'fix') == ['B09'] and any('message' in f['where'] for f in rep['findings'] if f['rule'] == 'B09')
          and FAKE_KEY not in out, out[-400:])

    # ── the shared ADR-009 patterns (_shared/db_rules.py) ────────────────────
    D = load_db_rules()
    js_cases = [("db.from('trips') /* why */ .insert({})", 'trips', 'insert'),
                ("db?.from<Trip>('trips')?.update({})", 'trips', 'update'),
                ("db.from(`trips`)['upsert' as const]({})", 'trips', 'upsert'),
                ("db\n  .from('trips')\n  // note\n  .delete()", 'trips', 'delete')]
    for src, table, method in js_cases:
        got = D.direct_writes(src)
        check(f'db_rules  direct_writes {method}: {src.splitlines()[0][:34]}…',
              [(g['table'], g['method']) for g in got] == [(table, method)], str(got))
    check('db_rules  a string holding // is not a comment', D.direct_writes("db.from('http://x').insert({})")[0]['table'] == 'http://x')
    check('db_rules  reads and rpc calls are not writes',
          D.direct_writes("db.from('t').select('a'); db.rpc('book_room', {})") == [] and
          D.loose_write_calls("db.from('t').select('a'); db.rpc('x')") == [])
    check('db_rules  a stored builder is a loose call; a file with no .from( has none',
          D.loose_write_calls("const q = db.from('t')\nq.insert({})")[0]['line'] == 2 and D.loose_write_calls("m.delete(k)") == [])
    sql = ("/* a\n /* nested */ grant insert on t to anon; */ select '--not a comment';\n"
           "grant all on all tables in schema public to anon;\n")
    check('db_rules  SQL comments blanked (nested block, line comment), strings kept, line numbers kept',
          "'--not a comment'" in D.strip_sql_comments(sql) and 'grant insert' not in D.strip_sql_comments(sql)
          and D.write_grants(sql)[0]['line'] == 3, str(D.write_grants(sql)))
    check('db_rules  execute on a function, usage on a schema and select are not write grants',
          D.write_grants('grant execute on function public.f(int) to authenticated;\ngrant usage on schema public to anon;\n'
                         'grant select on public.t to anon;\n') == [])
    pol = D.policies('create policy a on t to anon using (true);\ncreate policy b on s.t for select using (true);\n')
    check('db_rules  a policy with no FOR is ALL; with no TO it is public',
          [(p['name'], p['table'], p['command'], p['roles']) for p in pol] ==
          [('a', 'public.t', 'all', ['anon']), ('b', 's.t', 'select', ['public'])], str(pol))
    check('db_rules  functions: any schema, lowercased, comments ignored',
          [(f['schema'], f['name']) for f in D.functions('-- create function x()\ncreate or replace function "API".Do_It(a int)')]
          == [('api', 'do_it')])
    check('db_rules  revoke covers a table; "all" covers insert, update and delete; all tables in schema covers every table',
          D.tables_without_revoke(['create table a (i int); revoke all on a from anon, authenticated;']) == [] and
          D.tables_without_revoke(['create table b (i int); revoke insert on all tables in schema public from anon, authenticated;'])
          [0]['missing'] == ['anon: update', 'anon: delete', 'authenticated: update', 'authenticated: delete'])

    # ── inputs that can't be read: exit 2, never a traceback ─────────────────
    r, b, _ = build_repo(tmp, 'exit2', fixture='perfect', record=False)
    p = sh([sys.executable, '-I', CHECK, os.path.join(r, PRD), 'ST-09', '--repo', r], ok=False)
    check('an unknown story exits 2', p.returncode == 2 and 'ST-09' in p.stderr and 'Traceback' not in p.stderr)
    p = sh([sys.executable, '-I', CHECK, os.path.join(r, PRD), ST, '--repo', r, '--head', 'nope'], ok=False)
    check('a head that is not a commit exits 2', p.returncode == 2 and 'nope' in p.stderr and 'Traceback' not in p.stderr)

    # ── the real travel PRD, read only: the tool reads it and reports, it never crashes ──
    real_root = os.path.abspath(os.path.join(SKILL, '..', '..', '..'))
    real_prd = os.path.join(real_root, 'docs', 'travel', '01-prd.md')
    if os.path.isfile(real_prd) and (os.path.isdir(os.path.join(real_root, '.git'))
                                     or os.path.isfile(os.path.join(real_root, '.git'))):
        # ST-08 waits outside the MVP 1 slice, so it stays unbuilt (ST-11, used here first, was built on 2026-11-30).
        p = sh([sys.executable, '-I', CHECK, real_prd, 'ST-08', '--repo', real_root, '--main', 'HEAD', '--json'], ok=False)
        rep = json.loads(p.stdout) if p.stdout.startswith('{') else {}
        check('real PRD, ST-08 (unbuilt, outside the slice): Needs work, every criterion missing a test, no crash',
              p.returncode == 1 and rep.get('trace', {}).get('criteria', '').startswith('0 of')
              and 'B02' in rules(rep, 'fix') and 'Traceback' not in p.stderr, p.stderr[-300:])

    # ── housekeeping ─────────────────────────────────────────────────────────
    check('no __pycache__ left in the skill or _shared',
          not any('__pycache__' in d for base_dir in (SKILL, os.path.join(SKILL, '..', '_shared')) for d, _, _ in os.walk(base_dir)))
    print('\n'.join(lines))
    shutil.rmtree(tmp, ignore_errors=True)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
