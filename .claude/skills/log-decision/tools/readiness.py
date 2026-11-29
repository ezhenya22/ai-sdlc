#!/usr/bin/env python3
"""log-decision: list every infra-readiness line (CloudOps, DevOps, SecOps) across the architecture ADRs in a folder,
and check that each one's evidence exists. release-gate runs it with --gate at G5.

  readiness.py docs/<app>/adr                 the list and a count; exit 0 unless a line is malformed
  readiness.py docs/<app>/adr --gate          exit 1 unless every line is done with existing evidence, or n/a with a reason
  --today YYYY-MM-DD   pin the date (tests) · --json   machine-readable

A line passes the gate when: status `done` and the evidence path exists in the repo, or status `n/a` and the Plan cell
says why. `planned` never passes the gate. The script reads; it never changes an ADR.
Exit code: 0 ok · 1 gate not met (or a malformed line) · 2 the folder can't be read.
"""
import argparse, datetime as dt, importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder
_s = importlib.util.spec_from_file_location('adrlib', os.path.join(HERE, 'adrlib.py'))
L = importlib.util.module_from_spec(_s); _s.loader.exec_module(L)


def collect(folder, today):
    lines = []
    for p in L.adr_files(folder):
        a = L.read(p)
        if a['legacy'] or a['head'].get('kind') != 'architecture':
            continue
        _, rows = L.readiness(a['sections'])
        root = L.repo_root(p)
        for r in rows:
            evp = L.evidence_path(r['Evidence'])
            exists = bool(evp) and os.path.exists(os.path.join(root, evp))
            known = r['Area'] in L.READINESS and r['Item'] in L.READINESS[r['Area']] and r['Status'] in L.READY_STATUS
            reason = r['Plan'] and r['Plan'] not in L.NONE_CELL
            gate_ok = known and ((r['Status'] == 'done' and exists) or (r['Status'] == 'n/a' and bool(reason)))
            overdue = (r['Status'] == 'planned' and L.DATE_RX.match(r['By'] or '') is not None
                       and dt.date.fromisoformat(r['By']) < today)
            lines.append({'adr': a['head'].get('id'), 'area': r['Area'], 'item': r['Item'], 'status': r['Status'],
                          'evidence': evp, 'evidence_exists': exists, 'owner': r['Owner'], 'by': r['By'],
                          'known': known, 'overdue': overdue, 'gate_ok': gate_ok})
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder')
    ap.add_argument('--gate', action='store_true')
    ap.add_argument('--today')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if not os.path.isdir(a.folder):
        print(f'!! {a.folder} is not a folder', file=sys.stderr); sys.exit(2)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    lines = collect(a.folder, today)
    n = {s: sum(1 for x in lines if x['status'] == s) for s in L.READY_STATUS}
    bad = [x for x in lines if not x['known']]
    not_ok = [x for x in lines if not x['gate_ok']]
    summary = {'lines': len(lines), 'done': n['done'], 'planned': n['planned'], 'n/a': n['n/a'],
               'overdue': sum(1 for x in lines if x['overdue']), 'malformed': len(bad),
               'gate_ok': bool(lines) and not not_ok}
    if a.json:
        print(json.dumps({'schema': 'log-decision-readiness/1', 'summary': summary, 'lines': lines}, indent=1, ensure_ascii=False))
    else:
        if not lines:
            print('No architecture ADR with an infra-readiness table in this folder.')
        for x in lines:
            mark = 'ok  ' if x['gate_ok'] else ('LATE' if x['overdue'] else 'open')
            ev = (x['evidence'] or '—') + ('' if x['evidence_exists'] or not x['evidence'] else ' (not there yet)')
            print(f'{mark} {x["adr"]} {x["area"]:8} {x["item"]:18} {x["status"]:8} {ev} · {x["owner"] or "no owner"} · {x["by"] or "—"}')
        print(f'Readiness: {n["done"]} of {len(lines)} done · {n["planned"]} planned ({summary["overdue"]} overdue) · {n["n/a"]} n/a'
              + (f' · {len(bad)} malformed' if bad else '')
              + (f' · gate {"met" if summary["gate_ok"] else "NOT met"}' if a.gate else ''))
    if bad or (a.gate and not summary['gate_ok']):
        sys.exit(1)


if __name__ == '__main__':
    main()
