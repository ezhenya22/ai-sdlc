#!/usr/bin/env python3
"""Critical path to go-live over milestones and dependencies, with dates-based float. Printed, and as JSON.

  critical_path.py [program/plan.yaml] [--today YYYY-MM-DD] [--json out.json | --json -]

How it computes (no model involved):
  · a milestone's duration = its committed date minus its last predecessor's planned date (milestone or need date);
  · forecast = max(committed date, latest predecessor forecast + duration); a dependency forecasts at its resolved
    date, else its promise, else its need (flagged "no promise"); nothing unfinished is forecast before today;
  · float = latest allowed finish (back from the go-live target) minus forecast, in calendar days;
  · the critical path walks back from go-live through the predecessor with the latest forecast.
Exit code: 0 on target, 1 go-live forecast after its target or unknown, 2 the plan could not be read or has a cycle.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402


def summary(plan, res):
    ws = P.index(plan)[0]
    rows = []
    for nid in res['critical_path']:
        n = res['nodes'][nid]
        who = P.ws_label(ws, n['workstream']) if n['kind'] == 'MS' else f'{P.ws_label(ws, n["from"])} → {P.ws_label(ws, n["owed_to"])}'
        rows.append({'id': nid, 'kind': n['kind'], 'title': n['title'], 'team': who, 'planned': P.iso(n['pd']),
                     'forecast': P.iso(n.get('fd')), 'float_days': n['float'], 'open': n.get('open')})
    status, why = P.go_live_status(res)
    return {'schema': 'run-program/critical-path/1', 'today': res['today'], 'go_live': res['go_live'],
            'status': status, 'why': why, 'critical_path': rows,
            'float': {k: v['float'] for k, v in sorted(res['nodes'].items())}}


def print_summary(s, cr=None):
    gl = s['go_live']
    head = f'Go-live {gl["id"]} · target {gl["target"]} · forecast {gl["forecast"]}'
    if gl['shift_days'] is not None:
        head += f' · {"+" if gl["shift_days"] > 0 else ""}{gl["shift_days"]} d'
    print(head + f' · {s["status"]}: {s["why"]}')
    print('Critical path:')
    for i, r in enumerate(s['critical_path'], 1):
        fl = '' if r['float_days'] is None else f'float {r["float_days"]:>3} d'
        dates = f'planned {r["planned"] or "open":10} forecast {r["forecast"] or "?":10}'
        print(f'  {i:>2}. {r["id"]:6} {dates} {fl:13} {r["title"]}  [{r["team"]}]')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--today')
    ap.add_argument('--json', dest='json_out', help='write JSON here ("-" prints it)')
    a = ap.parse_args(argv)
    path = a.plan or os.path.join(P.find_repo(), 'program', 'plan.yaml')
    try:
        plan, _ = P.load(path)
        today = P.resolve_today(a.today, plan)
        res = P.compute(plan, today)
    except P.CycleError as e:
        print(f'Dependency cycle: {e}. Run check_plan.py.', file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f'Cannot read {path}: {e}', file=sys.stderr)
        return 2
    s = summary(plan, res)
    if a.json_out == '-':
        print(json.dumps(s, indent=1, ensure_ascii=False))
    else:
        print_summary(s)
        if a.json_out:
            with open(a.json_out, 'w', encoding='utf-8') as f:
                json.dump(s, f, indent=1, ensure_ascii=False)
    return 0 if s['status'] in ('On track', 'At risk') else 1


if __name__ == '__main__':
    sys.exit(main())
