#!/usr/bin/env python3
"""Critical path to go-live over milestones and dependencies, with dates-based float. Printed, and as JSON.

  critical_path.py [program/plan.yaml] [--today YYYY-MM-DD] [--json out.json | --json -]

How it computes (no model involved; the rules live in program_lib.compute and program_lib.program_status):
  · a milestone's duration = its committed date minus the last planned date before it (milestone or need date);
    a milestone with no committed date is looked through, so its hidden work stays in the next dated milestone;
  · forecast = max(committed date, latest predecessor forecast + duration, today while unfinished); a dependency
    forecasts at its resolved date, else its promise, else its need (flagged "no promise");
  · float = latest allowed finish (back from the go-live date) minus forecast, in calendar days;
  · critical = zero or negative float. The critical path walks back from go-live through the critical predecessor
    that finishes last; other critical chains (ties included) are printed under it;
  · a go-live with no committed date is never printed as a date: it is shown as its open question and its owner.
Exit code: 0 on target, 1 go-live forecast after its target or unknown, 2 the plan could not be read or has a cycle.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402


def summary(plan, res):
    plan, _ = P.sanitize(plan)
    ws = P.index(plan)[0]

    def row(nid):
        n = res['nodes'][nid]
        who = P.ws_label(ws, n['workstream']) if n['kind'] == 'MS' else f'{P.ws_label(ws, n["from"])} → {P.ws_label(ws, n["owed_to"])}'
        undated = n['kind'] == 'MS' and not n['pd'] and not n['done'] and not n['new']
        fin = n.get('done') or (n.get('resolved') if n['kind'] == 'DEP' else None)
        return {'id': nid, 'kind': n['kind'], 'title': n['title'], 'team': who, 'planned': P.iso(n['pd']),
                'forecast': None if undated else P.iso(n.get('fd')), 'float_days': n['float'], 'open': n.get('open'),
                'finished': P.iso(fin)}
    st = P.program_status(res)
    return {'schema': 'run-program/critical-path/1', 'today': res['today'], 'go_live': res['go_live'],
            'status': st['status'], 'why': st['why'], 'reasons': st['reasons'],
            'critical_path': [row(k) for k in res['critical_path']],
            'critical': res['critical'], 'float_basis': res['float_basis'],
            'critical_branches': [dict(b, items=[row(k) for k in b['chain']]) for b in res['critical_branches']],
            'float': {k: v['float'] for k, v in sorted(res['nodes'].items())}}


def go_live_line(gl):
    """One line for go-live. An uncommitted go-live is an open question with an owner, never a date."""
    if not gl.get('in_plan'):
        return 'Go-live: the plan names no go-live milestone'
    if gl.get('done'):
        return f'Go-live {gl["id"]} · done {gl["done"]}' + (f' · target {gl["target"]}' if gl['target'] else '')
    if not gl['target']:
        return f'Go-live {gl["id"]} · no committed date · open question: {gl["open"]} · owner: {gl["owner"]}'
    head = f'Go-live {gl["id"]} · target {gl["target"]} · forecast {gl["forecast"]}'
    if gl['uncertain']:
        head += ' or later (a floor: it rests on milestones with no committed date)'
    if gl['shift_days'] is not None:
        head += f' · {"+" if gl["shift_days"] > 0 else ""}{gl["shift_days"]} d'
    return head


def print_summary(s, cr=None):
    print(go_live_line(s['go_live']) + f' · {s["status"]}: {s["why"]}')
    for r in s.get('reasons', [])[1:]:
        print(f'  also: {r}')

    def line(i, r):
        fl = '' if r['float_days'] is None else f'float {r["float_days"]:>3} d'
        end = f'finished {r["finished"]:10}' if r.get('finished') else f'forecast {r["forecast"] or "open":10}'
        dates = f'planned {r["planned"] or "open":10} {end}'
        print(f'  {i:>2}. {r["id"]:6} {dates} {fl:13} {r["title"]}  [{r["team"]}]')
    if s.get('float_basis') == 'earliest':
        print('Driving chain (go-live has no committed date, so float is measured against the earliest possible finish):')
    else:
        print('Critical path (zero or negative float):')
    for i, r in enumerate(s['critical_path'], 1):
        line(i, r)
    if not s['critical_path']:
        print('  none: there is no go-live milestone to walk back from.')
    on = {r['id'] for r in s['critical_path']}
    for b in s.get('critical_branches', []):
        kind = 'Tied chain' if b['tied'] else 'Also critical'
        join = f', joins the path at {b["joins"]}' if b['joins'] else ''
        print(f'{kind} (float {b["float_days"]} d{join}):')
        for i, r in enumerate((r for r in b['items'] if r['id'] not in on), 1):
            line(i, r)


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
