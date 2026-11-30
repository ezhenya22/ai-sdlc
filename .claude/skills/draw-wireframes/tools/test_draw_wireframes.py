#!/usr/bin/env python3
"""Self-test for draw-wireframes. Runs the tools on the perfect and broken fixtures (a meeting-room booking app,
invented for testing) and fails if the results drift from examples/expected.json. Also proves:
  - coverage.py exits 0 on perfect and 1 on broken, both from the doc header and from --prd / --frames,
  - coverage.py fails when a story loses its frame, or a frame cites an id the PRD does not have,
  - the coverage table is written by the script and is deterministic (empty it, --write, it comes back identical),
  - the grayscale and font lint accept grays and the system stack and reject colors and web fonts,
  - the review findings of 2026-11-28 stay fixed (section 6): one defect at a time on a fresh copy of the perfect
    fixture, each caught under its rule id, and each sound input the old tool refused now passes,
  - the PRD reader counts a story's own criteria (the ids that open its bullets) and reads the real travel PRD,
  - every tool runs under `python3 -I` (no sibling imports).
Usage: python3 -I tools/test_draw_wireframes.py   (exit 0 = all pass)"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder
EX = os.path.join(HERE, '..', 'examples')
TODAY = '2026-11-28'


def tool(name, *args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, name), *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def main():
    expected = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))
    tmp = tempfile.mkdtemp()
    for d in ('perfect', 'broken'):
        shutil.copytree(os.path.join(EX, d), os.path.join(tmp, d))
    os.makedirs(os.path.join(tmp, 'sdlc'))          # marks the temp folder as the repo root
    failures, lines = [], []

    def record(ok, label, detail, why=None):
        lines.append(f'{"PASS" if ok else "FAIL"}  {label:40} {detail}')
        if not ok:
            failures.append(f'{label}: {why or detail}')

    # 1. rule checks and coverage against expected.json
    for rel, exp in expected.items():
        if rel.startswith('_'):
            continue
        doc = os.path.join(tmp, rel)
        code, out, err = tool('check_wireframes.py', doc, '--today', TODAY, '--json')
        rep = json.loads(out)
        got = {g: {f['rule'] for f in rep['findings'] if f['grade'] == g} for g in ('Fix', 'Check')}
        cov = rep['coverage']
        why = []
        if rep['status'] != exp['status']:
            why.append(f'status {rep["status"]}, expected {exp["status"]}')
        if exp['fix'] == [] and got['Fix']:
            why.append(f'perfect fixture got Fix findings {sorted(got["Fix"])}')
        for g, key in (('Fix', 'fix'), ('Check', 'check')):
            miss = set(exp[key]) - got[g]
            if miss:
                why.append(f'expected {g} rules not reported: {sorted(miss)}')
        if exp['check'] == [] and got['Check']:
            why.append(f'unexpected Check findings {sorted(got["Check"])}')
        c_txt, a_txt = f'{cov["covered"]} of {cov["stories"]}', f'{cov["shown"]} of {cov["acs"]}'
        if c_txt != exp['coverage'] or a_txt != exp['ac_shown']:
            why.append(f'coverage {c_txt} / AC {a_txt}, expected {exp["coverage"]} / {exp["ac_shown"]}')
        record(not why, f'check {rel}', f'{rep["status"]:10} Fix {rep["counts"]["Fix"]:>2} · Check {rep["counts"]["Check"]:>2} · stories {c_txt} · AC {a_txt}',
               '; '.join(why))
        ccode, cout, _ = tool('coverage.py', doc)
        ok = ccode == exp['coverage_exit'] and f'Stories with a frame: {exp["coverage"]}' in cout
        record(ok, f'coverage {rel}', f'exit {ccode} · "{cout.splitlines()[0] if cout else ""}"')

    # 2. coverage.py without the doc: --prd and --frames
    code, out, _ = tool('coverage.py', '--prd', os.path.join(tmp, 'perfect/01-prd.md'), '--frames', os.path.join(tmp, 'perfect/wireframes'))
    record(code == 0 and '3 of 3' in out, 'coverage --prd --frames (perfect)', f'exit {code}')

    # 3. a story loses its frame → exit 1; a frame cites an unknown id → exit 1
    w = os.path.join(tmp, 'perfect/wireframes')
    gone = os.path.join(w, 'ST-03-facilities-day-view.html')
    keep = open(gone, encoding='utf-8').read()
    os.remove(gone)
    c1, o1, _ = tool('coverage.py', os.path.join(tmp, 'perfect/02-wireframes.md'))
    open(gone, 'w', encoding='utf-8').write(keep.replace('data-ac="AC-03.1"', 'data-ac="AC-03.1 AC-03.9"'))
    c2, o2, _ = tool('coverage.py', os.path.join(tmp, 'perfect/02-wireframes.md'))
    open(gone, 'w', encoding='utf-8').write(keep)
    ok = c1 == 1 and 'ST-03 has no frame' in o1 and c2 == 1 and 'AC-03.9' in o2
    record(ok, 'coverage fails on a missing frame / bad id', f'missing frame exit {c1} · unknown AC exit {c2}')

    # 4. the table is written by the script, deterministically
    doc = os.path.join(tmp, 'perfect/02-wireframes.md')
    orig = open(doc, encoding='utf-8').read()
    emptied = re.sub(r'(?s)(<!-- coverage:start[^\n]*-->).*?(<!-- coverage:end -->)', r'\1\n\2', orig)
    open(doc, 'w', encoding='utf-8').write(emptied)
    s1, _, _ = tool('coverage.py', doc, '--check-table')
    tool('coverage.py', doc, '--write')
    s2, _, _ = tool('coverage.py', doc, '--check-table')
    same = open(doc, encoding='utf-8').read() == orig
    record(s1 == 1 and s2 == 0 and same, 'coverage table written by script', f'emptied stale {s1 == 1} · rewritten current {s2 == 0} · identical {same}')

    # 5. lint units: grays and the system stack pass, color and web fonts fail
    spec = importlib.util.spec_from_file_location('check_wireframes', os.path.join(HERE, 'check_wireframes.py'))
    cw = importlib.util.module_from_spec(spec); spec.loader.exec_module(cw)
    grays = ['#777', '#bbbbbb', '#eeeeeeff', 'rgb(10, 10, 10)', 'rgba(0,0,0,.5)', 'hsl(0, 0%, 40%)', 'white', '1px solid gray']
    colors = ['#2a6ebb', '#f00', 'rgb(10, 20, 10)', 'hsl(210, 50%, 40%)', 'red', '2px solid teal']
    g_ok = all(not cw.non_gray(v) for v in grays) and all(cw.non_gray(v) for v in colors)
    f_ok = (not [f for f in cw.font_families('font', '15px/1.4 system-ui, -apple-system, "Segoe UI", sans-serif') if f not in cw.SYSTEM_FONTS]
            and [f for f in cw.font_families('font-family', '"Comic Neue", sans-serif') if f not in cw.SYSTEM_FONTS] == ['comic neue'])
    record(g_ok and f_ok, 'lint: grayscale + system font', f'{len(grays)} grays pass, {len(colors)} colors fail · font stack ok {f_ok}')

    # 6. regressions from the independent review of 2026-11-28 (logs/raw/2026-11-28-build/review-findings.md, section A)
    F1, F2, F3 = ('perfect/wireframes/' + n for n in ('ST-01-book-a-free-room.html', 'ST-02-no-silent-overwrite.html', 'ST-03-facilities-day-view.html'))
    DOC, PRD = 'perfect/02-wireframes.md', 'perfect/01-prd.md'
    NOTE = r'(<p class="not-shown" data-not-shown="AC-02.2">).*?</p>'
    EMPTY = ('<!doctype html><html><head><meta name="viewport" content="width=device-width"></head><body>'
             '<main data-story="ST-03" data-viewport="390x844"><i data-ac="AC-03.1"></i></main>'
             '<footer>Independent work, not affiliated with Walmart.</footer></body></html>')
    SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 390 844" data-story="ST-03" data-viewport="390x844">'
           '<g data-ac="AC-03.1"><rect width="390" height="844" fill="#ffffff" stroke="#222222"/>'
           '<text x="16" y="60" font-family="system-ui, sans-serif" fill="#222222">Tomorrow: 12 bookings, each with room, time and owner</text></g>'
           '<text x="16" y="830" fill="#666666">Independent work, not affiliated with Walmart.</text></svg>')

    def fresh():
        d = tempfile.mkdtemp(dir=tmp)
        shutil.copytree(os.path.join(EX, 'perfect'), os.path.join(d, 'perfect'))
        os.makedirs(os.path.join(d, 'sdlc'))
        return d

    def sub(d, rel, old, new, rx=False):
        fp = os.path.join(d, rel)
        t = open(fp, encoding='utf-8').read()
        n = re.sub(old, new, t, count=1, flags=re.S) if rx else t.replace(old, new, 1)
        assert n != t, f'mutation did not apply in {rel}: {old[:50]!r}'
        open(fp, 'w', encoding='utf-8').write(n)

    def put(d, rel, text):
        open(os.path.join(d, rel), 'w', encoding='utf-8').write(text)

    def checked(d, rewrite=True):
        if rewrite:
            tool('coverage.py', os.path.join(d, DOC), '--write')
        code, out, err = tool('check_wireframes.py', os.path.join(d, DOC), '--today', TODAY, '--json')
        try:
            return code, json.loads(out), err
        except ValueError:
            return code, None, err

    def swap_svg(d):
        os.remove(os.path.join(d, F3))
        put(d, F3[:-5] + '.svg', SVG)
        sub(d, DOC, 'wireframes/ST-03-facilities-day-view.html`', 'wireframes/ST-03-facilities-day-view.svg`')

    def st3(d):
        sub(d, PRD, '### ST-03 — Facilities day view', '### ST-3 — Facilities day view')
        os.remove(os.path.join(d, F3))

    # (label, mutation, rule the broken input must fail with or None when the input is sound, grade, text the message must hold, rewrite the table first)
    cases = [
        ('A4 tag on an empty element is not "shown"', lambda d: put(d, F3, EMPTY), 'W05', 'Fix', '0 words of visible content', True),
        ('A4 one tag naming two criteria', lambda d: sub(d, F1, 'data-ac="AC-01.2"', 'data-ac="AC-01.2 AC-01.1"'), 'W04', 'Fix', 'names 2 criteria', True),
        ('A4 tag on a hidden element', lambda d: sub(d, F1, '<section class="state" data-ac="AC-01.2"', '<section class="state" hidden data-ac="AC-01.2"'), 'W05', 'Fix', 'hidden element', True),
        ('A4 tag inside <template>', lambda d: sub(d, F1, '<section class="state" data-ac="AC-01.2"', '<template><i data-ac="AC-01.2">Never rendered at all</i></template><section class="state"'), 'W05', 'Fix', 'hidden element', True),
        ('A4 "AC-02.2 is not drawn" is not a reason', lambda d: sub(d, F2, NOTE, r'\1AC-02.2 is not drawn</p>', rx=True), 'W05', 'Fix', 'no reason', True),
        ('A4 "to be decided" is not a reason', lambda d: sub(d, F2, NOTE, r'\1AC-02.2 is not drawn: to be decided</p>', rx=True), 'W05', 'Fix', 'no reason', True),
        ('A4 .phone { width: 1440px }', lambda d: sub(d, F1, '.phone { width: 390px; height: 844px;', '.phone { width: 1440px; height: 900px;'), 'W09', 'Fix', 'wider than a phone', True),
        ('A7 another story\'s AC id inside a criterion', lambda d: sub(d, PRD, 'the other request gets the AC-02.1 refusal', 'the other request gets the AC-01.2 message'), None, None, None, True),
        ('A8 confirm-by date 2026-02-30', lambda d: sub(d, DOC, '## Design notes\n', '## Design notes\n- Sort order: confirm — Dana Example, by 2026-02-30\n'), 'C04', 'Fix', 'not a calendar date', False),
        ('A8 answer-by date 2026-13-01 in a table', lambda d: sub(d, DOC, '| Dana Example | 2026-12-04 |', '| Dana Example | 2026-13-01 |'), 'C04', 'Fix', 'not a calendar date', False),
        ('A9 "- States: " left empty', lambda d: sub(d, DOC, r'- State 1 \(AC-03\.1\)[^\n]*', '- States: ', rx=True), 'C03', 'Fix', 'nothing after it', False),
        ('A9 empty list item and empty table row', lambda d: sub(d, DOC, r'## Open questions\n.*\Z', '## Open questions\n| Question | Owner | Answer by |\n|---|---|---|\n|  |  |  |\n', rx=True), 'C03', 'Fix', 'empty table cell', False),
        ('A9 template owner placeholder', lambda d: sub(d, DOC, 'owner: Dana Example (facilities lead)', 'owner: <person who decides at gate G3>'), 'C03', 'Fix', 'placeholder', False),
        ('A9 template story-title placeholder', lambda d: sub(d, DOC, '### ST-03 — Facilities day view', '### ST-03 — <story title>'), 'C03', 'Fix', 'placeholder', False),
        ('sound: selector .row:not(.gold)', lambda d: sub(d, F1, 'footer { margin-top: 24px;', '.row:not(.gold) span { margin: 0; }\n  footer { margin-top: 24px;'), None, None, None, True),
        ('sound: font-family: var(--font)', lambda d: (sub(d, F1, '--ink: #222222;', '--ink: #222222; --font: system-ui, sans-serif;'), sub(d, F1, 'h1 { font-size: 18px;', 'h1 { font-family: var(--font); font-size: 18px;')), None, None, None, True),
        ('sound: an .svg frame', swap_svg, None, None, None, True),
        ('rule stands: a frame may not link out', lambda d: sub(d, F1, '<h1>', '<a href="https://www.w3.org/TR/WCAG22/">WCAG</a><h1>'), 'W10', 'Fix', 'links out', True),
        ('var(--font) that hides a web font', lambda d: (sub(d, F1, '--ink: #222222;', '--ink: #222222; --font: "DM Sans", sans-serif;'), sub(d, F1, 'h1 { font-size: 18px;', 'h1 { font-family: var(--font); font-size: 18px;')), 'W08', 'Fix', 'dm sans', True),
        ('oklch() color', lambda d: sub(d, F1, '--ink: #222222', '--ink: oklch(60% 0.25 260)'), 'W07', 'Fix', 'oklch', True),
        ('a local <img>', lambda d: sub(d, F1, '<h1>', '<img src="../assets/mark.png" alt=""><h1>'), 'W07', 'Fix', 'image', True),
        ('font: medium "Everyday Sans"', lambda d: sub(d, F1, 'h1 { font-size: 18px;', 'h1 { font: medium "Everyday Sans"; font-size: 18px;'), 'W08', 'Fix', 'everyday sans', True),
        ('inline onclick', lambda d: sub(d, F1, '<h1>', '<h1 onclick="go()">'), 'W10', 'Fix', 'event handler', True),
        ('<iframe> of a local page', lambda d: sub(d, F1, '<h1>', '<iframe src="other.html"></iframe><h1>'), 'W10', 'Fix', 'embeds another document', True),
        ('<img srcset> to a remote address', lambda d: sub(d, F1, '<h1>', '<img srcset="https://example.com/a.png 2x" alt=""><h1>'), 'W10', 'Fix', 'outside the file', True),
        ('footer that is just "x"', lambda d: sub(d, F1, r'<footer>.*?</footer>', '<footer>x</footer>', rx=True), 'W11', 'Check', 'does not say', True),
        ('PRD heading "### ST-3" is not a smaller denominator', st3, 'W03', 'Fix', 'no valid story id', True),
        ('PRD bullet "AC-3.1" is not a smaller denominator', lambda d: sub(d, PRD, '- **AC-03.1** Given', '- **AC-3.1** Given'), 'W05', 'Fix', 'not a valid id', True),
    ]
    for label, mutate, rule, grade, needle, rewrite in cases:
        d = fresh()
        mutate(d)
        code, rep, err = checked(d, rewrite)
        if rep is None:
            record(False, label, f'no report, exit {code}', (err.strip().splitlines() or ['no output'])[-1])
        elif rule is None:
            fixes = sorted({f['rule'] for f in rep['findings'] if f['grade'] == 'Fix'})
            record(code == 0 and not rep['findings'] and rep['coverage']['unaccounted'] == 0, label,
                   f'passes · exit {code}', f'sound input got {fixes or rep["findings"]}, exit {code}')
        else:
            hit = [f for f in rep['findings'] if f['rule'] == rule and f['grade'] == grade and needle.lower() in f['message'].lower()]
            record(bool(hit) and code == (1 if grade == 'Fix' else 0), label, f'→ {rule} {grade} · exit {code}',
                   f'expected {rule} {grade} holding "{needle}", got {sorted((f["rule"], f["grade"], f["message"][:60]) for f in rep["findings"])} exit {code}')

    # 6b. an impossible --today is exit 2 with a message, not a traceback
    code, out, err = tool('check_wireframes.py', os.path.join(tmp, 'perfect/02-wireframes.md'), '--today', '2026-02-30')
    record(code == 2 and 'Traceback' not in err and 'not a calendar date' in err, 'A8 --today 2026-02-30', f'exit {code}', err.strip()[-120:])

    # 6c. "### ST-3": coverage.py and --check-table both exit 1 (the table matches the frames, coverage still fails)
    d = fresh()
    st3(d)
    tool('coverage.py', os.path.join(d, DOC), '--write')
    c1, o1, _ = tool('coverage.py', os.path.join(d, DOC))
    c2, o2, _ = tool('coverage.py', os.path.join(d, DOC), '--check-table')
    record(c1 == 1 and c2 == 1 and 'ST-3' in o1 and 'coverage fails' in o2, 'malformed story id: coverage and --check-table exit 1',
           f'coverage exit {c1} · --check-table exit {c2}')
    d = fresh()
    os.remove(os.path.join(d, F3))
    tool('coverage.py', os.path.join(d, DOC), '--write')
    c2, o2, _ = tool('coverage.py', os.path.join(d, DOC), '--check-table')
    record(c2 == 1 and 'ST-03 has no frame' in o2, '--check-table exits 1 when a story has no frame (W03)', f'exit {c2}')

    # 7. the PRD reader: a story's own criteria are the ids that open its bullets; the real travel PRD reads clean
    spec = importlib.util.spec_from_file_location('coverage', os.path.join(HERE, 'coverage.py'))
    cv = importlib.util.module_from_spec(spec); spec.loader.exec_module(cv)
    # 7a. (2026-11-30, G2 owed item 1) the reader is _shared/prd.py: same stories and criteria as parse_prd
    perfect_prd = os.path.join(tmp, 'perfect/01-prd.md')
    st, _, problems = cv.read_prd(perfect_prd)
    sp = cv.P.parse_prd(perfect_prd)
    want = {k: [c['id'] for c in v['criteria']] for k, v in sp['stories'].items()}
    record({k: v['acs'] for k, v in st.items()} == want and not problems, 'PRD reader is _shared/prd.py: same stories and criteria',
           f'{len(st)} stories · {sum(len(v["acs"]) for v in st.values())} ACs', f'{st} vs {want} {problems}')
    # 7b. a PRD the shared reader refuses is a Fix, never a pass: a criterion citing a row no table has (the
    #     "phantom" kind of defect review-doc let through before 2026-11-29); coverage exits 1 and check_wireframes Fixes
    d = fresh()
    sub(d, PRD, '- **AC-03.1** Given', '- **AC-03.1** Given rule ZQ-07 holds and')
    tool('coverage.py', os.path.join(d, DOC), '--write')
    c1, o1, _ = tool('coverage.py', os.path.join(d, DOC))
    code, rep, err = checked(d, False)
    hit = [f for f in (rep or {}).get('findings', []) if f['rule'] == 'W01' and f['grade'] == 'Fix' and 'ZQ-07' in f['message']]
    record(c1 == 1 and bool(hit) and code == 1, 'a PRD the shared reader refuses: W01 Fix, coverage exits 1',
           f'coverage exit {c1} · check exit {code}', f'{o1[-200:]} {(rep or {}).get("findings")}')
    real = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..', 'docs', 'travel', '01-prd.md'))
    if os.path.isfile(real):
        raw = open(real, encoding='utf-8').read()
        want_st, want_ac = len(re.findall(r'(?m)^### ST-\d{2}\b', raw)), len(re.findall(r'(?m)^- \*\*AC-\d{2}\.\d+\*\*', raw))
        st, _, problems = cv.read_prd(real)
        got_ac = sum(len(v['acs']) for v in st.values())
        record(len(st) == want_st and got_ac == want_ac and not problems and want_st > 0, 'PRD reader: the real travel PRD',
               f'{len(st)} stories · {got_ac} ACs · problems {len(problems)}', f'headings {want_st}, AC bullets {want_ac}, problems {problems[:3]}')

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        print(f'{len(failures)} of {len(lines)} checks FAIL')
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
