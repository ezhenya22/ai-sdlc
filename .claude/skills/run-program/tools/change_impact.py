#!/usr/bin/env python3
"""Critical-path impact of one change request. Prints the go-live shift in days and which milestones move.

  change_impact.py CR-nn [program/plan.yaml] [--today YYYY-MM-DD] [--json -]

The plan is not edited. The CR's `changes` are applied to a copy (milestone + add_days, dependency with a new
promise or need, new_milestone with days, after and before), the schedule is recomputed, and every forecast is
compared with the plan as written. The product owner decides; this only says what the change costs.
Exit code: 0 computed, 2 the plan or the CR could not be read.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402


def impact(plan, today, cr_id):
    base = P.compute(plan, today)
    after = P.compute(plan, today, cr_id)
    moved = []
    for nid, n in sorted(after['nodes'].items()):
        b = base['nodes'].get(nid)
        if n['kind'] != 'MS' or n.get('open'):
            continue          # an uncommitted date is never shown as a date, so it cannot "move"
        if b is None:
            moved.append({'id': nid, 'title': n['title'], 'before': None, 'after': P.iso(n['fd']), 'days': None, 'new': True})
        elif b.get('fd') and n.get('fd') and b['fd'] != n['fd']:
            moved.append({'id': nid, 'title': n['title'], 'before': P.iso(b['fd']), 'after': P.iso(n['fd']),
                          'days': (n['fd'] - b['fd']).days, 'new': False})
    gb, ga = base['go_live']['forecast'], after['go_live']['forecast']
    shift = (P.as_date(ga) - P.as_date(gb)).days if gb and ga else None
    cr = P.index(plan)[3][cr_id]
    return {'schema': 'run-program/change-impact/1', 'cr': cr_id, 'title': cr.get('title'), 'status': cr.get('status'),
            'today': today.isoformat(), 'applied': after['applied'], 'go_live_id': base['go_live']['id'],
            'go_live_target': base['go_live']['target'], 'go_live_before': gb, 'go_live_after': ga,
            'go_live_shift_days': shift, 'milestones_moved': moved,
            'critical_path_before': base['critical_path'], 'critical_path_after': after['critical_path']}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cr')
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--today')
    ap.add_argument('--json', dest='json_out', help='"-" prints JSON instead of text')
    a = ap.parse_args(argv)
    path = a.plan or os.path.join(P.find_repo(), 'program', 'plan.yaml')
    try:
        plan, _ = P.load(path)
        today = P.resolve_today(a.today, plan)
        r = impact(plan, today, a.cr)
    except P.CycleError as e:
        print(f'Dependency cycle: {e}. Run check_plan.py.', file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f'Cannot compute {a.cr} on {path}: {e}', file=sys.stderr)
        return 2
    if a.json_out == '-':
        print(json.dumps(r, indent=1, ensure_ascii=False))
        return 0
    s = r['go_live_shift_days']
    word = 'no change' if s == 0 else (f'{s} days later' if s and s > 0 else f'{-s} days earlier' if s else 'unknown')
    print(f'{r["cr"]} {r["title"]} ({r["status"]})')
    print(f'  applied: {"; ".join(r["applied"])}')
    print(f'  go-live {r["go_live_id"]}: forecast {r["go_live_before"]} → {r["go_live_after"]} ({word}); target {r["go_live_target"]}')
    print(f'  milestones that move: {len(r["milestones_moved"])}')
    for m in r['milestones_moved']:
        d = 'new' if m['new'] else f'{m["days"]:+d} d'
        print(f'    {m["id"]:6} {m["before"] or "—":10} → {m["after"]:10} {d:>6}  {m["title"]}')
    if r['critical_path_before'] != r['critical_path_after']:
        print(f'  critical path changes: {" → ".join(r["critical_path_after"])}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
