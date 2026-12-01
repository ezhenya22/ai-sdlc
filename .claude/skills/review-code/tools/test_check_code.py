#!/usr/bin/env python3
"""Self-test for review-code. Builds a throwaway git repo from examples/ (an invented room-booking app, demo data
only): base commit = the PRD, the slice, the prototype and the ADRs; head commit = the story. Then runs
check_code.py on it, once per case.

  python3 -I .claude/skills/review-code/tools/test_check_code.py

Standard library and git only. Leaves no __pycache__ and no file outside a temp folder.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import importlib.util, json, os, re, shutil, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SKILLS = os.path.dirname(SKILL)
EX = os.path.join(SKILL, 'examples')
TOOL = os.path.join(HERE, 'check_code.py')
TODAY = '2026-11-30'
REVIEWER = 'reviewer-session-0002'
KEY = 'sk-' + 'ant-' + 'api03-' + 'Z' * 40      # built here, never written into a fixture file
BUILD = 'docs/rooms/build'
REC = f'{BUILD}/ST-01.build.json'


def load(path, key):
    spec = importlib.util.spec_from_file_location(key, path)
    sys.modules[key] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


SP = load(os.path.join(SKILLS, '_shared', 'story_pack.py'), '_shared_story_pack')
CC = load(TOOL, '_review_code_check_code')
P = sys.modules['_shared_prd']
EXPECTED = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True, text=True).stdout


def overlay(src, dst):
    for root, _, files in os.walk(src):
        for f in files:
            s = os.path.join(root, f)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copyfile(s, d)


def put(repo, rel, text, mode='w'):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, encoding='utf-8') as f:
        f.write(text)


def edit_record(repo, **changes):
    p = os.path.join(repo, REC)
    rec = json.load(open(p, encoding='utf-8'))
    rec.update(changes)
    json.dump(rec, open(p, 'w', encoding='utf-8'), indent=1)


def edit_report(repo, change, rel=f'{BUILD}/ST-01/vitest.json'):
    p = os.path.join(repo, rel)
    r = json.load(open(p, encoding='utf-8'))
    change(r['testResults'][0]['assertionResults'])
    json.dump(r, open(p, 'w', encoding='utf-8'), indent=1)


def commit(repo, msg):
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', msg)


def make_repo(tmp, variant='perfect', name=None, edit=None, base_edit=None, extra_commits=None):
    """base = examples/perfect/base, head = perfect/head (+ broken/head for 'broken'); tags fixture-base and
    fixture-head. base_edit(repo) runs before the base commit; edit(repo) before the head commit;
    extra_commits(repo) after it (commits it makes are part of the range; fixture-head is moved to the last one)."""
    repo = os.path.join(tmp, name or variant)
    overlay(os.path.join(EX, 'perfect', 'base'), repo)
    if base_edit:
        base_edit(repo)
    git(repo, 'init', '-q', '-b', 'main')
    for k, v in (('user.email', 'fixture@example.invalid'), ('user.name', 'Fixture'), ('commit.gpgsign', 'false')):
        git(repo, 'config', k, v)
    commit(repo, 'base: rooms PRD, slice, prototype and ADRs')
    git(repo, 'tag', 'fixture-base')
    git(repo, 'checkout', '-q', '-b', 'story')          # main stays at base: merge-base(main, head) is the base
    overlay(os.path.join(EX, 'perfect', 'head'), repo)
    msg = open(os.path.join(EX, 'perfect', 'commit.txt'), encoding='utf-8').read().strip()
    if variant == 'broken':
        overlay(os.path.join(EX, 'broken', 'head'), repo)
        msg = open(os.path.join(EX, 'broken', 'commit.txt'), encoding='utf-8').read().strip()
        put(repo, 'app/src/book.ts', f'const KEY = "{KEY}"\n', 'a')
    prd = os.path.join(repo, 'docs', 'rooms', '01-prd.md')
    SP.write_pack(prd, 'ST-01', os.path.join(repo, 'docs', 'rooms', 'packs'))
    rec = json.load(open(os.path.join(repo, REC), encoding='utf-8'))
    if rec['prd_sha256'] == '@PRD_SHA256@':
        edit_record(repo, prd_sha256=P.parse_prd(prd)['sha256'])
    if edit:
        edit(repo)
    commit(repo, msg)
    git(repo, 'tag', 'fixture-head')
    if extra_commits:
        extra_commits(repo)
        git(repo, 'tag', '-f', 'fixture-head')
    return repo


def run(repo, *args, reviewer=REVIEWER, story='ST-01'):
    cmd = [sys.executable, '-I', TOOL, story, '--app', 'rooms', '--repo', repo, '--today', TODAY, *args]
    if reviewer:
        cmd += ['--reviewer-session', reviewer]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def record(repo, kind, story='ST-01'):
    p = os.path.join(repo, 'docs', 'rooms', 'reviews', 'code', f'{story}.{kind}.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def rules_of(rec, grade):
    return sorted({f['rule'] for f in rec['findings'] if f['grade'] == grade}) if rec else None


def where(rec, rule, grade=None):
    return {f['where'] for f in rec['findings'] if f['rule'] == rule and (grade is None or f['grade'] == grade)}


def main():
    tmp = tempfile.mkdtemp(prefix='review-code-')
    lines, failures = [], []

    def check(name, ok, detail=''):
        lines.append(f'{"PASS" if ok else "FAIL"}  {name}' + (f'  {detail}' if detail and not ok else ''))
        if not ok:
            failures.append(f'{name}: {detail}')

    def case(name, edit=None, base_edit=None, extra_commits=None, args=(), reviewer=REVIEWER, variant='perfect'):
        repo = make_repo(tmp, variant, name, edit, base_edit, extra_commits)
        rc, out, err = run(repo, *args, reviewer=reviewer)
        return repo, rc, record(repo, 'rules'), out + err

    def dump(rec):
        return json.dumps([(f['rule'], f['grade'], f['where']) for f in rec['findings']]) if rec else 'no record'

    try:
        # ── perfect: rule pass ───────────────────────────────────────────────
        good = make_repo(tmp, 'perfect')
        rc, out, err = run(good)
        rec = record(good, 'rules')
        want = EXPECTED['perfect']
        check('perfect  rule pass exits 0 and says "Rules pass", never Ready', rc == 0 and rec and rec['status'] == want['status'],
              out + err)
        check('perfect  no Fix, no Check, no Note', rec and rules_of(rec, 'Fix') == want['fix'] and rules_of(rec, 'Check') == want['check']
              and rules_of(rec, 'Note') == [], dump(rec))
        check('perfect  the trace reads N of N (3 of 3 criteria, 8 of 8 rows, passing, 1 commit cites ST-01)',
              rec and rec['trace']['ok'] and rec['trace']['criteria_passing'] == 3 and rec['trace']['rows_passing'] == 8
              and rec['trace']['commits_citing'] == 1, rec and rec['trace'])
        check('perfect  a rule run writes ST-01.rules.* and no review', record(good, 'review') is None
              and os.path.exists(os.path.join(good, 'docs/rooms/reviews/code/ST-01.rules.md')))
        check('perfect  the record carries schema, both sessions, base, head and the reports read',
              rec and rec['schema'] == 'review-code/1' and rec['reviewer']['session'] == REVIEWER
              and rec['author']['session'] == 'builder-session-0001' and len(rec['base']) == 40 and len(rec['head']) == 40
              and rec['reports'] == [f'{BUILD}/ST-01/vitest.json'] and set(rec['counts']) == {'fix', 'check', 'note'})
        # F10 the screens, beside the prototype, in the json and the md
        md = open(os.path.join(good, 'docs/rooms/reviews/code/ST-01.rules.md'), encoding='utf-8').read()
        check('F10  review.json lists each screen with prototype, adr, screenshot and width',
              rec and rec['screens'] == [{'screen': 'book', 'prototype': 'docs/rooms/prototype/index.html#book', 'adr': None,
                                          'screenshot': f'{BUILD}/ST-01/book-360.png', 'width': 720}], rec and rec['screens'])
        check('F10  the md shows the screenshot beside the prototype screen, by relative paths',
              '<img src="../../build/ST-01/book-360.png"' in md and '(../../prototype/index.html#book)' in md, md[-1500:])
        check('C7  the md carries the fixed "Not checked by the script" block', '## Not checked by the script' in md
              and 'refused by a request sent straight to the server' in md and rec['not_checked_by_the_script'])

        # ── stub and the judged pass ─────────────────────────────────────────
        rc, out, _ = run(good, '--stub')
        stub = json.loads(out) if rc == 0 else []
        check('stub  eight criteria J1–J8, each with verdict, quote, finding, suggested',
              [s['id'] for s in stub] == [f'J{i}' for i in range(1, 9)]
              and all({'verdict', 'quote', 'finding', 'suggested'} <= set(s) for s in stub), out[:300])
        jfile = os.path.join(EX, 'perfect', 'judgments.json')
        rc, out, err = run(good, '--judgments', jfile)
        rev = record(good, 'review')
        check('judged  the perfect judgments give Ready, exit 0', rc == 0 and rev and rev['status'] == 'Ready', out + err +
              json.dumps(rev and rev['judgments']))
        check('judged  8 of 8 answered, 0 rejected; passes rest on the head side of the diff, the pack or (J8) the record',
              rev and rev['judgments']['answered'] == 8 and rev['judgments']['total'] == 8 and rev['judgments']['rejected'] == []
              and len(rev['passed']) == 8 and all(p['file'].startswith('diff ') for p in rev['passed'] if p['id'] != 'J8')
              and [p['file'] for p in rev['passed'] if p['id'] == 'J8'] == [REC], rev and rev['passed'])
        check('judged  a first judged run has no since-last-run', rev and rev['since_last_run'] is None)
        rc, out, _ = run(good)
        check('judged  a rule run after a judged run leaves the review untouched', record(good, 'review') == rev)

        js = json.load(open(jfile, encoding='utf-8'))

        def judged(change, name, repo=good):
            j = [dict(x) for x in js]
            change(j)
            p = os.path.join(tmp, name + '.json')
            json.dump(j, open(p, 'w', encoding='utf-8'))
            rc, out, err = run(repo, '--judgments', p)
            return rc, record(repo, 'review'), out + err

        def fake(j):
            j[0]['quote'] = 'expect(r.persona).toBe("someone who is not in the diff")'
        rc, rv, out = judged(fake, 'fake')
        check('judged  an invented quote is rejected, its criterion stays unanswered, Needs work, exit 1',
              rc == 1 and rv['status'] == 'Needs work' and rv['judgments']['missing'] == ['J1']
              and any('quote not found' in r for r in rv['judgments']['rejected']), out)
        rc, rv, _ = judged(lambda j: j[1].update(quote='Pick a'), 'short')
        check('judged  a quote under 12 characters and 2 words is rejected',
              any('too short' in r for r in rv['judgments']['rejected']) and rv['status'] == 'Needs work')
        rc, rv, _ = judged(lambda j: j.append({'id': 'J9', 'verdict': 'pass', 'quote': 'on conflict (request_key) do nothing'}), 'unknown')
        check('judged  an unknown criterion is rejected', any('J9: not a review-code criterion' in r for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j[2].update(verdict='maybe'), 'verdict')
        check('judged  a verdict other than pass, check or fix is rejected', any('verdict must be' in r for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j[3].update(verdict='fix', finding='', suggested='x y'), 'nofinding')
        check('judged  a fix with no finding is rejected', any('needs `finding`' in r for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j[3].update(verdict='check', finding='A real concern here.', suggested=''), 'nosuggested')
        check('C2  a check with no `suggested` is rejected', any('needs `suggested`' in r for r in rv['judgments']['rejected']))

        def a_fix(j):
            j[4].update(verdict='fix', finding='An error from the server is shown raw, not as the pack\'s message.',
                        suggested='Map each server error to its RF row message.')
        rc, rv, _ = judged(a_fix, 'afix')
        check('judged  a judged fix makes Needs work, with its quote and where it was found',
              rc == 1 and rv['status'] == 'Needs work' and rv['counts']['fix'] == 1
              and rv['findings'][0]['rule'] == 'J5' and rv['findings'][0]['file'] == 'diff app/src/book.ts')
        check('judged  since last run counts new and resolved findings', rv['since_last_run'] == {'new': 1, 'resolved': 0},
              str(rv['since_last_run']))
        rc, rv, _ = judged(lambda j: None, 'again')
        check('judged  the fix gone on the next run is counted as resolved', rv['since_last_run'] == {'new': 0, 'resolved': 1}
              and rv['status'] == 'Ready')
        same = 'export async function bookSlot(db: SupabaseClient, room: string'
        rc, rv, _ = judged(lambda j: [x.update(quote=same) for x in j[:3]], 'same')
        check('judged  three passes on one quote leave an R03 Note (still Ready)', rv['status'] == 'Ready'
              and rules_of(rv, 'Note') == ['R03'])
        # C3 quote sources
        rc, rv, _ = judged(lambda j: j[0].update(quote='"status": "ready for review"'), 'recquote')
        check('C3  J1 may not quote the build record', any(r.startswith('J1: quote not found') for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j[0].update(quote='As a team lead, I want to book a free room'), 'packpass')
        check('New-8  a J1–J7 pass that quotes only the pack is rejected ("rests on the code … or answer check")',
              any('rests on the code' in r for r in rv['judgments']['rejected']) and rv['status'] == 'Needs work')
        rc, rv, _ = judged(lambda j: j[0].update(quote='As a team lead, I want to book a free room', verdict='check',
                                                 finding='The pack asks for this and the code is silent on it.', suggested='Add it.'), 'packcheck')
        check('New-8  a check may quote the pack', rv['judgments']['rejected'] == [] and rv['counts']['check'] == 1)
        rc, rv, _ = judged(lambda j: j[0].update(quote='=== app/src/book.ts'), 'marker')
        check('New-11  a quote of a diff marker line is not found', any(r.startswith('J1: quote not found') for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j.append(dict(j[0], verdict='fix', finding='x is wrong.', suggested='do y.')), 'dup')
        check('judged  a second judgment for the same criterion is rejected; the first stands',
              any('answered twice' in r for r in rv['judgments']['rejected']) and rv['counts']['fix'] == 0)
        p_obj = os.path.join(tmp, 'obj.json'); json.dump({'J1': js[0]}, open(p_obj, 'w'))
        rc, out, _ = run(good, '--judgments', p_obj); rv = record(good, 'review')
        check('judged  judgments given as an object, not a list, answer nothing', rc == 1 and rv['judgments']['answered'] == 0
              and any('JSON list' in r for r in rv['judgments']['rejected']))

        def removed_lines(repo):
            put(repo, 'app/src/old.ts', 'export const OLD_MESSAGE = "Please choose a room first"\n')
        old = make_repo(tmp, 'perfect', 'removed', base_edit=removed_lines,
                        edit=lambda r: os.remove(os.path.join(r, 'app/src/old.ts')))
        rc, rv, _ = judged(lambda j: j[1].update(quote='OLD_MESSAGE = "Please choose a room first"'), 'rmpass', old)
        check('C3  a pass may not rest on a removed line', any(r.startswith('J2: quote not found') for r in rv['judgments']['rejected']))
        rc, rv, _ = judged(lambda j: j[1].update(quote='OLD_MESSAGE = "Please choose a room first"', verdict='check',
                                                 finding='The old message text is gone; check nothing else used it.',
                                                 suggested='Search for OLD_MESSAGE.'), 'rmcheck', old)
        check('C3  a check may point at a removed line', rv['judgments']['rejected'] == [] and rv['counts']['check'] == 1,
              rv['judgments'])
        span = 'export const OLD_MESSAGE = "Please choose a room first" // ST-01: book a free room'
        rc, rv, _ = judged(lambda j: j[1].update(quote=span, verdict='check', finding='spans', suggested='x y'), 'rmspan', old)
        check('C3  a quote may not span a removed and an added line', any(r.startswith('J2: quote not found') for r in rv['judgments']['rejected']))

        # ── broken: exactly the expected rules fire ──────────────────────────
        bad = make_repo(tmp, 'broken')
        rc, out, err = run(bad, reviewer='same-session-0001')
        brec = record(bad, 'rules')
        want = EXPECTED['broken']
        check('broken  exit 1, Needs work', rc == 1 and brec and brec['status'] == 'Needs work', out + err)
        check(f'broken  exactly the expected Fix rules ({", ".join(want["fix"])})', rules_of(brec, 'Fix') == want['fix'],
              f'got {rules_of(brec, "Fix")}')
        check(f'broken  exactly the expected Check rules ({", ".join(want["check"])})', rules_of(brec, 'Check') == want['check'],
              f'got {rules_of(brec, "Check")}')
        check('broken  the trace is not N of N', brec and not brec['trace']['ok'])
        msgs = ' '.join(f['message'] for f in brec['findings']) if brec else ''
        check('broken  the same session as the author is a K04 Fix', 'never grades its own work' in msgs)
        check('broken  the direct table write and the guest grant are both K13 Fix',
              sum(f['rule'] == 'K13' and f['grade'] == 'Fix' for f in brec['findings']) == 2, dump(brec))
        check('broken  the planted key is reported without its value', 'Z' * 20 not in json.dumps(brec)
              and any(f['rule'] == 'K10' and 'anthropic-api-key' in f['message'] for f in brec['findings']))
        check('broken  AC-01.3 has no test, AC-01.2 RF-04 only a skipped one (K05)', {'AC-01.3', 'AC-01.2 RF-04'} <= where(brec, 'K05'))
        check('broken  a failed and a skipped-only criterion are K07; another story\'s failure is K08',
              {'AC-01.1', 'AC-01.2 RF-04'} <= where(brec, 'K07') and any('AC-02.1' in w for w in where(brec, 'K08')))
        check('broken  a screen not in the prototype with an ADR that does not exist is K11; the 500 px PNG a K12 Fix',
              'screen calendar' in where(brec, 'K11') and 'screen slot-taken' in where(brec, 'K12', 'Fix'))
        check('broken  functions: cancel_slot made but not listed, book_slot listed but not made; migrations match (K15)',
              where(brec, 'K15') == {'cancel_slot', 'book_slot'}, where(brec, 'K15'))
        check('broken  a table created without row level security (K21 Check) and without the revoke (K21 Fix)',
              where(brec, 'K21', 'Check') == {'bookings'} and where(brec, 'K21', 'Fix') == {'bookings'}, dump(brec))
        check('broken  a report result with no test at head (K22)', any('ghost' in w for w in where(brec, 'K22')))

        # ── one rule at a time ───────────────────────────────────────────────
        rc, _, _ = run(good, reviewer=None)
        check('K04  no reviewer session given: Fix', rc == 1 and 'K04' in rules_of(record(good, 'rules'), 'Fix'))
        rc, _, _ = run(good, reviewer='builder-session-0001')
        check('K04  the reviewer is the author\'s session: Fix', rc == 1 and rules_of(record(good, 'rules'), 'Fix') == ['K04'])
        rc, _, _ = run(good, reviewer='  Builder-Session-0001 ')
        check('C1  the author\'s id in other case and with spaces is still the author', rc == 1
              and rules_of(record(good, 'rules'), 'Fix') == ['K04'])
        rc, _, _ = run(good, reviewer='me')
        check('C1  a reviewer id that is not a session id shape is a K04 Fix', rc == 1
              and 'not a session id' in ' '.join(f['message'] for f in record(good, 'rules')['findings']))

        def no_report(repo):
            edit_record(repo, reports=[])
            os.remove(os.path.join(repo, BUILD, 'ST-01', 'vitest.json'))
        _, rc, r, out = case('noreport', no_report)
        check('K06  no test report at all: Fix, and nothing passes on the builder\'s word', rc == 1 and rules_of(r, 'Fix') == ['K06'],
              dump(r))

        broken_report = os.path.join(EX, 'broken', 'head', BUILD, 'ST-01', 'vitest.json')
        rc, _, _ = run(good, '--reports', broken_report)
        check('--reports  an extra report is read too; its failures count', rc == 1
              and {'K07', 'K08'} <= set(rules_of(record(good, 'rules'), 'Fix')))

        def hidden_default(repo):       # F7: the record lists only a passing copy; the default report fails
            shutil.copyfile(os.path.join(repo, BUILD, 'ST-01', 'vitest.json'), os.path.join(repo, BUILD, 'ST-01', 'extra.json'))
            shutil.copyfile(broken_report, os.path.join(repo, BUILD, 'ST-01', 'vitest.json'))
            edit_record(repo, reports=[f'{BUILD}/ST-01/extra.json'])
        _, rc, r, out = case('hidden', hidden_default)
        check('F7  a short report list in the record does not hide a failing default report',
              rc == 1 and {'K07', 'K08'} <= set(rules_of(r, 'Fix')) and len(r['reports']) == 2, dump(r))

        _, rc, r, _ = case('empty', lambda repo: edit_record(repo, head='fixture-base'))
        check('K17  base and head the same commit: nothing to review, Fix', rc == 1 and 'K17' in rules_of(r, 'Fix'))

        def stale(repo):
            put(repo, 'docs/rooms/01-prd.md', '\nA line added after the pack was built.\n', 'a')
        _, rc, r, _ = case('stale', stale)
        check('K03/F5  the range edits the PRD: two K03 (stale pack, old sha256) and a K19 Fix', rc == 1
              and rules_of(r, 'Fix') == ['K03', 'K19'] and len(where(r, 'K03')) == 2, dump(r))

        def other_pack(repo):            # F4: ST-02's fresh pack sits at ST-01's path
            SP.write_pack(os.path.join(repo, 'docs/rooms/01-prd.md'), 'ST-02', os.path.join(repo, 'docs/rooms/packs'))
            os.replace(os.path.join(repo, 'docs/rooms/packs/ST-02.pack.json'), os.path.join(repo, 'docs/rooms/packs/ST-01.pack.json'))
            os.replace(os.path.join(repo, 'docs/rooms/packs/ST-02.pack.md'), os.path.join(repo, 'docs/rooms/packs/ST-01.pack.md'))
        _, rc, r, _ = case('otherpack', other_pack)
        check('F4  another story\'s fresh pack at this story\'s path is a K03 Fix', rc == 1 and rules_of(r, 'Fix') == ['K03']
              and any('pack of ST-02' in f['message'] for f in r['findings']), dump(r))
        _, rc, r, _ = case('packpath', lambda repo: edit_record(repo, pack='docs/rooms/packs/ST-02.pack.json'))
        check('F4  a record naming another pack path is a K03 Fix', rc == 1 and rules_of(r, 'Fix') == ['K03'], dump(r))

        def proto_edit(repo):
            put(repo, 'docs/rooms/prototype/index.html', '<!-- touched by the story -->\n', 'a')
        _, rc, r, _ = case('protoedit', proto_edit)
        check('F5/F11  the range edits the prototype: K19 Fix, and the screen\'s page no longer counts (K11)',
              rc == 1 and rules_of(r, 'Fix') == ['K11', 'K19'], dump(r))

        _, rc, r, _ = case('protocode', lambda repo: edit_record(repo, screens=[{
            'screen': 'book', 'prototype': 'app/src/book.ts#book', 'adr': None, 'screenshot': f'{BUILD}/ST-01/book-360.png'}]))
        check('F11  a "prototype" outside docs/<app>/prototype/ does not count (K11)', rc == 1 and rules_of(r, 'Fix') == ['K11'], dump(r))

        def adr_screen(screen, adr):
            return lambda repo: edit_record(repo, screens=[{'screen': screen, 'prototype': None, 'adr': adr,
                                                            'screenshot': f'{BUILD}/ST-01/book-360.png'}])
        _, rc, r, _ = case('adrok', adr_screen('week-view', 'ADR-002'))
        check('C4  an approved ADR from before the range that names the screen covers it', rc == 0 and r['status'] == 'Rules pass', dump(r))
        _, rc, r, _ = case('adrother', adr_screen('week-view', 'ADR-001'))
        check('C4  an ADR that does not name the screen does not cover it (K11)', rc == 1 and 'does not name the screen' in
              ' '.join(f['message'] for f in r['findings']), dump(r))

        def proposed(repo):
            p = os.path.join(repo, 'docs/rooms/adr/ADR-002-week-view.md')
            put(repo, 'docs/rooms/adr/ADR-002-week-view.md', open(p, encoding='utf-8').read().replace('status: approved', 'status: proposed'))
        _, rc, r, _ = case('adrproposed', adr_screen('week-view', 'ADR-002'), base_edit=proposed)
        check('C4  a proposed ADR does not cover a screen (K11)', rc == 1 and '"proposed"' in ' '.join(f['message'] for f in r['findings']))

        def adr_in_range(repo):
            adr_screen('month-view', 'ADR-003')(repo)
            put(repo, 'docs/rooms/adr/ADR-003-month-view.md', '---\nstatus: approved\n---\n# ADR-003\nThe screen month-view.\n')
        _, rc, r, _ = case('adrnew', adr_in_range)
        check('C4  an ADR added in the story\'s own range does not cover a screen (K11, K19): ADRs are read at base', rc == 1
              and rules_of(r, 'Fix') == ['K11', 'K19'] and 'not an ADR in docs/rooms/adr at base' in ' '.join(f['message'] for f in r['findings']),
              dump(r))

        def not_png(repo):
            put(repo, f'{BUILD}/ST-01/book-360.png', 'not an image')
        _, rc, r, _ = case('notpng', not_png)
        check('F9  a screenshot that is not a PNG is a K12 Fix, so Ready is out of reach', rc == 1 and rules_of(r, 'Fix') == ['K12'], dump(r))

        def key_added_then_removed(repo):
            put(repo, 'app/src/config.ts', f'export const K = "{KEY}"\n')
            commit(repo, 'ST-01: config')
            put(repo, 'app/src/config.ts', 'export const K = process.env.KEY\n')
            commit(repo, 'ST-01: read the key from the environment')
        _, rc, r, _ = case('addremove', extra_commits=key_added_then_removed)
        check('F1  a key added by one commit and removed by a later one is still a K10 Fix', rc == 1
              and rules_of(r, 'Fix') == ['K10'] and 'stays in history' in ' '.join(f['message'] for f in r['findings']), dump(r))

        def key_in_base(repo):
            put(repo, 'app/src/legacy.ts', f'export const K = "{KEY}"\n')
        _, rc, r, _ = case('deletedkey', edit=lambda repo: os.remove(os.path.join(repo, 'app/src/legacy.ts')), base_edit=key_in_base)
        check('N4  a key only on a line the story deletes is not charged to the story', rc == 0 and rules_of(r, 'Fix') == [], dump(r))

        def no_diff_attr(repo):
            put(repo, '.gitattributes', '*.ts -diff\n*.sql -diff\n')
            put(repo, 'app/src/book.ts', "export const w = async (db: any) => db.from('bookings').insert({})\n", 'a')
        _, rc, r, _ = case('gitattr', no_diff_attr)
        check('F2  `*.ts -diff` in .gitattributes: K18 Fix (and K19: B12 guards it), and the direct write is still found (K13)',
              rc == 1 and rules_of(r, 'Fix') == ['K13', 'K18', 'K19'], dump(r))

        def noprefix(repo):
            git(repo, 'config', 'diff.noprefix', 'true')
        _, rc, r, _ = case('noprefix', noprefix)
        check('F2/N7  diff.noprefix in git config changes nothing', rc == 0 and r['status'] == 'Rules pass', dump(r))

        def grants(repo):
            put(repo, 'supabase/migrations/001_book_slot.sql',
                '\ngrant all privileges on bookings to anon;\n'
                'alter default privileges in schema public grant all on tables to authenticated;\n'
                'create table notes (id bigint primary key);\n', 'a')
        _, rc, r, _ = case('grants', grants)
        check('F3  `grant all privileges … to anon` and `alter default privileges … grant all` are K13; a table with no RLS '
              'is a K21 Check and with no revoke a K21 Fix',
              rc == 1 and sum(f['rule'] == 'K13' and f['grade'] == 'Fix' for f in r['findings']) == 2
              and where(r, 'K21', 'Check') == {'notes'} and where(r, 'K21', 'Fix') == {'notes'}
              and any('default privileges' in f['message'] for f in r['findings']), dump(r))

        def stricter(repo):              # what db_rules sees that the old patterns did not
            put(repo, 'supabase/migrations/001_book_slot.sql',
                '\ngrant service_role to anon;\n'
                'create policy anyone_writes on bookings to authenticated using (true);\n'
                '/* outer /* inner */ grant insert on bookings to anon; */\n', 'a')
        _, rc, r, _ = case('stricter', stricter)
        msgs = ' '.join(f['message'] for f in r['findings'])
        check('db_rules  a role-membership grant and a policy with no FOR clause (FOR ALL) are K13 Fix; a grant inside a nested '
              'comment is not', rc == 1 and sum(f['rule'] == 'K13' for f in r['findings']) == 2 and 'role membership' in msgs
              and 'FOR ALL' in msgs and 'INSERT grant' not in msgs, dump(r))

        def loose(repo):
            put(repo, 'app/src/book.ts', "export const q = (db: any) => { const t = db.from('bookings'); return t.insert({}) }\n", 'a')
        _, rc, r, _ = case('loose', loose)
        check('db_rules  a write through a stored query builder is a K13 Check', rc == 0 and where(r, 'K13', 'Check')
              and rules_of(r, 'Fix') == [], dump(r))

        def merged(repo):
            git(repo, 'checkout', '-q', '-b', 'side', 'fixture-base')
            put(repo, 'app/src/side.ts', f'export const K = "{KEY}"\n')
            commit(repo, 'ST-01: side work')
            git(repo, 'checkout', '-q', 'story')
            git(repo, 'merge', '-q', '--no-ff', '-m', 'ST-01: merge side', 'side')
        _, rc, r, _ = case('merge', extra_commits=merged)
        check('K26  a merge commit in the range is a Fix', rc == 1 and 'K26' in rules_of(r, 'Fix'), dump(r))

        def typed_from(repo):
            put(repo, 'app/src/book.ts', "export const a = (db: any) => db.from<Row>('bookings').update({})\n"
                "export const b = (db: any) => db.from('bookings' as const).delete()\n", 'a')
        _, rc, r, _ = case('typedfrom', typed_from)
        check('C6  `.from<Row>(…)` and `\'t\' as const` writes are K13', rc == 1
              and sum(f['rule'] == 'K13' for f in r['findings']) == 2, dump(r))

        _, rc, r, _ = case('dirty', extra_commits=lambda repo: put(repo, 'app/src/book.ts', '// edited after the commit\n', 'a'))
        check('F6  a changed file outside the hand-over folders: K20 Fix', rc == 1 and rules_of(r, 'Fix') == ['K20'], dump(r))

        def later_commit(repo):
            put(repo, 'app/src/later.ts', 'export const later = 1\n')
            commit(repo, 'ST-01: later')
        repo = make_repo(tmp, 'perfect', 'nothead')
        later_commit(repo)
        rc, _, _ = run(repo)
        check('F6  the checked-out commit is not the record\'s head: K20 Fix', rc == 1 and rules_of(record(repo, 'rules'), 'Fix') == ['K20'])

        def handover_after(repo):
            put(repo, f'{BUILD}/ST-01/notes.txt', 'hand-over note\n')
        repo = make_repo(tmp, 'perfect', 'handover')
        handover_after(repo)
        commit(repo, 'ST-01: hand-over files')
        put(repo, f'{BUILD}/ST-01/untracked.json', '{}')
        rc, _, _ = run(repo)
        check('F6  hand-over files committed after head, or untracked under build/, are allowed', rc == 0, dump(record(repo, 'rules')))

        def ghost(repo):
            edit_report(repo, lambda a: a.append({'title': 'AC-01.2 RF-01 a test nobody wrote', 'ancestorTitles': [],
                                                  'status': 'passed'}))
        _, rc, r, _ = case('ghost', ghost)
        check('C5  a report result with no matching test at head is a K22 Check', rc == 0 and rules_of(r, 'Check') == ['K22'], dump(r))

        def pm_row(repo):
            p = os.path.join(repo, 'docs/rooms/01-prd.md')
            t = open(p, encoding='utf-8').read().replace('**Then** it is refused.', '**Then** it is refused (PM-01).')
            put(repo, 'docs/rooms/01-prd.md', t)
        _, rc, r, _ = case('pmrow', base_edit=pm_row)
        check('C7  a "Who may do what" row the criteria cite with no test under app/tests/security: K23 Check',
              'K23' in rules_of(r, 'Check') and where(r, 'K23') == {'PM-01'}, dump(r))

        def ui_no_screen(repo):
            put(repo, 'app/src/Week.tsx', 'export const Week = () => null\n')
            edit_record(repo, screens=[])
        _, rc, r, _ = case('uinoscreen', ui_no_screen)
        check('N1  screen code added with no screen in the record: K24 Check', where(r, 'K24') == {'app/src/Week.tsx'}, dump(r))

        def migration_unlisted(repo):
            put(repo, 'supabase/migrations/002_more.sql', 'create or replace function more_slots() returns void language sql as $$ select 1 $$;\n')
        _, rc, r, _ = case('migunlisted', migration_unlisted)
        check('N1  a migration and a function the record does not list: K15 Checks',
              where(r, 'K15') == {'supabase/migrations/002_more.sql', 'more_slots'}, dump(r))

        def two_rows(repo):
            put(repo, 'app/tests/extra.test.ts', "import { test } from 'vitest'\ntest('AC-01.2 RF-01 RF-02 two rows at once', () => {})\n")
            edit_report(repo, lambda a: a.append({'title': 'AC-01.2 RF-01 RF-02 two rows at once', 'ancestorTitles': [], 'status': 'passed'}))
        _, rc, r, _ = case('tworows', two_rows)
        check('N1  one test that proves several rows is a K16 Note', rules_of(r, 'Note') == ['K16'], dump(r))

        def other_story_tests(repo):      # N2: a test of another story with an unknown row and a misplaced id
            put(repo, 'app/tests/other.test.ts', "import { test } from 'vitest'\n"
                "test('AC-02.1 ZZ-09 not a row', () => {})\ntest('refused: see AC-01.10', () => {})\n")
        _, rc, r, _ = case('otherstory', other_story_tests)
        check('N2  another story\'s bad test names are not charged to this story; AC-01.10 is not AC-01.1',
              rc == 0 and rules_of(r, 'Fix') == [] and rules_of(r, 'Check') == [], dump(r))

        # R3b Check5: a Vitest test.fails twin that "passed" can't stand in for a real test that was skipped
        def inverted_twin(repo):
            put(repo, 'app/tests/twin.test.ts', "import { describe, test } from 'vitest'\n"
                "describe('ST-01 book a free room', () => {\n"
                "  test.fails('AC-01.3 NL-02 a booking longer than the limit is refused (known bug)', () => { throw 1 })\n})\n")
            def change(a):
                real = next(x for x in a if x['title'].startswith('AC-01.3'))
                twin = json.loads(json.dumps(real))
                twin['title'] = 'AC-01.3 NL-02 a booking longer than the limit is refused (known bug)'
                twin['fullName'] = 'ST-01 book a free room ' + twin['title']
                real['status'] = 'skipped'
                a.append(twin)
            edit_report(repo, change)
        _, rc, r, _ = case('invtwin', inverted_twin)
        check('R3b Check5  a test.fails twin that passed is not counted: AC-01.3 is skipped only (K07 Fix), K06 Check names it',
              rc == 1 and 'AC-01.3' in where(r, 'K07', 'Fix') and 'K06' in rules_of(r, 'Check'), dump(r))

        # ── deferral to a later story, only as the slice says ───────────────
        def defer_ok(repo):
            edit_record(repo, deferred=[{'ac': 'AC-01.3', 'closes_with': 'ST-02'}])
            edit_report(repo, lambda a: [x.update(status='failed') for x in a if x['title'].startswith('AC-01.3')])
        _, rc, r, _ = case('deferok', defer_ok)
        check('deferral  a slice-named deferral: the failing AC-01.3 is a K07 Check "closes with ST-02", no Fix',
              rc == 0 and rules_of(r, 'Fix') == [] and where(r, 'K07', 'Check') == {'AC-01.3', 'AC-01.3 NL-02'}
              and r['trace']['ok'] and r['trace']['deferred'] == [{'ac': 'AC-01.3', 'closes_with': 'ST-02'}]
              and 'closes with ST-02' in ' '.join(f['message'] for f in r['findings']), dump(r))

        def defer_no_test(repo):
            defer_ok(repo)
            t = os.path.join(repo, 'app/tests/book.test.ts')
            put(repo, 'app/tests/book.test.ts', re.sub(r"  test\('AC-01\.3[^\n]*\n(?:[^\n]*\n){3}", '', open(t, encoding='utf-8').read()))
        _, rc, r, _ = case('defernotest', defer_no_test)
        check('deferral  the deferred criterion\'s test must still exist at head (K05 Fix)', rc == 1 and 'AC-01.3' in where(r, 'K05'), dump(r))

        # Calibration 2026-11-30 (ST-04's AC-04.3): the slice says the deferred criterion's test is written now and
        # passes when the closing story merges, so it is skipped until then. build-story accepts that; review-code must too.
        def defer_skipped(repo):
            defer_ok(repo)
            t = os.path.join(repo, 'app/tests/book.test.ts')
            put(repo, 'app/tests/book.test.ts', open(t, encoding='utf-8').read().replace("test('AC-01.3", "test.skip('AC-01.3"))
            edit_report(repo, lambda a: [x.update(status='skipped') for x in a if x['title'].startswith('AC-01.3')])
        _, rc, r, _ = case('deferskip', defer_skipped)
        check('Cal-1  a slice-deferred criterion whose test is written and skipped: no K05 Fix, K07 Check, K16 Note, no Fix',
              rc == 0 and rules_of(r, 'Fix') == [] and 'AC-01.3' in where(r, 'K07', 'Check')
              and 'K16' in rules_of(r, 'Note') and 'K16' not in rules_of(r, 'Check'), dump(r))

        def skipped_not_deferred(repo):
            t = os.path.join(repo, 'app/tests/book.test.ts')
            put(repo, 'app/tests/book.test.ts', open(t, encoding='utf-8').read().replace("test('AC-01.3", "test.skip('AC-01.3"))
            edit_report(repo, lambda a: [x.update(status='skipped') for x in a if x['title'].startswith('AC-01.3')])
        _, rc, r, _ = case('skipnodefer', skipped_not_deferred)
        check('Cal-1  a skipped test of a criterion the slice does NOT defer is still a K05 Fix and a K16 Check',
              rc == 1 and 'AC-01.3' in where(r, 'K05') and 'K16' in rules_of(r, 'Check') and 'K16' not in rules_of(r, 'Note'), dump(r))

        _, rc, r, _ = case('deferbad', lambda repo: edit_record(repo, deferred=[{'ac': 'AC-01.2', 'closes_with': 'ST-02'}]))
        check('deferral  a deferral the slice does not name is a K25 Fix', rc == 1 and rules_of(r, 'Fix') == ['K25'], dump(r))
        _, rc, r, _ = case('deferwrong', lambda repo: edit_record(repo, deferred=[{'ac': 'AC-01.3', 'closes_with': 'ST-09'}]))
        check('deferral  the right criterion deferred to the wrong story is a K25 Fix', rc == 1 and rules_of(r, 'Fix') == ['K25'], dump(r))

        def closing_slice(repo):         # the slice (at base) builds ST-02 first and says AC-02.1 closes with ST-01
            p = os.path.join(repo, 'docs/rooms/03-mvp-slice.md')
            t = open(p, encoding='utf-8').read().replace('| 1 | ST-01 | Book a free room | — |\n| 2 | ST-02 | Keep my booking | ST-01 |',
                                                        '| 1 | ST-02 | Keep my booking | — |\n| 2 | ST-01 | Book a free room | ST-02 |')
            put(repo, 'docs/rooms/03-mvp-slice.md', t + '\nAC-02.1 is written with ST-02 and closes with ST-01.\n')

        def closing(passes):
            def edit(repo):
                if passes:
                    put(repo, 'app/tests/keep.test.ts', "import { test } from 'vitest'\ntest('AC-02.1 another lead is refused', () => {})\n")
                    edit_report(repo, lambda a: a.append({'title': 'AC-02.1 another lead is refused', 'ancestorTitles': [], 'status': 'passed'}))
            return edit
        _, rc, r, _ = case('closingfail', closing(False), base_edit=closing_slice)
        check('New-5  the slice at base says AC-02.1 closes with ST-01: it must pass in ST-01\'s reports (K07 Fix)',
              rc == 1 and where(r, 'K07', 'Fix') == {'AC-02.1'} and r['trace']['closes_here'] == ['AC-02.1'], dump(r))
        _, rc, r, _ = case('closingok', closing(True), base_edit=closing_slice)
        check('New-5  … and passes the review when it does', rc == 0 and rules_of(r, 'Fix') == [], dump(r))
        def defer_earlier(repo):
            defer_ok(repo)
        _, rc, r, _ = case('defearlier', defer_earlier, base_edit=closing_slice)
        check('New-4  a deferral to a story that comes earlier in the build order is a K25 Fix', rc == 1
              and 'K25' in rules_of(r, 'Fix') and 'does not come after' in ' '.join(f['message'] for f in r['findings']), dump(r))

        def self_slice(repo):
            put(repo, 'docs/rooms/03-mvp-slice.md', '\nAC-01.2 is shown in ST-01 and closes with ST-01.\n', 'a')
        _, rc, r, _ = case('selfdefer', lambda repo: edit_record(repo, deferred=[{'ac': 'AC-01.2', 'closes_with': 'ST-01'}]),
                           base_edit=self_slice)
        check('New-4  a story deferring its own criterion to itself is a K25 Fix, even when the slice says so', rc == 1
              and rules_of(r, 'Fix') == ['K25'] and 'itself' in ' '.join(f['message'] for f in r['findings']), dump(r))

        def slice_edit(repo):
            put(repo, 'docs/rooms/03-mvp-slice.md', '\nAC-01.1 closes with ST-02.\n', 'a')
            edit_record(repo, deferred=[{'ac': 'AC-01.1', 'closes_with': 'ST-02'}])
        _, rc, r, _ = case('sliceedit', slice_edit)
        check('New-3  the story edits the slice to name its own deferral: K19, and the slice is read at base (K25)',
              rc == 1 and {'K19', 'K25'} <= set(rules_of(r, 'Fix')), dump(r))

        # ── base, snapshots, paths and links ────────────────────────────────
        _, rc, r, _ = case('basemoved', lambda repo: edit_record(repo, base='fixture-head'))
        check('New-1  a record base that is not merge-base(main, head) is a K27 Fix', rc == 1 and rules_of(r, 'Fix') == ['K27'], dump(r))
        repo = make_repo(tmp, 'perfect', 'mainflag')
        git(repo, 'branch', '-f', 'trunk', 'fixture-base')
        git(repo, 'branch', '-f', 'main', 'fixture-head')
        rc, _, err = run(repo, '--main', 'trunk')
        check('New-1  --main names the branch the base is measured from', rc == 0, err + dump(record(repo, 'rules')))

        def ignored_test(repo):
            put(repo, 'app/tests/book.test.ts', re.sub(r"  test\('AC-01\.3[^\n]*\n(?:[^\n]*\n){3}", '',
                                                       open(os.path.join(repo, 'app/tests/book.test.ts'), encoding='utf-8').read()))
            put(repo, '.gitignore', 'app/tests/ghost.test.ts\n')
        repo = make_repo(tmp, 'perfect', 'ignored', ignored_test)
        put(repo, 'app/tests/ghost.test.ts', "import { test } from 'vitest'\ntest('AC-01.3 NL-02 refused', () => {})\n")
        rc, _, _ = run(repo)
        r = record(repo, 'rules')
        check('New-2  a git-ignored test in the working tree is not read (K05) and is flagged (K20)', rc == 1
              and 'AC-01.3' in where(r, 'K05') and 'K20' in rules_of(r, 'Fix'), dump(r))

        def build_test(repo):
            rec = json.load(open(os.path.join(repo, REC), encoding='utf-8'))
            rec['tests'].append({'file': f'{BUILD}/ST-01/ghost.test.ts'})
            json.dump(rec, open(os.path.join(repo, REC), 'w', encoding='utf-8'), indent=1)
        _, rc, r, _ = case('buildtest', build_test)
        check('New-2  a record test file under docs/<app>/build/ is a K01 Fix', rc == 1 and rules_of(r, 'Fix') == ['K01'], dump(r))

        def symlink(repo):
            os.symlink('../../docs/rooms/build/ST-01/ghost.test.ts', os.path.join(repo, 'app/tests/ghost.test.ts'))
            os.symlink('../../../../outside.ts', os.path.join(repo, 'app/src/outside.ts'))
        _, rc, r, _ = case('symlink', symlink)
        check('New-2  symlinks into build/ and out of the repository are K28 Fix', rc == 1
              and where(r, 'K28') == {'app/tests/ghost.test.ts', 'app/src/outside.ts'}, dump(r))

        def symlink_in_tree(repo):        # only an in-tree link to an untracked hand-over file (safe extraction keeps it)
            put(repo, 'app/tests/book.test.ts', re.sub(r"  test\('AC-01\.3[^\n]*\n(?:[^\n]*\n){3}", '',
                                                       open(os.path.join(repo, 'app/tests/book.test.ts'), encoding='utf-8').read()))
            os.symlink('../../docs/rooms/build/ST-01/ghost.test.ts', os.path.join(repo, 'app/tests/ghost.test.ts'))
        repo = make_repo(tmp, 'perfect', 'symlink2', symlink_in_tree)
        put(repo, f'{BUILD}/ST-01/ghost.test.ts', "import { test } from 'vitest'\ntest('AC-01.3 NL-02 refused', () => {})\n")
        rc, _, err = run(repo)
        r = record(repo, 'rules')
        check('New-2  a link to an untracked hand-over test is not read through (K05) and is a K28 Fix, not a crash',
              rc == 1 and r and 'AC-01.3' in where(r, 'K05') and where(r, 'K28') == {'app/tests/ghost.test.ts'}, err + dump(r))

        slice_real = os.path.join(os.path.dirname(SKILLS), '..', 'docs', 'travel', '03-mvp-slice.md')
        if os.path.isfile(slice_real):
            named = CC.CS.deferrals_in_slice(open(slice_real, encoding='utf-8').read())
            check('New-4  the real slice: the shared sentence parser finds exactly AC-04.3 closes with ST-03',
                  named == {('AC-04.3', 'ST-03')}, str(named))

        def quoted(repo):
            put(repo, 'docs/rooms/prototype/calendrier-é.html', '<div id="calendar">made by the story</div>\n')
            put(repo, 'docs/rooms/prototype/x b/cal.html', '<div id="month">made by the story</div>\n')
            put(repo, 'docs/rooms/Prototype/week.html', '<div id="week">made by the story</div>\n')
        _, rc, r, _ = case('quoted', quoted)
        check('New-6  paths with é, a space or another letter case are read whole and are approved inputs (K19)',
              len(where(r, 'K19')) == 3 and {'docs/rooms/prototype/calendrier-é.html', 'docs/rooms/prototype/x b/cal.html'} <= where(r, 'K19')
              and all(w.casefold().startswith('docs/rooms/prototype/') for w in where(r, 'K19')), dump(r))
        # (on a case-insensitive disk `Prototype/` lands in `prototype/`; the case-blind match itself is tested below)
        check('New-6  an approved-input path in another letter case is still an approved input',
              CC.approved_input('docs/rooms', 'docs/rooms/Prototype/week.html') and CC.approved_input('docs/rooms', 'docs/rooms/03-MVP-slice.md')
              and CC.approved_input('docs/rooms', 'program/plan.yaml') and CC.approved_input('docs/rooms', 'docs/rooms/gates/G4.md')
              and not CC.approved_input('docs/rooms', 'docs/rooms/packs/ST-01.pack.json')
              and not CC.approved_input('docs/rooms', 'docs/rooms/build/ST-01.build.json'))

        def renamed(repo):
            git(repo, 'mv', 'app/tests/seed.test.ts', 'app/src/seed.ts')
        _, rc, r, _ = case('renamed', renamed, base_edit=lambda repo: put(
            repo, 'app/tests/seed.test.ts', "export const seed = (db: any) => db.from('bookings').insert({ room: 'A' })\n"))
        check('New-7  a direct write moved by a 100% rename into app code is read as added (K13)', rc == 1
              and any(w.startswith('app/src/seed.ts') for w in where(r, 'K13', 'Fix')), dump(r))

        def adr_out(repo):
            os.makedirs(os.path.join(repo, 'docs/rooms/notes'), exist_ok=True)
            git(repo, 'mv', 'docs/rooms/adr/ADR-001-one-function-per-write.md', 'docs/rooms/notes/old-001.md')
        _, rc, r, _ = case('adrout', adr_out)
        check('New-7  moving an ADR out of adr/ is a K19 Fix', 'docs/rooms/adr/ADR-001-one-function-per-write.md' in where(r, 'K19'), dump(r))

        def build_only(repo):
            overlay(os.path.join(EX, 'perfect', 'head', 'app'), os.path.join(repo, 'app'))
            overlay(os.path.join(EX, 'perfect', 'head', 'supabase'), os.path.join(repo, 'supabase'))
        _, rc, r, _ = case('buildonly', base_edit=build_only)
        check('New-8  a range that changes only build/ and packs/ is K17 (nothing to review)', rc == 1 and 'K17' in rules_of(r, 'Fix'), dump(r))

        def key_after(repo):
            put(repo, f'{BUILD}/ST-01/env.txt', f'KEY={KEY}\n')
            commit(repo, 'ST-01: hand-over files')
        repo = make_repo(tmp, 'perfect', 'keyafter')
        key_after(repo)
        rc, _, _ = run(repo)
        r = record(repo, 'rules')
        check('New-9  a key in a hand-over commit after head is a K10 Fix', rc == 1 and rules_of(r, 'Fix') == ['K10']
              and 'after head' in ' '.join(f['message'] for f in r['findings']), dump(r))

        def each_other(repo):
            put(repo, 'app/tests/other.test.ts', "import { test } from 'vitest'\ntest.each([1])('AC-%s other story table', () => {})\n")
            edit_report(repo, lambda a: a.append({'title': 'AC-01.1 RF-01 a test that is not at head', 'ancestorTitles': [], 'status': 'passed'}))
        _, rc, r, _ = case('eachother', each_other)
        check('New-10  another file\'s test.each prefix "AC-" does not excuse a report name with no test (K22)',
              any('not at head' in w for w in where(r, 'K22')), dump(r))

        def owner_policy(repo):
            put(repo, 'supabase/migrations/001_book_slot.sql', '\nalter table bookings owner to anon;\n'
                'alter policy p on bookings to authenticated;\n', 'a')
        _, rc, r, _ = case('ownerpolicy', owner_policy)
        msgs = ' '.join(f['message'] for f in r['findings'])
        check('New-12  `alter table … owner to anon` and `alter policy … to authenticated` are K13 Fix',
              rc == 1 and sum(f['rule'] == 'K13' for f in r['findings']) == 2 and 'ownership' in msgs and 'policy moved' in msgs, dump(r))

        # ── round 3 ──────────────────────────────────────────────────────────
        # R3 Fix1: the review record committed on main is what build-story's B08 reads at the next story's base
        repo = make_repo(tmp, 'perfect', 'fix1')
        rc, _, err = run(repo, '--judgments', jfile)
        git(repo, 'checkout', '-q', 'main')                  # the untracked review files stay in the tree
        git(repo, 'merge', '-q', '--ff-only', 'story')
        before = CC.CS.review_state(repo, git(repo, 'rev-parse', 'HEAD').strip(), 'rooms', 'ST-01')
        git(repo, 'add', 'docs/rooms/reviews/code/ST-01.review.json', 'docs/rooms/reviews/code/ST-01.review.md')
        git(repo, 'commit', '-q', '-m', 'ST-01: review-code record')
        after = CC.CS.review_state(repo, git(repo, 'rev-parse', 'HEAD').strip(), 'rooms', 'ST-01')
        check('R3 Fix1  the review record left untracked is missing for B08; committed on main as step 6 says, B08 reads Ready',
              rc == 0 and not before[0] and after[0] and 'ST-01.rules' not in git(repo, 'ls-files'), f'{err} {before} {after}')

        # R3 Fix2: a git-ignored code file anywhere under app/ or supabase/ is K20; node_modules is not
        repo = make_repo(tmp, 'perfect', 'fix2', base_edit=lambda repo: put(
            repo, '.gitignore', 'app/lib/\napp/node_modules/\nsupabase/functions/gen/\n'))
        put(repo, 'app/lib/helper.ts', 'export const h = 1\n')
        rc, _, _ = run(repo)
        r = record(repo, 'rules')
        k20 = ' '.join(f['message'] for f in r['findings'] if f['rule'] == 'K20')
        check('R3 Fix2  an ignored app/lib/helper.ts is a K20 Fix', rc == 1 and rules_of(r, 'Fix') == ['K20']
              and 'app/lib/helper.ts' in k20, dump(r))
        os.remove(os.path.join(repo, 'app/lib/helper.ts'))
        put(repo, 'app/node_modules/pkg/index.js', 'module.exports = 1\n')
        rc, _, _ = run(repo)
        check('R3 Fix2  an ignored file under app/node_modules/ is not', rc == 0, dump(record(repo, 'rules')))
        put(repo, 'supabase/functions/gen/types.ts', 'export type T = 1\n')
        rc, _, _ = run(repo)
        check('R3 Fix2  an ignored code file under supabase/ is a K20 Fix', rc == 1
              and 'supabase/functions/gen/types.ts' in ' '.join(f['message'] for f in record(repo, 'rules')['findings']))

        # R3 Check1: a quote reads the head file's own line order: a real run of lines is found, a stitched one is not
        util0 = "export function alpha() { return 1 }\nexport function beta() { return 2 }\nexport function gamma() { return 3 }\n"
        util1 = util0.replace('return 1 }\n', "return 1 }\nexport const inserted = 'new line here'\n")
        repo = make_repo(tmp, 'perfect', 'check1', lambda repo: put(repo, 'app/src/util.ts', util1),
                         lambda repo: put(repo, 'app/src/util.ts', util0))
        rc, rv, _ = judged(lambda j: j[0].update(quote="export const inserted = 'new line here'\nexport function beta() { return 2 }"),
                           'check1a', repo)
        check('R3 Check1  an added line and the unchanged line after it in the file are one quote (accepted)',
              rv['judgments']['rejected'] == [] and rv['status'] == 'Ready', rv['judgments'])
        rc, rv, _ = judged(lambda j: j[0].update(quote="export function gamma() { return 3 }\nexport const inserted = 'new line here'"),
                           'check1b', repo)
        check('R3 Check1  the last unchanged line stitched to an added line above it is not in the file (rejected)',
              any(x.startswith('J1: quote not found') for x in rv['judgments']['rejected']), rv['judgments'])
        far = ''.join(f'export const v{i} = {i}\n' for i in range(40))
        repo = make_repo(tmp, 'perfect', 'check1c',
                         lambda repo: put(repo, 'app/src/far.ts', far.replace('v2 = 2\n', 'v2 = 2\nexport const top = 1\n')
                                          .replace('v35 = 35\n', 'v35 = 35\nexport const bottom = 2\n')),
                         lambda repo: put(repo, 'app/src/far.ts', far))
        rc, rv, _ = judged(lambda j: j[0].update(quote='export const v5 = 5\nexport const v32 = 32'), 'check1c', repo)
        check('R3 Check1  a quote can\'t join two hunks of one file',
              any(x.startswith('J1: quote not found') for x in rv['judgments']['rejected']), rv['judgments'])

        # R3 Check2: K19 guards what build-story's B12 guards
        def guarded(repo):
            put(repo, 'docs/rooms/reviews/01-prd.review.json', '{"status": "Ready"}\n')
            put(repo, 'docs/rooms/wireframes/ST-01-book.html', '<div>changed by the story</div>\n')
            put(repo, 'sdlc/ids.md', 'changed\n')
            put(repo, '.claude/skills/review-code/reference/review_rules.md', 'changed\n')
            put(repo, 'CLAUDE.md', 'changed\n')
            put(repo, 'app/CLAUDE.md', 'changed\n')
            put(repo, '.github/workflows/ci.yml', 'on: push\n')
            put(repo, 'app/.gitattributes', '*.md text\n')
        _, rc, r, _ = case('check2', guarded)
        want_k19 = {'docs/rooms/reviews/01-prd.review.json', 'docs/rooms/wireframes/ST-01-book.html', 'sdlc/ids.md',
                    '.claude/skills/review-code/reference/review_rules.md', 'CLAUDE.md', 'app/CLAUDE.md',
                    '.github/workflows/ci.yml', 'app/.gitattributes'}
        check('R3 Check2  a story that edits a document review, a wireframe, sdlc/, .claude/, CLAUDE.md (any folder), .github/ '
              'or .gitattributes is a K19 Fix for each', rc == 1 and where(r, 'K19') == want_k19, dump(r))
        check('R3 Check2  approved_input reads B12\'s lists, case-blind; reviews/code/ and the story\'s own files are not inputs',
              CC.approved_input('docs/rooms', 'Docs/Rooms/Wireframes/x.html') and CC.approved_input('docs/rooms', 'app/claude.md')
              and CC.approved_input('docs/rooms', '.GitHub/ci.yml')
              and all(CC.approved_input('docs/rooms', x + 'f') for x in CC.CS.GUARDED_PREFIXES)
              and all(CC.approved_input('docs/rooms', 'x/' + n) for n in CC.CS.GUARDED_NAMES)
              and not CC.approved_input('docs/rooms', 'docs/rooms/reviews/code/ST-01.review.json')
              and not CC.approved_input('docs/rooms', 'app/src/claude.ts'))

        # R3 Check3: this story's own test.each with an empty prefix, or one with no full criterion id, excuses no result
        def own_each(title):
            def edit(repo):
                put(repo, 'app/tests/each.test.ts', "import { describe, test } from 'vitest'\n"
                    f"describe('AC-01.1 more rooms', () => {{\n  test.each(['Room D'])('{title}', () => {{}})\n}})\n")
                edit_report(repo, lambda a: a.append({'title': 'RF-01 a test that is not at head', 'fullName': 'x',
                                                      'ancestorTitles': ['AC-01.1 more rooms'], 'status': 'passed'}))
            return edit
        for label, title in (('an empty prefix ("%s books")', '%s books'), ('a prefix with no full criterion id ("RF-0%s")', 'RF-0%s books')):
            _, rc, r, _ = case('check3' + str(len(title)), own_each(title))
            check(f'R3 Check3  this story\'s test.each with {label} does not excuse a report name with no test (K22)',
                  any('not at head' in w for w in where(r, 'K22', 'Check')), dump(r))

        # R3 Note7: another story's test.fails result is its own review's business, not a K06 Check here
        def other_inverted(repo):
            put(repo, 'app/tests/other.test.ts', "import { test } from 'vitest'\n"
                "test.fails('AC-02.1 RF-01 another story known bug', () => { throw 1 })\n")
            edit_report(repo, lambda a: a.append({'title': 'AC-02.1 RF-01 another story known bug', 'fullName': 'x',
                                                  'ancestorTitles': [], 'status': 'passed'}))
        _, rc, r, _ = case('note7', other_inverted)
        check('R3 Note7  another story\'s test.fails that passed is no K06 Check in this review', rc == 0 and 'K06' not in rules_of(r, 'Check'),
              dump(r))

        # R3 Note8: a path with glob characters is read as itself
        repo = make_repo(tmp, 'perfect', 'note8', lambda repo: (put(repo, 'app/src/[id].tsx', "export const a = 'id page'\n"),
                                                                put(repo, 'app/src/i.tsx', "export const b = 'i page'\n")))
        F8 = CC.Findings()
        d8 = CC.read_diff(repo, git(repo, 'rev-parse', 'fixture-base').strip(), git(repo, 'rev-parse', 'fixture-head').strip(), F8)
        check('R3 Note8  app/src/[id].tsx and app/src/i.tsx are two entries, each with only its own lines',
              d8['files'].get('app/src/[id].tsx', {}).get('added') == [(1, "export const a = 'id page'")]
              and d8['files'].get('app/src/i.tsx', {}).get('added') == [(1, "export const b = 'i page'")] and not F8.items,
              json.dumps({k: v['added'] for k, v in d8['files'].items() if k.startswith('app/src/')}))

        # R3 Note1: the two K18 branches no fixture reaches (git with -z and --no-renames never prints them), monkeypatched
        real_ns, real_git = CC.name_status, CC.git
        try:
            CC.name_status = lambda repo, b, h: ([], ['R100'])
            F1 = CC.Findings()
            CC.read_diff(good, 'fixture-base', 'fixture-head', F1)
            check('R3 Note1  a token in the file list that can\'t be read is a K18 Fix',
                  [(f['rule'], f['grade']) for f in F1.items] == [('K18', 'Fix')] and 'R100' in F1.items[0]['message'])
            CC.name_status = lambda repo, b, h: ([('M', 'app/src/book.ts'), ('T', 'app/src/link.ts')], [])
            CC.git = lambda repo, *a, **k: '+only a line, no header\n'
            F1 = CC.Findings()
            CC.read_diff(good, 'fixture-base', 'fixture-head', F1)
            check('R3 Note1  a file diff with no header is a K18 Fix (a type change is not)',
                  [(f['rule'], f['grade'], f['where']) for f in F1.items] == [('K18', 'Fix', 'app/src/book.ts')], str(F1.items))
        finally:
            CC.name_status, CC.git = real_ns, real_git

        # ── inputs that can't be read: exit 2, nothing written ──────────────
        p = subprocess.run([sys.executable, '-I', TOOL, 'ST-02', '--app', 'rooms', '--repo', good, '--reviewer-session', REVIEWER],
                           capture_output=True, text=True)
        check('exit 2  no build record for the story; nothing written', p.returncode == 2 and 'no build record' in p.stderr
              and not os.path.exists(os.path.join(good, 'docs/rooms/reviews/code/ST-02.rules.json')))
        br = make_repo(tmp, 'perfect', 'badref', lambda r: edit_record(r, head='no-such-ref'))
        rc, _, err = run(br)
        check('exit 2  a head that is not a commit', rc == 2 and 'not a commit' in err and record(br, 'rules') is None, err)
        br2 = make_repo(tmp, 'perfect', 'badbase', lambda r: edit_record(r, base='no-such-ref'))
        rc, _, _ = run(br2)
        check('K27  a record base that is not a commit is a Fix, not a crash', rc == 1 and rules_of(record(br2, 'rules'), 'Fix') == ['K27'])
        rc, _, err = run(good, '--judgments', os.path.join(tmp, 'nowhere.json'))
        check('exit 2  an unreadable judgments file', rc == 2 and 'can\'t be read' in err)
        p = subprocess.run([sys.executable, '-I', TOOL, 'story-1', '--app', 'rooms', '--repo', good], capture_output=True, text=True)
        check('exit 2  a story id that is not ST-nn', p.returncode == 2)

        # ── the skill's own files agree ──────────────────────────────────────
        code = open(TOOL, encoding='utf-8').read()
        rules_md = open(os.path.join(SKILL, 'reference', 'review_rules.md'), encoding='utf-8').read()
        skill_md = open(os.path.join(SKILL, 'SKILL.md'), encoding='utf-8').read()
        in_code = set(re.findall(r"F\.add\('(K\d{2})', '(Fix|Check|Note)'", code))
        in_md = set(re.findall(r'^\| (K\d{2}) \| (Fix|Check|Note) \|', rules_md, re.M))
        check('docs  every (rule, grade) the code raises is in review_rules.md, and the reverse', in_code == in_md,
              f'code only {sorted(in_code - in_md)}, doc only {sorted(in_md - in_code)}')
        check('docs  SKILL.md names the rule range and all eight criteria', 'K01–K28' in skill_md
              and all(f'J{i}' in skill_md for i in (1, 8)))
        # R3b Check2: the run report waits for the final verdict and the merge, is named per story and is committed
        step5 = skill_md.split('5. **Report.**')[1].split('6. ')[0] if '5. **Report.**' in skill_md else ''
        step6 = skill_md.split('6. **After the final verdict**')[1].split('## ')[0] \
            if '6. **After the final verdict**' in skill_md else ''
        flat6 = ' '.join(step6.split())
        check('R3b Check2 SKILL.md: step 5 (on the story branch) runs no run report; step 6 runs it on main after the '
              'merge with "story": "ST-nn", commits it, and says what a Needs-work round writes',
              step5 and 'run_report.py' not in step5 and 'run_report.py' in step6 and '"story": "ST-nn"' in step6
              and '-ST-nn-review-code.md' in step6 and 'on `main`' in flat6 and "Commit the run report's two files" in flat6
              and 'Needs-work round writes no run report' in flat6, step5[-200:] + ' | ' + step6[:200])
        # R3 Fix1: step 6 commits the review record on main, before the run report, and says why
        rec_at, rep_at = flat6.find('`ST-nn: review-code record`'), flat6.find('`ST-nn: review-code run report`')
        check('R3 Fix1  SKILL.md step 6 commits reviews/code/ST-nn.review.json and .md on main as "ST-nn: review-code record", '
              'before the run report, for B08 and release-gate',
              0 <= rec_at < rep_at and 'docs/<app>/reviews/code/ST-nn.review.json' in flat6 and 'ST-nn.review.md' in flat6
              and 'B08' in flat6 and 'release-gate' in flat6 and 'commits no review record' in flat6, flat6[:300])
        howto = open(os.path.join(SKILL, 'HOWTO.md'), encoding='utf-8').read()
        check('R3b Check2 HOWTO.md lists the per-story run report, written on main after the merge',
              '-ST-nn-review-code.md' in howto and 'after the merge' in howto)
        check('R3 Fix1  HOWTO.md: the review record is committed on main ("ST-nn: review-code record"); no stale rows',
              '`ST-nn: review-code record`' in howto and 'other stories\' `docs/<app>/build/ST-*.build.json`' not in howto
              and '`deferrals_in_slice`' in howto and 'ST-nn.vitest.json' in howto and 'ST-nn.playwright.json' in howto
              and ') (the direct-write' not in howto)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check('no __pycache__ left in the skill', not any('__pycache__' in d for d, _, _ in os.walk(SKILL)))
    print('\n'.join(lines))
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
