#!/usr/bin/env python3
"""Owner nudges: drafts ONE digest per owner role. Nothing is ever sent.

  nudges.py [program/plan.yaml] [--out program/nudges] [--today YYYY-MM-DD | --now 2027-02-15T14:00:00Z]
  nudges.py --send [--go]        try to send the drafts whose send day is today: the sender refuses (see send())

What goes into an owner's digest (computed from the plan, in that owner's time zone):
  · their milestones and the dependencies their team owes that are due by the end of the next 2 working days,
    or already late (a promise date that has passed counts as late);
  · their open `confirm — <role>, by <date>` items whose date falls in the same window;
  · dependencies resolved in the last 7 days, as a note to the team that was waiting on them.
Rules in code: changes only (state.json remembers what was drafted), at most 1 digest per owner per send day,
at most 8 items per digest, no digest on the owner's day off, and the send window is the start of their working day.
A digest drafted after that start (say at 18:00 local) is for the NEXT working morning, never for a window that
has already passed. Drafts land in <out>/outbox/<send day>/<role>.md, and --send looks only at today's folder.
A malformed --today or --now is an error (exit 2), never a silent fall back to the system date.
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402

MAX_ITEMS = 8               # per digest
MAX_DIGESTS_PER_DAY = 1     # per owner, per local day
WINDOW_WORKING_DAYS = 2
RESOLVED_LOOKBACK_DAYS = 7


# ── the sender: the kill switch lives here, not in the caller ────────────────
def send(digest_path, go, nudges_dir):
    """Refuses unless the owner said go (--go) AND <nudges_dir>/SEND_ENABLED exists. Even then it only prints.

    Sending is not implemented on purpose. There is no transport, no address book and no token in this repo, so a
    bug elsewhere can never turn a draft into a message.
    """
    if not go:
        print(f'REFUSED  {digest_path}: no --go. Nothing sends without the owner\'s go.')
        return False
    if not os.path.exists(os.path.join(nudges_dir, 'SEND_ENABLED')):
        print(f'REFUSED  {digest_path}: kill switch is on (no {os.path.join(nudges_dir, "SEND_ENABLED")}).')
        return False
    print(f'WOULD SEND {digest_path}: sending is not implemented; nothing left this machine.')
    return False


# ── drafting ─────────────────────────────────────────────────────────────────
def owner_roles(plan):
    """role → the workstream whose time zone and working hours apply (the first one the role owns)."""
    ws, ms, _, _ = P.index(plan)
    out = {}
    for w in ws.values():
        if not P.is_blank(w.get('owner')):
            out.setdefault(str(w['owner']), w)
    for m in ms.values():
        if not P.is_blank(m.get('owner')) and m.get('workstream') in ws:
            out.setdefault(str(m['owner']), ws[m['workstream']])
    return out


def local_today(w, now, fixed):
    if fixed:
        return fixed
    return now.astimezone(ZoneInfo(w['time_zone'])).date()


def day_start(day, w):
    h = P.HOURS_RX.match(str(w.get('working_hours')))
    return dt.datetime.combine(day, dt.time(int(h.group('a')), int(h.group('am'))), ZoneInfo(w['time_zone']))


def send_window(day, w):
    """Start of the owner's working day on `day` (or the next working day), in local time and in UTC."""
    guard = 0
    while not P.is_working(day, w) and guard < 400:
        day += dt.timedelta(days=1)
        guard += 1
    start = day_start(day, w)
    return start, start.astimezone(dt.timezone.utc)


def send_day(w, now, fixed):
    """(drafted_on, send_day). send_day is None on the owner's day off.

    With a pinned date (--today, as_of) there is no clock, so the digest is for that day's window. With a clock,
    a digest drafted after the start of the owner's working day is for the next working morning.
    """
    if fixed:
        return fixed, (fixed if P.is_working(fixed, w) else None)
    local = now.astimezone(ZoneInfo(w['time_zone']))
    drafted = local.date()
    if not P.is_working(drafted, w):
        return drafted, None
    if local <= day_start(drafted, w):
        return drafted, drafted
    return drafted, P.nth_working_day_after(drafted, 1, w)


def items_for(role, plan, res, day, w):
    ws, ms, deps, _ = P.index(plan)
    end = P.nth_working_day_after(day, WINDOW_WORKING_DAYS, w)
    nodes, items = res['nodes'], []

    def when(d):
        if d < day:
            return f'{(day - d).days} days late'
        return 'today' if d == day else f'due {d}'
    for mid, m in ms.items():
        n = nodes.get(mid)
        if n and m.get('owner') == role and not n['done'] and n['pd'] and n['pd'] <= end:
            items.append({'key': mid, 'fp': f'{n["pd"]}|open', 'date': n['pd'], 'late': n['pd'] < day,
                          'text': f'**{mid}** {n["title"]}: {when(n["pd"])} ({n["pd"]}).'})
    for did, d in deps.items():
        n = nodes.get(did)
        if not n:
            continue
        owing = (ws.get(d.get('from')) or {}).get('owner')
        waiting = (ws.get(d.get('owed_to')) or {}).get('owner')
        if owing == role and n['status'] != 'resolved' and n['pd']:
            due = min(x for x in (n['pd'], n['promise']) if x)
            if due <= end:
                pr = f'your promise {n["promise"]}' if n['promise'] else 'no promise given yet'
                broken = bool(n['promise'] and n['promise'] < day <= n['pd'])
                tail = (f'Your promise date passed {P.days((day - n["promise"]).days)} ago' if broken
                        else when(n['pd']).capitalize())
                items.append({'key': did, 'fp': f'{n["pd"]}|{n["promise"]}|{n["status"]}', 'date': due,
                              'late': n['pd'] < day or broken, 'text': f'**{did}** {n["title"]}: owed to '
                              f'{P.ws_label(ws, d.get("owed_to"))}, needed {n["pd"]}, {pr}. {tail}.'})
        if waiting == role and n['status'] == 'resolved' and n['resolved'] and \
                day - dt.timedelta(days=RESOLVED_LOOKBACK_DAYS) <= n['resolved'] <= day:
            unblocks = ', '.join(listed for listed in n['blocks']) or 'nothing listed'
            items.append({'key': f'resolved:{did}', 'fp': f'{n["resolved"]}', 'date': n['resolved'], 'late': False,
                          'text': f'**{did} resolved** by {P.ws_label(ws, d.get("from"))} on {n["resolved"]}: '
                          f'{n["title"]}. It was blocking {unblocks}.'})
    for src, raw in [(mid, m.get('open')) for mid, m in ms.items() if not P.as_date(m.get('done'))] + \
                    [(did, d.get('promise')) for did, d in deps.items() if d.get('status') != 'resolved']:
        cp = P.confirm_parts(raw) if isinstance(raw, str) else None
        if cp and cp[0].lower() == str(role).lower() and cp[1] and cp[1] <= end:
            items.append({'key': f'confirm:{src}', 'fp': f'{cp[1]}', 'date': cp[1], 'late': cp[1] < day,
                          'text': f'**{src}** you owe an answer: "{raw}". {when(cp[1]).capitalize()}.'})
    items.sort(key=lambda i: (not i['late'], i['date'], i['key']))
    return items, end


def draft(plan, plan_path, out_dir, now=None, fixed_day=None):
    """Write the digests. Returns a list of {role, path | skipped}. Never sends."""
    plan, _ = P.sanitize(plan)
    now = now or dt.datetime.now(dt.timezone.utc)
    today_for_schedule = fixed_day or now.date()
    res = P.compute(plan, today_for_schedule)
    state_path = os.path.join(out_dir, 'state.json')
    state = None
    if os.path.exists(state_path):
        try:
            state = json.load(open(state_path, encoding='utf-8'))
        except ValueError:
            state = None
    if not isinstance(state, dict) or not isinstance(state.get('roles'), dict):
        state = {'schema': 'run-program/nudges-state/1', 'roles': {}}
    results = []
    for role, w in sorted(owner_roles(plan).items()):
        if not P.valid_zone(w.get('time_zone')) or not P.valid_hours(w.get('working_hours')):
            results.append({'role': role, 'skipped': f'workstream {w.get("id")} has no valid time zone or working hours '
                            '(PR05), so no send window can be set'})
            continue
        drafted_on, day = send_day(w, now, fixed_day)
        rs = state['roles'].setdefault(role, {'last_drafted': None, 'items': {}})
        if day is None:
            results.append({'role': role, 'skipped': f'{drafted_on} is not a working day in {w["time_zone"]}'})
            continue
        if rs['last_drafted'] == day.isoformat() and MAX_DIGESTS_PER_DAY == 1:
            results.append({'role': role, 'skipped': f'already drafted a digest for {day} (cap: {MAX_DIGESTS_PER_DAY} per day)'})
            continue
        items, end = items_for(role, plan, res, day, w)
        changed = [i for i in items if rs['items'].get(i['key']) != i['fp']]
        if not items:
            results.append({'role': role, 'skipped': f'nothing due by {end} and nothing resolved for them'})
            continue
        if not changed:
            results.append({'role': role, 'skipped': 'nothing changed since the last digest'})
            continue
        kept, extra = changed[:MAX_ITEMS], len(changed) - MAX_ITEMS
        local, utc = send_window(day, w)
        lines = [f'# Digest for {role} · {day}', '',
                 f'Draft, not sent. Drafted {drafted_on}. Send window: {local:%H:%M} {w["time_zone"]} on {local:%Y-%m-%d} '
                 f'({utc:%H:%M} UTC), and only after the owner says go.',
                 f'Window: due by {end} (next {WINDOW_WORKING_DAYS} working days), plus anything late. '
                 'Changes since the last digest only.', '']
        lines += [f'{k}. {i["text"]}' for k, i in enumerate(kept, 1)]
        if extra > 0:
            lines.append(f'\n+{extra} more on the dashboard (cap: {MAX_ITEMS} items per digest).')
        lines += ['', f'Source: {plan_path}, computed by run-program/tools/nudges.py. The dashboard has the full picture.', '']
        folder = os.path.join(out_dir, 'outbox', day.isoformat())
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, P.slug(role) + '.md')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        for i in kept:
            rs['items'][i['key']] = i['fp']
        rs['last_drafted'] = day.isoformat()
        results.append({'role': role, 'path': path, 'items': len(kept), 'more': max(0, extra),
                        'drafted_on': drafted_on.isoformat(), 'send_day': day.isoformat()})
    os.makedirs(out_dir, exist_ok=True)
    with open(state_path, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=1, ensure_ascii=False, sort_keys=True)
    return results


def send_dates(plan, now, fixed):
    """The local dates that count as "today" for --send: the pinned date, else today in each owner's time zone."""
    if fixed:
        return [fixed]
    out = set()
    for w in (owner_roles(plan).values() if plan else []):
        if P.valid_zone(w.get('time_zone')):
            out.add(now.astimezone(ZoneInfo(w['time_zone'])).date())
    return sorted(out or {now.astimezone().date()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--out', help='nudges folder (default program/nudges)')
    ap.add_argument('--today', help='pin every owner\'s local date (tests, seeds)')
    ap.add_argument('--now', help='UTC instant, e.g. 2027-02-15T20:00:00Z; each owner\'s date follows their zone')
    ap.add_argument('--send', action='store_true', help='try to send the drafts whose send day is today (refused)')
    ap.add_argument('--go', action='store_true', help='the owner\'s go; still refused without SEND_ENABLED')
    a = ap.parse_args(argv)
    repo = P.find_repo()
    path = a.plan or os.path.join(repo, 'program', 'plan.yaml')
    out = a.out or os.path.join(repo, 'program', 'nudges')
    fixed = None
    if a.today:
        fixed = P.as_date(a.today)
        if not fixed:
            print(f'--today must be YYYY-MM-DD, got {a.today!r}. Nothing was drafted.', file=sys.stderr)
            return 2
    now = dt.datetime.now(dt.timezone.utc)
    if a.now:
        try:
            now = dt.datetime.fromisoformat(a.now.replace('Z', '+00:00'))
        except ValueError:
            print(f'--now must be an ISO instant such as 2027-02-15T20:00:00Z, got {a.now!r}. Nothing was drafted.',
                  file=sys.stderr)
            return 2
        if now.tzinfo is None:
            now = now.replace(tzinfo=dt.timezone.utc)
    plan, err = None, None
    try:
        plan = P.sanitize(P.load(path)[0])[0]
    except Exception as e:  # noqa: BLE001
        err = e
    if plan and not fixed and not a.now and plan.get('as_of'):
        fixed = P.as_date(plan['as_of'])
    if a.send:
        dates = send_dates(plan, now, fixed)
        drafts = sorted(p for d in dates for p in glob.glob(os.path.join(out, 'outbox', d.isoformat(), '*.md')))
        if not drafts:
            print(f'No drafts to send for {", ".join(d.isoformat() for d in dates)}.')
        for d in drafts:
            send(d, a.go, out)
        return 0
    if plan is None:
        print(f'Cannot read {path}: {err}', file=sys.stderr)
        return 2
    try:
        results = draft(plan, os.path.relpath(path), out, now=now, fixed_day=fixed)
    except P.CycleError as e:
        print(f'Dependency cycle: {e}. Run check_plan.py; nothing was drafted.', file=sys.stderr)
        return 2
    for r in results:
        if 'path' in r:
            more = f' (+{r["more"]} capped)' if r['more'] else ''
            print(f'DRAFTED  {r["role"]}: {r["items"]} items{more} → {os.path.relpath(r["path"])}')
        else:
            print(f'SKIPPED  {r["role"]}: {r["skipped"]}')
    print('Nothing was sent. Sending needs the owner\'s go, --go and a SEND_ENABLED file, and is not implemented.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
