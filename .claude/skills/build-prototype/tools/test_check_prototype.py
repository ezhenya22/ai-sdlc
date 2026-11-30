#!/usr/bin/env python3
"""Runs check_prototype.py on the perfect and broken fixtures and fails if the results drift from examples/expected.json.
Then mutates a copy of the perfect fixture one defect at a time and proves each rule fires on its own, and that the
safe demo patterns (example.com, 555-01xx, palette colors as tokens) do not fire.
The second block holds the regressions from the independent review of 2026-11-28 (section B of
logs/raw/2026-11-28-build/review-findings.md): each broken input fails under its rule id, each sound input the old
tool refused now passes, and no input ends in a traceback. The last block proves the fixture frames are in the form
draw-wireframes writes, and that the PRD reader counts the real travel PRD.
Usage: python3 -I tools/test_check_prototype.py   (exit 0 = all pass)"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True     # loading the checker by path must not leave __pycache__ in the skill folder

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
        ('frame path wrong', P, 'data-frame="../wireframes/ST-03-facilities-day-view.html"', 'data-frame="../wireframes/ST-03-day.html"', 'PT04'),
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
            edit(os.path.join(d, fn), 'perfect/', 'case/', -1) if 'perfect/' in open(os.path.join(d, fn)).read() else None
        edit(os.path.join(d, f), old, new, -1 if name == 'no failure path' else 1)
        code, rep, err = run(os.path.join(d, 'prototype'))
        if name == 'no failure path':
            ok = rep and any(x['rule'] == 'PT09' and 'No failure path' in x['message'] for x in rep['findings'])
        elif name == 'expired confirm':
            ok = rep and rules(rep, 'Check') == {'C04'} and rep['status'] == 'Rules pass'
        else:
            ok = rep is not None and rule in rules(rep, 'Fix') and code == 1
        lines.append(f'{"PASS" if ok else "FAIL"}  mutation: {name:34} → {rule or ("PT09" if "failure" in name else "C04 Check")}')
        if not ok:
            failures.append(f'mutation "{name}": got {sorted((x["rule"], x["grade"]) for x in (rep or {}).get("findings", []))} exit {code} {err.strip()}')

    # safe demo patterns must stay quiet
    d = os.path.join(tmp, 'safe')
    shutil.copytree(os.path.join(EX, 'perfect'), d)
    for fn in ('prototype/WALKTHROUGH.md', '02-wireframes.md', '01-prd.md'):
        edit(os.path.join(d, fn), 'perfect/', 'safe/', -1)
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

    # ── regressions from the review of 2026-11-28 ────────────────────────────────────────────────────────────────
    I, W, C, J, M = 'prototype/index.html', 'prototype/WALKTHROUGH.md', 'prototype/styles.css', 'prototype/app.js', 'prototype/manifest.webmanifest'
    TPL = open(os.path.join(HERE, '..', 'assets', 'walkthrough_template.md'), encoding='utf-8').read()
    KEPT_COMMENT = TPL.split('## Paths\n')[1].split('\n\n### Path 1')[0]
    SCROLL = 'window.scrollTo(0, 0);'

    def fresh(name):
        d = os.path.join(tmp, name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(os.path.join(EX, 'perfect'), d)
        for fn in ('prototype/WALKTHROUGH.md', '02-wireframes.md', '01-prd.md'):
            edit(os.path.join(d, fn), 'perfect/', name + '/', -1)
        return d

    def sub(rel, old, new):
        return lambda d: edit(os.path.join(d, rel), old, new)

    def write(rel, data):
        return lambda d: open(os.path.join(d, rel), 'wb').write(data)

    def both(*fns):
        return lambda d: [fn(d) for fn in fns]

    # (finding, name, mutation, rule that must fire as Fix or None when the input is sound, text its message must hold)
    regress = [
        ('B2', 'screen no control leads to', sub(I, 'data-goto="booked-4a"', 'data-goto="home"'), 'PT04', 'cannot be reached'),
        ('B2', 'screen whose only link is removed', sub(I, '<a href="#day-view" data-tab-for="day-view">Day view</a>', ''), 'PT04', 'cannot be reached'),
        ('B2', 'data-next is not navigation', sub(I, '<button class="btn" data-goto="booked-4a">', '<button class="btn" data-next="booked-4a">'), 'PT04', 'is not navigation'),
        ('B2', 'href to an id that is not a screen', both(sub(I, '<h1>Rooms</h1>', '<h1 id="top">Rooms</h1>'), sub(I, 'href="#other-lead"', 'href="#top"')), 'PT04', 'not a screen'),
        ('B3', 'img srcset to a remote address', sub(I, '<h2>Rooms today</h2>', '<h2>Rooms today</h2><img src="icon.svg" srcset="https://cdn.example.org/a.png 2x" alt="">'), 'PT05', 'srcset'),
        ('B3', 'meta refresh to a remote address', sub(I, '<title>', '<meta http-equiv="refresh" content="30;url=https://tracker.example.org/"><title>'), 'PT05', 'content'),
        ('B3', 'onclick window.open of a remote address', sub(I, '<button class="btn" data-goto="booked-4a">', '<button class="btn" data-goto="booked-4a" onclick="window.open(\'https://agency.example.org\')">'), 'PT05', 'onclick'),
        ('B3', 'URL assembled from string parts', sub(J, SCROLL, SCROLL + ' new Image().src = "https://" + "collect.example.org/p.gif";'), 'PT05', 'remote URL'),
        ('B3', 'URL in a template literal', sub(J, SCROLL, SCROLL + ' var h = "collect.example.org"; new Image().src = `https://${h}/p.gif`;'), 'PT05', 'remote URL'),
        ('B3', 'http://localhost in a script', sub(J, SCROLL, SCROLL + ' new Image().src = "http://localhost:54321/rest/v1/x";'), 'PT05', 'remote URL'),
        ('B3', 'manifest start_url remote', sub(M, '"./index.html"', '"https://travel.example.org/app"'), 'PT05', 'start_url'),
        ('B3', 'CSS image-set to a remote address', sub(C, 'footer {', '.x { background-image: image-set("https://cdn.example.org/a.png" 1x); }\nfooter {'), 'PT05', 'remote'),
        ('B4', 'sound: a labeled confirmation number', sub(I, 'Booked. Room 4A', 'Booked. Confirmation 482-915-3307. Room 4A'), None, None),
        ('B4', 'sound: the demo reference format', sub(I, 'Booked. Room 4A', 'Booked. Booking reference: DEMO-7Q4K2M, cost center 100 200 3000. Room 4A'), None, None),
        ('B4', 'sound: icon@2x.png is a file name', both(write('prototype/icon@2x.png', b'\x89PNG'), sub(I, '<h2>Rooms today</h2>', '<h2>Rooms today</h2><img src="icon@2x.png" alt="">')), None, None),
        ('B4', 'sound: createElementNS with the SVG namespace', sub(J, SCROLL, SCROLL + ' var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");'), None, None),
        ('B4', 'sound: --font-size-sm is not a font stack', sub(C, '--radius: 14px;', '--radius: 14px;\n  --font-size-sm: 13px;\n  --font-weight-bold: 700;'), None, None),
        ('B4', 'sound: class="sparkline"', sub(I, '<h2>Tomorrow · 12 bookings</h2>', '<h2>Tomorrow · 12 bookings</h2><div class="sparkline"></div>'), None, None),
        ('B4', 'sound: a comment that mentions fetch() and a URL', sub(J, '// build-prototype router.', '// build-prototype router. Never call fetch() here; see https://example.org/why.'), None, None),
        ('B4', 'still caught: a phone number after "call"', sub(I, 'Booked. Room 4A', 'Booked. Confirmation line: call 482-915-3307. Room 4A'), 'PT06', 'phone'),
        ('B4', 'still caught: an unlabeled phone number', sub(I, 'Booked. Room 4A', 'Booked. Reach Dana on 482-915-3307. Room 4A'), 'PT06', 'phone'),
        ('B4', 'still caught: a real-looking email', sub(I, 'Booked. Room 4A', 'Booked. Write to dana.lee@gmail.com. Room 4A'), 'PT06', 'email'),
        ('B4', 'still caught: class="spark-logo"', sub(I, '<h2>Tomorrow · 12 bookings</h2>', '<h2>Tomorrow · 12 bookings</h2><div class="spark-logo"></div>'), 'PT07', 'Spark'),
        ('B4', 'still caught: a real remote URL beside the namespace', sub(J, SCROLL, SCROLL + ' var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); var u = "http://www.w3.org/2000/svg/pixel.gif";'), 'PT05', 'remote URL'),
        ('B9', 'palette hex with alpha outside a token', sub(C, '.tag.free { color: var(--ok); }', '.tag.free { color: #0053e2ff; }'), 'PT07', '#0053e2ff'),
        ('B9', 'palette rgb() in space syntax', sub(C, '.tag.free { color: var(--ok); }', '.tag.free { color: rgb(0 83 226); }'), 'PT07', 'outside a design token'),
        ('B9', 'font: 14px Georgia', sub(C, '.hint { color: var(--muted);', '.hint { font: 14px Georgia, serif; color: var(--muted);'), 'PT07', 'Georgia'),
        ('B9', 'a var() that hides another font', sub(C, '--radius: 14px;', '--radius: 14px;\n  --font-heading: Georgia;\n} h2 { font-family: var(--font-heading); } :root {'), 'PT07', 'Georgia'),
        ('B9', 'manifest name "Walmart Travel"', sub(M, '"Room booking prototype"', '"Walmart Travel"'), 'PT07', 'app name'),
        ('B9', 'page title and app title with the Walmart name', both(sub(I, 'content="Rooms"', 'content="Walmart Travel"'), sub(I, '<title>Room booking', '<title>Walmart travel')), 'PT07', 'reads as a wordmark'),
        ('B9', 'failure path that never leaves the start screen', sub(W, '2. `#past-error` — You see "That time has passed" and "Nothing was booked".\n', ''), 'PT09', 'never leaves the start screen'),
        ('B8', 'manifest {{App name}} left in', sub(M, '"Room booking prototype"', '"{{App name}} prototype"'), 'C03', '{{App name}}'),
        ('B8', 'meta content {{Short name}} left in', sub(I, 'content="Rooms"', 'content="{{Short name}}"'), 'C03', '{{Short name}}'),
        ('B8', 'template "<label>" left in a step', sub(W, 'Tap "4A · 10:00–11:00 Free".', 'Tap "<label>".'), 'C03', '<label>'),
        ('B8', 'template placeholder left in a path heading', sub(W, '### Path 4 — ST-03 Facilities checks tomorrow', '### Path 4 — ST-03 <what happens>'), 'C03', '<what happens>'),
        ('B8', 'sound: a kept template comment', sub(W, '## Paths\n', '## Paths\n' + KEPT_COMMENT + '\n'), None, None),
        ('B10', 'manifest icons as a list of strings', sub(M, '[{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}]', '["icon.svg"]'), 'PT08', 'icons'),
        ('B10', 'manifest that is a JSON list', write(M, b'[]'), 'PT08', 'not an object'),
        ('B10', 'a stylesheet that is not UTF-8', write(C, b':root { --font: "DM Sans", system-ui; } /* caf\xe9 */ body { margin: 0; }'), 'PT05', 'not UTF-8'),
        ('B10', 'a page that is not UTF-8', write('prototype/help.html', b'<!doctype html><title>caf\xe9</title>'), 'PT05', 'not UTF-8'),
        ('B10', 'a walkthrough that is not UTF-8', write(W, b'---\ndoc_type: prototype\n---\ncaf\xe9\n'), 'PT01', 'not UTF-8'),
        ('B10', 'confirm-by date 2026-02-30', sub(W, 'by 2026-12-04', 'by 2026-02-30'), 'C04', 'not a calendar date'),
        ('A7', 'a path that cites another story\'s AC', sub(W, 'Story: ST-01 · Kind: happy · Shows: AC-01.1', 'Story: ST-01 · Kind: happy · Shows: AC-01.1, AC-03.1'), 'PT09', 'not a criterion of ST-01'),
        ('A7', 'sound: another story\'s AC id inside a criterion', lambda d: edit(os.path.join(d, '01-prd.md'), 'Then the slot shows my name.', 'Then the slot shows my name (the day view in AC-03.1 is separate).'), None, None),
        ('A-minor', 'PRD heading "### ST-3" is not a smaller denominator', lambda d: edit(os.path.join(d, '01-prd.md'), '### ST-03 — Facilities day view', '### ST-3 — Facilities day view'), 'PT03', 'no valid story id'),
    ]
    for finding, name, mutate, rule, needle in regress:
        d = fresh('case')
        mutate(d)
        code, rep, err = run(os.path.join(d, 'prototype'))
        if rep is None or 'Traceback' in err:
            ok, why = False, f'no report, exit {code}: {(err.strip().splitlines() or ["no output"])[-1]}'
        elif rule is None:
            ok, why = code == 0 and not rep['findings'], f'sound input got {[(x["rule"], x["message"][:70]) for x in rep["findings"]]} exit {code}'
        else:
            hit = [x for x in rep['findings'] if x['rule'] == rule and x['grade'] == 'Fix' and needle.lower() in x['message'].lower()]
            ok, why = bool(hit) and code == 1, f'expected {rule} Fix holding "{needle}", got {sorted((x["rule"], x["grade"], x["message"][:60]) for x in rep["findings"])} exit {code}'
        lines.append(f'{"PASS" if ok else "FAIL"}  {finding:7} {name:52} → {rule + " Fix" if rule else "passes"}')
        if not ok:
            failures.append(f'{finding} "{name}": {why}')

    # an impossible --today is exit 2 with a message, not a traceback
    p = subprocess.run([sys.executable, '-I', CHECK, os.path.join(tmp, 'perfect', 'prototype'), '--today', '2026-02-30'], capture_output=True, text=True)
    ok = p.returncode == 2 and 'Traceback' not in p.stderr and 'not a calendar date' in p.stderr
    lines.append(f'{"PASS" if ok else "FAIL"}  B10     --today 2026-02-30                                   → exit {p.returncode} (expected 2)')
    if not ok:
        failures.append(f'--today 2026-02-30: exit {p.returncode} {p.stderr.strip()[-120:]}')

    # B12 · the fixture frames are in the form draw-wireframes writes: ST-nn-<slug>.html, and its own checker passes them
    names = sorted(os.listdir(os.path.join(EX, 'perfect', 'wireframes'))) + sorted(os.listdir(os.path.join(EX, 'broken', 'wireframes')))
    form_ok = bool(names) and all(re.fullmatch(r'ST-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*\.html', n) for n in names)
    dw = os.path.normpath(os.path.join(HERE, '..', '..', 'draw-wireframes', 'tools', 'check_wireframes.py'))
    detail = f'{len(names)} frames named ST-nn-<slug>.html'
    if os.path.isfile(dw):
        p = subprocess.run([sys.executable, '-I', dw, os.path.join(tmp, 'perfect', '02-wireframes.md'), '--today', TODAY], capture_output=True, text=True)
        form_ok = form_ok and p.returncode == 0 and 'Rules pass' in p.stdout
        detail += f' · draw-wireframes check: exit {p.returncode}'
    lines.append(f'{"PASS" if form_ok else "FAIL"}  B12     fixture frames are draw-wireframes output            {detail}')
    if not form_ok:
        failures.append(f'B12 fixture frames: {names} · {detail}')

    # the PRD reader: own criteria only, v5 format, and the real travel PRD (counted two ways)
    spec = importlib.util.spec_from_file_location('check_prototype', CHECK)
    cp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cp)
    # (2026-11-30, G2 owed item 1) the reader is _shared/prd.py: the same stories and criteria as parse_prd
    pp = os.path.join(tmp, 'perfect', '01-prd.md')
    _, reqs, st, problems = cp.read_prd(pp)
    sp = cp.P.parse_prd(pp)
    ok = (set(reqs) == set(sp['requirements']) and not problems
          and {k: v['acs'] for k, v in st.items()} == {k: [c['id'] for c in v['criteria']] for k, v in sp['stories'].items()})
    lines.append(f'{"PASS" if ok else "FAIL"}  PRD reader is _shared/prd.py: same requirements, stories and criteria')
    if not ok:
        failures.append(f'PRD reader vs shared: {reqs} {st} {problems}')
    # a PRD the shared reader refuses is a Fix, never a pass: a criterion citing a row no table has ("phantom" row)
    d = os.path.join(tmp, 'phantom')
    shutil.copytree(os.path.join(EX, 'perfect'), d)
    for fn in ('prototype/WALKTHROUGH.md', '02-wireframes.md', '01-prd.md'):
        edit(os.path.join(d, fn), 'perfect/', 'phantom/', -1) if 'perfect/' in open(os.path.join(d, fn)).read() else None
    t = open(os.path.join(d, '01-prd.md'), encoding='utf-8').read()
    open(os.path.join(d, '01-prd.md'), 'w', encoding='utf-8').write(
        t.replace('- **AC-01.1** Given room 4A', '- **AC-01.1** Given rule ZQ-07 holds and room 4A', 1))
    code, rep, _ = run(os.path.join(d, 'prototype'))
    hit = [f for f in (rep or {}).get('findings', []) if f['rule'] == 'PT01' and f['grade'] == 'Fix' and 'ZQ-07' in f['message']]
    ok = code == 1 and bool(hit)
    lines.append(f'{"PASS" if ok else "FAIL"}  a PRD the shared reader refuses: PT01 Fix, exit 1   exit {code}')
    if not ok:
        failures.append(f'phantom row: exit {code}, {(rep or {}).get("findings")}')
    real = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..', 'docs', 'travel', '01-prd.md'))
    if os.path.isfile(real):
        raw = open(real, encoding='utf-8').read()
        want = (len(re.findall(r'(?m)^\| REQ-\d{2} \|', raw)), len(re.findall(r'(?m)^### ST-\d{2}\b', raw)), len(re.findall(r'(?m)^- \*\*AC-\d{2}\.\d+\*\*', raw)))
        _, reqs, st, problems = cp.read_prd(real)
        got = (len(reqs), len(st), sum(len(v['acs']) for v in st.values()))
        ok = got == want and not problems and all(got)
        lines.append(f'{"PASS" if ok else "FAIL"}  PRD reader: the real travel PRD            {got[0]} REQ · {got[1]} ST · {got[2]} AC · problems {len(problems)}')
        if not ok:
            failures.append(f'PRD reader real: got {got}, the file holds {want}, problems {problems[:3]}')

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
