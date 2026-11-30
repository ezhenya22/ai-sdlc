#!/usr/bin/env python3
"""Critical-path impact of one change request. Prints the go-live shift in days and which milestones move.

  change_impact.py CR-nn [program/plan.yaml] [--today YYYY-MM-DD] [--json -]

The plan is not edited. The CR's `changes` are applied to a copy (milestone + add_days, dependency with a new
promise or need, new_milestone with days, after and before), the schedule is recomputed, and every forecast is
compared with the plan as written. The product owner decides; this only says what the change costs.

Work added is work added. A new milestone starts no earlier than today, however long ago its predecessors
finished. Days added to a milestone with no committed date still move every dated milestone after it. When go-live
itself has no committed date, the shift is not printed as dates: the tool says why ("no committed date: impact cannot
be computed") and gives the days the earliest possible go-live moves. It never prints "no change" for a change it
could not score, and it refuses (exit 2) a change it cannot apply: days added to a milestone that is already done,
a new milestone whose id is taken, or a change that creates a cycle.
Exit code: 0 computed (scored or not, see `scored`), 2 the plan or the CR could not be read or applied.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402


def impact(plan, today, cr_id):
    plan, _ = P.sanitize(plan)
    base = P.compute(plan, today)
    after = P.compute(plan, today, cr_id)
    moved = []
    for nid, n in sorted(after['nodes'].items()):
        b = base['nodes'].get(nid)
        if n['kind'] != 'MS' or (n.get('open') and not n['new']):
            continue          # an uncommitted date is never shown as a date, so it cannot "move"
        if b is None:
            moved.append({'id': nid, 'title': n['title'], 'before': None, 'after': P.iso(n['fd']), 'days': None, 'new': True})
        elif b.get('fd') and n.get('fd') and b['fd'] != n['fd']:
            moved.append({'id': nid, 'title': n['title'], 'before': P.iso(b['fd']), 'after': P.iso(n['fd']),
                          'days': (n['fd'] - b['fd']).days, 'new': False})
    gid = base['go_live']['id']
    gb, ga = base['go_live']['forecast'], after['go_live']['forecast']
    shift = (P.as_date(ga) - P.as_date(gb)).days if gb and ga else None
    fb, fa = base['go_live'].get('floor'), after['go_live'].get('floor')
    nb, na = base['nodes'].get(gid) or {}, after['nodes'].get(gid) or {}
    # the earliest possible go-live, before and after: the looked-through value when go-live has no date of its own
    eb, ea = nb.get('pt') or nb.get('fd'), na.get('pt') or na.get('fd')
    floor_shift = (ea - eb).days if ea and eb else None
    why = None
    if not base['go_live'].get('in_plan'):
        why = 'the plan names no go-live milestone: impact cannot be computed'
    elif shift is None:
        why = f'go-live {gid} has no committed date: impact cannot be computed as dates ({base["go_live"].get("open")})'
    elif not after['applied']:
        shift = None
        why = f'{cr_id} names no change that can be applied (check_plan.py reports why)'
    floor_note = None
    if shift is not None and after['go_live']['uncertain']:
        opens = sorted(k for k in P.ancestors({k: v['preds'] for k, v in after['nodes'].items()}, gid)
                       if after['nodes'][k]['kind'] == 'MS' and after['nodes'][k].get('open') and not after['nodes'][k]['done']
                       and not after['nodes'][k]['new'])
        floor_note = (f'a floor: go-live rests on milestones with no committed date ({", ".join(opens)}), '
                      'so the real shift can be larger')
    cr = P.index(plan)[3][cr_id]
    return {'schema': 'run-program/change-impact/1', 'cr': cr_id, 'title': cr.get('title'), 'status': cr.get('status'),
            'today': today.isoformat(), 'applied': after['applied'], 'go_live_id': gid,
            'go_live_target': base['go_live']['target'], 'go_live_before': gb, 'go_live_after': ga,
            'go_live_shift_days': shift, 'milestones_moved': moved,
            'critical_path_before': base['critical_path'], 'critical_path_after': after['critical_path'],
            'scored': shift is not None, 'why_not_scored': why, 'earliest_go_live_shift_days': floor_shift,
            'floor_note': floor_note, 'go_live_floor_before': fb, 'go_live_floor_after': fa}


def shift_words(r):
    """The go-live line of the result, in words. Never "no change" for a change that could not be scored."""
    s = r['go_live_shift_days']
    if s is None:
        e = r.get('earliest_go_live_shift_days')
        more = ''
        if e:
            more = f' The earliest possible go-live moves {P.days(abs(e))} {"later" if e > 0 else "earlier"}.'
        elif e == 0:
            more = ' The earliest possible go-live does not move; that is a floor, not a forecast.'
        return f'not scored: {r["why_not_scored"]}.{more}'
    word = 'no change' if s == 0 else (f'{P.days(s)} later' if s > 0 else f'{P.days(-s)} earlier')
    if r.get('floor_note'):
        word = ('at least ' + word if s > 0 else word + ' computed') + f'; {r["floor_note"]}'
    return word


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
        print(f'Cannot compute {a.cr} on {path}: applying it gives a dependency cycle: {e}. Run check_plan.py (PR08).',
              file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        msg = e.args[0] if isinstance(e, KeyError) and e.args else e
        print(f'Cannot compute {a.cr} on {path}: {msg}', file=sys.stderr)
        return 2
    if a.json_out == '-':
        print(json.dumps(r, indent=1, ensure_ascii=False))
        return 0
    print(f'{r["cr"]} {r["title"]} ({r["status"]})')
    print(f'  applied: {"; ".join(r["applied"])}')
    if r['scored']:
        print(f'  go-live {r["go_live_id"]}: forecast {r["go_live_before"]} → {r["go_live_after"]} ({shift_words(r)}); '
              f'target {r["go_live_target"]}')
    else:
        print(f'  go-live {r["go_live_id"]}: {shift_words(r)}')
    print(f'  milestones that move: {len(r["milestones_moved"])}')
    for m in r['milestones_moved']:
        d = 'new' if m['new'] else f'{m["days"]:+d} d'
        print(f'    {m["id"]:6} {m["before"] or "—":10} → {m["after"]:10} {d:>6}  {m["title"]}')
    if r['critical_path_before'] != r['critical_path_after']:
        print(f'  critical path changes: {" → ".join(r["critical_path_after"])}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
