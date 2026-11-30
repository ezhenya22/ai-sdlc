#!/usr/bin/env python3
"""Self-test for review-doc. Usage: python3 -I tools/test_check_doc.py   (exit 0 = all pass)

1. Brief and PRD: check_doc.py on review-doc's own perfect and broken fixtures must match examples/expected.json,
   and the judgment merge keeps a real quote, rejects a made-up one and an unknown criterion.
2. The findings of 2026-11-28: an impossible date is a finding, not a crash; a button label "Confirm — …" is not a
   placeholder; a quote too short to point anywhere is rejected.
3. The PRD rules approved on 2026-11-28 (P09 to P12), P13 (the shared reader reads the PRD whole) and criterion J9, each on a sound input and a broken one.
4. Every registered doc type (adr, wireframes, prototype, mvp-slice, program, rollout): the rule pass is the maker
   skill's own checker and nothing is lost in the fold; a rule-only run never says Ready; Ready needs every criterion
   answered with a quote found in the artifact; an empty artifact is never Ready. The makers' examples/ folders are
   the fixtures: read-only, copied to a temp folder first.
The program and rollout checkers need PyYAML; the test reaches it the way the tool does (uv), offline."""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading check_doc.py by path must not leave __pycache__ in the skill folder
os.environ.setdefault('UV_OFFLINE', '1')
EX = os.path.join(HERE, '..', 'examples')
CHECK = os.path.join(HERE, 'check_doc.py')
SKILLS = os.path.normpath(os.path.join(HERE, '..', '..'))
TODAY = '2026-11-23'
LINES, FAILURES = [], []


def load_checker():
    spec = importlib.util.spec_from_file_location('check_doc', CHECK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def record(ok, label, detail='', why=None):
    LINES.append(f'{"PASS" if ok else "FAIL"}  {label:58} {detail}'.rstrip())
    if not ok:
        FAILURES.append(f'{label}: {why or detail}')
    return ok


def out_path(doc, kind):
    return os.path.join(os.path.dirname(doc), 'reviews', os.path.splitext(os.path.basename(doc))[0] + f'.{kind}.json')


def call(target, *extra, today=TODAY, script=CHECK):
    """Run check_doc.py as a stage session does: (exit code, stdout, stderr)."""
    cmd = [sys.executable, '-I', '-B', script, target] + (['--today', today] if today else []) + list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def run(doc, *extra):
    """Brief and PRD: (exit code, the record written, stderr)."""
    code, _, err = call(doc, '--quiet', *extra)
    path = out_path(doc, 'review' if '--judgments' in extra else 'rules')
    return code, (json.load(open(path)) if os.path.exists(path) else None), err


def load(base, judged=False):
    path = f'{base}.{"review" if judged else "rules"}.json'
    return json.load(open(path, encoding='utf-8')) if os.path.exists(path) else None


def rules(rep, grade):
    return {f['rule'] for f in rep['findings'] if f['grade'] == grade}


def edit(path, old, new, to=None):
    s = open(path, encoding='utf-8').read()
    assert old in s, f'mutation anchor not found in {os.path.basename(path)}: {old[:50]}'
    open(to or path, 'w', encoding='utf-8').write(s.replace(old, new, 1))
    return to or path


def dump(obj, path):
    json.dump(obj, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    return path


def quotes(path):
    """Lines of the file that can serve as word-for-word quotes (25+ characters, 4+ words), in file order."""
    out = []
    for line in open(path, encoding='utf-8').read().splitlines():
        s = line.strip()
        if s.lower().endswith(('.html', '.svg')) or path.lower().endswith(('.html', '.svg')):
            s = ' '.join(m.strip() for m in re.findall(r'>([^<>]+)<', line) if m.strip())
        if len(s) >= 25 and len(s.split()) >= 4 and s not in out:
            out.append(s)
    return out


# ── 1. brief and PRD fixtures ────────────────────────────────────────────────
def test_fixtures(tmp, expected):
    for rel, exp in expected.items():
        if rel.startswith('_'):
            continue
        code, rep, err = run(os.path.join(tmp, rel))
        fixes, checks, why = rules(rep, 'Fix'), rules(rep, 'Check'), []
        if rep['status'] != exp['status']:
            why.append(f'status {rep["status"]}, expected {exp["status"]}')
        if exp.get('fix') == [] and fixes:
            why.append(f'perfect fixture got Fix findings: {sorted(fixes)}')
        if exp.get('check') == [] and checks:
            why.append(f'perfect fixture got Check findings: {sorted(checks)}')
        if set(exp.get('fix', [])) - fixes:
            why.append(f'expected Fix rules not reported: {sorted(set(exp["fix"]) - fixes)}')
        if set(exp.get('check', [])) - checks:
            why.append(f'expected Check rules not reported: {sorted(set(exp["check"]) - checks)}')
        cov = f'{rep["coverage"]["covered"]} of {rep["coverage"]["requirements"]}' if rep.get('coverage') else None
        if 'coverage' in exp and cov != exp['coverage']:
            why.append(f'coverage {cov}, expected {exp["coverage"]}')
        if (code == 0) != (rep['status'] == 'Rules pass'):
            why.append(f'exit {code} does not match status {rep["status"]}')
        record(not why, rel, f'{rep["status"]:10} Fix {rep["counts"]["Fix"]:>2} · Check {rep["counts"]["Check"]:>2}'
               + (f' · coverage {cov}' if cov else ''), '; '.join(why))


def test_merge_and_history(tmp):
    # judgment merge: real quote kept, invented quote rejected, unknown criterion rejected
    jf = dump([
        {'id': 'J4', 'verdict': 'fix', 'quote': 'Number of bookings made in the app', 'finding': 'Counts activity, not the problem.',
         'suggested': 'Room collisions per month'},
        {'id': 'J1', 'verdict': 'fix', 'quote': 'There is no app for booking rooms, so people book rooms in a spreadsheet.',
         'finding': 'Problem phrased as a missing feature.', 'suggested': 'Name who collides and what it costs.'},
        {'id': 'J2', 'verdict': 'check', 'quote': 'Collisions cost the company $2 million a year.', 'finding': 'Invented quote.', 'suggested': 'x'},
        {'id': 'J9', 'verdict': 'fix', 'quote': 'Time travel.', 'finding': 'Not a criterion.', 'suggested': 'x'},
        {'id': 'J3', 'verdict': 'pass'}, {'id': 'J5', 'verdict': 'pass'}, {'id': 'J6', 'verdict': 'pass'},
    ], os.path.join(tmp, 'j.json'))
    code, rep, err = run(os.path.join(tmp, 'broken/00-brief.md'), '--judgments', jf)
    js = rep['judgments']
    kept = {f['rule'] for f in rep['findings'] if f['source'] == 'judgment'}
    record(kept == {'J1', 'J4'} and len(js['rejected']) == 2 and js['missing'] == ['J2'], 'judgment merge',
           f'kept {sorted(kept)} · rejected {len(js["rejected"])} (made-up quote, unknown id) · unanswered {js["missing"]}')
    # a rule-only run never says Ready and never touches the judged review; since-last-run compares judged runs
    pb = os.path.join(tmp, 'perfect/00-brief.md')
    jp = dump([{'id': f'J{i}', 'verdict': 'pass'} for i in range(1, 7)], os.path.join(tmp, 'pass.json'))
    _, r1, _ = run(pb, '--judgments', jp)
    before = open(out_path(pb, 'review')).read()
    _, rr, _ = run(pb)
    untouched = open(out_path(pb, 'review')).read() == before
    _, r2, _ = run(pb, '--judgments', jp)
    record(r1['status'] == 'Ready' and rr['status'] == 'Rules pass' and untouched
           and r1['since_last_run'] is None and r2['since_last_run'] == {'new': 0, 'resolved': 0}, 'review history',
           f'judged {r1["status"]} · rule-only {rr["status"]}, review file untouched {untouched} · since last run {r2["since_last_run"]}')


# ── 2. the reviewers' findings on review-doc itself (2026-11-28) ─────────────
def test_own_findings(tmp):
    brief = os.path.join(tmp, 'perfect/00-brief.md')
    passes = [{'id': f'J{i}', 'verdict': 'pass'} for i in range(1, 7)]
    # A8: `confirm — x, by 2026-02-30` crashed with a traceback
    doc = edit(brief, '## Constraints\n', '## Constraints\n- Budget: confirm — Dana Example, by 2026-02-30\n', os.path.join(tmp, 'perfect/f_date.md'))
    code, rep, err = run(doc)
    c04 = [f for f in (rep or {}).get('findings', []) if f['rule'] == 'C04' and f['grade'] == 'Fix']
    record(code == 1 and 'Traceback' not in err and len(c04) == 1 and '2026-02-30' in c04[0]['message'],
           'C04 impossible date 2026-02-30 is a Fix, not a crash', f'exit {code} · {c04[0]["message"] if c04 else err.strip()[-60:]}')
    # A minor: a button label is not a placeholder (sound input must pass) …
    doc = edit(brief, '## Constraints\n', '## Constraints\n- Button: Confirm — sends the request.\nThe button reads Confirm — it sends the request.\n',
               os.path.join(tmp, 'perfect/f_label.md'))
    code, rep, _ = run(doc)
    record(code == 0 and 'C04' not in rules(rep, 'Fix') | rules(rep, 'Check'),
           'C04 "Confirm — sends the request" is a label, no finding', f'{rep["status"]} · Fix {rep["counts"]["Fix"]}')
    # … while a real placeholder with no owner or date still fails, and a capitalized complete one is still read
    doc = edit(brief, '## Constraints\n', '## Constraints\n- Budget: confirm — Dana Example\n- Seats: Confirm — Dana Example, by 2020-01-01\n',
               os.path.join(tmp, 'perfect/f_open.md'))
    code, rep, _ = run(doc)
    got = sorted((f['grade'], f['message'][:28]) for f in rep['findings'] if f['rule'] == 'C04')
    record(code == 1 and [g for g, _ in got] == ['Check', 'Fix'], 'C04 unfinished placeholder still a Fix; passed date a Check', str(got))
    # C minor: a one-character quote was accepted
    for quote, label in (('a', 'one character'), ('spreadsheet', 'one word'), ('in a', 'four characters')):
        jf = dump([{'id': 'J1', 'verdict': 'fix', 'quote': quote, 'finding': 'x', 'suggested': 'y'}] + passes[1:], os.path.join(tmp, 'short.json'))
        code, rep, _ = run(brief, '--judgments', jf)
        js = rep['judgments']
        record(code == 1 and rep['status'] == 'Needs work' and js['missing'] == ['J1'] and len(js['rejected']) == 1
               and 'too short' in js['rejected'][0] and not [f for f in rep['findings'] if f['source'] == 'judgment'],
               f'quote of {label} ("{quote}") is rejected', f'{rep["status"]} · rejected {js["rejected"][0][:44] if js["rejected"] else "nothing"}')
    quote = 'still collide'                      # 13 characters, 2 words: the shortest quote that still points somewhere
    assert quote in open(brief, encoding='utf-8').read()
    jf = dump([{'id': 'J1', 'verdict': 'check', 'quote': quote, 'finding': 'x', 'suggested': 'y'}] + passes[1:], os.path.join(tmp, 'short.json'))
    code, rep, _ = run(brief, '--judgments', jf)
    record(code == 0 and rep['status'] == 'Ready' and not rep['judgments']['rejected'],
           'a short quote of 12+ characters and 2+ words is kept', f'"{quote}" · {rep["status"]}')
    # a rejected judgment is never Ready, even when another entry answers the same criterion
    jf = dump([{'id': 'J1', 'verdict': 'fix', 'quote': 'This sentence is in no document at all.', 'finding': 'x', 'suggested': 'y'}] + passes,
              os.path.join(tmp, 'dup.json'))
    code, rep, _ = run(brief, '--judgments', jf)
    record(code == 1 and rep['status'] == 'Needs work' and not rep['judgments']['missing'] and len(rep['judgments']['rejected']) == 1,
           'a rejected judgment is never Ready (duplicate id)', f'{rep["status"]} · answered {rep["judgments"]["answered"]}/6 · rejected 1')
    code, _, err = call(brief, today='2026-13-45')
    record(code == 2 and 'Traceback' not in err, '--today that is not a date exits 2', err.strip()[:60])


# ── 3. PRD rules P09-P12, R01 and criterion J9 ───────────────────────────────
def test_prd_rules(tmp):
    prd = os.path.join(tmp, 'perfect/01-prd.md')
    n = [0]

    def case(label, old, new, want_fix=(), want_check=(), status='Needs work', none_of=()):
        n[0] += 1
        doc = edit(prd, old, new, os.path.join(tmp, f'perfect/p_{n[0]:02d}.md')) if old else prd
        code, rep, err = run(doc)
        got = {(f['rule'], f['grade']) for f in rep['findings']}
        new_rules = sorted(f'{r} {g}' for r, g in got if r in ('P09', 'P10', 'P11', 'P12', 'R01', 'P04'))
        ok = (rep['status'] == status and all((r, 'Fix') in got for r in want_fix) and all((r, 'Check') in got for r in want_check)
              and not any(r in {x for x, _ in got} for r in none_of) and (code == 0) == (status == 'Rules pass'))
        record(ok, label, f'{rep["status"]} · {", ".join(new_rules) or "no P09–P12"}')
        return rep

    rep = case('PRD sound: rows, a range, a limit, a question, a wrapped AC', None, None, status='Rules pass',
               none_of=('P04', 'P09', 'P10', 'P11', 'P12', 'R01'))
    record(rep['coverage'].get('criteria') == 4 and rep['coverage']['stories'] == 3 and rep['coverage']['requirements'] == 3,
           'PRD counts: requirements, stories, criteria', f'{rep["coverage"]["requirements"]} / {rep["coverage"]["stories"]} / {rep["coverage"].get("criteria")}')
    case('P09 a cited row that does not exist', '(BF-02)', '(BF-09)', want_fix=['P09'])
    case('P09 a range that runs past the table', 'BF-01 to BF-03', 'BF-01 to BF-04', want_fix=['P09'])
    case('P09 a range written backward', 'BF-01 to BF-03', 'BF-03 to BF-01', want_fix=['P09'])
    case('P09 a prefix no table declares is a Check; the shared reader refuses it (P13 Fix)', '(BF-02)', '(ZZ-02)',
         want_check=['P09'], want_fix=['P13'])
    case('P09 story and criterion ids are not row ids', 'in the past (BF-02)', 'in the past (BF-02), as in ST-02 and AC-02.1',
         status='Rules pass', none_of=('P09',))
    seven = ''.join(f'- **AC-03.{k}** Given a booking, When I open tomorrow, Then I see row {k}.\n' for k in range(2, 8))
    case('P10 seven criteria in a story pass', '\n## Non-functional requirements', seven + '\n## Non-functional requirements',
         status='Rules pass', none_of=('P10',))
    case('P10 eight criteria is a Check, never Needs work', '\n## Non-functional requirements',
         seven + '- **AC-03.8** Given a booking, When I open tomorrow, Then I see row 8.\n\n## Non-functional requirements',
         want_check=['P10'], status='Rules pass')
    case('P11 a number that differs from its limits row', 'within 2 seconds (NL-01)', 'within 3 seconds (NL-01)', want_fix=['P11'])
    case('P11 a number elsewhere in the criterion is a Check', 'for every lead within 2 seconds (NL-01)',
         'as fast as NL-01 says, for all 9 leads', want_check=['P11'], status='Rules pass')
    case('P11 a limit still open (confirm) is not compared', 'in the past (BF-02)', 'in the past (BF-02) for a booking of 4 hours (NL-02)',
         status='Rules pass', none_of=('P11',))
    case('P12 a cited question that does not exist', 'Depends on: Q-01', 'Depends on: Q-02', want_fix=['P12'])
    # P13: what the shared reader (_shared/prd.py) refuses is a Fix here too, so G2 never passes a PRD the build tools can't read
    case('P13 sound PRD: the shared reader reads it whole', None, None, status='Rules pass', none_of=('P13',))
    case('P13 a question date that is not a calendar date', '| Dana Example | 2026-12-04 |\n\n## Dependencies',
         '| Dana Example | 2026-13-04 |\n\n## Dependencies', want_fix=['P13'])
    case('P13 a story heading with no title', '### ST-03 — Facilities day view', '### ST-03', want_fix=['P13'])
    case('P13 a table that lost its |---| line', '| Id | Question | Owner | Answer by |\n|---|---|---|---|\n',
         '| Id | Question | Owner | Answer by |\n', want_fix=['P13'])
    case('P13 a placeholder row | - | is read, never dropped', '| Q-01 | Can facilities',
         '| - | - | - | - |\n| Q-01 | Can facilities', want_fix=['P13'])
    # 2026-11-30: the PRD rules read through _shared/prd.py. A pointer line that names another story's criterion is a
    # cross-reference, not a criterion: the old private reader (criteria_of) made it a phantom AC (P01, P04, P10)
    rep = case('P01/P04 a pointer line naming AC-01.2 under ST-02 is not a phantom criterion',
               'Then they see "Booked by Dana" and the booking is refused.\n',
               'Then they see "Booked by Dana" and the booking is refused.\n\nFree text: AC-01.2 (BF-02).\n',
               status='Rules pass', none_of=('P01', 'P04', 'P10', 'P13'))
    record(rep['coverage'].get('criteria') == 4, 'pointer line: still 4 criteria', f'criteria {rep["coverage"].get("criteria")}')
    doc = os.path.join(tmp, 'perfect/p_none.md')
    open(doc, 'w', encoding='utf-8').write(open(prd, encoding='utf-8').read().replace('### ST-', '#### ST-'))
    code, rep, _ = run(doc)
    record(code == 1 and 'R01' in rules(rep, 'Fix'), 'R01 a PRD with zero stories is never Rules pass', f'{rep["status"]} · stories {rep["coverage"]["stories"]}')
    # J9 is part of the PRD rubric: eight answers are no longer all of them
    eight = [{'id': f'J{i}', 'verdict': 'pass'} for i in range(1, 9)]
    code, rep, _ = run(prd, '--judgments', dump(eight, os.path.join(tmp, 'j8.json')))
    miss = rep['judgments']['missing']
    code2, rep2, _ = run(prd, '--judgments', dump(eight + [{'id': 'J9', 'verdict': 'pass'}], os.path.join(tmp, 'j9.json')))
    record(code == 1 and miss == ['J9'] and code2 == 0 and rep2['status'] == 'Ready' and rep2['judgments']['criteria'] == 9,
           'J9 readability is a PRD criterion', f'J1–J8 only: {rep["status"]}, missing {miss} · with J9: {rep2["status"]} 9/9')


# ── 4. registered doc types ──────────────────────────────────────────────────
def maker_report(cd, kind, target, today, tmp):
    """The maker's checker run by the test itself, to compare with what review-doc folded in."""
    spec = cd.REGISTRY[kind]
    cmd = cd.python_for(spec['needs']) + ['-I', '-B', os.path.join(SKILLS, spec['checker']), target] + (['--today', today] if today else [])
    if spec['json'] == 'stdout':
        p = subprocess.run(cmd + ['--json'], capture_output=True, text=True)
        return p.returncode, json.loads(p.stdout)
    jf = os.path.join(tmp, 'maker.json')
    p = subprocess.run(cmd + ['--json', jf], capture_output=True, text=True)
    return p.returncode, json.load(open(jf, encoding='utf-8'))


def all_pass(target, today, root, kind):
    """A full set of judgments for a target: every criterion the stub lists, verdict pass, each with its own quote
    taken from the file the judgment is about."""
    code, out, err = call(target, '--stub', today=today)
    rows = json.loads(out)
    pools = {}
    for i, r in enumerate(rows):
        if r.get('unit'):
            folder = target if os.path.isdir(target) else os.path.dirname(target)
            src = next(os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.startswith(r['unit'] + '-'))
        elif os.path.isdir(target):
            src = os.path.join(target, 'WALKTHROUGH.md')
        else:
            src = target
        pool = pools.setdefault(src, quotes(src))
        r.update(verdict='pass', quote=pool[(i % 9) % len(pool)], finding='', suggested='')
    return rows


def test_registry(tmp, expected, cd):
    reg = expected['_registry']
    try:
        py = cd.python_for('yaml')
        # uv runs offline here (UV_OFFLINE): with a cold cache it can't fetch PyYAML, so probe it, never assume it
        yaml_ok = subprocess.run(py + ['-c', 'import yaml'], capture_output=True).returncode == 0
    except SystemExit:
        yaml_ok = False
    roots = {}
    for name, e in reg.items():
        if e.get('needs') == 'yaml' and not yaml_ok:
            LINES.append(f'SKIP  {name}: needs PyYAML (or uv to fetch it)')
            continue
        root = roots.get(e['maker'])
        if not root:
            root = roots[e['maker']] = os.path.join(tmp, 'makers', e['maker'])
            shutil.copytree(os.path.join(SKILLS, e['maker'], 'examples'), root)
            os.makedirs(os.path.join(root, 'sdlc'))                 # marks the copy as a repo root
        kind, today = e['doc_type'], e['today']
        perfect, broken, base = os.path.join(root, e['perfect']), os.path.join(root, e['broken']), os.path.join(root, e['record'])
        assert record_base(kind, perfect) == base, f'{name}: expected.json record path'
        # a. the rule pass on the maker's perfect example: Rules pass, never Ready, the maker's checker on record
        code, out, err = call(perfect, today=today)
        rep = load(base)
        first = out.splitlines()[0] if out else err.strip()
        ok = (code == 0 and rep is not None and rep['status'] == 'Rules pass' and first.startswith('Rules pass: Fix 0 ·')
              and first.endswith('judgments not run') and 'Ready' not in out and rep['doc_type'] == kind
              and rep['rule_pass']['checker'] == cd.REGISTRY[kind]['checker'] and rep['judgments'] is None
              and (e['units'] is None or rep['units']['count'] >= 1))
        record(ok, f'{name}: rule pass, perfect', first)
        # b. the broken example: Needs work, with exactly the maker's findings under the maker's ids
        code, out, err = call(broken, today=today)
        brep = load(record_base(kind, broken))
        mcode, mrep = maker_report(cd, kind, broken, today, tmp)
        key = lambda f: (f['rule'], f['grade'], str(f.get('where') or ''), str(f.get('message') or ''))
        mine = sorted(key(f) for f in brep['findings'] if not f['rule'].startswith('R0'))
        theirs = sorted(key(f) for f in mrep['findings'])
        prefixed = sorted({f['rule'] for f in brep['findings'] if re.fullmatch(e['prefix'] + r'\d\d', f['rule'])})
        ok = code == 1 and mcode == 1 and brep['status'] == 'Needs work' and mine == theirs and len(prefixed) >= 3
        record(ok, f'{name}: rule pass, broken = the maker\'s findings', f'Needs work · {len(mine)} findings folded · {prefixed[0]}…{prefixed[-1]}' if prefixed else 'no findings',
               f'exit {code}/{mcode}, {len(mine)} vs {len(theirs)} findings, ids {prefixed}')
        # c. judged: every criterion answered with a quote from the artifact → Ready, and the rule-only record stays
        rules_before = open(base + '.rules.json', encoding='utf-8').read()
        full = all_pass(perfect, today, root, kind)
        jf = dump(full, os.path.join(tmp, 'full.json'))
        code, out, err = call(perfect, '--judgments', jf, today=today)
        jrep = load(base, judged=True)
        first = out.splitlines()[0] if out else err.strip()
        want = e['criteria'] * (jrep['units']['count'] if e.get('per_unit') else 1) if jrep else -1
        ok = (code == 0 and jrep['status'] == 'Ready' and jrep['judgments']['criteria'] == want == len(full)
              and jrep['judgments']['answered'] == want and not jrep['judgments']['rejected']
              and len(jrep['judgments']['passed']) == want and open(base + '.rules.json', encoding='utf-8').read() == rules_before)
        record(ok, f'{name}: judged, every criterion quoted', first)
        # d. the reviewer's attack: `--judgments []` printed "Ready … judgments 0/0"
        code, out, _ = call(perfect, '--judgments', dump([], os.path.join(tmp, 'none.json')), today=today)
        jrep = load(base, judged=True)
        ok = code == 1 and jrep['status'] == 'Needs work' and jrep['judgments']['answered'] == 0 and len(jrep['judgments']['missing']) == want
        record(ok, f'{name}: no judgments is Needs work, 0 of {want}', out.splitlines()[0] if out else '')
        # e. a pass with no quote proves nothing about the artifact
        bare = [{k: v for k, v in r.items() if k in ('id', 'unit', 'verdict')} for r in full]
        code, out, _ = call(perfect, '--judgments', dump(bare, os.path.join(tmp, 'bare.json')), today=today)
        jrep = load(base, judged=True)
        ok = code == 1 and jrep['status'] == 'Needs work' and len(jrep['judgments']['rejected']) == want and jrep['judgments']['answered'] == 0
        record(ok, f'{name}: a pass with no quote is rejected', out.splitlines()[0] if out else '')
    return roots, yaml_ok


def record_base(kind, target):
    """Where the review record of a registered target lands (without .rules.* / .review.*): next to the document,
    or next to the folder when the target is an ADR folder, one ADR, or a prototype folder."""
    name = os.path.splitext(os.path.basename(target))[0]
    if kind == 'adr':
        folder = target if os.path.isdir(target) else os.path.dirname(target)
        return os.path.join(os.path.dirname(folder), 'reviews', name)
    return os.path.join(os.path.dirname(target), 'reviews', name)


def fresh(tmp, maker, name):
    """A new copy of a maker's examples for one mutation, so cases never see each other's edits."""
    root = os.path.join(tmp, 'cases', name)
    shutil.copytree(os.path.join(SKILLS, maker, 'examples'), root)
    os.makedirs(os.path.join(root, 'sdlc'))
    return root


def test_never_ready(tmp, cd, yaml_ok):
    T = '2026-11-28'
    # the reviewer's first case: an ADR whose Decision says `Chosen: Z`, with every criterion answered
    root = fresh(tmp, 'log-decision', 'chosen-z')
    adr = os.path.join(root, 'perfect/adr')
    target = next(os.path.join(adr, f) for f in sorted(os.listdir(adr)) if f.startswith('ADR-002'))
    s = open(target, encoding='utf-8').read()
    m = re.search(r'Chosen:\s*[A-Z]\b', s)
    open(target, 'w', encoding='utf-8').write(s.replace(m.group(0), 'Chosen: Z', 1))
    code, out, _ = call(adr, '--judgments', dump(all_pass(adr, T, root, 'adr'), os.path.join(tmp, 'z.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    record(code == 1 and rep['status'] == 'Needs work' and 'D04' in rules(rep, 'Fix') and not rep['judgments']['missing'],
           'ADR with `Chosen: Z`, all criteria answered: Needs work', out.splitlines()[0] if out else '')
    # the reviewer's second case: a wireframes doc with zero frames
    root = fresh(tmp, 'draw-wireframes', 'no-frames')
    os.makedirs(os.path.join(root, 'perfect/no-frames-here'))
    doc = os.path.join(root, 'perfect/02-wireframes.md')
    s = open(doc, encoding='utf-8').read()
    open(doc, 'w', encoding='utf-8').write(re.sub(r'(?m)^frames:.*$', 'frames: perfect/no-frames-here', s, count=1))
    code, out, _ = call(doc, '--judgments', dump(all_pass(doc, T, root, 'wireframes'), os.path.join(tmp, 'nf.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/02-wireframes'), judged=True)
    record(code == 1 and rep['status'] == 'Needs work' and 'R01' in rules(rep, 'Fix') and rep['units']['count'] == 0,
           'wireframes with zero frames, all criteria answered: Needs work', out.splitlines()[0] if out else '')
    # zero screens, zero stories in, zero ADRs, zero milestones: never Rules pass, never Ready
    root = fresh(tmp, 'build-prototype', 'no-screens')
    page = os.path.join(root, 'perfect/prototype/index.html')
    s = open(page, encoding='utf-8').read()
    open(page, 'w', encoding='utf-8').write(re.sub(r'class="screen', 'class="panel', s))
    code, out, err = call(os.path.join(root, 'perfect/prototype'), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/prototype'))
    record(code != 0 and (rep is None or ('R01' in rules(rep, 'Fix') and rep['status'] == 'Needs work')),
           'prototype with zero screens: never Rules pass', (out or err).splitlines()[0])
    root = fresh(tmp, 'slice-mvp', 'no-stories')
    doc = os.path.join(root, 'perfect/03-mvp-slice.md')
    s = open(doc, encoding='utf-8').read()
    part = re.search(r'(?ms)^## Stories in\n(.*?)(?=^## )', s)
    kept = '\n'.join(l for l in part.group(1).splitlines() if not re.match(r'\|\s*ST-\d{2}\s*\|', l))
    open(doc, 'w', encoding='utf-8').write(s.replace(part.group(1), kept + '\n'))
    code, out, err = call(doc, today=T)
    rep = load(os.path.join(root, 'perfect/reviews/03-mvp-slice'))
    record(code != 0 and (rep is None or ('R01' in rules(rep, 'Fix') and rep['status'] == 'Needs work')),
           'slice with zero stories in: never Rules pass', (out or err).splitlines()[0])
    root = fresh(tmp, 'log-decision', 'legacy-only')
    adr = os.path.join(root, 'perfect/adr')
    marked = [f for f in sorted(os.listdir(adr)) if open(os.path.join(adr, f), encoding='utf-8').read().startswith('<!-- legacy-adr:')]
    only = os.path.join(root, 'perfect/adr-old')
    os.makedirs(only)
    for f in marked:
        shutil.copy(os.path.join(adr, f), only)
    code, out, err = call(only, today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr-old'))
    record(marked and code != 0 and (rep is None or ('R01' in rules(rep, 'Fix') and rep['units']['count'] == 0)),
           'ADR folder with only a marked-legacy record: never Rules pass', (out or err).splitlines()[0])
    # … but a file with no header is under review (the checker fails it), in any letter case of its name
    open(os.path.join(adr, 'ADR-009-no-header.md'), 'w', encoding='utf-8').write('# ADR-009 — A note\n\n## Decision\nKeep the pilot small.\n')
    open(os.path.join(adr, 'adr-010-lower-case.md'), 'w', encoding='utf-8').write('\r\n# ADR-010 — Another note\r\n\r\n## Decision\r\nKeep it.\r\n')
    code, out, err = call(adr, today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr'))
    _, mrep = maker_report(cd, 'adr', adr, T, tmp)
    record(code == 1 and rep['units']['count'] == len(mrep['checked']) and {'ADR-009', 'ADR-010'} <= set(rep['units']['ids'])
           and not any(u.startswith('ADR-000') for u in rep['units']['ids']),
           'ADR units = the files the checker checked (no header counts, legacy does not)', f'{rep["units"]["count"]} ADRs: {", ".join(rep["units"]["ids"])}')
    empty = os.path.join(root, 'perfect/empty/adr')
    os.makedirs(empty)
    code, out, err = call(empty, today=T)
    record(code != 0 and 'Rules pass' not in out and 'Ready' not in out, 'empty ADR folder: never Rules pass', (out or err).splitlines()[0])
    if yaml_ok:
        root = fresh(tmp, 'run-program', 'no-milestones')
        plan = os.path.join(root, 'perfect/plan.yaml')
        s = open(plan, encoding='utf-8').read()
        open(plan, 'w', encoding='utf-8').write(re.sub(r'(?ms)^milestones:\n.*?(?=^\w)', 'milestones: []\n\n', s, count=1))
        code, out, err = call(plan, today=None)
        rep = load(os.path.join(root, 'perfect/reviews/plan'))
        record(code != 0 and (rep is None or ('R01' in rules(rep, 'Fix') and rep['status'] == 'Needs work')),
               'plan with zero milestones: never Rules pass', (out or err).splitlines()[0])


def test_quotes_and_units(tmp, cd):
    T = '2026-11-28'
    # what a person reads on a page, across tags; scripts and styles are not page text
    spaced, tight = cd.visible_text('<p>Booked by <strong>Dana</strong> Example.</p><script>var hidden = "secret words here"</script>'
                                    '<div><span>10:00</span><span>Free</span></div>')
    record('booked by dana example.' in cd.norm(tight) and '10:00 free' in cd.norm(spaced) and 'secret words' not in spaced + tight,
           'page text: inline tags join, blocks separate, scripts dropped')
    # wireframes: a quote that exists only in a frame file is found, and the record names the file
    root = fresh(tmp, 'draw-wireframes', 'frame-quote')
    doc = os.path.join(root, 'perfect/02-wireframes.md')
    fdir = os.path.join(root, 'perfect/wireframes')
    frame = os.path.join(fdir, sorted(f for f in os.listdir(fdir) if f.endswith('.html'))[0])
    edit(frame, '</main>', '<p>Slot held by <strong>Quinn Example</strong> until noon.</p>\n</main>')
    full = all_pass(doc, T, root, 'wireframes')
    assert 'Quinn Example' not in open(doc, encoding='utf-8').read()
    full[0].update(verdict='check', quote='Slot held by Quinn Example until noon.', finding='The holder is not in the PRD.', suggested='Use a persona from the PRD.')
    full[1].update(verdict='check', quote='Slot held by Riley Example until midnight.', finding='Invented.', suggested='x')
    code, out, _ = call(doc, '--judgments', dump(full, os.path.join(tmp, 'fq.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/02-wireframes'), judged=True)
    kept = [f for f in rep['findings'] if f['source'] == 'judgment']
    ok = (len(kept) == 1 and kept[0]['file'].endswith(os.path.basename(frame)) and len(rep['judgments']['rejected']) == 1
          and rep['judgments']['missing'] == [full[1]['id']] and os.path.basename(frame) in ' '.join(rep['artifact_files']))
    record(ok, 'wireframes: a quote from a frame file is found, an invented one is not',
           f'kept {kept[0]["rule"]} in {os.path.basename(kept[0]["file"])} · rejected 1' if kept else 'nothing kept')
    # prototype: a quote from a page
    root = fresh(tmp, 'build-prototype', 'page-quote')
    proto = os.path.join(root, 'perfect/prototype')
    full = all_pass(proto, T, root, 'prototype')
    walk = open(os.path.join(proto, 'WALKTHROUGH.md'), encoding='utf-8').read()
    page_only = next(q for q in quotes(os.path.join(proto, 'index.html')) if q not in walk)
    full[0].update(quote=page_only)
    code, out, _ = call(proto, '--judgments', dump(full, os.path.join(tmp, 'pq.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/prototype'), judged=True)
    got = [p for p in rep['judgments']['passed'] if p['quote'] == page_only]
    record(code == 0 and rep['status'] == 'Ready' and got and got[0]['file'].endswith('index.html'),
           'prototype: a quote from index.html is found', f'"{page_only[:40]}" in {os.path.basename(got[0]["file"]) if got else "?"}')
    code2, out2, _ = call(os.path.join(proto, 'WALKTHROUGH.md'), today=T)
    record(code2 == 0 and 'reviews/prototype.rules.md' in out2.replace(os.sep, '/'), 'prototype: WALKTHROUGH.md and the folder are one target')
    # ADR folder: each ADR is judged; another ADR's text does not answer for it
    root = fresh(tmp, 'log-decision', 'per-adr')
    adr = os.path.join(root, 'perfect/adr')
    full = all_pass(adr, T, root, 'adr')
    units = sorted({r['unit'] for r in full})
    one = [r for r in full if r['unit'] == units[0]]
    code, out, _ = call(adr, '--judgments', dump(one, os.path.join(tmp, 'one.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    miss = rep['judgments']['missing']
    record(code == 1 and rep['status'] == 'Needs work' and len(miss) == len(one) and all(m.startswith(units[1]) for m in miss),
           'ADR folder: judging one ADR leaves the other unanswered', f'{rep["judgments"]["answered"]}/{rep["judgments"]["criteria"]} · missing {miss[0]} … {miss[-1]}')
    other = next(r['quote'] for r in full if r['unit'] == units[1] and r['quote'] not in open(
        next(os.path.join(adr, f) for f in os.listdir(adr) if f.startswith(units[0] + '-')), encoding='utf-8').read())
    swapped = [dict(r) for r in full]
    swapped[0]['quote'] = other
    nounit = [dict(r) for r in full]
    del nounit[1]['unit']
    code, _, _ = call(adr, '--judgments', dump(swapped, os.path.join(tmp, 'sw.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    code2, _, _ = call(adr, '--judgments', dump(nounit, os.path.join(tmp, 'nu.json')), today=T)
    rep2 = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    record(code == 1 and len(rep['judgments']['rejected']) == 1 and 'not found' in rep['judgments']['rejected'][0]
           and code2 == 1 and len(rep2['judgments']['rejected']) == 1 and '`unit`' in rep2['judgments']['rejected'][0],
           'ADR folder: a quote from another ADR, or no `unit`, is rejected')
    # the same quote under many passes is told to the person at the gate (a Note, not a verdict)
    lazy = [dict(r, quote=next(x['quote'] for x in full if x['unit'] == r['unit'])) for r in full]
    code, _, _ = call(adr, '--judgments', dump(lazy, os.path.join(tmp, 'lazy.json')), today=T)
    rep = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    record(code == 0 and rep['status'] == 'Ready' and len([f for f in rep['findings'] if f['rule'] == 'R03' and f['grade'] == 'Note']) == len(units),
           'one quote under every pass is flagged with a Note per ADR')
    # stub: one row per criterion and, on a folder, per ADR
    code, out, err = call(adr, '--stub', today=T)
    rows = json.loads(out)
    record(len(rows) == 9 * len(units) and {r['unit'] for r in rows} == set(units) and 'pass included' in err,
           'stub: ADR folder lists every criterion per ADR', f'{len(rows)} rows for {len(units)} ADRs')
    # history for a registered type: since-last-run compares judged review to judged review
    code, _, _ = call(adr, '--judgments', dump(full, os.path.join(tmp, 'full2.json')), today=T)
    a1 = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    code, _, _ = call(adr, '--judgments', dump(full, os.path.join(tmp, 'full2.json')), today=T)
    a2 = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    record(a1['status'] == 'Ready' and a2['since_last_run'] == {'new': 0, 'resolved': 0} and a1['since_last_run']['resolved'] >= 1,
           'registered type: since last run', f'{a1["since_last_run"]} then {a2["since_last_run"]}')


def test_routing_and_failures(tmp, cd, yaml_ok):
    T = '2026-11-28'
    # an unknown header or a folder that is nothing: exit 2 and the list of types
    odd = os.path.join(tmp, 'odd.md')
    open(odd, 'w', encoding='utf-8').write('---\ndoc_type: memo\napp: x\n---\n\n# Memo\n')
    code, out, err = call(odd, today=T)
    record(code == 2 and all(t in err for t in ('brief', 'prd', 'adr', 'wireframes', 'prototype', 'mvp-slice', 'rollout')),
           'unknown doc_type exits 2 and lists the types', err.strip()[:70])
    os.makedirs(os.path.join(tmp, 'nothing'))
    code, out, err = call(os.path.join(tmp, 'nothing'), today=T)
    record(code == 2 and 'WALKTHROUGH.md' in err, 'a folder that is no prototype and no ADR set exits 2')
    if yaml_ok:
        root = fresh(tmp, 'run-program', 'by-name')
        shutil.copy(os.path.join(root, 'perfect/plan.yaml'), os.path.join(root, 'perfect/wave.yml'))
        code, out, err = call(os.path.join(root, 'perfect/wave.yml'), today=None)
        rep = load(os.path.join(root, 'perfect/reviews/wave'))
        record(code == 0 and rep and rep['doc_type'] == 'program' and rep['rule_pass']['checker'].endswith('check_plan.py'),
               'a plan is routed by its file name (*.yaml, *.yml)', out.splitlines()[0] if out else err.strip())
    # the rule checker did not run: no verdict, no record. A fake skills tree stands in for a broken maker.
    fake = os.path.join(tmp, 'fake-skills')
    shutil.copytree(os.path.join(SKILLS, 'review-doc', 'tools'), os.path.join(fake, 'review-doc', 'tools'), ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(os.path.join(SKILLS, 'review-doc', 'reference'), os.path.join(fake, 'review-doc', 'reference'))
    os.makedirs(os.path.join(fake, 'log-decision', 'tools'))
    script = os.path.join(fake, 'review-doc', 'tools', 'check_doc.py')
    root = fresh(tmp, 'log-decision', 'fake-maker')
    adr = os.path.join(root, 'perfect/adr')
    full = dump(all_pass(adr, T, root, 'adr'), os.path.join(tmp, 'fk.json'))
    bodies = {
        'a checker that crashes': ('raise RuntimeError("boom")\n', 2),
        'a checker that exits 2': ('import sys\nprint("!! cannot read it", file=sys.stderr)\nsys.exit(2)\n', 2),
        'a checker that prints no JSON and exits 0': ('print("Rules pass")\n', 2),
        'a checker that exits 3 with a report': ('import sys\nprint(\'{"findings": [], "status": "Rules pass"}\')\nsys.exit(3)\n', 2),
    }
    for label, (body, want) in bodies.items():
        open(os.path.join(fake, 'log-decision', 'tools', 'check_adr.py'), 'w', encoding='utf-8').write(body)
        code, out, err = call(adr, '--judgments', full, today=T, script=script)
        made = os.path.exists(os.path.join(root, 'perfect/reviews'))
        record(code == want and not made and 'Ready' not in out and 'Rules pass' not in out and 'Traceback' not in err,
               f'{label}: exit 2, no record', err.strip().splitlines()[-1][:60] if err.strip() else '')
    open(os.path.join(fake, 'log-decision', 'tools', 'check_adr.py'), 'w', encoding='utf-8').write(
        'import sys\nprint(\'{"findings": [], "status": "Needs work", "counts": {"Fix": 1}}\')\nsys.exit(1)\n')
    code, out, err = call(adr, '--judgments', full, today=T, script=script)
    rep = load(os.path.join(root, 'perfect/reviews/adr'), judged=True)
    record(code == 1 and rep['status'] == 'Needs work' and 'R02' in rules(rep, 'Fix'),
           'a checker that fails with no Fix finding: R02, Needs work', out.splitlines()[0] if out else '')
    open(os.path.join(fake, 'log-decision', 'tools', 'check_adr.py'), 'w', encoding='utf-8').write(
        'import json\nprint(json.dumps({"findings": [{"rule": "D99", "grade": "Severe", "where": "x", "message": "y"}]}))\n')
    code, out, err = call(adr, today=T, script=script)
    rep = load(os.path.join(root, 'perfect/reviews/adr'))
    record(code == 1 and rules(rep, 'Fix') == {'D99'}, 'a finding with an unknown grade counts as a Fix')


def test_rubrics(cd):
    """review-doc's rubric is the copy the reviewer loads; it must say what the maker's criteria say."""
    def blocks(path, lo=1, hi=99):
        text = open(path, encoding='utf-8').read()
        out = {}
        for part in re.split(r'(?m)^(?=### J\d+ )', text)[1:]:
            part = re.split(r'(?m)^## ', part)[0]
            m = re.match(r'### (J(\d+)) ', part)
            if lo <= int(m.group(2)) <= hi:
                out[m.group(1)] = ' '.join(part.split())
        return out
    ref = os.path.join(SKILLS, 'review-doc', 'reference')
    pairs = [('adr', 'log-decision', 1, 99), ('wireframes', 'draw-wireframes', 1, 99), ('prototype', 'build-prototype', 1, 99),
             ('mvp-slice', 'slice-mvp', 1, 99), ('program', 'run-program', 1, 7), ('rollout', 'run-program', 8, 10)]
    for kind, maker, lo, hi in pairs:
        mine = blocks(os.path.join(ref, f'rubric_{kind}.md'))
        theirs = blocks(os.path.join(SKILLS, maker, 'reference', 'review_rules.md'), lo, hi)
        drift = sorted(k for k in set(mine) | set(theirs) if mine.get(k) != theirs.get(k))
        record(mine == theirs and len(mine) == len(cd.criteria(kind)) > 0, f'rubric_{kind}.md = {maker}\'s criteria, word for word',
               f'{", ".join(mine)}' if not drift else f'differs: {drift}')
    record([c[0] for c in cd.criteria('prd')] == [f'J{i}' for i in range(1, 10)] and len(cd.criteria('brief')) == 6,
           'rubric_prd.md has J1–J9, rubric_brief.md J1–J6')
    record(all(os.path.isfile(os.path.join(SKILLS, s['checker'])) for s in cd.REGISTRY.values()),
           'every registered checker exists', ', '.join(sorted(cd.REGISTRY)))


def main():
    expected = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))
    cd = load_checker()
    tmp = tempfile.mkdtemp()
    for d in ('perfect', 'broken'):
        shutil.copytree(os.path.join(EX, d), os.path.join(tmp, d))
    os.makedirs(os.path.join(tmp, 'sdlc'))          # marks the temp folder as the repo root
    test_fixtures(tmp, expected)
    test_merge_and_history(tmp)
    test_own_findings(tmp)
    test_prd_rules(tmp)
    roots, yaml_ok = test_registry(tmp, expected, cd)
    test_never_ready(tmp, cd, yaml_ok)
    test_quotes_and_units(tmp, cd)
    test_routing_and_failures(tmp, cd, yaml_ok)
    test_rubrics(cd)
    # hand-verified 2026-11-29, under test since 2026-11-30: the suite leaves no __pycache__ in review-doc or _shared
    here = os.path.dirname(os.path.abspath(__file__))
    left = [d for d in (here, os.path.join(here, '..', '..', '_shared')) if os.path.isdir(os.path.join(d, '__pycache__'))]
    record(not left, 'no __pycache__ left in review-doc/tools or _shared', str(left))
    print('\n'.join(LINES))
    shutil.rmtree(tmp)
    if FAILURES:
        print('\n'.join('  ✗ ' + f for f in FAILURES))
        print(f'{len(FAILURES)} of {sum(1 for l in LINES if l[:4] in ("PASS", "FAIL"))} checks failed')
        sys.exit(1)
    print(f'all {sum(1 for l in LINES if l.startswith("PASS"))} checks pass')


if __name__ == '__main__':
    main()
