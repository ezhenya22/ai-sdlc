#!/usr/bin/env python3
"""log-decision: list every infra-readiness line (CloudOps, DevOps, SecOps) across the architecture ADRs in a folder,
and check that each one's evidence exists. release-gate runs it with --gate at G5.

  readiness.py docs/<app>/adr                 the list and a count; exit 0 unless a line is malformed
  readiness.py docs/<app>/adr --gate          exit 1 unless the full checklist is there and every line passes
  --today YYYY-MM-DD   pin the date (tests) · --json   machine-readable

Order of operations: index_adr.py <adr-dir>, then check_adr.py <adr-dir>, then this. The gate reads the tables as
they are written; it does not need the index, and it does not replace the rule check.

The gate is met only when both hold:
  1. Complete: each of the 13 checklist items (4 CloudOps, 4 DevOps, 5 SecOps) has a line in an architecture ADR
     in this folder. A deleted line is a missing item, not a shorter list.
  2. Every line passes: status `done` and its evidence is an existing, non-empty regular file inside the repo that
     is not the ADR itself; or status `n/a` and the Plan cell gives the reason as a sentence (at least four words;
     "n/a", "None", "no", "skip", "not applicable" are not reasons). `planned` never passes.
Lines of an ADR whose status is superseded are listed and not counted: the ADR that replaced it carries the checklist.
The script reads; it never changes an ADR.
Exit code: 0 ok · 1 gate not met (or a malformed line) · 2 the folder can't be read.
"""
import argparse, datetime as dt, importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder
_s = importlib.util.spec_from_file_location('adrlib', os.path.join(HERE, 'adrlib.py'))
L = importlib.util.module_from_spec(_s); _s.loader.exec_module(L)

CHECKLIST = [(area, item) for area, items in L.READINESS.items() for item in items]


def collect(folder, today):
    lines = []
    for p in L.adr_files(folder):
        a = L.read(p)
        if a['headless'] or a['head'].get('kind') != 'architecture':
            continue
        _, rows = L.readiness(a['sections'])
        root = L.repo_root(p)
        superseded = a['head'].get('status') == 'superseded'
        for r in rows:
            j = L.judge_line(r, root, p)
            overdue = r['Status'] == 'planned' and j['by'] is not None and j['by'] < today
            lines.append({'adr': a['head'].get('id'), 'area': r['Area'], 'item': r['Item'], 'status': r['Status'],
                          'evidence': j['evidence'], 'evidence_exists': bool(j['evidence']) and not j['evidence_problem']
                          and r['Status'] != 'planned', 'owner': r['Owner'], 'by': r['By'],
                          'known': j['known'], 'overdue': overdue, 'gate_ok': j['gate_ok'],
                          # added 2026-11-29 (keys above are unchanged)
                          'file': os.path.basename(p), 'adr_status': a['head'].get('status') or '', 'superseded': superseded,
                          'known_item': j['known_item'], 'reason_ok': j['reason_ok'],
                          'evidence_problem': j['evidence_problem'] if j['evidence'] else '',
                          'by_valid': j['by_valid'], 'why': j['why']})
    return lines


def summarize(lines):
    """Counts and the gate verdict over the lines that count (superseded ADRs are listed, not counted)."""
    live = [x for x in lines if not x['superseded']]
    n = {s: sum(1 for x in live if x['status'] == s) for s in L.READY_STATUS}
    have = {(x['area'], x['item']) for x in live if x['known_item']}
    missing = [f'{a}/{i}' for a, i in CHECKLIST if (a, i) not in have]
    not_ok = [x for x in live if not x['gate_ok']]
    return {'lines': len(live), 'done': n['done'], 'planned': n['planned'], 'n/a': n['n/a'],
            'overdue': sum(1 for x in live if x['overdue']), 'malformed': sum(1 for x in live if not x['known']),
            'gate_ok': bool(live) and not not_ok and not missing,
            # added 2026-11-29
            'checklist': len(CHECKLIST), 'missing': missing, 'not_passing': len(not_ok),
            'superseded_lines': len(lines) - len(live)}


def a_date(s):
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f'"{s}" is not a calendar date (YYYY-MM-DD)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder')
    ap.add_argument('--gate', action='store_true')
    ap.add_argument('--today', type=a_date)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if not os.path.isdir(a.folder):
        print(f'!! {a.folder} is not a folder', file=sys.stderr); sys.exit(2)
    today = a.today or dt.date.today()
    lines = collect(a.folder, today)
    summary = summarize(lines)
    if a.json:
        print(json.dumps({'schema': 'log-decision-readiness/1', 'summary': summary, 'lines': lines}, indent=1, ensure_ascii=False))
    else:
        if not lines:
            print('No architecture ADR with an infra-readiness table in this folder.')
        for x in lines:
            mark = 'skip' if x['superseded'] else 'ok  ' if x['gate_ok'] else ('LATE' if x['overdue'] else 'open')
            ev = x['evidence'] or '—'
            if x['evidence'] and x['status'] == 'planned':
                ev += f' ({x["evidence_problem"]})' if x['evidence_problem'] else ' (not there yet)'
            elif x['evidence'] and x['evidence_problem']:
                ev += f' ({x["evidence_problem"]})'
            note = ' · superseded ADR, not counted' if x['superseded'] else ''
            shown = x['status'] == 'done' and x['evidence'] and x['evidence_problem']     # already in brackets
            if not x['superseded'] and not x['gate_ok'] and x['status'] != 'planned' and not shown:
                note += f' · {x["why"]}'
            if not x['by_valid']:
                note += f' · By {x["by"]} is not a calendar date'
            print(f'{mark} {x["adr"]} {x["area"]:8} {x["item"]:18} {x["status"]:8} {ev} · {x["owner"] or "no owner"} · {x["by"] or "—"}{note}')
        for m in summary['missing']:
            print(f'MISSING {m}: no line for it in any architecture ADR here')
        print(f'Readiness: {summary["done"]} of {summary["lines"]} done · {summary["planned"]} planned ({summary["overdue"]} overdue) · {summary["n/a"]} n/a'
              + (f' · {summary["malformed"]} malformed' if summary['malformed'] else '')
              + (f' · {len(summary["missing"])} of {summary["checklist"]} checklist items missing' if summary['missing'] else '')
              + (f' · gate {"met" if summary["gate_ok"] else "NOT met"}' if a.gate else ''))
    if summary['malformed'] or (a.gate and not summary['gate_ok']):
        sys.exit(1)


if __name__ == '__main__':
    main()
