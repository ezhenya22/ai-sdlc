#!/usr/bin/env python3
"""Self-test for log-decision. Runs the tools on the perfect and broken fixtures (a meeting-room booking app, invented
for testing) and fails if the results drift from examples/expected.json. Also proves:
  - the index is written by the script and is deterministic (rewrite → --check passes; a stale index fails),
  - the readiness gate fails while any line is planned, and passes once every line is done with real evidence,
  - an ADR without a header is refused in file mode (exit 2) and listed as legacy in folder mode,
  - every tool runs under `python3 -I` (no sibling imports).
Usage: python3 -I tools/test_log_decision.py   (exit 0 = all pass)"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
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

    # 1. rule checks against expected.json
    for rel, exp in expected.items():
        if rel.startswith('_'):
            continue
        code, out, err = tool('check_adr.py', os.path.join(tmp, rel), '--today', TODAY, '--json')
        rep = json.loads(out)
        got = {g: {f['rule'] for f in rep['findings'] if f['grade'] == g} for g in ('Fix', 'Check', 'Note')}
        why = []
        if rep['status'] != exp['status']:
            why.append(f'status {rep["status"]}, expected {exp["status"]}')
        if exp['fix'] == [] and got['Fix']:
            why.append(f'perfect target got Fix findings {sorted(got["Fix"])}')
        for g, key in (('Fix', 'fix'), ('Check', 'check'), ('Note', 'note')):
            miss = set(exp.get(key, [])) - got[g]
            if miss:
                why.append(f'expected {g} rules not reported: {sorted(miss)}')
        if exp.get('check') == [] and got['Check']:
            why.append(f'unexpected Check findings {sorted(got["Check"])}')
        if len(rep['checked']) != exp['checked']:
            why.append(f'{len(rep["checked"])} ADRs checked, expected {exp["checked"]}')
        if (code == 0) != (rep['status'] == 'Rules pass'):
            why.append(f'exit {code} does not match status')
        c = rep['counts']
        record(not why, rel, f'{rep["status"]:10} Fix {c["Fix"]:>2} · Check {c["Check"]:>2} · Note {c["Note"]}', '; '.join(why))

    # 2. the index: perfect is current, broken is stale, a rewrite makes it current, and output is deterministic
    pc, _, _ = tool('index_adr.py', os.path.join(tmp, 'perfect/adr'), '--check')
    bc, _, _ = tool('index_adr.py', os.path.join(tmp, 'broken/adr'), '--check')
    tool('index_adr.py', os.path.join(tmp, 'broken/adr'))
    first = open(os.path.join(tmp, 'broken/adr/README.md'), encoding='utf-8').read()
    tool('index_adr.py', os.path.join(tmp, 'broken/adr'))
    again = open(os.path.join(tmp, 'broken/adr/README.md'), encoding='utf-8').read()
    rc, _, _ = tool('index_adr.py', os.path.join(tmp, 'broken/adr'), '--check')
    ok = pc == 0 and bc == 1 and rc == 0 and first == again
    record(ok, 'index written by script', f'perfect current {pc == 0} · broken stale {bc == 1} · rewrite current {rc == 0} · same twice {first == again}')

    # 3. readiness: counts, the gate fails while lines are planned, and passes when all are done with evidence
    exp_r = expected['_readiness']['perfect/adr']
    code, out, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--json')
    s = json.loads(out)['summary']
    gcode, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    ok = code == 0 and gcode == 1 and all(s[k] == v for k, v in exp_r.items())
    record(ok, 'readiness counts + gate (planned)', f'{s["done"]} of {s["lines"]} done · {s["planned"]} planned · {s["n/a"]} n/a · gate exit {gcode}',
           f'summary {s}, exit {code}, gate exit {gcode}')
    adr = os.path.join(tmp, 'perfect/adr/ADR-001-booking-store.md')
    txt = open(adr, encoding='utf-8').read()
    done = re.sub(r'(?m)^(\| \w+Ops \| [\w-]+ \| [^|]+\| )planned \| [^|]+\|',
                  r'\1done | perfect/evidence/ci.yml |', txt)
    open(adr, 'w', encoding='utf-8').write(done)
    gcode2, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    os.remove(os.path.join(tmp, 'perfect/evidence/ci.yml'))
    gcode3, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    record(gcode2 == 0 and gcode3 == 1, 'readiness gate (all done, then evidence gone)', f'all done exit {gcode2} · evidence deleted exit {gcode3}')
    open(adr, 'w', encoding='utf-8').write(txt)

    # 4. a legacy ADR (no header) is refused in file mode
    lcode, _, lerr = tool('check_adr.py', os.path.join(tmp, 'perfect/adr/ADR-000-pilot-one-floor.md'), '--today', TODAY)
    record(lcode == 2 and 'no doc_type' in lerr, 'legacy ADR refused in file mode', f'exit {lcode}')

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        print(f'{len(failures)} of {len(lines)} checks FAIL')
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
