#!/usr/bin/env python3
"""Runs slice_to_plan.py on copies of slice-mvp's perfect fixture (the real hand-off: a slice and its PRD) and checks
what plan-program reads from it. The "review 2026-11-28" cases are the independent reviewers' repros, reduced
(finding B7 in logs/raw/2026-11-28-build/review-findings.md).
Usage: python3 -I tools/test_slice_to_plan.py   (exit 0 = all pass)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'slice_to_plan.py')
FIXTURE = os.path.join(HERE, '..', '..', 'slice-mvp', 'examples', 'perfect')
B1 = '| 1 | ST-01 | Book a free room | — | WS-01 App |'
B2 = '| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 Data |'


def fresh(tmp, edits=(), keep_prd=True):
    d = os.path.join(tmp, 'case')
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(FIXTURE, d)
    for fn in ('03-mvp-slice.md', '01-prd.md'):
        p = os.path.join(d, fn)
        text = open(p, encoding='utf-8').read().replace('perfect/', 'case/')
        if fn == '03-mvp-slice.md':
            for old, new in edits:
                assert old in text, f'mutation anchor not found: {old[:50]}'
                text = text.replace(old, new, 1)
        open(p, 'w', encoding='utf-8').write(text)
    if not keep_prd:
        os.remove(os.path.join(d, '01-prd.md'))
    return os.path.join(d, '03-mvp-slice.md')


def run(doc, *args):
    p = subprocess.run([sys.executable, '-I', TOOL, doc, *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def main():
    if not os.path.isdir(FIXTURE):
        print(f'!! fixture not found: {FIXTURE}'); sys.exit(2)
    tmp = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmp, 'sdlc'))
    results = []

    def check(name, ok, detail=''):
        results.append((name, bool(ok), detail))

    code, out, err = run(fresh(tmp))
    check('clean fixture: one milestone per story, after: from Depends on',
          code == 0 and not err and out.count('  - id: MS-') == 2 and 'title: "ST-01 accepted: Book a free room"' in out
          and 'title: "ST-02 accepted: No silent overwrite"\n' in out and 'after: [MS-01]' in out and 'workstream: WS-02\n' in out
          and 'dependencies:' not in out, out + err)

    code, out, err = run(fresh(tmp), '--start', '2', '--after', 'MS-01')
    check('--start 2 --after MS-01', code == 0 and '- id: MS-02' in out and '- id: MS-03' in out and out.count('after: [MS-01]') == 1
          and 'after: [MS-02]' in out, out + err)

    # review B7: the title comes from the PRD; a slice that says something else is named, not copied into the plan
    code, out, err = run(fresh(tmp, [(B2, '| 2 | ST-02 | Payments integration | ST-01 | WS-02 Data |')]))
    check('review 2026-11-28 B7: wrong title in the slice → the PRD title is printed and the difference named',
          code == 0 and 'title: "ST-02 accepted: No silent overwrite"' in out and 'title: "ST-02 accepted: Payments integration"' not in out
          and 'the slice says "Payments integration"' in out and 'ST-02' in err and 'Payments integration' in err, out + err)

    code, out, err = run(fresh(tmp, keep_prd=False))
    check('no PRD to read: the slice title is printed and marked as not checked',
          code == 0 and 'title: "ST-02 accepted: No silent overwrite"   # title from the slice: no PRD was read' in out and 'No PRD found' in err, out + err)

    code, out, err = run(fresh(tmp, [(B2, '| 2 | ST-02 | Payments integration | ST-01 | WS-02 Data |')], keep_prd=False),
                         '--prd', os.path.join(FIXTURE, '01-prd.md'))
    check('--prd names the PRD', code == 0 and 'title: "ST-02 accepted: No silent overwrite"' in out, out + err)

    # review B7: DEP-nn and ADR-nnn in "Depends on" are kept
    code, out, err = run(fresh(tmp, [(B2, '| 2 | ST-02 | No silent overwrite | ST-01, DEP-03, ADR-002 | WS-02 Data |')]))
    dep = out.split('dependencies:')[1] if 'dependencies:' in out else ''
    check('review 2026-11-28 B7: DEP-03 becomes a dependency that blocks the milestone; ADR-002 is kept as a comment',
          code == 0 and 'after: [MS-01]' in out and '- id: DEP-03' in dep and 'blocks: [MS-02]' in dep and 'owed_to: WS-02' in dep
          and '# relies on ADR-002' in out and '# waits on DEP-03' in out, out + err)

    # review B7: a cycle is an error with its path, not a plan
    code, out, err = run(fresh(tmp, [(B1, '| 1 | ST-01 | Book a free room | ST-02 | WS-01 App |')]))
    check('review 2026-11-28 B7: a dependency cycle → exit 1, the cycle named, nothing printed',
          code == 1 and not out and 'ST-01 → ST-02 → ST-01' in err, f'exit {code} · {out} · {err}')

    code, out, err = run(fresh(tmp, [(B2, '| 2 | ST-01 | No silent overwrite | — | WS-02 Data |')]))
    check('a story listed twice → exit 1', code == 1 and not out and 'ST-01 appears twice' in err, f'exit {code} · {out} · {err}')

    code, out, err = run(fresh(tmp, [('WS-02 Data |', 'Data (WS-02) |')]))
    check('workstream "Data (WS-02)" → WS-02', code == 0 and 'workstream: WS-02\n' in out, out + err)

    code, out, err = run(fresh(tmp, [('WS-02 Data |', 'Data |')]))
    check('workstream with no WS-nn id is kept, with a comment', code == 0 and 'workstream: "Data"   # map to a WS-nn id' in out, out + err)

    code, out, err = run(fresh(tmp, [('| Order | ST | Title | Depends on | Workstream |', '| Order | Story | Name | Needs | Team |')]))
    check('no build-order table → exit 2', code == 2 and not out, f'exit {code} · {out} · {err}')

    code, out, err = run(os.path.join(tmp, 'missing.md'))
    check('slice not found → exit 2, no traceback', code == 2 and 'Traceback' not in err, f'exit {code} · {err}')

    shutil.rmtree(tmp)
    for name, ok, _ in results:
        print(f'{"PASS" if ok else "FAIL"}  {name}')
    bad = [(n, d) for n, ok, d in results if not ok]
    if bad:
        for n, d in bad:
            print(f'  ✗ {n}\n{d}')
        sys.exit(1)
    print(f'all checks pass ({len(results)} of {len(results)})')


if __name__ == '__main__':
    main()
