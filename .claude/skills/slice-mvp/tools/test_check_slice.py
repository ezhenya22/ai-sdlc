#!/usr/bin/env python3
"""Runs check_slice.py on the perfect and broken fixtures and fails if the results drift from examples/expected.json.
Then mutates a copy of the perfect fixture one defect at a time and proves each rule fires on its own, proves that
sound inputs the first version failed now pass, and checks the --uat-stub and --order outputs that the maker and
plan-program read. The "review 2026-11-28" cases are the independent reviewers' repros, reduced (findings B5–B8, B11,
A8 in logs/raw/2026-11-28-build/review-findings.md).
Usage: python3 -I tools/test_check_slice.py   (exit 0 = all pass)"""
import json, os, re, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True        # a test leaves no __pycache__ behind

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, '..', 'examples')
CHECK = os.path.join(HERE, 'check_slice.py')
TODAY = '2026-11-28'


def run(doc, *extra):
    out = os.path.join(os.path.dirname(doc), 'out.json')
    p = subprocess.run([sys.executable, '-I', CHECK, doc, '--today', TODAY, '--quiet', '--json', out, *extra], capture_output=True, text=True)
    rep = json.load(open(out)) if os.path.exists(out) else None
    if os.path.exists(out):
        os.remove(out)
    return p.returncode, rep, p.stdout + p.stderr


def rules(rep, grade):
    return {f['rule'] for f in rep['findings'] if f['grade'] == grade}


def cov(rep):
    c = rep['coverage']
    return f'in {c["in"]} · out {c["out"]} · Must in {c["must_in"]} of {c["must"]} · UAT {c["uat_covered"]} of {c["acs_in"]}'


def fresh(tmp, name):
    d = os.path.join(tmp, name)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.join(EX, 'perfect'), d)
    for fn in ('03-mvp-slice.md', '01-prd.md'):
        p = os.path.join(d, fn)
        text = open(p, encoding='utf-8').read()          # read first: open(p, 'w') truncates
        open(p, 'w', encoding='utf-8').write(text.replace('perfect/', f'{name}/'))
    return os.path.join(d, '03-mvp-slice.md')


def sib(doc, name):
    """A file beside the slice: 'prd' → 01-prd.md, 'gate' → gates/G3.md, 'slice' → the slice itself."""
    return {'slice': doc, 'prd': os.path.join(os.path.dirname(doc), '01-prd.md'),
            'gate': os.path.join(os.path.dirname(doc), 'gates', 'G3.md')}[name]


def tool(doc, *args):
    return subprocess.run([sys.executable, '-I', CHECK, doc, *args], capture_output=True, text=True)


# strings of the perfect fixture that the review cases mutate
IN2 = '| ST-02 | No silent overwrite | REQ-02 | Must | Overwrites are what cause collisions (M-01) |\n'
OUT3 = "| Release 2, or sooner if the coordinator asks for it during the pilot |\n"
B1 = '| 1 | ST-01 | Book a free room | — | WS-01 App |'
B2 = '| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 Data |\n'
U3 = '| 3 | AC-02.1 | From a second lead\'s sign-in, try to book the held 4A slot; see "Booked by Dana" and the booking is refused | Facilities coordinator (did not build it) |\n'
RUN = 'Facilities coordinator (did not build it)'
DOD = ['- Tests are written from the acceptance criteria; each test name starts with its AC id (`AC-01.1 …`), and all pass in CI.\n',
       '- `review-code` has run in a fresh context (never the author) and reports 0 Fix findings.\n',
       '- The trace reads N of N for the story: requirement → story → AC → test → commit that cites the ST id.\n']
DECISION = '| Decision | **Approved. Slice MVP 1 from the three stories as shown.** |'
REQ_HEAD = '| Id | Requirement | Priority | Traces to |'


def must_out(reason, back):
    """ST-02 (the only story of Must REQ-02) moves to Stories out with this reason and this "comes back when"."""
    return [('slice', IN2, ''), ('slice', B2, ''), ('slice', U3, ''),
            ('slice', OUT3, OUT3 + f'| ST-02 | No silent overwrite | REQ-02 | Must | {reason} | {back} |\n')]


def all_runners(new):
    return [('slice', RUN, new)] * 3


def edit(path, old, new):
    s = open(path, encoding='utf-8').read()
    assert old in s, f'mutation anchor not found: {old[:50]}'
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1))


def main():
    expected = json.load(open(os.path.join(EX, 'expected.json')))
    tmp = tempfile.mkdtemp()
    for d in ('perfect', 'broken'):
        shutil.copytree(os.path.join(EX, d), os.path.join(tmp, d))
    os.makedirs(os.path.join(tmp, 'sdlc'))          # marks the temp folder as the repo root, as in review-doc's test
    failures, lines = [], []
    for rel, exp in expected.items():
        if rel.startswith('_'):
            continue
        code, rep, err = run(os.path.join(tmp, rel))
        if rep is None:
            failures.append(f'{rel}: no report ({err.strip()})'); continue
        fixes, checks, probs = rules(rep, 'Fix'), rules(rep, 'Check'), []
        if exp['fix'] == [] and fixes:
            probs.append(f'unexpected Fix {sorted(fixes)}')
        if exp.get('check') == [] and checks:
            probs.append(f'unexpected Check {sorted(checks)}')
        if set(exp['fix']) - fixes:
            probs.append(f'expected Fix not reported {sorted(set(exp["fix"]) - fixes)}')
        if set(exp.get('check', [])) - checks:
            probs.append(f'expected Check not reported {sorted(set(exp["check"]) - checks)}')
        for k, got in (('status', rep['status']), ('coverage', cov(rep)), ('cycle', rep['coverage']['cycle']), ('exit', code)):
            if got != exp[k]:
                probs.append(f'{k} {got}, expected {exp[k]}')
        failures += [f'{rel}: {p}' for p in probs]
        lines.append(f'{"FAIL" if probs else "PASS"}  {rel:24} {rep["status"]:10} Fix {rep["counts"]["Fix"]:>2} · Check {rep["counts"]["Check"]:>2} · {cov(rep)} · exit {code}')

    # one defect at a time on a fresh copy of the perfect fixture: (name, old, new, rule that must fire as Fix)
    S = '| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 Data |'
    cases = [
        ('three-story cycle', S, '| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 Data |\n| 3 | ST-03 | Facilities day view | ST-02 | WS-01 App |', 'S06'),
        ('dependency built later', '| 1 | ST-01 | Book a free room | — | WS-01 App |', '| 1 | ST-01 | Book a free room | ST-02 | WS-01 App |', 'S06'),
        ('in-story missing from build order', S + '\n', '', 'S06'),
        ('Must story dropped', '| ST-02 | No silent overwrite | REQ-02 | Must | Overwrites are what cause collisions (M-01) |\n', '', 'S03'),
        ('out reason blank', "| It does not reduce collisions; the coordinator can open each room's day in ST-01 for the pilot (owner's decision) |", '|  |', 'S05'),
        ('risk owner blank', '| WS-02 Data lead |', '|  |', 'S07'),
        ('UAT step missing', '| 2 | AC-01.2 |', '| 2 | AC-01.9 |', 'S10'),
        ('UAT run by the builder', '| Facilities coordinator (did not build it) |\n| 2', '| build-story agent |\n| 2', 'S10'),
        ('no review-code in DoD', '`review-code` has run in a fresh context (never the author)', 'Code is reviewed', 'S08'),
        ('no non-builder in release criteria', 'run by a non-builder, ', '', 'S09'),
        ('change control loses the owner', 'the owner decides', 'it is discussed', 'S11'),
        ('CR row without impact', '| — | None yet | — | — |', '| CR-01 | Add desk booking |  | confirm — Dana Example, by 2026-12-04 |', 'S11'),
        ('priority drifts from the PRD', '| REQ-01 | Must | Without it', '| REQ-01 | Should | Without it', 'S02'),
    ]
    # review 2026-11-28: broken inputs that passed. (name, [(file, old, new) …], rule that must fire as Fix)
    review_broken = [
        ('B5 runner "The developer who wrote it"', all_runners('The developer who wrote it'), 'S10'),
        ('B5 runner "Developer"', all_runners('Developer'), 'S10'),
        ('B5 runner "AI build agent"', all_runners('AI build agent'), 'S10'),
        ('B5 runner "The author"', all_runners('The author'), 'S10'),
        ('B5 end-to-end pass run by the build skill', [('slice', '· run by the facilities coordinator (did not build it)', '· run by Claude (build-story)')], 'S10'),
        ('B5 end-to-end pass with no runner', [('slice', ' · run by the facilities coordinator (did not build it)', '')], 'S10'),
        ('B6 Must out, reason "."', must_out('.', 'Release 2'), 'S03'),
        ('B6 Must out, reason "no time"', must_out('no time', 'Release 2'), 'S03'),
        ('B6 Must out, a reason but no wave', must_out('The pilot runs with one lead per room, so nothing can be overwritten yet', 'later'), 'S03'),
        ('B6 no requirement readable in the PRD', [('prd', '| REQ-01 |', '| R1 |'), ('prd', '| REQ-02 |', '| R2 |'), ('prd', '| REQ-03 |', '| R3 |')], 'S03'),
        ('B6 PRD requirement id "REQ-2" not read', [('prd', '| REQ-02 |', '| REQ-2 |')], 'S03'),
        ('B6 PRD priority "High" cannot be counted', [('prd', 'cannot be taken by someone else | Must |', 'cannot be taken by someone else | High |')], 'S03'),
        ('B6 PRD story heading "### ST-3" not read', [('prd', '### ST-03 — Facilities day view', '### ST-3 — Facilities day view')], 'S04'),
        ('B6 in-story with no readable criterion', [('prd', '- **AC-02.1** Given', '- Given')], 'S10'),
        ('B7 build-order title differs from the PRD', [('slice', B2, '| 2 | ST-02 | Payments integration | ST-01 | WS-02 Data |\n')], 'S06'),
        ('B7 build-order title empty', [('slice', B2, '| 2 | ST-02 |  | ST-01 | WS-02 Data |\n')], 'S06'),
        ('B7 dependency "ST-1" is not an id', [('slice', B2, '| 2 | ST-02 | No silent overwrite | ST-1 | WS-02 Data |\n')], 'S06'),
        ('B8 header owner is template text', [('slice', 'owner: Dana Example (facilities lead)', 'owner: <person who decides at gate G4>')], 'C03'),
        ('B8 G5 owner is template text', [('slice', 'Go / no-go at G5: Dana Example (facilities lead).', 'Go / no-go at G5: <person who decides at gate G5>.')], 'C03'),
        ('B8 one-word template text "<role>"', [('slice', '| WS-02 Data lead |', '| <role> |')], 'C03'),
        ('B8 mustache template text', [('slice', '# Room booking: MVP 1 slice', '# {{App name}}: MVP 1 slice')], 'C03'),
        ('B11 definition of done says "no tests, no review-code, no trace"',
         [('slice', DOD[0], '- Merged is done: no tests from the AC, no review-code, no fresh reviewer, no trace.\n'), ('slice', DOD[1], ''), ('slice', DOD[2], '')], 'S08'),
        ('B11 definition of done: tests "not required"', [('slice', DOD[0], '- Tests named by AC id are not required for a spike.\n')], 'S08'),
        ('B11 definition of done: trace without N of N', [('slice', DOD[2], '- The trace exists.\n')], 'S08'),
        ('B11 G3 sent back', [('gate', DECISION, '| Decision | **Sent back; cannot be approved until the day view is shown.** |')], 'S01'),
        ('B11 G3 pending', [('gate', DECISION, '| Decision | Pending: to be approved after the second walkthrough |')], 'S01'),
        ('B11 G3 record has no decision', [('gate', DECISION + '\n', '')], 'S01'),
        ('A8 confirm-by 2026-02-30', [('slice', '| Dana Example | 2026-12-04 |', '| confirm — Dana Example, by 2026-02-30 | 2026-12-04 |')], 'C04'),
        ('one UAT row for three criteria', [('slice', '| 2 | AC-01.2 | Try to book a slot that has passed; see "That time has passed" and nothing is booked | Facilities coordinator (did not build it) |\n', ''),
                                            ('slice', U3, ''), ('slice', '| 1 | AC-01.1 |', '| 1 | AC-01.1, AC-01.2, AC-02.1 |')], 'S10'),
        ('UAT step text blank', [('slice', '| 1 | AC-01.1 | Book room 4A for 10:00 to 11:00; the slot shows your name |', '| 1 | AC-01.1 |  |')], 'S10'),
        ('in-row with no requirement', [('slice', '| ST-02 | No silent overwrite | REQ-02 | Must | Over', '| ST-02 | No silent overwrite |  | Must | Over')], 'S02'),
        ('slice and PRD name different apps', [('slice', 'app: room-booking', 'app: travel')], 'S01'),
    ]
    for name, edits, rule in review_broken:
        doc = fresh(tmp, 'case')
        for f, old, new in edits:
            edit(sib(doc, f), old, new)
        code, rep, err = run(doc)
        ok = rep is not None and rule in rules(rep, 'Fix') and code == 1 and 'Traceback' not in err
        lines.append(f'{"PASS" if ok else "FAIL"}  review 2026-11-28, must fail: {name[:58]:58} → {rule}')
        if not ok:
            failures.append(f'review case "{name}": exit {code}, got {sorted((f["rule"], f["grade"], f["message"][:50]) for f in (rep or {}).get("findings", []))} {err.strip()}')
    doc = fresh(tmp, 'case')                          # B11: no gate record at all
    os.remove(sib(doc, 'gate'))
    code, rep, err = run(doc)
    ok = rep is not None and code == 1 and any(f['rule'] == 'S01' and 'no record' in f['message'] for f in rep['findings'])
    lines.append(f'{"PASS" if ok else "FAIL"}  review 2026-11-28, must fail: {"B11 no gates/G3.md":58} → S01')
    if not ok:
        failures.append(f'no G3 record: exit {code} {err.strip()}')

    # review 2026-11-28: sound inputs that failed. (name, edits, Check rules allowed) → exit 0, no Fix, no other Check
    review_sound = [
        ('B5 runner "Travel agent at the approved agency"', all_runners('Travel agent at the approved agency'), set()),
        ('B5 runner "QA lead, a non-builder"', all_runners('QA lead, a non-builder'), set()),
        ('B5 runner "Travel policy author"', all_runners('Travel policy author'), set()),
        ('B5 runner "Finance operating model lead"', all_runners('Finance operating model lead'), set()),
        ('B5 runner "A developer from another team, did not build it"', all_runners('A developer from another team, did not build it'), set()),
        ('B6 PRD header "| REQ | Requirement |" is read', [('prd', REQ_HEAD, '| REQ | Requirement | Priority | Traces to |')], set()),
        ('B6 PRD priority "**Must**" is read', [('prd', 'cannot be taken by someone else | Must |', 'cannot be taken by someone else | **Must** |')], set()),
        ('B6 Must out with the owner\'s reason and its wave: a Check',
         must_out('The pilot runs with one lead per room, so nothing can be overwritten yet (owner\'s decision)', 'Wave 2, before a second lead joins'), {'S03'}),
        ('B7 dependencies "ST-01, DEP-03, ADR-002"', [('slice', B2, '| 2 | ST-02 | No silent overwrite | ST-01, DEP-03, ADR-002 | WS-02 Data |\n')], set()),
        ('B7 dependency with a note in brackets', [('slice', B2, '| 2 | ST-02 | No silent overwrite | ST-01 (needs the booking table) | WS-02 Data |\n')], set()),
        ('B8 a kept template comment',
         [('slice', '## UAT plan\n', '## UAT plan\n<!-- One row per AC of every in-story. Generate the rows with:\n     check_slice.py docs/<app-folder>/03-mvp-slice.md --uat-stub (<what happens>) -->\n')], set()),
        ('B8 an HTML line break and a link', [('slice', 'Load the list from facilities before UAT', 'Load the list<br>from <https://example.com/rooms> before UAT')], set()),
        ('B11 definition of done worded "not done until …"',
         [('slice', DOD[0], '- A story is not done until its tests, each named by its AC id, pass in CI.\n')], set()),
        ('B11 G3 "Approved, with conditions"', [('gate', DECISION, '| Decision | **Approved, with conditions carried into the slice** |')], set()),
        ('B11 G3 record with a later table headed Decision', [('gate', '| Decision | Her reason |', '| Decision | Sent back or pending? |')], set()),
        ('release criteria in other words', [('slice', '- UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.',
                                              '- UAT passes: every acceptance criterion of every in-story has its own step, run by QA who built none of it, plus one end-to-end pass.')], set()),
    ]
    for name, edits, allowed in review_sound:
        doc = fresh(tmp, 'case')
        for f, old, new in edits:
            edit(sib(doc, f), old, new)
        code, rep, err = run(doc)
        ok = rep is not None and code == 0 and not rules(rep, 'Fix') and rules(rep, 'Check') == allowed
        if ok and 'Must out' in name:              # the Must that waits is listed for the G4 record, and counted
            ok = [m['req'] for m in rep['must_out']] == ['REQ-02'] and rep['coverage']['must_out'] == 1 and rep['coverage']['must_in'] == 1
        lines.append(f'{"PASS" if ok else "FAIL"}  review 2026-11-28, must pass: {name[:58]:58} → {"Check " + ", ".join(sorted(allowed)) if allowed else "clean"}')
        if not ok:
            failures.append(f'sound case "{name}": exit {code}, got {sorted((f["rule"], f["grade"], f["message"][:60]) for f in (rep or {}).get("findings", []))} {err.strip()}')

    for name, old, new, rule in cases:
        doc = fresh(tmp, 'case')
        if name == 'three-story cycle':      # put ST-03 in so the cycle is the only thing wrong with the build graph
            edit(doc, S, new)
            edit(doc, '| 1 | ST-01 | Book a free room | — | WS-01 App |', '| 1 | ST-01 | Book a free room | ST-03 | WS-01 App |')
            code, rep, err = run(doc)
            ok = rep and any(f['rule'] == 'S06' and 'cycle' in f['message'] for f in rep['findings'])
            rule = 'S06 (cycle)'
        else:
            edit(doc, old, new)
            code, rep, err = run(doc)
            ok = rep is not None and rule in rules(rep, 'Fix') and code == 1
        lines.append(f'{"PASS" if ok else "FAIL"}  mutation: {name:36} → {rule}')
        if not ok:
            failures.append(f'mutation "{name}": got {sorted((f["rule"], f["grade"], f["message"][:50]) for f in (rep or {}).get("findings", []))} {err.strip()}')

    # helper outputs: the UAT stub has one row per in-story AC, in build order; --order is plan-program's input
    doc = fresh(tmp, 'helpers')
    p = subprocess.run([sys.executable, '-I', CHECK, doc, '--uat-stub'], capture_output=True, text=True)
    stub = [l for l in p.stdout.splitlines() if l.startswith('| ') and 'AC-' in l]
    sok = [l.split('|')[2].strip() for l in stub] == ['AC-01.1', 'AC-01.2', 'AC-02.1']
    lines.append(f'{"PASS" if sok else "FAIL"}  --uat-stub                                  {len(stub)} rows, build order')
    if not sok:
        failures.append(f'--uat-stub: {stub}')
    p = subprocess.run([sys.executable, '-I', CHECK, doc, '--order'], capture_output=True, text=True)
    try:
        order = json.loads(p.stdout)
        ook = [(o['order'], o['st'], o['depends_on'], o['workstream']) for o in order] == [(1, 'ST-01', [], 'WS-01'), (2, 'ST-02', ['ST-01'], 'WS-02')]
    except Exception:
        ook, order = False, p.stdout
    lines.append(f'{"PASS" if ook else "FAIL"}  --order (for plan-program)                  {len(order) if ook else "?"} rows')
    if not ook:
        failures.append(f'--order: {order}')

    # review B7: the order keeps DEP-nn and ADR-nnn, prints the PRD's title, and a cycle is an error, not an order
    doc = fresh(tmp, 'helpers')
    edit(doc, B2, '| 2 | ST-02 | Payments integration | ST-01, DEP-03, ADR-002 | WS-02 Data |\n')
    p = tool(doc, '--order')
    try:
        o = json.loads(p.stdout)[1]
        ok = (o['title'], o['depends_on'], o['deps'], o['adrs']) == ('No silent overwrite', ['ST-01'], ['DEP-03'], ['ADR-002'])
    except Exception:
        ok = False
    lines.append(f'{"PASS" if ok else "FAIL"}  --order keeps DEP-nn and ADR-nnn, PRD title')
    if not ok:
        failures.append(f'--order DEP/ADR/title: {p.stdout} {p.stderr}')
    doc = fresh(tmp, 'helpers')
    edit(doc, B1, '| 1 | ST-01 | Book a free room | ST-02 | WS-01 App |')
    for flag in ('--order', '--uat-stub'):
        p = tool(doc, flag)
        ok = p.returncode == 1 and 'ST-01 → ST-02 → ST-01' in p.stderr and not p.stdout.strip()
        lines.append(f'{"PASS" if ok else "FAIL"}  {flag} with a cycle                        exit {p.returncode} (expected 1), cycle named')
        if not ok:
            failures.append(f'{flag} with a cycle: exit {p.returncode} · {p.stdout[:80]} · {p.stderr.strip()}')

    # a PRD in the travel PRD's format: story index table, "Requirement: REQ-nn · Must", bold Given/When/Then bullets,
    # a rules table whose rows have ids. The stub cites the rows a criterion cites; a step that drops them is a Check.
    doc = fresh(tmp, 'helpers')
    prd = sib(doc, 'prd')
    edit(prd, '## User stories\n', '## Rules and limits\n\n| Id | Field | Rule |\n|---|---|---|\n| BR-01 | Start | Not in the past |\n| BR-02 | End | After the start |\n'
              '| BR-03 | Room | Exists |\n| BR-04 | Length | 8 hours or less |\n\n## User stories\n\n| Story | Title | Role | Requirement | Priority |\n|---|---|---|---|---|\n'
              '| ST-01 | Book a free room | Team lead | REQ-01 | Must |\n| ST-02 | No silent overwrite | Team lead | REQ-02 | Must |\n| ST-03 | Facilities day view | Coordinator | REQ-03 | Should |\n')
    edit(prd, 'Requirement: REQ-01\n', 'Requirement: REQ-01 · Must\n\nDepends on: Q-01\n')
    # the question it depends on has an id (2026-11-30: the shared PRD reader refuses a "Depends on" with no such question)
    edit(prd, '| Question | Owner | Answer by |\n|---|---|---|\n| Can facilities', '| Id | Question | Owner | Answer by |\n|---|---|---|---|\n| Q-01 | Can facilities')
    edit(prd, '- **AC-01.1** Given room 4A is free from 10:00 to 11:00, When I book it, Then the slot shows my name.',
              '- **AC-01.1** **Given** room 4A is free and the slot meets BR-01 and BR-04, **When** I book it, **Then** the slot shows my name (AC-03.1 shows the day).')
    edit(prd, '- **AC-01.2** Given I pick a slot in the past, When I try to book it,', '- **AC-01.2** **Given** a value breaks a rule (BR-01 to BR-03), **When** I try to book it,')
    code, rep, err = run(doc)
    p = tool(doc, '--uat-stub')
    cells = [l.split('|')[2].strip() for l in p.stdout.splitlines() if l.startswith('| ') and 'AC-' in l]
    drop = [f['where'] for f in (rep or {}).get('findings', []) if f['rule'] == 'S10' and f['grade'] == 'Check']
    ok = cells == ['AC-01.1 (BR-01, BR-04)', 'AC-01.2 (BR-01 to BR-03)', 'AC-02.1'] and '**' not in p.stdout and code == 0 and drop == ['AC-01.1', 'AC-01.2']
    edit(doc, '| 1 | AC-01.1 |', '| 1 | AC-01.1 (BR-01, BR-04) |')
    edit(doc, '| 2 | AC-01.2 |', '| 2 | AC-01.2 (BR-01 to BR-03) |')
    code, rep, err = run(doc)
    ok = ok and code == 0 and rep['counts'] == {'Fix': 0, 'Check': 0, 'Note': 0} and cov(rep).endswith('UAT 3 of 3')
    lines.append(f'{"PASS" if ok else "FAIL"}  travel-format PRD: --uat-stub cites table rows  {cells}')
    if not ok:
        failures.append(f'travel-format PRD: stub {cells}, row Checks {drop}, exit {code}, {(rep or {}).get("findings")} {p.stderr} {err}')

    # S12 (2026-11-30): a drop order strands nothing that stays, read from the criteria text and the build order
    CUT = 'only booking and protection move it.\n'

    def s12(name, cut_extra, prd_edit=None):
        d = fresh(tmp, name)
        edit(d, CUT, CUT + '\n' + cut_extra + '\n')
        if prd_edit:
            edit(sib(d, 'prd'), *prd_edit)
        code, rep, err = run(d)
        got = sorted((f['grade'], f['where']) for f in (rep or {}).get('findings', []) if f['rule'] == 'S12')
        return code, got, rep, err

    A11 = ('When I book it, Then the slot shows my name.', 'When I book it, Then the slot shows my name and ST-02 protects it.')
    cases_s12 = [
        ('S12 sound: a drop order nobody else names passes', 'Drop order: 1. ST-02. ST-01 never drops.', None, 0, []),
        ('S12 a never-drop story whose build order depends on the drop is a Fix', 'Drop order: 1. ST-01. ST-02 never drops.', None, 1,
         [('Fix', 'ST-02')]),
        ('S12 a never-drop story whose criterion names the drop is a Fix', 'Drop order: 1. ST-02. ST-01 never drops.', A11, 1,
         [('Fix', 'AC-01.1')]),
        ('S12 the same, named in the Cut line as amended on the drop, is a Note', 'Drop order: 1. ST-02, and a drop amends AC-01.1. ST-01 never drops.',
         A11, 0, [('Note', 'AC-01.1')]),
        ('S12 a story not said to never drop: a Check', 'Drop order: 1. ST-02.', A11, 0, [('Check', 'AC-01.1')]),
        ('S12 in the drop order and said to never drop: a Fix', 'Drop order: 1. ST-02. ST-02 never drops.', None, 1, [('Fix', 'ST-02')]),
    ]
    for label, cut_extra, pe, want_code, want in cases_s12:
        code, got, rep, err = s12('s12', cut_extra, pe)
        ok = code == want_code and got == want
        lines.append(f'{"PASS" if ok else "FAIL"}  {label:70} exit {code} · {got}')
        if not ok:
            failures.append(f'{label}: exit {code} (want {want_code}), S12 {got} (want {want}) {err[-200:]}')

    # hand-verified 2026-11-29, under test since 2026-11-30: an "Answer by" date in Open questions is a calendar date
    doc = fresh(tmp, 'answerby')
    t = open(doc, encoding='utf-8').read()
    m = re.search(r'(?ms)^## Open questions\n.*?\n\|[^\n]*\|\s*(\d{4}-\d{2}-\d{2})\s*\|', t)
    if m:
        edit(doc, m.group(0), m.group(0)[:m.start(1) - m.start(0)] + '2026-02-30' + m.group(0)[m.end(1) - m.start(0):])
    code, rep, err = run(doc)
    hit = [f for f in (rep or {}).get('findings', []) if f['rule'] == 'C04' and f['grade'] == 'Fix' and 'not a calendar date' in f['message']]
    ok = bool(m) and bool(hit) and code == 1
    lines.append(f'{"PASS" if ok else "FAIL"}  Open questions answer-by 2026-02-30 is a C04 Fix   exit {code}')
    if not ok:
        failures.append(f'answer-by: anchor {bool(m)}, exit {code}, {(rep or {}).get("findings")} {err}')

    # review A8: a date that is not on the calendar is a message and exit 2, never a traceback
    doc = fresh(tmp, 'helpers')
    p = tool(doc, '--today', '2026-02-30')
    ok = p.returncode == 2 and 'Traceback' not in p.stderr and 'not a calendar date' in p.stderr
    lines.append(f'{"PASS" if ok else "FAIL"}  --today 2026-02-30                          exit {p.returncode} (expected 2), no traceback')
    if not ok:
        failures.append(f'--today 2026-02-30: exit {p.returncode} {p.stderr.strip()[-200:]}')

    # --gates points at a gate folder that is not beside the slice
    doc = fresh(tmp, 'helpers')
    moved = os.path.join(tmp, 'gates-elsewhere')
    shutil.rmtree(moved, ignore_errors=True)
    shutil.move(os.path.dirname(sib(doc, 'gate')), moved)
    c1, r1, _ = run(doc)
    c2, r2, _ = run(doc, '--gates', moved)
    ok = c1 == 1 and 'S01' in rules(r1, 'Fix') and c2 == 0 and r2['coverage']['g3'] == 'passed'
    lines.append(f'{"PASS" if ok else "FAIL"}  --gates DIR                                 exit {c1} without, {c2} with')
    if not ok:
        failures.append(f'--gates: {c1} {c2}')

    # the real travel PRD, any version: read through _shared/prd.py (since 2026-11-30), the slice reader's counts equal
    # the shared reader's, with no problem; Must count from the requirements themselves
    real = os.path.join(HERE, '..', '..', '..', '..', 'docs', 'travel', '01-prd.md')
    if os.path.exists(real):
        sys.path.insert(0, HERE)
        import check_slice
        _, reqs, st, diag = check_slice.load_prd_full(real)
        sp = check_slice.P.parse_prd(real)
        got = (len(reqs), len(st), sum(len(x['acs']) for x in st.values()))
        want = (sp['counts']['requirements'], sp['counts']['stories'], sp['counts']['criteria'])
        musts = sum(1 for r in sp['requirements'].values() if r['priority'] == 'Must')
        ok = got == want and all(got) and sum(1 for r in reqs.values() if r['priority'] == 'Must') == musts \
            and not diag['prd_problems'] and not diag['bad_priority'] and not diag['stray_acs']
        lines.append(f'{"PASS" if ok else "FAIL"}  docs/travel/01-prd.md v{sp["version"]} through the shared reader   '
                     f'{got[0]} requirements ({musts} Must) · {got[1]} stories · {got[2]} criteria')
        if not ok:
            failures.append(f'real PRD: {got} vs shared {want}; {diag["prd_problems"][:3]} {diag["bad_priority"]} {diag["stray_acs"]}')
    else:
        print('SKIP  docs/travel/01-prd.md is absent: its counts were not checked')

    # no PRD → exit 2
    doc = fresh(tmp, 'noprd')
    os.remove(os.path.join(os.path.dirname(doc), '01-prd.md'))
    code, _, _ = run(doc)
    lines.append(f'{"PASS" if code == 2 else "FAIL"}  no PRD                                      exit {code} (expected 2)')
    if code != 2:
        failures.append(f'no PRD: exit {code}')

    # hand-verified 2026-11-29, under test since 2026-11-30: the suite leaves no __pycache__ in the skill folder
    left = [d for d in (HERE, os.path.join(HERE, '..', '..', '_shared')) if os.path.isdir(os.path.join(d, '__pycache__'))]
    lines.append(f'{"PASS" if not left else "FAIL"}  no __pycache__ left in slice-mvp/tools or _shared')
    if left:
        failures.append(f'__pycache__ left in {left}')

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
