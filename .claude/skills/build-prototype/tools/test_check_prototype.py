#!/usr/bin/env python3
"""Runs check_prototype.py on the perfect and broken fixtures and fails if the results drift from examples/expected.json.
Then mutates a copy of the perfect fixture one defect at a time and proves each rule fires on its own, and that the
safe demo patterns (example.com, 555-01xx, palette colors as tokens) do not fire.
Usage: python3 -I tools/test_check_prototype.py   (exit 0 = all pass)"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, '..', 'examples')
CHECK = os.path.join(HERE, 'check_prototype.py')
TODAY = '2026-11-28'


def run(proto):
    out = os.path.join(os.path.dirname(proto), 'out.json')
    p = subprocess.run([sys.executable, '-I', CHECK, proto, '--today', TODAY, '--quiet', '--json', out], capture_output=True, text=True)
    rep = json.load(open(out)) if os.path.exists(out) else None
    if os.path.exists(out):
        os.remove(out)
    return p.returncode, rep, p.stderr


def rules(rep, grade):
    return {f['rule'] for f in rep['findings'] if f['grade'] == grade}


def edit(path, old, new, count=1):
    s = open(path, encoding='utf-8').read()
    assert old in s, f'mutation anchor not found in {path}: {old[:40]}'
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, count))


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
        fixes, checks = rules(rep, 'Fix'), rules(rep, 'Check')
        cov = f'{rep["coverage"]["covered"]} of {rep["coverage"]["stories"]}'
        probs = []
        if exp['fix'] == [] and fixes:
            probs.append(f'unexpected Fix {sorted(fixes)}')
        if exp.get('check') == [] and checks:
            probs.append(f'unexpected Check {sorted(checks)}')
        if set(exp['fix']) - fixes:
            probs.append(f'expected Fix not reported {sorted(set(exp["fix"]) - fixes)}')
        if set(exp.get('check', [])) - checks:
            probs.append(f'expected Check not reported {sorted(set(exp["check"]) - checks)}')
        if rep['status'] != exp['status']:
            probs.append(f'status {rep["status"]}, expected {exp["status"]}')
        if cov != exp['coverage']:
            probs.append(f'coverage {cov}, expected {exp["coverage"]}')
        if code != exp['exit']:
            probs.append(f'exit {code}, expected {exp["exit"]}')
        failures += [f'{rel}: {p}' for p in probs]
        lines.append(f'{"FAIL" if probs else "PASS"}  {rel:18} {rep["status"]:10} Fix {rep["counts"]["Fix"]:>2} · Check {rep["counts"]["Check"]:>2} · coverage {cov} · exit {code}')

    # one defect at a time on a fresh copy of the perfect fixture: (name, file, old, new, rule that must fire as Fix)
    P = 'prototype/index.html'
    cases = [
        ('websocket in app.js', 'prototype/app.js', '(function () {', '(function () {\n  var ws = new WebSocket("wss://demo.invalid");', 'PT05'),
        ('remote script tag', P, '<script src="app.js"></script>', '<script src="https://cdn.example.com/x.js"></script><script src="app.js"></script>', 'PT05'),
        ('remote font in css', 'prototype/styles.css', ':root {', '@import url("https://fonts.example.com/dm.css");\n:root {', 'PT05'),
        ('mailto link', P, '<a class="btn secondary" href="#home">Cancel</a>', '<a class="btn secondary" href="mailto:help@example.com">Cancel</a>', 'PT05'),
        ('palette rgb outside a token', 'prototype/styles.css', '.btn.secondary {', '.x { color: rgb(255, 194, 32); }\n.btn.secondary {', 'PT07'),
        ('footer removed', P, '<footer>Independent work, not affiliated with Walmart.</footer>', '<footer>Demo</footer>', 'PT07'),
        ('duplicate screen id', P, 'id="past-error"', 'id="booked-4a"', 'PT02'),
        ('missing local file', P, 'href="styles.css"', 'href="style.css"', 'PT04'),
        ('frame path wrong', P, 'data-frame="../wireframes/st-03-day.svg"', 'data-frame="../wireframes/st-03.svg"', 'PT04'),
        ('real-looking phone in walkthrough', 'prototype/WALKTHROUGH.md', '## Not in this prototype', 'Call +44 20 7946 1234.\n\n## Not in this prototype', 'PT06'),
        ('story lost its screen', P, 'data-st="ST-03"', 'data-st="ST-01"', 'PT03'),
        ('no failure path', 'prototype/WALKTHROUGH.md', 'Kind: failure', 'Kind: happy', None),
        ('expired confirm', 'prototype/WALKTHROUGH.md', 'by 2026-12-04', 'by 2026-11-01', None),
    ]
    for name, f, old, new, rule in cases:
        d = os.path.join(tmp, 'case')
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(os.path.join(EX, 'perfect'), d)
        for fn in ('prototype/WALKTHROUGH.md', '02-wireframes.md', '01-prd.md'):
            edit(os.path.join(d, fn), 'perfect/', 'case/') if 'perfect/' in open(os.path.join(d, fn)).read() else None
        edit(os.path.join(d, f), old, new, -1 if name == 'no failure path' else 1)
        code, rep, err = run(os.path.join(d, 'prototype'))
        if name == 'no failure path':
            ok = rep and any(x['rule'] == 'PT09' and 'No failure path' in x['message'] for x in rep['findings'])
        elif name == 'expired confirm':
            ok = rep and 'C04' in rules(rep, 'Check') and rep['status'] == 'Rules pass'
        else:
            ok = rep is not None and rule in rules(rep, 'Fix') and code == 1
        lines.append(f'{"PASS" if ok else "FAIL"}  mutation: {name:34} → {rule or ("PT09" if "failure" in name else "C04 Check")}')
        if not ok:
            failures.append(f'mutation "{name}": got {sorted((x["rule"], x["grade"]) for x in (rep or {}).get("findings", []))} exit {code} {err.strip()}')

    # safe demo patterns must stay quiet
    d = os.path.join(tmp, 'safe')
    shutil.copytree(os.path.join(EX, 'perfect'), d)
    for fn in ('prototype/WALKTHROUGH.md', '02-wireframes.md', '01-prd.md'):
        edit(os.path.join(d, fn), 'perfect/', 'safe/')
    edit(os.path.join(d, P), 'Tap a free slot to book it.', 'Tap a free slot to book it. Help: rooms@example.com, 555-0142, 2026-12-04, 10:00–11:00.')
    code, rep, _ = run(os.path.join(d, 'prototype'))
    ok = code == 0 and not rep['findings']
    lines.append(f'{"PASS" if ok else "FAIL"}  safe patterns stay quiet          example.com · 555-01xx · dates · palette as tokens')
    if not ok:
        failures.append(f'safe patterns: {[(x["rule"], x["message"]) for x in rep["findings"]]}')

    # no PRD → exit 2
    d = os.path.join(tmp, 'noprd')
    shutil.copytree(os.path.join(EX, 'perfect'), d)
    os.remove(os.path.join(d, '01-prd.md'))
    edit(os.path.join(d, 'prototype/WALKTHROUGH.md'), 'prd: perfect/01-prd.md', 'prd: noprd/01-prd.md')
    code, _, _ = run(os.path.join(d, 'prototype'))
    lines.append(f'{"PASS" if code == 2 else "FAIL"}  no PRD                              exit {code} (expected 2)')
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
