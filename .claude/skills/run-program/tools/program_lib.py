#!/usr/bin/env python3
"""run-program shared library. Deterministic: the same plan and the same date give the same answers.

Loads program/plan.yaml (schema: plan-program/1, see ../../plan-program/reference/plan_schema.md), checks it against
the PR rules, and computes the schedule: forecasts, dates-based float, the critical path to go-live, slip and the
needs-attention list. Every tool in this folder imports it; none of them asks the model for a number.

Run the tools with PyYAML available:  uv run --with pyyaml python3 tools/<tool>.py
"""
import datetime as dt
import os
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit('PyYAML is missing. Run as: uv run --with pyyaml python3 tools/<tool>.py')

SCHEMA = 'plan-program/1'
GATES = ['G1', 'G2', 'G3', 'G4', 'G5']
STAGE_OF_GATE = {'G1': '1 Frame', 'G2': '2 Define', 'G3': '3 Design + prototype', 'G4': '4 Plan MVP 1',
                 'G5': '6 Release'}
ID_RX = {k: re.compile(rf'^{k}-\d{{2}}$') for k in ('WS', 'MS', 'DEP', 'CR')}
STORY_RX = re.compile(r'^ST-\d{2}$')
DATE_RX = re.compile(r'^\d{4}-\d{2}-\d{2}$')
HOURS_RX = re.compile(r'^(?P<a>[01]\d|2[0-3]):(?P<am>[0-5]\d)\s*-\s*(?P<b>[01]\d|2[0-4]):(?P<bm>[0-5]\d)$')
IANA_RX = re.compile(r'^(UTC|[A-Z][A-Za-z_]+(/[A-Za-z0-9_+\-]+)+)$')
CONFIRM_FULL = re.compile(r'^confirm\s*[—–-]\s*(?P<who>[^,<>]+?)\s*,\s*by\s+(?P<date>\d{4}-\d{2}-\d{2})\s*$', re.I)
# Same pattern review-doc uses to find placeholders inside documents.
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
BLANK_RX = re.compile(r'^\s*$|\b(TBD|TODO|TBC|XXX)\b|\?\?\?|<[^>]*>', re.I)
MULTI_OWNER_RX = re.compile(r'\s(and|&)\s|/|\+|;', re.I)
ROLE_WORDS = {'owner', 'lead', 'leads', 'manager', 'engineer', 'engineering', 'team', 'ops', 'cloudops', 'devops',
              'secops', 'admin', 'director', 'analyst', 'designer', 'pm', 'tpm', 'architect', 'sponsor', 'champion',
              'coordinator', 'specialist', 'partner', 'panel', 'desk', 'council', 'board', 'steward', 'head', 'chief',
              'officer', 'qa', 'uat', 'sre', 'security', 'platform', 'gtm', 'enablement', 'trainer', 'support',
              'reviewer', 'tester', 'committee', 'program', 'product', 'release', 'operations'}
DEP_STATUSES = {'open', 'promised', 'resolved', 'blocked'}
CR_STATUSES = {'proposed', 'approved', 'applied', 'rejected', 'withdrawn'}
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
TOP_REQUIRED = ['program', 'product', 'go_live', 'workstreams', 'milestones']

# Hard-coded thresholds (documented in HOWTO.md)
ATTENTION_DAYS = 14      # "due in 14 days"


class CycleError(Exception):
    def __init__(self, cycle):
        super().__init__(' → '.join(cycle))
        self.cycle = cycle


# ── reading ──────────────────────────────────────────────────────────────────
def find_repo(start=None):
    """The repo root is the nearest folder that holds sdlc/. Falls back to the start folder."""
    cur = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(cur, 'sdlc')):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.path.abspath(start or os.getcwd())
        cur = parent


def load(path):
    text = open(path, encoding='utf-8').read()
    data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        raise ValueError('plan.yaml must be a mapping at the top level')
    return data, text


def as_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str) and DATE_RX.match(v.strip()):
        try:
            return dt.date.fromisoformat(v.strip())
        except ValueError:
            return None
    return None


def iso(d):
    return d.isoformat() if isinstance(d, dt.date) else None


def listify(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def is_blank(v):
    return v is None or (isinstance(v, str) and bool(BLANK_RX.search(v))) or (isinstance(v, (list, dict)) and not v)


def resolve_today(arg, plan):
    """--today wins; then the plan's as_of (fixtures and seeds only); then the system date."""
    if arg:
        d = as_date(arg)
        if not d:
            raise ValueError(f'--today must be YYYY-MM-DD, got {arg!r}')
        return d
    return as_date(plan.get('as_of')) or dt.date.today()


def index(plan):
    def by_id(key):
        out = {}
        for item in plan.get(key) or []:
            if isinstance(item, dict) and item.get('id') is not None and str(item.get('id')) not in out:
                out[str(item['id'])] = item
        return out
    return by_id('workstreams'), by_id('milestones'), by_id('dependencies'), by_id('change_requests')


def confirm_parts(s):
    m = CONFIRM_FULL.match(s.strip()) if isinstance(s, str) else None
    return (m.group('who').strip(), as_date(m.group('date'))) if m else None


def ws_label(ws, wid):
    w = ws.get(wid) or {}
    return w.get('name') or wid or '?'


# ── rule checks (PR01–PR19) ──────────────────────────────────────────────────
class Findings:
    def __init__(self):
        self.items = []

    def add(self, rule, grade, where, message, fix=''):
        self.items.append({'rule': rule, 'grade': grade, 'where': where, 'message': message, 'suggested': fix})

    def counts(self):
        c = {'Fix': 0, 'Check': 0, 'Note': 0}
        for f in self.items:
            c[f['grade']] += 1
        return c


def _graph(ms, deps):
    """preds[node] → list of predecessor ids (milestones via `after`, dependencies via `blocks`)."""
    preds = {mid: [p for p in listify(m.get('after')) if p in ms] for mid, m in ms.items()}
    for did, d in deps.items():
        preds.setdefault(did, [])
        for b in listify(d.get('blocks')):
            if b in ms:
                preds[b].append(did)
    return preds


def topo(preds):
    """Kahn's algorithm over the predecessor map. Raises CycleError with one cycle."""
    succs = {n: [] for n in preds}
    for n, ps in preds.items():
        for p in ps:
            succs.setdefault(p, []).append(n)
    indeg = {n: len(set(ps)) for n, ps in preds.items()}
    ready = sorted(n for n, k in indeg.items() if k == 0)
    order = []
    while ready:
        n = ready.pop(0)
        order.append(n)
        for s in sorted(set(succs.get(n, []))):
            indeg[s] -= 1
            if indeg[s] == 0:
                ready.append(s)
                ready.sort()
    if len(order) < len(preds):
        left = {n for n in preds if n not in order}
        start = sorted(left)[0]
        path, seen, cur = [], {}, start
        while cur not in seen:           # walk predecessors inside the leftover set until one repeats
            seen[cur] = len(path)
            path.append(cur)
            cur = sorted(p for p in preds[cur] if p in left)[0]
        cyc = path[seen[cur]:] + [cur]
        raise CycleError(list(reversed(cyc)))
    return order


def ancestors(preds, node):
    out, stack = set(), [node]
    while stack:
        for p in preds.get(stack.pop(), []):
            if p not in out:
                out.add(p)
                stack.append(p)
    return out


def check(plan, today):
    F = Findings()
    ws, ms, deps, crs = index(plan)

    # PR01 required top-level keys
    for k in TOP_REQUIRED:
        if is_blank(plan.get(k)):
            F.add('PR01', 'Fix', 'plan', f'Required key `{k}` is missing or blank.',
                  f'Add `{k}:` (see plan_schema.md).')

    # PR02 id format and duplicates
    for key, prefix in (('workstreams', 'WS'), ('milestones', 'MS'), ('dependencies', 'DEP'), ('change_requests', 'CR')):
        seen = set()
        for i, item in enumerate(plan.get(key) or []):
            iid = str(item.get('id')) if isinstance(item, dict) else None
            if not iid or not ID_RX[prefix].match(iid):
                F.add('PR02', 'Fix', f'{key}[{i}]', f'Id {iid!r} is not in the form {prefix}-nn.',
                      f'Use the next unused {prefix}-nn id; ids are never reused.')
            elif iid in seen:
                F.add('PR02', 'Fix', iid, f'Id {iid} is used twice.', 'Give the second item the next unused id.')
            seen.add(iid)
    for mid, m in ms.items():
        for s in listify(m.get('stories')):
            if not STORY_RX.match(str(s)):
                F.add('PR02', 'Fix', mid, f'Story id {s!r} is not in the form ST-nn.', 'Cite the PRD story id.')

    # PR03 owner present · PR04 one owner · PR13 a role, not a name
    def owner_rules(where, owner, single=True):
        if is_blank(owner if not isinstance(owner, list) else (owner or None)):
            F.add('PR03', 'Fix', where, 'No owner.', 'Name the owner role that delivers it (a role, never a person).')
            return
        if isinstance(owner, list) or (single and MULTI_OWNER_RX.search(str(owner))):
            F.add('PR04', 'Fix', where, f'More than one owner: {owner!r}.',
                  'Pick the one role accountable for the date; the others become dependencies.')
            return
        words = set(re.findall(r'[a-z]+', str(owner).lower()))
        if '@' in str(owner) or not words & ROLE_WORDS:
            F.add('PR13', 'Check', where, f'Owner {owner!r} reads like a person, not a role.',
                  'Write the role ("QA lead", "Cloud operations lead"); people change, roles stay.')

    for wid, w in ws.items():
        owner_rules(wid, w.get('owner'))
        # PR05 time zone and working hours
        tz = w.get('time_zone')
        ok_tz = isinstance(tz, str) and IANA_RX.match(tz)
        if ok_tz:
            try:
                ZoneInfo(tz)
            except (ZoneInfoNotFoundError, ValueError):
                ok_tz = False
        if not ok_tz:
            F.add('PR05', 'Fix', wid, f'Time zone {tz!r} is not an IANA name.',
                  'Use an IANA zone such as America/Chicago or Asia/Kolkata (never CST or IST).')
        hm = HOURS_RX.match(str(w.get('working_hours') or ''))
        if not hm or (hm.group('a'), hm.group('am')) >= (hm.group('b'), hm.group('bm')):
            F.add('PR05', 'Fix', wid, f'Working hours {w.get("working_hours")!r} are not HH:MM-HH:MM.',
                  'Write the local working hours, e.g. "09:00-17:00".')
        for d in listify(w.get('working_days')):
            if d not in WEEKDAYS:
                F.add('PR05', 'Fix', wid, f'Working day {d!r} is not one of {", ".join(WEEKDAYS)}.', 'Use Mon … Sun.')

    preds = _graph(ms, deps)

    # PR06 committed date or an open question, never a date-shaped guess
    for mid, m in ms.items():
        owner_rules(mid, m.get('owner'))
        has_date, has_open = 'date' in m and m.get('date') is not None, 'open' in m and m.get('open') is not None
        if has_date and has_open:
            F.add('PR06', 'Fix', mid, 'Has both a date and an open question.',
                  'Keep the date only if it is committed; otherwise delete it and keep `open:`.')
        elif has_date and not as_date(m.get('date')):
            F.add('PR06', 'Fix', mid, f'Date {m.get("date")!r} is not a committed date (YYYY-MM-DD).',
                  'Write the committed date, or replace it with `open: "confirm — <who>, by <YYYY-MM-DD>"`.')
        elif has_open and not confirm_parts(m.get('open')):
            F.add('PR06', 'Fix', mid, f'Open question {m.get("open")!r} is not `confirm — <who>, by <YYYY-MM-DD>`.',
                  'Name who will commit the date and by when.')
        elif not has_date and not has_open:
            F.add('PR06', 'Fix', mid, 'No committed date and no open question.',
                  'Add `date:` if committed, or `open: "confirm — <who>, by <YYYY-MM-DD>"`.')
        if m.get('done') is not None and not as_date(m.get('done')):
            F.add('PR06', 'Fix', mid, f'Done date {m.get("done")!r} is not YYYY-MM-DD.', 'Write the date it was done.')
        # PR07 unknown references
        if m.get('workstream') not in ws:
            F.add('PR07', 'Fix', mid, f'Workstream {m.get("workstream")!r} is not defined.', 'Use a WS-nn id from `workstreams`.')
        for p in listify(m.get('after')):
            if p not in ms:
                F.add('PR07', 'Fix', mid, f'`after` names {p!r}, which is not a milestone.', 'Use an MS-nn id from `milestones`.')
        o = m.get('open')
        cp = confirm_parts(o) if o else None
        if cp and cp[1] and cp[1] < today:
            F.add('PR14', 'Check', mid, f'The confirm-by date {cp[1]} has passed ({o}).',
                  'Get the answer and commit the date, or agree a new confirm-by date with that owner.')

    if not is_blank(plan.get('go_live')) and plan.get('go_live') not in ms:
        F.add('PR07', 'Fix', 'go_live', f'go_live names {plan.get("go_live")!r}, which is not a milestone.',
              'Point go_live at the MS-nn id of the go-live milestone.')

    for did, d in deps.items():
        missing = [k for k in ('from', 'owed_to', 'what') if is_blank(d.get(k))]
        need = as_date(d.get('need'))
        if not need:
            missing.append('need (YYYY-MM-DD)')
        if missing:
            F.add('PR10', 'Fix', did, f'Dependency is missing: {", ".join(missing)}.',
                  'Write it as "<what>, owed by <from> to <owed_to>, needed <YYYY-MM-DD>".')
        for k in ('from', 'owed_to'):
            if not is_blank(d.get(k)) and d.get(k) not in ws:
                F.add('PR07', 'Fix', did, f'`{k}` names {d.get(k)!r}, which is not a workstream.', 'Use a WS-nn id.')
        for b in listify(d.get('blocks')):
            if b not in ms:
                F.add('PR07', 'Fix', did, f'`blocks` names {b!r}, which is not a milestone.', 'Use an MS-nn id.')
        status = d.get('status', 'open')
        if status not in DEP_STATUSES:
            F.add('PR10', 'Fix', did, f'Status {status!r} is not one of {sorted(DEP_STATUSES)}.', 'Use open, promised, blocked or resolved.')
        resolved = status == 'resolved'
        pr = d.get('promise')
        prd = as_date(pr)
        if pr is not None and not prd and not confirm_parts(pr):
            F.add('PR06', 'Fix', did, f'Promise {pr!r} is neither a committed date nor `confirm — <who>, by <date>`.',
                  'Write the date the owing team committed to, or an open confirm with its owner.')
        cp = confirm_parts(pr) if pr is not None else None
        if cp and cp[1] and cp[1] < today and not resolved:
            F.add('PR14', 'Check', did, f'The confirm-by date {cp[1]} has passed ({pr}).',
                  'Ask the owing team for a date now, or agree a new confirm-by date.')
        if pr is None and not resolved:
            F.add('PR12', 'Check', did, 'No delivery promise: the owing team has not given a date.',
                  f'Ask {ws_label(ws, d.get("from"))} for a promise date, or write `promise: "confirm — <who>, by <date>"`.')
        if prd and need and prd > need and not resolved:
            F.add('PR09', 'Fix', did, f'Promise {prd} sits {(prd - need).days} days after the need {need} (slip {(prd - need).days} d).',
                  'Pull the promise in, move the need (and say what moves with it), or raise a change request.')
        if not listify(d.get('blocks')):
            F.add('PR15', 'Check', did, 'Blocks no milestone, so it can never show on the critical path.',
                  'Add `blocks: [MS-nn]` for the milestone that waits on it.')
        if not is_blank(d.get('from')) and d.get('from') == d.get('owed_to'):
            F.add('PR10', 'Fix', did, 'A workstream owes this to itself; that is a task, not a dependency.',
                  'Move it into the workstream\'s milestone, or name the team that really owes it.')

    # PR08 cycles · PR11 a milestone dated before its predecessor · PR16 go-live rests on an open date
    try:
        topo(preds)
    except CycleError as e:
        F.add('PR08', 'Fix', e.cycle[0], f'Dependency cycle: {" → ".join(e.cycle)}.',
              'Break the loop: one of these cannot wait for the other.')
    for mid, m in ms.items():
        md = as_date(m.get('date'))
        if not md:
            continue
        for p in preds.get(mid, []):
            pd = as_date((ms.get(p) or {}).get('date')) if p in ms else as_date((deps.get(p) or {}).get('need'))
            if pd and pd > md:
                F.add('PR11', 'Fix', mid, f'Dated {md}, before its predecessor {p} ({pd}).',
                      f'Move {mid} to {pd} or later, or remove the link if it does not really wait.')
    gl = plan.get('go_live')
    if gl in ms:
        opens = sorted(n for n in ancestors(preds, gl) | {gl} if n in ms and as_date(ms[n].get('date')) is None
                       and not as_date(ms[n].get('done')))
        if opens:
            F.add('PR16', 'Check', gl, f'The go-live date rests on milestones with no committed date: {", ".join(opens)}.',
                  'Close those confirms first; until then the go-live forecast is a floor, not a date.')

    # PR17 as_of pins the date
    if plan.get('as_of') is not None:
        F.add('PR17', 'Note', 'as_of', f'as_of pins "today" to {plan.get("as_of")}. Fine for a seed or fixture, never in a live plan.',
              'Delete as_of in a live plan so the tools use the real date.')

    # PR18 change request complete · PR19 a decided change request names who decided
    for cid, c in crs.items():
        miss = [k for k in ('title', 'raised_by', 'raised', 'status') if is_blank(c.get(k))]
        if c.get('raised') is not None and not as_date(c.get('raised')):
            miss.append('raised as YYYY-MM-DD')
        if not listify(c.get('changes')):
            miss.append('changes')
        if c.get('status') and c.get('status') not in CR_STATUSES:
            miss.append(f'a known status (got {c.get("status")!r})')
        for ch in listify(c.get('changes')):
            if not isinstance(ch, dict):
                miss.append('changes as mappings')
                continue
            if 'milestone' in ch:
                if ch['milestone'] not in ms:
                    F.add('PR07', 'Fix', cid, f'Change names {ch["milestone"]!r}, which is not a milestone.', 'Use an MS-nn id.')
                if not isinstance(ch.get('add_days'), int):
                    miss.append('add_days as a whole number')
            elif 'dependency' in ch:
                if ch['dependency'] not in deps:
                    F.add('PR07', 'Fix', cid, f'Change names {ch["dependency"]!r}, which is not a dependency.', 'Use a DEP-nn id.')
                if not (as_date(ch.get('promise')) or as_date(ch.get('need'))):
                    miss.append('a new promise or need date')
            elif 'new_milestone' in ch:
                nm = ch.get('new_milestone') or {}
                if nm.get('id') in ms:
                    F.add('PR02', 'Fix', cid, f'New milestone id {nm.get("id")} is already used.', 'Reserve the next unused MS-nn id.')
                if not isinstance(nm.get('days'), int) or not nm.get('id') or not nm.get('title'):
                    miss.append('new_milestone id, title and days')
                for p in listify(nm.get('after')) + listify(ch.get('before')):
                    if p not in ms:
                        F.add('PR07', 'Fix', cid, f'Change names {p!r}, which is not a milestone.', 'Use an MS-nn id.')
            else:
                miss.append('a known change type (milestone + add_days, dependency, new_milestone)')
        if miss:
            F.add('PR18', 'Fix', cid, f'Change request is incomplete: {", ".join(dict.fromkeys(miss))}.',
                  'Fill it from the requester\'s words; the impact is computed, never written by hand.')
        if c.get('status') in ('approved', 'rejected', 'applied') and (is_blank(c.get('decided_by')) or not as_date(c.get('decided'))):
            F.add('PR19', 'Check', cid, f'Status is {c.get("status")} but `decided_by` or `decided` is missing.',
                  'Record the deciding role and the date, with the owner\'s words in the gate or CR record.')
        if not is_blank(c.get('raised_by')):
            words = set(re.findall(r'[a-z]+', str(c.get('raised_by')).lower()))
            if not words & ROLE_WORDS:
                F.add('PR13', 'Check', cid, f'raised_by {c.get("raised_by")!r} reads like a person, not a role.', 'Write the role.')
    return F


# ── schedule ─────────────────────────────────────────────────────────────────
def build_nodes(plan):
    ws, ms, deps, _ = index(plan)
    preds = _graph(ms, deps)
    nodes = {}
    for mid, m in ms.items():
        pd = as_date(m.get('date'))
        nodes[mid] = {'id': mid, 'kind': 'MS', 'pd': pd, 'target': pd, 'done': as_date(m.get('done')),
                      'open': m.get('open') if pd is None else None, 'preds': list(dict.fromkeys(preds.get(mid, []))),
                      'title': m.get('title', ''), 'workstream': m.get('workstream'), 'owner': m.get('owner'),
                      'gate': m.get('gate'), 'stories': listify(m.get('stories')), 'new': False}
    for did, d in deps.items():
        need = as_date(d.get('need'))
        st = d.get('status', 'open')
        nodes[did] = {'id': did, 'kind': 'DEP', 'pd': need, 'target': need, 'promise': as_date(d.get('promise')),
                      'promise_raw': d.get('promise'), 'resolved': as_date(d.get('resolved')) if st == 'resolved' else None,
                      'status': st, 'preds': [], 'title': d.get('what', ''), 'from': d.get('from'),
                      'owed_to': d.get('owed_to'), 'blocks': listify(d.get('blocks')), 'new': False}
    for n in nodes.values():       # base durations: planned date minus the last predecessor's planned date
        if n['kind'] == 'MS':
            starts = [nodes[p]['pd'] for p in n['preds'] if p in nodes and nodes[p]['pd']]
            n['start_pd'] = max(starts) if starts else n['pd']
            n['dur'] = max(0, (n['pd'] - n['start_pd']).days) if n['pd'] and n['start_pd'] else 0
        else:
            n['start_pd'], n['dur'] = n['pd'], 0
    return nodes


def apply_change_request(nodes, cr):
    """Apply a CR to the nodes in place (forecast only; the base durations stay)."""
    applied = []
    for ch in listify(cr.get('changes')):
        if 'milestone' in ch and ch['milestone'] in nodes:
            n, k = nodes[ch['milestone']], int(ch.get('add_days') or 0)
            n['dur'] += k
            if n['target']:
                n['target'] = n['target'] + dt.timedelta(days=k)
            applied.append(f'{ch["milestone"]} +{k} d of work')
        elif 'dependency' in ch and ch['dependency'] in nodes:
            n = nodes[ch['dependency']]
            if as_date(ch.get('promise')):
                n['promise'] = as_date(ch['promise'])
                applied.append(f'{ch["dependency"]} promise → {n["promise"]}')
            if as_date(ch.get('need')):
                n['pd'] = n['target'] = as_date(ch['need'])
                applied.append(f'{ch["dependency"]} need → {n["pd"]}')
        elif 'new_milestone' in ch:
            nm = ch['new_milestone']
            nid = str(nm['id'])
            nodes[nid] = {'id': nid, 'kind': 'MS', 'pd': None, 'target': None, 'done': None, 'open': None,
                          'preds': [p for p in listify(nm.get('after')) if p in nodes], 'title': nm.get('title', ''),
                          'workstream': nm.get('workstream'), 'owner': nm.get('owner'), 'gate': None,
                          'stories': listify(nm.get('stories')), 'new': True, 'start_pd': None,
                          'dur': int(nm.get('days') or 0)}
            for b in listify(ch.get('before')):
                if b in nodes:
                    nodes[b]['preds'].append(nid)
            applied.append(f'new {nid} ({nodes[nid]["dur"]} d) before {", ".join(listify(ch.get("before"))) or "nothing"}')
    return applied


def compute(plan, today, cr_id=None):
    """Forecast every node, then dates-based float and the critical path to go-live.

    Milestone forecast = max(target, latest predecessor forecast + own duration); an open milestone passes its
    predecessors' forecast through (zero duration) and is marked uncertain. A dependency's forecast is its resolved
    date, else its promise, else its need date (flagged "no promise"). Nothing unfinished is forecast in the past.
    """
    nodes = build_nodes(plan)
    applied = []
    if cr_id:
        crs = index(plan)[3]
        if cr_id not in crs:
            raise KeyError(f'{cr_id} is not a change request in this plan')
        applied = apply_change_request(nodes, crs[cr_id])
    preds = {k: v['preds'] for k, v in nodes.items()}
    order = topo(preds)
    succs = {k: [] for k in nodes}
    for k, v in nodes.items():
        for p in v['preds']:
            succs[p].append(k)
    for nid in order:
        n = nodes[nid]
        n['uncertain'] = any(nodes[p].get('uncertain') for p in n['preds'])
        if n['kind'] == 'DEP':
            n['no_promise'] = False
            if n['resolved'] or n['status'] == 'resolved':
                n['fd'] = n['resolved'] or n['pd']
            elif n['promise']:
                n['fd'] = n['promise']
            else:
                n['fd'], n['no_promise'] = n['pd'], True
            if n['status'] != 'resolved' and n['fd'] and n['fd'] < today:
                n['fd'] = today
            continue
        pf = [nodes[p]['fd'] for p in n['preds'] if nodes[p].get('fd')]
        if n['done']:
            n['fd'] = n['done']
        elif n['new']:
            n['fd'] = (max(pf) if pf else today) + dt.timedelta(days=n['dur'])
        elif n['target']:
            n['fd'] = max(n['target'], max(pf) + dt.timedelta(days=n['dur'])) if pf else n['target']
        else:   # open: no committed date
            n['fd'] = max(pf) if pf else None
            n['uncertain'] = True
        if not n['done'] and n['fd'] and n['fd'] < today:
            n['fd'] = today
    go = plan.get('go_live')
    for n in nodes.values():
        n['lf'], n['float'] = None, None
    if go in nodes:
        g = nodes[go]
        g['lf'] = g['pd'] or g['fd']
        for nid in reversed(order):
            if nid == go:
                continue
            lfs = [nodes[s]['lf'] - dt.timedelta(days=nodes[s]['dur']) for s in succs[nid] if nodes[s]['lf']]
            nodes[nid]['lf'] = min(lfs) if lfs else None
        for n in nodes.values():
            if n['lf'] and n.get('fd'):
                n['float'] = (n['lf'] - n['fd']).days
    path = []
    if go in nodes:
        cur = go
        path.append(cur)
        while nodes[cur]['preds']:
            cands = sorted(set(nodes[cur]['preds']),
                           key=lambda p: (-(nodes[p]['fd'].toordinal() if nodes[p].get('fd') else 0),
                                          nodes[p]['float'] if nodes[p]['float'] is not None else 10**6, p))
            cur = cands[0]
            path.append(cur)
        path.reverse()
    g = nodes.get(go, {})
    result = {
        'today': iso(today), 'cr': cr_id, 'applied': applied,
        'go_live': {'id': go, 'title': g.get('title'), 'target': iso(g.get('pd')),
                    'forecast': iso(g.get('fd')), 'uncertain': bool(g.get('uncertain')),
                    'shift_days': (g['fd'] - g['pd']).days if g.get('fd') and g.get('pd') else None},
        'critical_path': path, 'order': order, 'nodes': nodes, 'succs': succs,
    }
    return result


def go_live_status(res, today=None):
    """On track · At risk · Off track · Unknown, from the computed schedule only.

    Off track: go-live forecast after its target. At risk: on target, but an item on the way to go-live is overdue,
    has no delivery promise, or has no committed date. A dates-based plan has zero float on its driving chain by
    construction, so float alone is never the amber signal.
    """
    gl = res['go_live']
    nodes = res['nodes']
    if not gl['forecast'] or gl['shift_days'] is None:
        return 'Unknown', 'go-live has no committed date'
    if gl['shift_days'] > 0:
        return 'Off track', f'go-live forecast {gl["forecast"]} is {gl["shift_days"]} days after the target {gl["target"]}'
    today = as_date(res['today'])
    anc = ancestors({k: v['preds'] for k, v in nodes.items()}, gl['id']) | {gl['id']}
    opens = sorted(n for n in anc if nodes[n]['kind'] == 'MS' and nodes[n].get('open') and not nodes[n]['done'])
    if opens:
        return 'At risk', f'the path to go-live includes milestones with no committed date ({", ".join(opens)})'
    nop = sorted(n for n in anc if nodes[n]['kind'] == 'DEP' and nodes[n].get('no_promise') and nodes[n]['status'] != 'resolved')
    if nop:
        return 'At risk', f'dependencies on the way to go-live have no delivery promise ({", ".join(nop)})'
    late = sorted(n for n in anc if not (nodes[n].get('done') or nodes[n].get('status') == 'resolved')
                  and nodes[n]['pd'] and nodes[n]['pd'] < today)
    if late:
        return 'At risk', f'items on the way to go-live are overdue ({", ".join(late)})'
    return 'On track', f'go-live forecast {gl["forecast"]} meets the target {gl["target"]}'


def path_to_green(res, plan):
    """Where the critical path loses days, and what date each origin must hit to win them back. Computed."""
    ws = index(plan)[0]
    nodes, path = res['nodes'], res['critical_path']
    out, worst = [], 0
    for nid in path:
        n = nodes[nid]
        if n['float'] is not None and n['float'] < worst:
            gain = worst - n['float']
            worst = n['float']
            need_by = n['fd'] - dt.timedelta(days=gain)
            if n['kind'] == 'DEP':
                out.append({'id': nid, 'days': gain, 'text':
                            f'{nid} {n["title"]}: owed by {ws_label(ws, n["from"])} to {ws_label(ws, n["owed_to"])}. '
                            f'Forecast {n["fd"]}; it must land by {need_by} to win back {gain} days.'})
            else:
                out.append({'id': nid, 'days': gain, 'text':
                            f'{nid} {n["title"]}: forecast {n["fd"]}; it must finish by {need_by} to win back {gain} days.'})
    for nid in path:
        n = nodes[nid]
        if n['kind'] == 'MS' and n.get('open'):
            out.append({'id': nid, 'days': 0, 'text': f'{nid} {n["title"]} has no committed date: {n["open"]}.'})
    return out


def attention(plan, res, today):
    """Needs-attention list, each item once: overdue > no delivery promise > due in 14 days."""
    ws = index(plan)[0]
    horizon = today + dt.timedelta(days=ATTENTION_DAYS)
    rows, seen = [], set()

    def add(cat, nid, text, date):
        if nid not in seen:
            seen.add(nid)
            rows.append({'category': cat, 'id': nid, 'text': text, 'date': iso(date)})
    nodes = res['nodes']
    items = sorted(nodes.values(), key=lambda n: (n['pd'] or dt.date.max, n['id']))
    for n in items:
        if n['kind'] == 'MS' and not n['done'] and n['pd'] and n['pd'] < today:
            add('overdue', n['id'], f'{n["title"]}: due {n["pd"]}, {(today - n["pd"]).days} days late. Owner: {n["owner"]}.', n['pd'])
        if n['kind'] == 'DEP' and n['status'] != 'resolved':
            if n['pd'] and n['pd'] < today:
                add('overdue', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {n["pd"]}, '
                    f'{(today - n["pd"]).days} days late.', n['pd'])
            elif n['promise'] and n['promise'] < today:
                add('overdue', n['id'], f'{n["title"]}: promised {n["promise"]} by {ws_label(ws, n["from"])}, not resolved.', n['promise'])
    for n in items:
        if n['kind'] == 'DEP' and n['status'] != 'resolved' and not n['promise']:
            extra = f' Open: {n["promise_raw"]}.' if n.get('promise_raw') else ''
            add('no promise', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {n["pd"]}; '
                f'{ws_label(ws, n["from"])} has given no date.{extra}', n['pd'])
    for n in items:
        if n['kind'] == 'MS' and not n['done'] and n['pd'] and today <= n['pd'] <= horizon:
            add('due in 14 days', n['id'], f'{n["title"]}: due {n["pd"]}. Owner: {n["owner"]}.', n['pd'])
        if n['kind'] == 'DEP' and n['status'] != 'resolved' and n['pd'] and today <= n['pd'] <= horizon:
            add('due in 14 days', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {n["pd"]}.', n['pd'])
    return rows


def blocked(plan, res, today):
    """Milestones waiting directly on a dependency that is blocked, overdue, or promised after its need."""
    ws = index(plan)[0]
    nodes, out = res['nodes'], []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        if n['kind'] != 'MS' or n['done']:
            continue
        for p in n['preds']:
            d = nodes[p]
            if d['kind'] != 'DEP' or d['status'] == 'resolved':
                continue
            why = None
            if d['status'] == 'blocked':
                why = 'marked blocked'
            elif d['pd'] and d['pd'] < today:
                why = f'overdue since {d["pd"]}'
            elif d['promise'] and d['pd'] and d['promise'] > d['pd']:
                why = f'promised {d["promise"]}, {(d["promise"] - d["pd"]).days} days after its need {d["pd"]}'
            if why:
                out.append({'id': n['id'], 'by': p, 'text': f'{n["id"]} {n["title"]} waits on {p} '
                            f'({d["title"]}, owed by {ws_label(ws, d["from"])}): {why}.'})
    return out


def slips(plan):
    out = []
    for did, d in index(plan)[2].items():
        need, pr = as_date(d.get('need')), as_date(d.get('promise'))
        if need and pr and pr > need and d.get('status') != 'resolved':
            out.append({'id': did, 'need': iso(need), 'promise': iso(pr), 'slip_days': (pr - need).days})
    return out


# ── working days and time zones (nudges) ─────────────────────────────────────
def working_days(w):
    days = listify(w.get('working_days')) or WEEKDAYS[:5]
    return {WEEKDAYS.index(d) for d in days if d in WEEKDAYS}


def is_working(d, w):
    return d.weekday() in working_days(w) and d not in {as_date(h) for h in listify(w.get('holidays'))}


def nth_working_day_after(d, n, w):
    cur, k = d, 0
    while k < n:
        cur += dt.timedelta(days=1)
        if is_working(cur, w):
            k += 1
    return cur


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s).lower()).strip('-') or 'owner'


def jsonable(res):
    """The schedule as plain JSON (dates as ISO strings)."""
    def conv(v):
        if isinstance(v, dt.date):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        if isinstance(v, list):
            return [conv(x) for x in v]
        return v
    return conv({k: v for k, v in res.items() if k not in ('succs', 'order')})
