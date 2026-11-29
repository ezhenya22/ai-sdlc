#!/usr/bin/env python3
"""Self-test for draw-wireframes. Runs the tools on the perfect and broken fixtures (a meeting-room booking app,
invented for testing) and fails if the results drift from examples/expected.json. Also proves:
  - coverage.py exits 0 on perfect and 1 on broken, both from the doc header and from --prd / --frames,
  - coverage.py fails when a story loses its frame, or a frame cites an id the PRD does not have,
  - the coverage table is written by the script and is deterministic (empty it, --write, it comes back identical),
  - the grayscale and font lint accept grays and the system stack and reject colors and web fonts,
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

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        print(f'{len(failures)} of {len(lines)} checks FAIL')
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
