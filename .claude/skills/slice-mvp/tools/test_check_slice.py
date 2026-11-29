#!/usr/bin/env python3
"""Runs check_slice.py on the perfect and broken fixtures and fails if the results drift from examples/expected.json.
Then mutates a copy of the perfect fixture one defect at a time and proves each rule fires on its own, and checks the
--uat-stub and --order outputs that the maker and plan-program read.
Usage: python3 -I tools/test_check_slice.py   (exit 0 = all pass)"""
import json, os, shutil, subprocess, sys, tempfile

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

    # no PRD → exit 2
    doc = fresh(tmp, 'noprd')
    os.remove(os.path.join(os.path.dirname(doc), '01-prd.md'))
    code, _, _ = run(doc)
    lines.append(f'{"PASS" if code == 2 else "FAIL"}  no PRD                                      exit {code} (expected 2)')
    if code != 2:
        failures.append(f'no PRD: exit {code}')

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
