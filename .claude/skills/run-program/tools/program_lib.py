#!/usr/bin/env python3
"""run-program shared library. Deterministic: the same plan and the same date give the same answers.

Loads program/plan.yaml (schema: plan-program/1, see ../../plan-program/reference/plan_schema.md), checks it against
the PR rules, and computes the schedule: forecasts, dates-based float, the critical path to go-live, slip, the
program status and the needs-attention list. Every tool in this folder imports it; none of them asks the model for a
number. The status and "overdue" are each decided in ONE place here (program_status, overdue_of) so that two views
of the same plan can never disagree.

Run the tools with PyYAML available:  uv run --with pyyaml python3 tools/<tool>.py
"""
import copy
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
MULTI_OWNER_RX = re.compile(r'\s(?:and|&)\s|/|\+|;', re.I)
ROLE_WORDS = {'owner', 'lead', 'leads', 'manager', 'engineer', 'engineering', 'team', 'ops', 'cloudops', 'devops',
              'secops', 'admin', 'director', 'analyst', 'designer', 'pm', 'tpm', 'architect', 'sponsor', 'champion',
              'coordinator', 'specialist', 'partner', 'panel', 'desk', 'council', 'board', 'steward', 'head', 'chief',
              'officer', 'qa', 'uat', 'sre', 'security', 'platform', 'gtm', 'enablement', 'trainer', 'support',
              'reviewer', 'tester', 'committee', 'program', 'product', 'release', 'operations'}
# The noun that makes a phrase a role or a group that can own a date. PR04 counts two owners only when two parts of
# the owner text each carry one ("App engineering lead / QA lead"), so "Research and development lead" is one role.
ROLE_HEADS = {'owner', 'lead', 'leads', 'manager', 'engineer', 'director', 'analyst', 'designer', 'pm', 'tpm',
              'architect', 'sponsor', 'champion', 'coordinator', 'specialist', 'partner', 'steward', 'head', 'chief',
              'officer', 'sre', 'trainer', 'reviewer', 'tester', 'admin', 'team', 'panel', 'desk', 'council', 'board',
              'committee'}
DEP_STATUSES = {'open', 'promised', 'resolved', 'blocked'}
CR_STATUSES = {'proposed', 'approved', 'applied', 'rejected', 'withdrawn'}
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
TOP_REQUIRED = ['program', 'product', 'go_live', 'workstreams', 'milestones']
NO_DATE = 'no committed date and no open question (PR06)'

# Hard-coded thresholds (documented in HOWTO.md)
ATTENTION_DAYS = 14      # "due in 14 days"
MAX_BRANCHES = 6         # other zero-or-negative-float chains listed beside the critical path

# A gate is passed only when its Decision cell STARTS with one of these words and the decision has a date.
APPROVAL_RX = re.compile(r'^(approved|passed|go)\b(?!\s*/)', re.I)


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


def days(n):
    """'1 day', '2 days'."""
    return f'{n} day' if abs(n) == 1 else f'{n} days'


def listify(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def is_blank(v):
    return v is None or (isinstance(v, str) and bool(BLANK_RX.search(v))) or (isinstance(v, (list, dict)) and not v)


def resolve_today(arg, plan):
    """--today wins; then the plan's as_of (fixtures and seeds only); then the system date.

    A malformed --today is an error. A malformed as_of is a PR22 finding (check_plan) and the system date is used.
    """
    if arg:
        d = as_date(arg)
        if not d:
            raise ValueError(f'--today must be YYYY-MM-DD, got {arg!r}')
        return d
    as_of = plan.get('as_of') if isinstance(plan, dict) else None
    return as_date(as_of) or dt.date.today()


# ── shape: every malformed input becomes a finding, never a traceback ────────
_TOP_SCALARS = ('schema', 'program', 'product', 'app', 'label', 'go_live', 'as_of')
_FIELDS = {
    'workstreams': (('id', 'name', 'owner', 'time_zone', 'working_hours'), ('working_days', 'holidays')),
    'milestones': (('id', 'title', 'workstream', 'owner', 'date', 'open', 'done', 'gate'), ('after', 'stories')),
    'dependencies': (('id', 'from', 'owed_to', 'what', 'need', 'promise', 'status', 'resolved'), ('blocks',)),
    'change_requests': (('id', 'title', 'raised_by', 'raised', 'status', 'decided_by', 'decided'), ()),
}
_NEW_MS = (('id', 'title', 'workstream', 'owner'), ('after', 'stories'))


def _is_scalar(v):
    return v is None or isinstance(v, (str, int, float, bool, dt.date))


def _kind(v):
    return 'a list' if isinstance(v, (list, tuple)) else 'a mapping' if isinstance(v, dict) else type(v).__name__


def _clean_item(item, scalars, lists, where, probs):
    for k in scalars:
        v = item.get(k)
        if k == 'owner' and isinstance(v, (list, tuple)) and v and all(_is_scalar(x) and x is not None for x in v):
            item['_owners'] = len(v)                 # PR04 reports it; the tools read one string
            item[k] = ' / '.join(str(x) for x in v)
        elif not _is_scalar(v):
            probs.append((where, f'`{k}` must be one value, got {_kind(v)}.'))
            item[k] = None
    for k in scalars:                                # the tools read text and dates; a stray number becomes text
        if isinstance(item.get(k), (int, float, bool)):
            item[k] = str(item[k])
    if 'gate' in scalars and item.get('gate') is not None and item['gate'] not in GATES:
        probs.append((where, f'`gate` is {item["gate"]!r}; it must be one of {", ".join(GATES)}.'))
        item['gate'] = None
    for k in lists:
        v = item.get(k)
        if v is None:
            continue
        if isinstance(v, dict):
            probs.append((where, f'`{k}` must be a list, got a mapping.'))
            item[k] = []
            continue
        out = []
        for x in listify(v):
            if x is None or not _is_scalar(x):
                probs.append((where, f'`{k}` holds {_kind(x) if x is not None else "an empty entry"}; each entry must be one value.'))
            elif k == 'holidays':
                if as_date(x):
                    out.append(as_date(x))
                else:
                    probs.append((where, f'Holiday {x!r} is not YYYY-MM-DD.'))
            else:
                out.append(str(x))
        item[k] = out


def sanitize(plan):
    """A deep copy of the plan in the shapes the tools rely on, plus [(where, message)] for every wrong shape.

    Wrong-shaped values are dropped (set to nothing) so the other rules and the schedule still run on what is left.
    Idempotent: sanitizing a sanitized plan changes nothing and reports nothing.
    """
    probs = []
    if not isinstance(plan, dict):
        return {}, [('plan', 'plan.yaml must be a mapping at the top level.')]
    p = copy.deepcopy(plan)
    for k in _TOP_SCALARS:
        if not _is_scalar(p.get(k)):
            probs.append(('plan', f'`{k}` must be one value, got {_kind(p.get(k))}.'))
            p[k] = None
        elif isinstance(p.get(k), (int, float, bool)):
            p[k] = str(p[k])
    if p.get('as_of') is not None and not as_date(p.get('as_of')):
        probs.append(('as_of', f'as_of {p.get("as_of")!r} is not YYYY-MM-DD; the tools fall back to the system date.'))
        p['as_of'] = None
    for key, (scalars, lists) in _FIELDS.items():
        raw = p.get(key)
        if raw is None:
            if key in p:
                p[key] = []
            continue
        if not isinstance(raw, list):
            probs.append(('plan', f'`{key}` must be a list, got {_kind(raw)}.'))
            p[key] = []
            continue
        kept = []
        for i, item in enumerate(raw):
            if not isinstance(item, dict):
                probs.append((f'{key}[{i}]', f'Entry must be a mapping with an id, got {_kind(item)}.'))
                continue
            where = str(item.get('id')) if _is_scalar(item.get('id')) and item.get('id') is not None else f'{key}[{i}]'
            _clean_item(item, scalars, lists, where, probs)
            if key == 'change_requests':
                _clean_changes(item, where, probs)
            kept.append(item)
        p[key] = kept
    return p, probs


def _clean_changes(cr, where, probs):
    raw = cr.get('changes')
    if raw is None:
        return
    if not isinstance(raw, list):
        probs.append((where, f'`changes` must be a list, got {_kind(raw)}.'))
        cr['changes'] = []
        return
    out = []
    for ch in raw:
        if not isinstance(ch, dict):
            out.append({'_bad': True})             # PR18 reports "changes as mappings"
            continue
        for k in ('milestone', 'dependency', 'promise', 'need'):
            if k in ch and (ch[k] is None or not _is_scalar(ch[k])):
                probs.append((where, f'Change `{k}` must be one value, got {_kind(ch[k])}.'))
                del ch[k]
        for k in ('milestone', 'dependency'):
            if k in ch:
                ch[k] = str(ch[k])
        if 'new_milestone' in ch:
            nm = ch['new_milestone']
            if not isinstance(nm, dict):
                probs.append((where, f'`new_milestone` must be a mapping, got {_kind(nm)}.'))
                ch['new_milestone'] = {}
            else:
                _clean_item(nm, _NEW_MS[0], _NEW_MS[1], where, probs)
        b = ch.get('before')
        if isinstance(b, dict) or any(not _is_scalar(x) or x is None for x in listify(b)):
            probs.append((where, '`before` must be a list of milestone ids.'))
            ch['before'] = []
        elif b is not None:
            ch['before'] = [str(x) for x in listify(b)]
        out.append(ch)
    cr['changes'] = out


def index(plan):
    def by_id(key):
        out = {}
        for item in plan.get(key) or []:
            if isinstance(item, dict) and item.get('id') is not None and str(item.get('id')) not in out:
                out[str(item['id'])] = item
        return out
    return by_id('workstreams'), by_id('milestones'), by_id('dependencies'), by_id('change_requests')


def confirm_parts(s):
    """(who, date) of a full `confirm — <who>, by <YYYY-MM-DD>`; None when it has no real owner or date."""
    m = CONFIRM_FULL.match(s.strip()) if isinstance(s, str) else None
    if not m:
        return None
    who = m.group('who').strip()
    if not who or BLANK_RX.search(who) or not re.search(r'[A-Za-z]', who):
        return None                                 # "confirm — , by …" and "confirm — TBD, by …" name nobody
    return who, as_date(m.group('date'))


def ws_label(ws, wid):
    w = ws.get(wid) or {}
    return w.get('name') or wid or '?'


# ── short labels for one-line rows (the full text always stays in the plan and in the row's fold) ──
SHORT_LIMIT = 56
_CUTS = (' (', ': ', ' so ', ' at ', ', ')
_ID_TOKEN = re.compile(r'^[A-Z]{1,4}-?\d+(\.\d+)?$')
_TAIL_WORDS = {'a', 'an', 'the', 'and', 'or', 'of', 'to', 'in', 'on', 'for', 'by', 'with', 'from', 'at', 'as', 'that',
               'each', 'its', 'is', 'are', 'be', 'so', 'than', 'then', 'when', 'while', 'after', 'before', 'one'}
_ABBREVIATIONS = {'operations': 'ops', 'engineering': 'eng'}


def _phrase(head):
    """A cut must leave a phrase a reader can use: two words or more besides ids, eight characters or more."""
    words = [w for w in head.split() if not _ID_TOKEN.match(w.strip('.,;:'))]
    return len(words) >= 2 and len(head) >= 8


def short(title, limit=SHORT_LIMIT):
    """A long plan title as a short label. Cut at the first " (", ": ", " so ", " at " or ", " that leaves a phrase
    (a comma inside a list "a, b and c" is not a cut); then cut at a word to `limit` characters. A label cut at a
    word ends with "…"; a word is never cut in half."""
    t = ' '.join(str(title or '').split())
    spots = sorted((m.start(), sep) for sep in _CUTS for m in re.finditer(re.escape(sep), t))
    for pos, sep in spots:
        head = t[:pos]
        if not _phrase(head):
            continue
        if sep == ', ':                              # "a, b and c": the comma belongs to a list, look further
            nxt = t[pos + 2:].split(', ')[0].split(' (')[0]
            if ' and ' in ' ' + ' '.join(nxt.split()[:3]) + ' ' or ' or ' in ' ' + ' '.join(nxt.split()[:3]) + ' ':
                continue
        t = head
        break
    if len(t) <= limit:
        return t
    words = t[:limit + 1].rsplit(' ', 1)[0].split()
    while len(words) > 2 and words[-1].lower().strip('.,;:') in _TAIL_WORDS:
        words.pop()
    return ' '.join(words).rstrip('.,;:') + '…'


def short_name(name):
    """A workstream or owner name for a table cell: the text before " (", with the long words people shorten."""
    t = str(name or '').split(' (')[0].strip()
    return ' '.join(_ABBREVIATIONS.get(w.lower(), w) for w in t.split()) or '?'


def ws_short(ws, wid):
    return short_name(ws_label(ws, wid))


def owner_count(owner):
    """How many roles an owner text names: parts split on and, &, /, +, ; that each carry a role noun."""
    parts = [x for x in MULTI_OWNER_RX.split(str(owner)) if x.strip()]
    if len(parts) < 2:
        return 1
    heads = sum(1 for x in parts if set(re.findall(r'[a-z]+', x.lower())) & ROLE_HEADS)
    return heads if heads >= 2 else 1


# ── lifecycle records: gates ─────────────────────────────────────────────────
def parse_gate(text):
    """Every decision table in a gate record, in file order: [{'date', 'decision', 'approved'}].

    A decision table is a `| Date | … |` row and a `| Decision | … |` row in the same table (an addendum adds another
    table). A row that is the HEADER of some other table ("| Decision | His reason |" followed by "|---|---|") is
    not a decision. The date is the YYYY-MM-DD that opens the Date cell. `approved` is true only when the Decision
    cell, with its markdown marks removed, STARTS with Approved, Passed or Go. "Sent back; cannot be approved until
    Fix is 0" and "Pending: to be approved after UAT" are therefore not approvals.
    """
    out, date = [], None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.lstrip().startswith('|'):
            date = None                              # a Date row only pairs with a Decision row of its own table
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ''
        if re.match(r'^\s*\|\s*:?-{2,}', nxt):
            continue                                 # this row is a table header, not a record row
        d = re.match(r'^\s*\|\s*Date\s*\|\s*(.*?)\s*\|\s*$', line)
        if d:
            m = re.match(r'^[*_`\s]*(\d{4}-\d{2}-\d{2})', d.group(1))
            date = as_date(m.group(1)) if m else None
            continue
        dec = re.match(r'^\s*\|\s*Decision\s*\|\s*(.*?)\s*\|\s*$', line)
        if dec:
            words = re.sub(r'[*_`]', '', dec.group(1)).strip()
            out.append({'date': date, 'decision': words, 'approved': bool(APPROVAL_RX.match(words))})
            date = None
    return out


def gate_state(decisions, today=None):
    """Passed = the latest decision dated on or before today is an approval and has a date.

    `date` is the day the gate was passed: the first approval of the unbroken run of approvals that ends at the
    latest decision. Decisions dated after today are not counted and are returned in `future` (check_plan: PR20).
    """
    future = [d for d in decisions if d['date'] and today and d['date'] > today]
    seen = [d for d in decisions if d not in future]
    last = seen[-1] if seen else None
    passed = bool(last and last['approved'] and last['date'])
    date = None
    if passed:
        run = []
        for d in reversed(seen):
            if not (d['approved'] and d['date']):
                break
            run.append(d)
        date = run[-1]['date']
    why = ''
    if last and not passed:
        why = 'approval has no date' if last['approved'] else 'decision is not an approval'
    elif not last:
        why = 'no decision dated on or before today' if future else 'no decision row'
    return {'passed': passed, 'date': iso(date) if passed else iso(last['date']) if last else None,
            'decision': last['decision'] if last else '', 'last_decided': iso(last['date']) if last else None,
            'decisions': len(seen), 'future': [iso(d['date']) for d in future], 'why_not': why}


def read_gates(app_dir, today=None):
    out = {}
    for g in GATES:
        f = os.path.join(app_dir, 'gates', f'{g}.md')
        if not os.path.exists(f):
            continue
        st = gate_state(parse_gate(open(f, encoding='utf-8').read()), today)
        st['file'] = f
        out[g] = st
    return out


# ── rule checks (PR01–PR22) ──────────────────────────────────────────────────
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
        done = set(order)
        left = {n for n in preds if n not in done}
        # start inside a cycle: a leftover node all of whose leftover predecessors lead back to it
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


def _cr_graph(ms, deps, cr):
    """The predecessor map with one change request's new milestones folded in (for the cycle check)."""
    preds = {k: list(v) for k, v in _graph(ms, deps).items()}
    for ch in listify(cr.get('changes')):
        nm = ch.get('new_milestone') if isinstance(ch, dict) else None
        if not isinstance(nm, dict) or not nm.get('id') or str(nm['id']) in preds:
            continue
        nid = str(nm['id'])
        preds[nid] = [p for p in listify(nm.get('after')) if p in preds]
        for b in listify(ch.get('before')):
            if b in preds:
                preds[b].append(nid)
    return preds


def check(plan, today, gates=None):
    """All PR findings. `gates` (from read_gates) is optional: with it, a gate record dated after today is PR20."""
    F = Findings()
    plan, shape = sanitize(plan)
    ws, ms, deps, crs = index(plan)

    # PR22 wrong shape (a list where one value belongs, a value where a list belongs, an entry that is not a mapping)
    for where, msg in shape:
        F.add('PR22', 'Fix', where, msg, 'Write the field in the shape plan_schema.md gives; the tools ignored this value.')

    # PR01 required keys: top level, the schema version, a milestone's title, a workstream's name
    for k in TOP_REQUIRED:
        if is_blank(plan.get(k)):
            F.add('PR01', 'Fix', 'plan', f'Required key `{k}` is missing or blank.',
                  f'Add `{k}:` (see plan_schema.md).')
    if plan.get('schema') != SCHEMA:
        F.add('PR01', 'Fix', 'plan', f'`schema` is {plan.get("schema")!r}; these tools read `{SCHEMA}`.',
              f'Add `schema: {SCHEMA}` as the first key.')
    for wid, w in ws.items():
        if is_blank(w.get('name')):
            F.add('PR01', 'Fix', wid, 'Workstream has no `name`.', 'Name the team as people say it ("CloudOps").')
    for mid, m in ms.items():
        if is_blank(m.get('title')):
            F.add('PR01', 'Fix', mid, 'Milestone has no `title`.', 'Write the outcome that is true when it is done.')

    # PR02 id format and duplicates
    for key, prefix in (('workstreams', 'WS'), ('milestones', 'MS'), ('dependencies', 'DEP'), ('change_requests', 'CR')):
        seen = set()
        for i, item in enumerate(plan.get(key) or []):
            iid = str(item.get('id')) if isinstance(item, dict) and item.get('id') is not None else None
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
    def owner_rules(where, item):
        owner = item.get('owner')
        if is_blank(owner):
            F.add('PR03', 'Fix', where, 'No owner.', 'Name the owner role that delivers it (a role, never a person).')
            return
        if item.get('_owners', 0) > 1 or owner_count(owner) > 1:
            F.add('PR04', 'Fix', where, f'More than one owner: {owner!r}.',
                  'Pick the one role accountable for the date; the others become dependencies.')
            return
        words = set(re.findall(r'[a-z]+', str(owner).lower()))
        if '@' in str(owner) or not words & ROLE_WORDS:
            F.add('PR13', 'Check', where, f'Owner {owner!r} reads like a person, not a role.',
                  'Write the role ("QA lead", "Cloud operations lead"); people change, roles stay.')

    for wid, w in ws.items():
        owner_rules(wid, w)
        # PR05 time zone and working hours
        tz = w.get('time_zone')
        if not valid_zone(tz):
            F.add('PR05', 'Fix', wid, f'Time zone {tz!r} is not an IANA name.',
                  'Use an IANA zone such as America/Chicago or Asia/Kolkata (never CST or IST).')
        if not valid_hours(w.get('working_hours')):
            F.add('PR05', 'Fix', wid, f'Working hours {w.get("working_hours")!r} are not HH:MM-HH:MM.',
                  'Write the local working hours, e.g. "09:00-17:00".')
        for d in listify(w.get('working_days')):
            if d not in WEEKDAYS:
                F.add('PR05', 'Fix', wid, f'Working day {d!r} is not one of {", ".join(WEEKDAYS)}.', 'Use Mon … Sun.')

    preds = _graph(ms, deps)

    # PR06 committed date or an open question, never a date-shaped guess
    for mid, m in ms.items():
        owner_rules(mid, m)
        has_date, has_open = m.get('date') is not None, m.get('open') is not None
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
        done = as_date(m.get('done'))
        if m.get('done') is not None and not done:
            F.add('PR06', 'Fix', mid, f'Done date {m.get("done")!r} is not YYYY-MM-DD.', 'Write the date it was done.')
        # PR20 nothing is done in the future
        if done and done > today:
            F.add('PR20', 'Fix', mid, f'Done date {done} is after today ({today}).',
                  'Remove `done:` until the outcome is accepted; a planned finish belongs in `date:`.')
        # PR07 unknown references
        if m.get('workstream') not in ws:
            F.add('PR07', 'Fix', mid, f'Workstream {m.get("workstream")!r} is not defined.', 'Use a WS-nn id from `workstreams`.')
        for p in listify(m.get('after')):
            if p not in ms:
                F.add('PR07', 'Fix', mid, f'`after` names {p!r}, which is not a milestone.', 'Use an MS-nn id from `milestones`.')
        o = m.get('open')
        cp = confirm_parts(o) if o else None
        if cp and cp[1] and cp[1] < today and not done:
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
        rd = as_date(d.get('resolved'))
        if rd and rd > today:
            F.add('PR20', 'Fix', did, f'Resolved date {rd} is after today ({today}).',
                  'Keep `status: promised` and the promise date until it is delivered.')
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
    cyclic = False
    try:
        topo(preds)
    except CycleError as e:
        cyclic = True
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
        anc = ancestors(preds, gl)
        opens = sorted(n for n in anc | {gl} if n in ms and as_date(ms[n].get('date')) is None
                       and not as_date(ms[n].get('done')))
        if opens:
            F.add('PR16', 'Check', gl, f'The go-live date rests on milestones with no committed date: {", ".join(opens)}.',
                  'Close those confirms first; until then the go-live forecast is a floor, not a date.')
        # PR21 a milestone that go-live does not wait on and that does not come after go-live
        succs = {}
        for n, ps in preds.items():
            for p in ps:
                succs.setdefault(p, []).append(n)
        after_gl = ancestors(succs, gl)
        for mid in ms:
            if mid != gl and mid not in anc and mid not in after_gl:
                F.add('PR21', 'Check', mid, f'Go-live {gl} does not wait on {mid}, and {mid} does not come after it: '
                      'it has no float and can never show on the critical path.',
                      f'Put {mid} in the `after:` list of the milestone that waits on it, or take it out of this plan.')

        # PR23 (2026-11-30) work with no time of its own: a dated, unfinished milestone that go-live waits on, that is
        # not a gate and carries no stories, gets 0 planned days (its date minus its latest predecessor's date, a
        # dependency's need date included). Work added before it then moves nothing, so a change request reads "no
        # change" (CR-01 on the travel plan: UAT dated the day DEP-05 was needed). Story milestones are left out:
        # at agent pace several stories share a day on purpose, and the forecast after the first stories measures them.
        if not cyclic:
            try:
                nodes = build_nodes(plan)
            except CycleError:
                nodes = {}
            for mid in sorted(anc):
                n, m = nodes.get(mid), ms.get(mid)
                if not n or not m or n['kind'] != 'MS' or not n['pd'] or n['done'] or n['gate'] or n['stories']:
                    continue
                if n['dur'] == 0 and n['preds']:
                    first = max((p for p in n['preds'] if nodes.get(p, {}).get('pd')),
                                key=lambda p: nodes[p]['pd'], default=None)
                    F.add('PR23', 'Check', mid, f'{mid} ({str(m.get("title") or "")[:60]}) has 0 planned days: it is dated '
                          f'{n["pd"]}, the same day as {first or "its latest predecessor"}. Work added before it moves '
                          'nothing, so a change request that adds work there reads "no change".',
                          f'Give {mid} its own time (move its date, or pull the predecessor in), or record why it takes none.')

    # PR17 as_of pins the date
    if plan.get('as_of') is not None:
        F.add('PR17', 'Note', 'as_of', f'as_of pins "today" to {plan.get("as_of")}. Fine for a seed or fixture, never in a live plan.',
              'Delete as_of in a live plan so the tools use the real date.')

    # PR18 change request complete · PR19 a decided change request names who decided
    used_new = {}
    for cid, c in crs.items():
        miss = [k for k in ('title', 'raised_by', 'raised', 'status') if is_blank(c.get(k))]
        if c.get('raised') is not None and not as_date(c.get('raised')):
            miss.append('raised as YYYY-MM-DD')
        if not listify(c.get('changes')):
            miss.append('changes')
        if c.get('status') and c.get('status') not in CR_STATUSES:
            miss.append(f'a known status (got {c.get("status")!r})')
        for k in ('raised', 'decided'):
            kd = as_date(c.get(k))
            if kd and kd > today:
                F.add('PR20', 'Fix', cid, f'The `{k}` date {kd} is after today ({today}).',
                      'Write the date it happened; a change request is not raised or decided in the future.')
        collides = False
        for ch in listify(c.get('changes')):
            if not isinstance(ch, dict) or ch.get('_bad'):
                miss.append('changes as mappings')
                continue
            if 'milestone' in ch:
                if ch['milestone'] not in ms:
                    F.add('PR07', 'Fix', cid, f'Change names {ch["milestone"]!r}, which is not a milestone.', 'Use an MS-nn id.')
                elif as_date(ms[ch['milestone']].get('done')) and c.get('status') in ('proposed', 'approved'):
                    miss.append(f'work on a milestone that is not already done ({ch["milestone"]} is done: use new_milestone)')
                if type(ch.get('add_days')) is not int:
                    miss.append('add_days as a whole number')
            elif 'dependency' in ch:
                if ch['dependency'] not in deps:
                    F.add('PR07', 'Fix', cid, f'Change names {ch["dependency"]!r}, which is not a dependency.', 'Use a DEP-nn id.')
                if not (as_date(ch.get('promise')) or as_date(ch.get('need'))):
                    miss.append('a new promise or need date')
            elif 'new_milestone' in ch:
                nm = ch.get('new_milestone') or {}
                nid = str(nm.get('id')) if nm.get('id') is not None else None
                if nid and (nid in ms or nid in deps or nid in ws or nid in crs):
                    collides = True
                    F.add('PR02', 'Fix', cid, f'New milestone id {nid} is already used.', 'Reserve the next unused MS-nn id.')
                elif nid and not ID_RX['MS'].match(nid):
                    collides = True
                    F.add('PR02', 'Fix', cid, f'New milestone id {nid!r} is not in the form MS-nn.', 'Reserve the next unused MS-nn id.')
                elif nid and nid in used_new:
                    collides = True
                    F.add('PR02', 'Fix', cid, f'New milestone id {nid} is also reserved by {used_new[nid]}.', 'Reserve the next unused MS-nn id.')
                elif nid:
                    used_new[nid] = cid
                if type(nm.get('days')) is not int or nm.get('days') < 0 or not nid or is_blank(nm.get('title')):
                    miss.append('new_milestone id, title and days')
                if is_blank(nm.get('owner')) or nm.get('workstream') not in ws:
                    miss.append('new_milestone workstream and owner')
                for p in listify(nm.get('after')) + listify(ch.get('before')):
                    if p not in ms:
                        F.add('PR07', 'Fix', cid, f'Change names {p!r}, which is not a milestone.', 'Use an MS-nn id.')
            else:
                miss.append('a known change type (milestone + add_days, dependency, new_milestone)')
        if miss:
            F.add('PR18', 'Fix', cid, f'Change request is incomplete: {", ".join(dict.fromkeys(miss))}.',
                  'Fill it from the requester\'s words; the impact is computed, never written by hand.')
        if not cyclic and not collides and c.get('status') in ('proposed', 'approved'):
            try:                                     # PR08 again: the plan with this change folded in
                topo(_cr_graph(ms, deps, c))
            except CycleError as e:
                F.add('PR08', 'Fix', cid, f'Applying {cid} would create a dependency cycle: {" → ".join(e.cycle)}.',
                      'Change `after:` or `before:` so the new milestone does not wait on something that waits on it.')
        if c.get('status') in ('approved', 'rejected', 'applied') and (is_blank(c.get('decided_by')) or not as_date(c.get('decided'))):
            F.add('PR19', 'Check', cid, f'Status is {c.get("status")} but `decided_by` or `decided` is missing.',
                  'Record the deciding role and the date, with the owner\'s words in the gate or CR record.')
        if not is_blank(c.get('raised_by')):
            words = set(re.findall(r'[a-z]+', str(c.get('raised_by')).lower()))
            if not words & ROLE_WORDS:
                F.add('PR13', 'Check', cid, f'raised_by {c.get("raised_by")!r} reads like a person, not a role.', 'Write the role.')

    # PR20 a gate record dated after today (only when the gate records were read)
    for g, rec in sorted((gates or {}).items()):
        for fd in rec.get('future') or []:
            F.add('PR20', 'Fix', g, f'Gate record {g} carries a decision dated {fd}, after today ({today}).',
                  'A gate is decided on the day the owner says so; fix the date in the gate record.')
    return F


def valid_zone(tz):
    if not (isinstance(tz, str) and IANA_RX.match(tz)):
        return False
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False
    return True


def valid_hours(h):
    hm = HOURS_RX.match(str(h or ''))
    return bool(hm) and (hm.group('a'), hm.group('am')) < (hm.group('b'), hm.group('bm'))


# ── schedule ─────────────────────────────────────────────────────────────────
def build_nodes(plan):
    """Nodes with their planned dates and base durations. Raises CycleError when the plan has a loop.

    A milestone's duration is its committed date minus the latest planned date before it. A milestone with no
    committed date has no duration of its own and is looked through: the next dated milestone's duration runs from the
    last dated item before the open one, so the work hidden in an open milestone is never lost from the schedule.
    """
    ws, ms, deps, _ = index(plan)
    preds = _graph(ms, deps)
    nodes = {}
    for mid, m in ms.items():
        pd = as_date(m.get('date'))
        op = None
        if pd is None:
            op = m['open'].strip() if isinstance(m.get('open'), str) and m['open'].strip() else NO_DATE
        nodes[mid] = {'id': mid, 'kind': 'MS', 'pd': pd, 'target': pd, 'done': as_date(m.get('done')),
                      'open': op, 'preds': list(dict.fromkeys(preds.get(mid, []))),
                      'title': str(m.get('title') or ''), 'workstream': m.get('workstream'), 'owner': m.get('owner'),
                      'gate': m.get('gate'), 'stories': listify(m.get('stories')), 'new': False, 'extra': 0}
    for did, d in deps.items():
        need = as_date(d.get('need'))
        st = d.get('status', 'open')
        nodes[did] = {'id': did, 'kind': 'DEP', 'pd': need, 'target': need, 'promise': as_date(d.get('promise')),
                      'promise_raw': d.get('promise'), 'resolved': as_date(d.get('resolved')) if st == 'resolved' else None,
                      'status': st, 'preds': [], 'title': str(d.get('what') or ''), 'from': d.get('from'),
                      'owed_to': d.get('owed_to'), 'blocks': listify(d.get('blocks')), 'new': False, 'extra': 0,
                      'done': None, 'open': None}
    anchor = {}
    for nid in topo({k: v['preds'] for k, v in nodes.items()}):
        n = nodes[nid]
        if n['kind'] == 'DEP':
            anchor[nid], n['start_pd'], n['dur'] = n['pd'], n['pd'], 0
            continue
        starts = [anchor[p] for p in n['preds'] if anchor.get(p)]
        if n['pd']:
            n['start_pd'] = max(starts) if starts else n['pd']
            n['dur'] = max(0, (n['pd'] - n['start_pd']).days)
            anchor[nid] = n['pd']
        else:
            n['start_pd'], n['dur'] = (max(starts) if starts else None), 0
            anchor[nid] = n['start_pd']
    return nodes


def apply_change_request(nodes, cr):
    """Apply a CR to the nodes in place (forecast only; the base durations stay). Raises ValueError when it can't."""
    applied = []
    cid = cr.get('id')
    for ch in listify(cr.get('changes')):
        if not isinstance(ch, dict) or ch.get('_bad'):
            raise ValueError(f'{cid} has a change that is not a mapping (PR18)')
        if 'milestone' in ch:
            if ch['milestone'] not in nodes or nodes[ch['milestone']]['kind'] != 'MS':
                raise ValueError(f'{cid} names {ch["milestone"]!r}, which is not a milestone (PR07)')
            if type(ch.get('add_days')) is not int:
                raise ValueError(f'{cid}: add_days must be a whole number (PR18)')
            n, k = nodes[ch['milestone']], ch['add_days']
            if n['done']:
                raise ValueError(f'{cid} adds work to {ch["milestone"]}, which is done ({n["done"]}): '
                                 'write it as a new_milestone so the days are counted (PR18)')
            n['dur'] += k
            n['extra'] += k
            if n['target']:
                n['target'] = n['target'] + dt.timedelta(days=k)
            applied.append(f'{ch["milestone"]} +{k} d of work')
        elif 'dependency' in ch:
            if ch['dependency'] not in nodes or nodes[ch['dependency']]['kind'] != 'DEP':
                raise ValueError(f'{cid} names {ch["dependency"]!r}, which is not a dependency (PR07)')
            n = nodes[ch['dependency']]
            if as_date(ch.get('promise')):
                n['promise'] = as_date(ch['promise'])
                applied.append(f'{ch["dependency"]} promise → {n["promise"]}')
            if as_date(ch.get('need')):
                n['pd'] = n['target'] = as_date(ch['need'])
                applied.append(f'{ch["dependency"]} need → {n["pd"]}')
        elif 'new_milestone' in ch:
            nm = ch.get('new_milestone') or {}
            nid = str(nm.get('id')) if nm.get('id') is not None else None
            if not nid or type(nm.get('days')) is not int or nm.get('days') < 0:
                raise ValueError(f'{cid}: new_milestone needs an id and a whole number of days (PR18)')
            if nid in nodes:
                raise ValueError(f'{cid}: new milestone id {nid} is already used in the plan (PR02)')
            nodes[nid] = {'id': nid, 'kind': 'MS', 'pd': None, 'target': None, 'done': None, 'open': None,
                          'preds': [p for p in listify(nm.get('after')) if p in nodes], 'title': str(nm.get('title') or ''),
                          'workstream': nm.get('workstream'), 'owner': nm.get('owner'), 'gate': None,
                          'stories': listify(nm.get('stories')), 'new': True, 'start_pd': None,
                          'dur': nm['days'], 'extra': 0}
            for b in listify(ch.get('before')):
                if b in nodes:
                    nodes[b]['preds'].append(nid)
            applied.append(f'new {nid} ({nodes[nid]["dur"]} d) before {", ".join(listify(ch.get("before"))) or "nothing"}')
    return applied


def compute(plan, today, cr_id=None):
    """Forecast every node, then dates-based float and the critical path to go-live.

    Forecast (`fd`), in calendar days:
      · dependency: its resolved date, else its promise, else its need date ("no promise"); never before today
        while it is unresolved;
      · done milestone: the day it was done;
      · unfinished milestone with a committed date: the latest of its date, its latest predecessor + its duration,
        and today. An unfinished milestone is never forecast before today, and that lateness carries down the chain;
      · milestone with no committed date: looked through. It has no date of its own; it passes its predecessors'
        forecast on, so the next dated milestone is forecast from the last dated item + the whole planned span;
      · work added by a change request starts no earlier than today: a new milestone finishes at
        max(predecessors, today) + its days, and add_days lands after today on a milestone that is already late;
      · a `done` or `resolved` date after today is not believed: the item is treated as unfinished (PR20 reports it).
    Float = latest allowed finish (back from the go-live date) minus forecast. Critical = zero or negative float.
    The critical path is the chain of critical items that drives go-live; other critical chains are `branches`.
    """
    plan, _ = sanitize(plan)
    nodes = build_nodes(plan)
    for n in nodes.values():                        # nothing is done or delivered in the future (PR20 reports it)
        if n['kind'] == 'MS' and n['done'] and n['done'] > today:
            n['done'], n['done_ignored'] = None, n['done']
        if n['kind'] == 'DEP' and n['status'] == 'resolved' and n['resolved'] and n['resolved'] > today:
            n['status'], n['resolved'] = ('promised' if n['promise'] else 'open'), None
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
    day = dt.timedelta(days=1)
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
            n['pt'] = n['fd']
            continue
        ppt = [nodes[p]['pt'] for p in n['preds'] if nodes[p].get('pt')]
        pfd = [nodes[p]['fd'] for p in n['preds'] if nodes[p].get('fd')]
        base = max(ppt) if ppt else None            # what the predecessors pass on
        floor = max(pfd) if pfd else None           # nothing finishes before a predecessor's own forecast
        added = max(0, n['extra'])                  # work a change request adds starts no earlier than today
        dated = bool(n['pd'])
        if n['done']:
            n['fd'] = n['done']
            n['pt'] = n['done'] if (dated or n['new']) else base
        elif n['new']:
            start = max(d for d in (base, floor, today) if d)
            n['fd'] = n['pt'] = start + n['dur'] * day
        elif dated:
            cands = [n['target'], today + added * day]
            if base:
                cands.append(base + n['dur'] * day)
            if floor:
                cands.append(floor)
            n['fd'] = n['pt'] = max(cands)
        else:                                       # no committed date: looked through, and marked uncertain
            n['pt'] = base + n['extra'] * day if base else None
            n['fd'] = max([d for d in (n['pt'], floor) if d] + [today + added * day])
            n['uncertain'] = True
    go = plan.get('go_live')
    go = go if go in nodes else None
    basis = None
    for n in nodes.values():
        n['lf'], n['float'] = None, None
    if go:
        g = nodes[go]
        if g['pd']:
            g['lf'], basis = g['pd'], 'target'
        elif g.get('pt'):
            g['lf'], basis = g['pt'], 'earliest'    # no committed go-live: float against the earliest possible finish
        for nid in reversed(order):
            if nid == go:
                continue
            lfs = [nodes[s]['lf'] - nodes[s]['dur'] * day for s in succs[nid] if nodes[s]['lf']]
            nodes[nid]['lf'] = min(lfs) if lfs else None
        for n in nodes.values():
            ref = n.get('fd') if (n['kind'] == 'DEP' or n['pd'] or n['new']) else n.get('pt')
            if n['lf'] and ref:
                n['float'] = (n['lf'] - ref).days
    path, critical, branches = [], [], []
    if go:
        anc = ancestors(preds, go) | {go}
        crit = {k for k in anc if nodes[k]['float'] is not None and nodes[k]['float'] <= 0}

        def drives(p):                              # the predecessor that finishes last drives its successor
            ref = nodes[p].get('pt') or nodes[p].get('fd')
            return (-(ref.toordinal() if ref else 0), nodes[p]['float'], p)
        cur = go
        path.append(cur)
        while True:
            cands = sorted((p for p in set(nodes[cur]['preds']) if p in crit), key=drives)
            if not cands:
                break
            cur = cands[0]
            path.append(cur)
        path.reverse()
        critical = [k for k in order if k in crit]
        on, covered = set(path), set()
        for k in critical:                          # every other critical item, as the chain that joins the path
            if k in on or k in covered:
                continue
            chain, cur = [k], k
            covered.add(k)
            while True:
                nxt = sorted((s for s in set(succs[cur]) if s in crit), key=lambda s: (nodes[s]['float'], s))
                if not nxt:
                    break
                cur = nxt[0]
                chain.append(cur)
                if cur in on:
                    break
                covered.add(cur)
            off = [c for c in chain if c not in on]
            fl = min(nodes[c]['float'] for c in off)
            branches.append({'chain': chain, 'joins': chain[-1] if chain[-1] in on else None, 'float_days': fl,
                             'tied': fl == nodes[go]['float']})
    g = nodes.get(go) or {}
    dated = bool(g.get('pd'))
    cp = confirm_parts(g.get('open')) if g and not dated else None
    shown = g.get('fd') if (dated or g.get('done')) else None       # an uncommitted date is never drawn as a date
    result = {
        'today': iso(today), 'cr': cr_id, 'applied': applied,
        'go_live': {'id': go if go else plan.get('go_live'), 'title': g.get('title'), 'target': iso(g.get('pd')),
                    'forecast': iso(shown), 'uncertain': bool(g.get('uncertain')),
                    'shift_days': (g['fd'] - g['pd']).days if g.get('fd') and g.get('pd') else None,
                    'open': g.get('open') if g and not dated and not g.get('done') else None,
                    'owner': g.get('owner'), 'confirm_who': cp[0] if cp else None,
                    'confirm_by': iso(cp[1]) if cp else None, 'done': iso(g.get('done')),
                    'floor': iso(g.get('fd')), 'in_plan': bool(go)},
        'critical_path': path, 'critical': critical, 'critical_branches': branches[:MAX_BRANCHES],
        'critical_branches_more': max(0, len(branches) - MAX_BRANCHES), 'float_basis': basis,
        'order': order, 'nodes': nodes, 'succs': succs,
    }
    return result


# ── one place for "overdue" and one place for the status ─────────────────────
def overdue_of(n, today):
    """Why an item is overdue, or None. Used by the status, the needs-attention list, blocked and the nudges.

    Returns (kind, date): 'date' a milestone past its committed date and not done; 'need' an unresolved dependency
    past its need date; 'promise' an unresolved dependency past its promise (a broken promise); 'answer' a milestone
    with no committed date whose confirm-by date has passed.
    """
    if n['kind'] == 'MS':
        if n['done']:
            return None
        if n['pd'] and n['pd'] < today:
            return 'date', n['pd']
        cp = confirm_parts(n.get('open')) if n.get('open') else None
        if cp and cp[1] and cp[1] < today:
            return 'answer', cp[1]
        return None
    if n['status'] == 'resolved':
        return None
    if n['pd'] and n['pd'] < today:
        return 'need', n['pd']
    if n.get('promise') and n['promise'] < today:
        return 'promise', n['promise']
    return None


def program_status(res):
    """The ONE status function. Returns {'status', 'why', 'reasons', 'short'}; every tool and every view calls this.
    `why` is the full reason with ids and dates; `short` is the same reason in a few words, for a tile.

    Unknown    the plan names no go-live milestone, or go-live has no committed date (it is an open question).
    Off track  go-live is forecast after its committed date (or was done after it).
    At risk    go-live is forecast on its date, but: anything in the plan is overdue (a milestone past its date, a
               dependency past its need or its promise, an answer past its confirm-by date); or, on the way to
               go-live, a dependency is marked blocked or has no delivery promise, or a milestone has no committed date.
    On track   none of the above. So "On track" never stands beside an overdue item or a broken promise.
    """
    gl, nodes = res['go_live'], res['nodes']
    today = as_date(res['today'])
    gid = gl['id']
    if gid not in nodes:
        return {'status': 'Unknown', 'why': 'the plan names no go-live milestone', 'reasons': [],
                'short': 'no go-live milestone'}
    g = nodes[gid]
    if g['done']:
        if g['pd'] and g['done'] > g['pd']:
            why = f'go-live was done on {g["done"]}, {days((g["done"] - g["pd"]).days)} after its date {g["pd"]}'
            return {'status': 'Off track', 'why': why, 'reasons': [why],
                    'short': f'done {days((g["done"] - g["pd"]).days)} after target'}
        why = f'go-live was done on {g["done"]}'
        return {'status': 'On track', 'why': why, 'reasons': [], 'short': 'go-live is done'}
    if not g['pd']:
        why = f'go-live {gid} has no committed date: {g["open"]}'
        return {'status': 'Unknown', 'why': why, 'reasons': [why], 'short': 'go-live has no committed date'}
    if gl['shift_days'] > 0:
        if gl['uncertain']:
            why = (f'go-live is forecast no earlier than {gl["forecast"]}, at least {days(gl["shift_days"])} after the '
                   f'target {gl["target"]}')
        else:
            why = f'go-live forecast {gl["forecast"]} is {gl["shift_days"]} days after the target {gl["target"]}'
        return {'status': 'Off track', 'why': why, 'reasons': [why],
                'short': ('at least ' if gl['uncertain'] else '') + f'{days(gl["shift_days"])} after target'}
    anc = ancestors({k: v['preds'] for k, v in nodes.items()}, gid) | {gid}
    reasons, brief = [], []
    word = {'date': 'due', 'need': 'needed', 'promise': 'promised', 'answer': 'answer due'}
    late = [f'{k} ({word[od[0]]} {od[1]})' for k, od in sorted((k, overdue_of(n, today)) for k, n in nodes.items()) if od]
    if late:
        reasons.append(f'overdue and not finished: {", ".join(late)}')
        brief.append(f'{len(late)} overdue, not finished')
    blk = sorted(k for k in anc if nodes[k]['kind'] == 'DEP' and nodes[k]['status'] == 'blocked')
    if blk:
        reasons.append(f'dependencies on the way to go-live are marked blocked ({", ".join(blk)})')
        brief.append(f'{len(blk)} blocked on the way')
    nop = sorted(k for k in anc if nodes[k]['kind'] == 'DEP' and nodes[k].get('no_promise') and nodes[k]['status'] != 'resolved')
    if nop:
        reasons.append(f'dependencies on the way to go-live have no delivery promise ({", ".join(nop)})')
        brief.append(f'{len(nop)} with no promise date')
    opens = sorted(k for k in anc if nodes[k]['kind'] == 'MS' and nodes[k].get('open') and not nodes[k]['done'])
    if opens:
        reasons.append(f'the path to go-live includes milestones with no committed date ({", ".join(opens)})')
        brief.append(f'{len(opens)} with no committed date')
    if reasons:
        return {'status': 'At risk', 'why': reasons[0], 'reasons': reasons, 'short': brief[0]}
    return {'status': 'On track', 'why': f'go-live forecast {gl["forecast"]} meets the target {gl["target"]}', 'reasons': [],
            'short': 'forecast meets the target'}


def go_live_status(res, today=None):
    """(status, why): the short form of program_status()."""
    s = program_status(res)
    return s['status'], s['why']


def finished(n):
    return bool(n.get('done')) or (n['kind'] == 'DEP' and n.get('status') == 'resolved')


def path_to_green(res, plan):
    """Where the critical path loses days and which UNFINISHED item can still win them back. Computed.

    Days lost at an item that is already done or delivered are spent: the entry says so (0 days to win) and the days
    move to the next unfinished item on the path. Nothing is asked to finish before today.
    Each entry: `id` (shown as a chip, never inside the sentence), `kind` (spent, late, win, lost, open), `text` (one
    short plain line, 90 characters or fewer), `by` (the date to finish by, for `win`), `days`, `movable`.
    """
    name = lambda n: short(n['title'], 38)  # noqa: E731
    plan, _ = sanitize(plan)
    nodes, path, today = res['nodes'], res['critical_path'], as_date(res['today'])
    out, level, carry = [], 0, 0
    gid = res['go_live']['id']
    if res['go_live']['target'] and not nodes[gid]['done']:
        for nid in path:
            n = nodes[nid]
            if n['float'] is None or (n['kind'] == 'MS' and not n['pd'] and not n['new']):
                continue                             # an open milestone has no date to pull in; its days carry on
            lost = max(0, level - n['float'])
            level = min(level, n['float'])
            if finished(n):
                if lost:
                    when = n.get('done') or n.get('resolved') or n.get('fd')
                    out.append({'id': nid, 'days': 0, 'movable': False, 'kind': 'spent', 'text':
                                f'{name(n)} finished {when}, {days(lost)} late. Those days are spent.'})
                    carry += lost
                continue
            want = lost + carry
            if not want:
                continue
            ref = n['fd']
            win = min(want, max(0, (ref - today).days))
            carry = want - win
            if lost and win < lost and n['kind'] == 'MS' and n['pd'] and n['pd'] < today:
                out.append({'id': nid, 'days': 0, 'movable': True, 'kind': 'late', 'text':
                            f'{name(n)} is {days((today - n["pd"]).days)} late. Each extra day moves go-live a day.'})
            if win:
                by = ref - dt.timedelta(days=win)
                out.append({'id': nid, 'days': win, 'movable': True, 'kind': 'win', 'by': iso(by), 'text':
                            f'{name(n)} must finish by {by} to win back {days(win)}.'})
        if carry:
            out.append({'id': gid, 'days': 0, 'movable': False, 'kind': 'lost', 'text':
                        f'{days(carry).capitalize()} cannot be won back. Cut scope or move the date.'})
    if gid in nodes:
        anc = ancestors({k: v['preds'] for k, v in nodes.items()}, gid) | {gid}
        opens = [nodes[k] for k in anc if nodes[k]['kind'] == 'MS' and nodes[k].get('open') and not nodes[k]['done']]

        def by_date(n):
            cp = confirm_parts(n['open'])
            return (cp[1] if cp and cp[1] else dt.date.max, n['id'])
        for n in sorted(opens, key=by_date):
            cp = confirm_parts(n['open'])
            text = f'{name(n)} has no committed date.'
            if cp and cp[1] and len(text) + len(cp[0]) + 26 <= 94:      # 94 with an ISO date = 90 as "15 Mar"
                text += f' {short_name(cp[0])} owes it by {cp[1]}.'
            out.append({'id': n['id'], 'days': 0, 'movable': True, 'kind': 'open', 'text': text})
    return out


def attention(plan, res, today):
    """Needs-attention list, each item once: overdue > no delivery promise > due in 14 days.

    Each row: `category`, `id`, `date`, `kind` (date, answer, need, promise, no promise, due, answer due, needed),
    `late_days` (overdue rows) and `text`, the full sentence."""
    plan, _ = sanitize(plan)
    ws = index(plan)[0]
    horizon = today + dt.timedelta(days=ATTENTION_DAYS)
    rows, seen = [], set()

    def add(cat, nid, text, date, kind, late=None):
        if nid not in seen:
            seen.add(nid)
            rows.append({'category': cat, 'id': nid, 'text': text, 'date': iso(date), 'kind': kind, 'late_days': late})
    nodes = res['nodes']

    def key_date(n):
        if n['pd']:
            return n['pd']
        cp = confirm_parts(n.get('open')) if n.get('open') else None
        return cp[1] if cp and cp[1] else dt.date.max
    items = sorted(nodes.values(), key=lambda n: (key_date(n), n['id']))
    for n in items:
        od = overdue_of(n, today)
        if not od:
            continue
        kind, d = od
        k = (today - d).days
        late = days(k)
        if kind == 'date':
            add('overdue', n['id'], f'{n["title"]}: due {d}, {late} late. Owner: {n["owner"]}.', d, kind, k)
        elif kind == 'answer':
            cp = confirm_parts(n['open'])
            add('overdue', n['id'], f'{n["title"]}: no committed date; {cp[0]} owed the answer by {d}, {late} ago.', d, kind, k)
        elif kind == 'need':
            add('overdue', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {d}, {late} late.', d, kind, k)
        else:
            add('overdue', n['id'], f'{n["title"]}: promised {d} by {ws_label(ws, n["from"])}, not resolved.', d, kind, k)
    for n in items:
        if n['kind'] == 'DEP' and n['status'] != 'resolved' and not n['promise']:
            extra = f' Open: {n["promise_raw"]}.' if n.get('promise_raw') else ''
            add('no promise', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {n["pd"] or "no date"}; '
                f'{ws_label(ws, n["from"])} has given no date.{extra}', n['pd'], 'no promise')
    for n in items:
        if n['kind'] == 'MS' and not n['done'] and n['pd'] and today <= n['pd'] <= horizon:
            add('due in 14 days', n['id'], f'{n["title"]}: due {n["pd"]}. Owner: {n["owner"]}.', n['pd'], 'due')
        if n['kind'] == 'MS' and not n['done'] and not n['pd']:
            cp = confirm_parts(n.get('open')) if n.get('open') else None
            if cp and cp[1] and today <= cp[1] <= horizon:
                add('due in 14 days', n['id'], f'{n["title"]}: no committed date; {cp[0]} owes the answer by {cp[1]}.', cp[1],
                    'answer due')
        if n['kind'] == 'DEP' and n['status'] != 'resolved' and n['pd'] and today <= n['pd'] <= horizon:
            add('due in 14 days', n['id'], f'{n["title"]}: owed to {ws_label(ws, n["owed_to"])}, needed {n["pd"]}.', n['pd'],
                'needed')
    return rows


def blocked(plan, res, today):
    """Milestones waiting directly on a dependency that is blocked, overdue, or promised after its need."""
    plan, _ = sanitize(plan)
    ws = index(plan)[0]
    nodes, out = res['nodes'], []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        if n['kind'] != 'MS' or n['done']:
            continue
        for p in n['preds']:
            d = nodes[p]
            if d['kind'] != 'DEP' or d['status'] == 'resolved':
                continue
            why = brief = None
            od = overdue_of(d, today)
            if d['status'] == 'blocked':
                why = brief = 'marked blocked'
            elif od and od[0] == 'need':
                why, brief = f'overdue since {d["pd"]}', f'{days((today - d["pd"]).days)} late'
            elif od:
                why, brief = f'promised {d["promise"]}, not delivered', 'promise not kept'
            elif d['promise'] and d['pd'] and d['promise'] > d['pd']:
                why = f'promised {d["promise"]}, {(d["promise"] - d["pd"]).days} days after its need {d["pd"]}'
                brief = f'slips {days((d["promise"] - d["pd"]).days)}'
            if why:
                out.append({'id': n['id'], 'by': p, 'why': brief, 'text': f'{n["id"]} {n["title"]} waits on {p} '
                            f'({d["title"]}, owed by {ws_label(ws, d["from"])}): {why}.'})
    return out


def slips(plan):
    plan, _ = sanitize(plan)
    out = []
    for did, d in index(plan)[2].items():
        need, pr = as_date(d.get('need')), as_date(d.get('promise'))
        if need and pr and pr > need and d.get('status') != 'resolved':
            out.append({'id': did, 'need': iso(need), 'promise': iso(pr), 'slip_days': (pr - need).days})
    return out


# ── working days and time zones (nudges) ─────────────────────────────────────
def working_days(w):
    days_ = listify(w.get('working_days')) or WEEKDAYS[:5]
    return {WEEKDAYS.index(d) for d in days_ if d in WEEKDAYS} or set(range(5))


def is_working(d, w):
    return d.weekday() in working_days(w) and d not in {as_date(h) for h in listify(w.get('holidays'))}


def nth_working_day_after(d, n, w):
    cur, k, guard = d, 0, 0
    while k < n and guard < 400:
        cur += dt.timedelta(days=1)
        guard += 1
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
