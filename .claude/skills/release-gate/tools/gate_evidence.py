#!/usr/bin/env python3
"""release-gate: the evidence for gate G5, criterion by criterion, read from the MVP slice's own "Release criteria".
It prints what is there and what is missing. It never decides: the product owner decides go or no-go at G5.

  gate_evidence.py --app <app>                         check docs/<app>/ against its slice; write the G5 evidence
  gate_evidence.py --app <app> --repo DIR              the repo root (default: the current folder)
  gate_evidence.py --app <app> --evidence DIR          where the reports are (default: docs/<app>/release/evidence)
  gate_evidence.py --app <app> --builder "A Person"    add a person who built the app (repeatable)
  gate_evidence.py ... --today YYYY-MM-DD              pin the date (tests)
  gate_evidence.py ... --json                          print the record as JSON instead of the summary
  gate_evidence.py ... --no-write                      write nothing (a dry look)

Writes docs/<app>/release/G5-evidence.md and .json (schema release-gate/1). Each release criterion of the slice gets
a verdict: met · met (checked parts) · gap · waived; "owner decides" and "not used" are shown and not counted. A
criterion this script has no check for is a gap, never a pass, and the parts of a criterion no script checks are
listed with it. The status is "Evidence complete" (0 gaps) or "Evidence incomplete: N gaps". The record ends with
the line "The owner decides go or no-go at G5." The G5 gate record (docs/<app>/gates/G5.md) holds the owner's words;
this script never writes it. Rules G00–G22: ../reference/review_rules.md.

Standard library only. Runs under `python3 -I`. Writes no __pycache__.
Exit code: 0 Evidence complete · 1 Evidence incomplete · 2 the slice, the PRD, a test report or the readiness check
can't be read.
"""
import argparse, datetime as dt, glob, importlib.util, json, os, re, subprocess, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.abspath(os.path.join(HERE, '..', '..'))
SCHEMA = 'release-gate/1'
OWNER_LINE = 'The owner decides go or no-go at G5.'
READINESS = os.path.join(SKILLS, 'log-decision', 'tools', 'readiness.py')
TEMPLATE = os.path.join(SKILLS, 'release-gate', 'assets', 'g5_evidence_template.md')


def load(key, path):
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, path)
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


CS = load('_slice_check_slice', os.path.join(SKILLS, 'slice-mvp', 'tools', 'check_slice.py'))
P = load('_shared_prd', os.path.join(SKILLS, '_shared', 'prd.py'))
T = load('_shared_ac_tests', os.path.join(SKILLS, '_shared', 'ac_tests.py'))
R = load('_shared_test_report', os.path.join(SKILLS, '_shared', 'test_report.py'))

# ══ THE CRITERION KINDS: how a release-criteria item of the slice is matched to a check. Every kind that matches
# runs, on that item's own text. A "waiver" item (it waives the non-builder rule) and a "decider" item (it starts
# "Go / no-go") run nothing themselves; when an item also names another kind, that kind runs too. A kind several
# items name runs once per item; a finding they share is kept once and lists each item that raised it. ══════════
KINDS = [
    ('uat', re.compile(r'\bUAT\b')),
    ('trace', re.compile(r'\btrace\b', re.I)),
    ('measure', re.compile(r'\bM-\d{2}\b')),
    ('readiness', re.compile(r'\breadiness\b', re.I)),
    ('audit', re.compile(r'\bnpm audit\b', re.I)),
    ('ui', re.compile(r'\bPlaywright\b|\baxe\b', re.I)),
]
NAME_RX = r"[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+)+"
# Words that name a role, a team or a department, not a person: a "Run by" name made only of these ("UAT Helper",
# "QA Team", "Facilities Coordinator", "Test Lead") is a role alone, never a person.
ROLE_WORDS = set("""
helper helpers team teams lead leads leader leaders coordinator coordinators tester testers owner owners qa uat manager
managers engineer engineers builder builders reviewer reviewers staff group groups member members admin administrator
analyst analysts developer developers designer designers director head chief officer specialist assistant operator
operators user users person people someone somebody contractor consultant intern panel panelist panelists committee
approver approvers traveler travelers guest guests persona agent agents representative rep sme expert crew squad
department dept unit office desk service services support help facilities facility operations ops it hr legal finance
security product project program programme platform build dev development design data quality assurance test testing
acceptance end on-call pilot business customer org organization organisation acting interim senior junior principal
the a an of and for to
""".split())
WAIVER_ITEM = re.compile(r'\bwaiv\w*\b.*\bnon-?\s?builder|\bnon-?\s?builder\b.*\bwaiv', re.I)
DECIDER_START = re.compile(r'^\W*go\s*/\s*no-go\b', re.I)
ITEM_RX = re.compile(r'^\s{0,3}(?:[-*+]|\d{1,3}[.)])\s+(.*)$')

# ══ CLAUSES NO SCRIPT CHECKS: listed with the criterion that says them, so "met" never hides them. ══════════════
UNCHECKED = [
    (re.compile(r'on every screen', re.I), 'that every screen was scanned: only the pages in the reports are read'),
    (re.compile(r'computes (M-\d{2}) from the seed\w* history and equals its known value', re.I),
     'that the {0} test asserts the known value from the seed: only that a test naming {0} passed'),
    (re.compile(r'hand-checks? the seed values', re.I), 'that the seed values were hand-checked'),
    (re.compile(r'shown on the program board', re.I), 'that it is shown on the program board'),
    (re.compile(r'If no UAT helper is named by (\d{4}-\d{2}-\d{2})', re.I),
     'whether no UAT helper was named by {0} (the owner states it in the G5 record)'),
]
# ══ WHAT EACH KIND CHECKS, AS WORDS: removed from an item's text before the rest is read. Whatever is left (split on
# , ; : and "and") is listed with the item as "not checked by any script", and the item reads "met (checked parts)".
# A parenthesis that holds only citations (ids, dates, "n/a", "axe") is dropped; any other parenthesis is listed
# whole as one unchecked clause. ════════════════════════════════════════════════════════════════════════════════
_N = r'(?:\d+|one|two|three|N)'
PHRASES = {
    'uat': [r'\bUAT passes\b', r'\bone (?:UAT )?step per acceptance criterion(?: of (?:every|each) in-story)?',
            r'\brun by (?:a|the) non-builder', r'\b(?:plus )?one end-to-end pass\b', r'\bUAT\b'],
    'trace': [rf'\bthe trace reads {_N} of {_N} (?:stories|requirements|acceptance criteria)(?: and {_N} of {_N} (?:requirements|acceptance criteria))?',
              r'\(fewer only after a change request drops one\)',
              r'\bevery acceptance criterion of (?:each|every) in-story has a passing test\b'],
    'measure': [r'\bthe M-\d{2} unit test(?: passes)?\b', r'\bM-\d{2} unit test\b'],
    'readiness': [r'\bevery infra-readiness line(?: in ADR-\d{3})?(?: except [\w\s,-]+?\(n/a\))? reads done with its evidence file(?::[^;]*)?'],
    'audit': [r'`?npm audit`? reports 0 high(?: or critical)?(?: findings)?\b', r'`?npm audit`? reports 0 critical(?: findings)?\b'],
    'ui': [r'\bplaywright passes at \d+ CSS pixels and at laptop size\b', r'\b(?:the )?automated accessibility scan \(axe\) reports 0 violations\b',
           r'\baxe reports 0 violations\b'],
    'waiver': [r'\bthe waiver of the non-builder rule is recorded in the G5 record(?: with (?:the|this|its) reason)?',
               rf'\b(?:the product owner|{NAME_RX}) runs every UAT step(?: and the end-to-end pass)?'],
    'decider': [rf'^\W*go\s*/\s*no-go at G5\s*:\s*(?:{NAME_RX})(?:\s*\([^)]*\))?\W*$'],
}
PAREN = re.compile(r'\(([^()]*)\)')
# A parenthesis is dropped only when it holds nothing but citations: ids, gate names, dates, a source document, "n/a",
# "axe", "per", "see", "owner's decision at Gn" and separators. Anything else in it is a clause, listed as unchecked.
CITATION_TOKEN = re.compile(r"(?i)\s*(?:[,;:/·&+]|\band\b|\bper\b|\bsee\b|\bn/a\b|\baxe\b|\b(?-i:[A-Z]{2,3}-\d{2,3})\b"
                            r"|\bADR-\d{3}\b|\bNL-\d+\b|\b(?-i:G\d)\b|\b(?-i:PRD|ADR|NFR)\b|\bnon-functional requirements?\b"
                            r"|\bsection\b|§\s*\d[\d.]*|\b\d{4}-\d{2}-\d{2}\b|\b(?:the\s+)?owner['’]s decision at G\d\b)\s*")
FILLER = {'the', 'a', 'an', 'and', 'or', 'at', 'of', 'on', 'in', 'to', 'its', 'with', 'every', 'each', 'all', 'is', 'are',
          'be', 'by', 'for', 'then', 'that', 'this', 'it', 'plus', 'also', 'only', 'when', 'if', 'once'}
E2E_DEVICES = re.compile(r'\bon ((?:one|a|two|\d+) [\w\s]+?(?: and (?:one|a|two|\d+) [\w\s]+?)?)(?:\s*[·(]|$)', re.I)

RESULT_PASS = re.compile(r'^\s*pass(?:ed)?\s*$', re.I)
RESULT_FAIL = re.compile(r'^\s*fail(?:ed)?\s*$', re.I)
LAPTOP_MIN_WIDTH = 1024        # a Playwright project at least this wide counts as "laptop size"
PHONE_WIDTH = 360              # the phone width in CSS pixels; read from the criterion when it names one
CR_DECIDED = ('approved', 'applied')                  # plan_schema.md: proposed · approved · applied · rejected · withdrawn
DROP_RX = re.compile(r'\bdrop(?:s|ped|ping)?\s+([^,;:.]*)', re.I)    # one clause: "drop ST-02, add ST-03" drops ST-02
ADD_RX = re.compile(r'\badd(?:s|ed|ing)?\s+([^,;:.]*)', re.I)
DECISION_YES = re.compile(r'^\s*(?:accepted|approved|applied)\b(?!\s*\?)', re.I)
DECISION_NO = re.compile(r"\b(?:no|not|rejected|withdrawn|declined|refused|pending|proposed)\b|n['’]t\b", re.I)
WAIVER_HEADING = re.compile(r'(?im)^#{1,4}\s+Waiver of the non-builder rule\b.*$')
WAIVER_NEG = re.compile(r"\b(?:no|not|never|refus\w*|declin\w*|den(?:y|ies|ied)|reject\w*|without|withdraw\w*|nobody|no one)\b"
                        r"|n['’]t\b", re.I)
WAIVER_YES = r'\b(?:accept|accepts|accepted|applies|granted|given|agreed)\b'
REASON_RX = re.compile(r'\b(?:because|reason(?:\s+is)?\s*:?)\s+(.*?)(?:[.!?](?:\s|$)|$)', re.I)
MIN_REASON_WORDS = 4
ROLES_MAX_CHARS = 2000         # the Roles paragraph is read up to this many characters
READINESS_TIMEOUT = 60         # seconds; a readiness check that takes longer is exit 2


class CantRead(Exception):
    pass


class Out:
    """Findings. grade: gap (blocks "Evidence complete") · check (shown) · waived (shown, not a gap). `kind` is the
    check that raised it; the criterion is the first one that names that kind."""
    def __init__(self):
        self.items = []
        self.kind = None
        self.crit = None
        self.seen = 0              # pieces of evidence a check examined; 0 with no finding means it ran on nothing

    def add(self, rule, grade, where, message, crit=None, kind=None):
        self.items.append({'rule': rule, 'grade': grade, 'criterion': crit or self.crit, 'kind': kind or self.kind,
                           'where': where, 'message': message})


# ── reading ─────────────────────────────────────────────────────────────────────────────────────────────────────
def rel(path, root):
    return os.path.relpath(path, root) if path else ''


def read_text(path):
    with open(path, encoding='utf-8-sig') as f:
        return f.read().replace('\r\n', '\n')


def parse_doc(path):
    """(raw, head, sections) like check_slice.parse, but read as utf-8-sig (a leading byte-order mark is not part of
    the header) with CRLF folded. check_slice's own parse belongs to slice-mvp and is not changed here."""
    raw = read_text(path).replace('\r\n', '\n')
    m = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    head, body = {}, raw
    if m:
        body, key = raw[m.end():], None
        for line in m.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            item = re.match(r'^\s+-\s+(.*)$', line)
            if item and key:
                if isinstance(head.get(key), list):
                    head[key].append(item.group(1).split('  #')[0].strip())
                continue
            kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
            if kv:
                key, val = kv.group(1), kv.group(2).split('  #')[0].strip()
                head[key] = val if val else []
    sections, cur = {}, None
    for line in body.splitlines():
        h = re.match(r'^##\s+(.*?)\s*$', line)
        if h and not line.startswith('###'):
            cur = h.group(1)
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    return raw, head, {k: '\n'.join(v).strip() for k, v in sections.items()}


def read_json(path):
    """(data, problem): problem is '' when the file is valid UTF-8 JSON."""
    try:
        return json.loads(read_text(path)), ''
    except UnicodeDecodeError:
        return None, 'is not UTF-8 text'
    except ValueError as e:
        return None, f'is not valid JSON ({e.msg})'
    except OSError as e:
        return None, f'can\'t be read ({e.strerror})'


def items(text):
    """The items of a list section: `-`, `*`, `+` or `1.` / `1)`. Any other non-blank line continues the item above
    it (a wrapped line, indented or not). Text before the first item is not a criterion."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = ITEM_RX.match(line)
        if m:
            out.append(m.group(1).strip())
        elif out:
            out[-1] += ' ' + line.strip()
    return out


def kinds_of(text):
    k = [name for name, rx in KINDS if rx.search(text)]
    if WAIVER_ITEM.search(text):
        k.append('waiver')
    if not k and DECIDER_START.match(text):
        k = ['decider']
    return k


def story_ids(text):
    return list(dict.fromkeys(re.findall(r'\bST-\d{2}\b', text or '')))


def person_of(cell):
    """"Dana Example (facilities lead)" → "Dana Example"."""
    return re.sub(r'\s*\(.*?\)\s*', ' ', CS.plain(cell or '')).strip()


def read_slice(path):
    if not os.path.isfile(path):
        raise CantRead(f'{path}: the slice is not there')
    try:
        raw, head, sections = parse_doc(path)
    except UnicodeDecodeError:
        raise CantRead(f'{path}: the slice is not UTF-8 text')
    text = sections.get('Release criteria', '')
    crits = items(text)
    if not text.strip():
        raise CantRead(f'{path}: no "Release criteria" section, so there is nothing to check G5 against')
    if not crits:
        raise CantRead(f'{path}: "Release criteria" has text but no list item (-, *, + or 1.), so no criterion can be read')
    ins = [CS.plain(CS.col(r, 'st')) for r in CS.table(sections.get('Stories in', ''))[0]]
    ins = [s for s in ins if re.fullmatch(r'ST-\d{2}', s)]
    steps = []
    for r in CS.table(sections.get('UAT plan', ''))[0]:
        ac = re.match(r'\s*(AC-\d{2}\.\d+)', CS.plain(CS.col(r, 'ac')))
        steps.append({'step': CS.plain(CS.col(r, 'step')), 'ac': ac.group(1) if ac else None,
                      'cell': CS.plain(CS.col(r, 'ac')), 'run_by': CS.plain(CS.col(r, 'run by') or '')})
    e2e = re.search(r'(?im)^\s*End-to-end pass:\s*(.*)$', sections.get('UAT plan', ''))
    changes = []
    for r in CS.table(sections.get('Change control', ''))[0]:
        change, decision = CS.plain(CS.col(r, 'change')), CS.plain(CS.col(r, 'decision'))
        if DECISION_YES.match(decision) and not DECISION_NO.search(decision):
            changes.append({'id': CS.plain(CS.col(r, 'id')) or 'slice Change control', 'text': change, 'stories': []})
    roles = ''
    for sec in sections.values():
        m = re.search(r'\*\*Roles\.\*\*(.*?)(?:\n\s*\n|\Z)', sec, re.S)
        if m:
            roles = ' '.join(m.group(1).split())[:ROLES_MAX_CHARS]     # the role regexes are not linear on long text
    owner = person_of(head.get('owner')) if isinstance(head.get('owner'), str) else ''
    return {'path': path, 'raw': raw, 'head': head, 'owner': owner, 'sections': sections, 'ins': ins, 'steps': steps,
            'e2e': e2e.group(1).strip() if e2e else None, 'changes': changes, 'roles': roles, 'criteria': crits}


def plan_facts(path):
    """From program/plan.yaml, without a YAML library: change requests (id, title, status, the stories of a new
    milestone) and the owner roles of workstreams whose name says "build". Only these keys are read; the plan's own
    checker is run-program."""
    if not os.path.isfile(path):
        return {'found': False, 'crs': [], 'build_roles': []}
    try:
        text = read_text(path)
    except UnicodeDecodeError:
        raise CantRead(f'{path}: not UTF-8 text')

    def unq(v):
        v = v.split(' #')[0].strip()
        return v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in '"\'' else v
    crs, build_roles = [], []
    for block in re.split(r'(?m)^\s*-\s+id:\s*', text)[1:]:
        lines = block.splitlines()
        body = []
        for ln in lines[1:]:
            if re.match(r'^\S', ln):           # a top-level key ends the entry
                break
            body.append(ln)
        bid, fields = lines[0].split('#')[0].strip(), {}
        for ln in body:
            m = re.match(r'^\s{2,6}(title|status|name|owner):\s*(.*)$', ln)
            if m and m.group(1) not in fields:
                fields[m.group(1)] = unq(m.group(2))
        if bid.startswith('CR-'):
            added = []
            for m in re.finditer(r'(?m)^\s+stories:\s*\[([^\]]*)\]', '\n'.join(body)):
                added += story_ids(m.group(1))
            crs.append({'id': bid, 'title': fields.get('title', ''), 'status': fields.get('status', '').lower(),
                        'stories': added})
        if bid.startswith('WS-') and re.search(r'\bbuild\b', fields.get('name', ''), re.I) and fields.get('owner'):
            build_roles.append(fields['owner'])
    return {'found': True, 'crs': crs, 'build_roles': build_roles}


def scope_changes(sl, plan):
    """{'dropped': {ST: by}, 'added': {ST: by}} from decided changes only: slice Change control rows whose Decision
    starts Accepted / Approved / Applied (and says no "rejected", "pending" …), and plan CRs with status approved or
    applied. A drop reads one clause ("drop ST-02, add ST-03" drops only ST-02); an add comes from "add ST-nn" or
    the stories of a new milestone."""
    dropped, added = {}, {}
    decided = list(sl['changes']) + [{'id': c['id'], 'text': c['title'], 'stories': c['stories']}
                                     for c in plan['crs'] if c['status'] in CR_DECIDED]
    for c in decided:
        for m in DROP_RX.finditer(c['text']):
            for s in story_ids(m.group(1)):
                dropped.setdefault(s, c['id'])
        adds = list(c['stories'])
        for m in ADD_RX.finditer(c['text']):
            adds += story_ids(m.group(1))
        for s in adds:
            if s not in dropped:
                added.setdefault(s, c['id'])
    return dropped, added


ORDINALS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6}


def role_map(sl):
    """{role (lower case): person} from the slice's Roles paragraph. Roles are the names written before "(WS-nn)".
    A person takes roles by "X holds the first two", "X (title) holds the Build lead role", "the first two are held
    by X", "the build lead is X" or "X is the build lead"."""
    text = sl['roles']
    roles = [r.strip() for r in re.findall(r"([A-Z][\w'’ -]*?)\s*\(WS-\d{2}\)", text)]
    out = {}

    def held(spec):
        m = re.match(r'(?i)\s*(?:the\s+)?first\s+(\w+)', spec)
        if m:
            k = ORDINALS.get(m.group(1).lower()) or (int(m.group(1)) if m.group(1).isdigit() else 0)
            return roles[:k]
        return [r for r in roles if re.search(rf'(?i)\b{re.escape(r)}\b', spec)]
    for m in re.finditer(rf"\b({NAME_RX})\s*(?:\([^)]*\)\s*)?holds?\s+([^.;]+)", text):
        for r in held(m.group(2)):
            out[r.lower()] = m.group(1)
    for m in re.finditer(rf"([^.;,]+?)\s+(?:is|are)\s+held by\s+({NAME_RX})", text):
        for r in held(m.group(1)):
            out[r.lower()] = m.group(2)
    for r in roles:
        rx = re.escape(r)
        for m in re.finditer(rf"(?i:\bthe\s+{rx}\s+is)\s+({NAME_RX})|\b({NAME_RX})\s+(?i:is\s+the\s+{rx})\b", text):
            out[r.lower()] = m.group(1) or m.group(2)
    return out


def builders(sl, plan, app_dir, extra, O):
    """People: whoever the slice's Roles paragraph says holds a build role, and --builder. Agents: each build record's
    author {agent, session}. Roles: the build workstream's owner role (default "Build lead")."""
    people = {n.strip() for n in extra if n.strip()}
    agents = set()
    for f in sorted(glob.glob(os.path.join(app_dir, 'build', '*.build.json'))):
        d, prob = read_json(f)
        if prob or not isinstance(d, dict):
            O.add('G21', 'gap', os.path.basename(f),
                  f'The build record {prob or "is not a JSON object"}; its author and deferrals can\'t be read.',
                  crit='—', kind='build')
            continue
        a = d.get('author')
        if isinstance(a, dict) and any(isinstance(a.get(k), str) and a.get(k).strip() for k in ('agent', 'session')):
            agents |= {a[k].strip() for k in ('agent', 'session') if isinstance(a.get(k), str) and a[k].strip()}
        else:
            O.add('G21', 'gap', os.path.basename(f), 'The build record has no readable author {agent, session}.',
                  crit='—', kind='build')
    roles = plan['build_roles'] or ['Build lead']
    rmap = role_map(sl)
    for r in roles:
        if r.lower() in rmap:
            people.add(rmap[r.lower()])
    return sorted(people), sorted(agents), roles, rmap


def outside_parens(t):
    return re.sub(r'\([^()]*\)', ' ', t)


def names_match(person, text):
    """A person is named in text by their full name, or by their first and last name, outside parentheses; or when
    their first and last words both appear, in that order, inside one run of capitalized words ("Dana Maria Example"
    names Dana Example). One shared word ("Dana", "Example") is never enough."""
    plain = outside_parens(CS.plain(text))
    t = ' '.join(plain.lower().split())
    words = person.lower().split()
    if not words:
        return False
    forms = {' '.join(words)} | ({f'{words[0]} {words[-1]}'} if len(words) > 2 else set())
    if any(re.search(rf"(?<![\w'’-]){re.escape(f)}(?![\w'’-])", t) for f in forms):
        return True
    if len(words) < 2:
        return False
    for m in re.finditer(NAME_RX, plain):
        run = m.group(0).lower().split()
        if words[0] in run and words[-1] in run[run.index(words[0]) + 1:]:
            return True
    return False


def role_only(name, roles=()):
    """True when a capitalized run names a role, not a person: every word is a role or team word (ROLE_WORDS), or
    the run equals a role the slice names (its Roles paragraph, its UAT plan's "Run by")."""
    words = [w for w in re.split(r"[\s-]+", name.lower()) if w]
    if all(w.strip("'’") in ROLE_WORDS for w in words):
        return True
    bare = re.sub(r'^(?:the|a|an)\s+', '', ' '.join(name.lower().split()))
    return bare in {re.sub(r'^(?:the|a|an)\s+', '', ' '.join(r.lower().split())) for r in roles}


def named_person(cell, roles=()):
    """The first person's name (two or more capitalized words, not a role alone) outside parentheses, or None."""
    for m in re.finditer(NAME_RX, outside_parens(CS.plain(cell))):
        if not role_only(m.group(0), roles):
            return m.group(0)
    return None


def role_names(sl):
    """Every role the slice names: the roles written before "(WS-nn)" in its Roles paragraph, and the "Run by" of its
    UAT plan with any parenthesis taken off ("UAT helper (did not build it)" → "UAT helper")."""
    out = [r.strip() for r in re.findall(r"([A-Z][\w'’ -]*?)\s*\(WS-\d{2}\)", sl['roles'])]
    out += [person_of(s.get('run_by', '')) for s in sl['steps']]
    return sorted({r for r in out if r})


def persons_in(cell, ctx):
    """The people a "Run by" cell points at: a known person by full name (or first plus last), a role the Roles
    paragraph gives to someone, or "product owner" / "the owner" / "owner" / "me" / "I", read as the header owner."""
    t = CS.plain(cell)
    low = t.lower()
    known = set(ctx['people']) | set(ctx['waiver']['people']) | ({ctx['owner']} if ctx['owner'] else set()) \
        | set(ctx['role_map'].values())
    out = {p for p in known if names_match(p, t)}
    for role, who in ctx['role_map'].items():
        if re.search(rf'\b{re.escape(role)}\b', low):
            out.add(who)
    if ctx['owner'] and (re.search(r'\b(?:product owner|the owner|owner)\b', low) or re.match(r'^\W*(?:me|i|myself)\b', low)):
        out.add(ctx['owner'])
    return out


def runner_is_builder(cell, ctx):
    """Role words and names win over "did not build it": "Build lead (did not build it)" is a builder, and so is
    "Facilities lead" when the Roles paragraph gives that role to a builder."""
    t = CS.plain(cell)
    low = t.lower()
    if any(r.lower() in low for r in ctx['build_roles']):
        return True
    if persons_in(cell, ctx) & set(ctx['people']):
        return True
    if any(a.lower() in low for a in ctx['agents']):
        return True
    return CS.is_builder(t)


def waiver_spec(sl):
    """The slice's waiver item and the person it lets run UAT: a named person, or the role "product owner" read
    as the slice header's owner."""
    for i, text in enumerate(sl['criteria'], 1):
        if not WAIVER_ITEM.search(text):
            continue
        who = set()
        m = re.search(rf'\b(?:the\s+)?(product owner|{NAME_RX})\s+runs?\b', text)
        if m:
            if m.group(1).lower() == 'product owner':
                if sl['owner']:
                    who.add(sl['owner'])
            else:
                who.add(m.group(1))
        return {'criterion': f'RC-{i}', 'people': sorted(who)}
    return None


def waiver_recorded(g5_path):
    """(ok, detail). The owner's G5 record holds one "Waiver of the non-builder rule" section with an affirmative
    sentence that gives the waiver, no sentence that refuses it, and a reason of at least MIN_REASON_WORDS words
    after "because" or "Reason:", with no TBD and no <placeholder>. Negation is read only in the clause before
    "because" / "Reason:" (a reason may say "no helper was named"); questions and struck-through text count for
    nothing."""
    if not os.path.isfile(g5_path):
        return False, 'there is no G5 record yet'
    try:
        text = read_text(g5_path)
    except UnicodeDecodeError:
        return False, 'the G5 record is not UTF-8 text, so the waiver can\'t be read'
    heads = list(WAIVER_HEADING.finditer(text))
    if not heads:
        return False, 'the G5 record has no "Waiver of the non-builder rule" section'
    if len(heads) > 1:
        return False, f'the G5 record has {len(heads)} "Waiver of the non-builder rule" sections; one only'
    h = heads[0]
    nxt = re.search(r'(?m)^#{1,4}\s', text[h.end():])
    sec = text[h.end(): h.end() + nxt.start()] if nxt else text[h.end():]
    sec = re.sub(r'~~.*?~~', ' ', sec, flags=re.S)
    sec = ' '.join(re.sub(r'<[^<>]*>', ' ', sec).split())
    sentences = [x for x in re.split(r'(?<=[.!?])\s+', sec) if x.strip() and not x.rstrip().endswith('?')]

    def before_reason(x):
        return re.split(r'(?i)\bbecause\b|\breason(?:\s+is)?\s*:', x)[0]
    refused = [x for x in sentences if re.search(r'\bwaiv', before_reason(x), re.I) and WAIVER_NEG.search(before_reason(x))]
    if refused:
        return False, f'the waiver section refuses or negates the waiver ("{refused[0][:120]}")'
    given = [x for x in sentences if re.search(r'\bwaiv', before_reason(x), re.I)
             and re.search(WAIVER_YES, before_reason(x), re.I) and CS.affirmed(before_reason(x), WAIVER_YES)]
    if not given:
        return False, 'the waiver section has no sentence that gives the waiver ("… is accepted")'
    for x in sentences:
        m = REASON_RX.search(x)
        if m:
            reason = m.group(1).strip()
            words = re.findall(r"[A-Za-z0-9][\w'’-]*", reason)
            if len(words) >= MIN_REASON_WORDS and not CS.BLANK_RX.search(reason):
                return True, ' '.join(sentences)[:300]
    return False, f'the waiver has no reason of at least {MIN_REASON_WORDS} words after "because" or "Reason:"'


def a_date(s):
    try:
        return dt.date.fromisoformat(s) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', s or '') else None
    except ValueError:
        return None


# ── the checks, one per kind ────────────────────────────────────────────────────────────────────────────────────
def runner_verdict(ctx, cell, where, O, rule):
    """None when the runner may run it; else adds the finding and returns its grade."""
    if not cell.strip():
        O.add(rule, 'gap', where, 'Nobody is named in "Run by".')
        return 'gap'
    if CS.BUILDER_RX.search(CS.plain(cell)):
        O.add(rule, 'gap', where, f'Run by "{cell}", an AI build agent; no waiver covers an agent.')
        return 'gap'
    if not named_person(cell, ctx.get('role_names', ())):
        O.add(rule, 'gap', where, f'"Run by" reads "{cell}": no person named. Write the person\'s first and last name, '
              'then the role ("Sam Lee (facilities coordinator, did not build it)").')
        return 'gap'
    if not runner_is_builder(cell, ctx):
        return None
    w = ctx['waiver']
    if not w['item']:
        O.add(rule, 'gap', where, f'Run by "{cell}", who built the app; the slice has no waiver criterion.')
        return 'gap'
    if not w['recorded']:
        O.add(rule, 'gap', where, f'Run by "{cell}", who built the app; the waiver is not in force: {w["detail"]}.')
        return 'gap'
    if not (persons_in(cell, ctx) & set(w['people'])):
        named = ', '.join(w['people']) or 'nobody'
        O.add(rule, 'gap', where, f'Run by "{cell}", who built the app; the waiver lets only {named} run UAT.')
        return 'gap'
    return 'waived'


def check_uat(ctx, text, O):
    sl, uat_path, today, root = ctx['slice'], ctx['uat_path'], ctx['today'], ctx['root']
    ctx['uat_dates'] = []
    if not ctx['people']:
        O.add('G05', 'gap', 'builders', 'The non-builder rule can\'t be checked: no builder is named. No person in the '
              'slice\'s Roles paragraph holds the build role; name them there, or run again with --builder "Full Name".')
    if not os.path.isfile(uat_path):
        O.add('G01', 'gap', rel(uat_path, root), 'There is no UAT record. UAT has not been recorded.')
        return
    try:
        _, uhead, sections = parse_doc(uat_path)
    except UnicodeDecodeError:
        O.add('G01', 'gap', rel(uat_path, root), 'The UAT record is not UTF-8 text, so it can\'t be read.')
        return
    want = {'app': str(sl['head'].get('app', '')), 'slice': rel(sl['path'], root), 'slice_version': str(sl['head'].get('version', ''))}
    got = {k: str(uhead.get(k, '')) if isinstance(uhead.get(k, ''), str) else '' for k in want}
    bad = [f'{k} "{got[k] or "blank"}" (the slice: "{want[k]}")' for k in want if got[k] != want[k]]
    if bad:
        O.add('G01', 'gap', rel(uat_path, root), 'The UAT record\'s header is not tied to this slice: ' + '; '.join(bad) + '.')
    rows = [{k: CS.plain(v) for k, v in r.items()} for r in CS.table(sections.get('Steps', ''))[0]]
    O.seen += len(rows)
    seen = {}
    for r in rows:
        s = CS.col(r, 'step')
        if s in seen:
            O.add('G02', 'gap', rel(uat_path, root), f'The UAT record is ambiguous: step {s} is recorded twice.')
        seen[s] = r
    planned = {st['step']: st for st in sl['steps']}
    passing, waived_steps, helper_steps = set(), [], []

    def judge(step, ac, row, where):
        rec_ac = re.match(r'\s*(AC-\d{2}\.\d+)', CS.col(row, 'ac') or '')
        if ac and (not rec_ac or rec_ac.group(1) != ac):
            O.add('G02', 'gap', where, f'The record\'s row cites "{CS.col(row, "ac")}", not {ac} as the slice plans.')
            return
        result = CS.col(row, 'result')
        if not RESULT_PASS.match(result or ''):
            O.add('G03', 'gap', where, f'The result is "{result or "blank"}", not "pass".')
            return
        d = a_date(CS.col(row, 'date'))
        if d is None or d > today:
            O.add('G07', 'gap', where, f'The date "{CS.col(row, "date") or "blank"}" is not a past calendar date.')
            return
        ctx['uat_dates'].append(d)
        v = runner_verdict(ctx, CS.col(row, 'run by'), where, O, 'G05')
        if v == 'gap':
            return
        if v == 'waived':
            waived_steps.append(step)
        elif v is None:
            helper_steps.append(step)
        if ac:
            passing.add(ac)

    for st in sl['steps']:
        if st['ac'] and 'ST-' + st['ac'][3:5] in ctx['dropped']:
            continue                     # a step of a story a decided change dropped
        where = f'UAT step {st["step"]} ({st["ac"] or st["cell"]})'
        row = seen.get(st['step'])
        if row is None:
            O.add('G02', 'gap', where, 'The slice plans this step; the UAT record has no row for it.')
            continue
        judge(st['step'], st['ac'], row, where)
    for step, row in seen.items():
        if step in planned:
            continue
        m = re.match(r'\s*(AC-\d{2}\.\d+)', CS.col(row, 'ac') or '')
        ac = m.group(1) if m else None
        if ac and 'ST-' + ac[3:5] in ctx['added']:
            judge(step, ac, row, f'UAT step {step} ({ac}, added story)')
        else:
            O.add('G02', 'check', f'UAT step {step}', 'The record has a row the slice does not plan (and no added story owns it).')
    ctx['waived_steps'] = waived_steps
    if waived_steps:
        O.add('G05', 'waived', 'UAT record', f'{len(waived_steps)} step(s) were run by {", ".join(ctx["waiver"]["people"])} '
              f'under the waiver recorded in the G5 record. The fresh-context review-code records stand as the independent check.')
        if helper_steps:
            item = next((t for t in sl['criteria'] if WAIVER_ITEM.search(t)), '')
            cond = re.search(r'\bif no UAT helper is named\b[^,;.]*', item, re.I)
            O.add('G05', 'check', 'UAT record', f'A person who did not build the app ran step(s) {", ".join(helper_steps)}, '
                  f'while step(s) {", ".join(waived_steps)} ran under the waiver; '
                  + (f'the waiver\'s condition "{cond.group(0).strip()}" may not hold.' if cond else
                     'a helper was there, so check that the waiver was needed.'))
    for s in ctx['stories']:
        for x in ctx['prd']['stories'].get(s, {}).get('criteria', []):
            if x['id'] not in passing:
                O.add('G04', 'gap', x['id'], f'No passing UAT step for {x["id"]} ({s}).')
    # end-to-end pass: runs are ordered by date (row order breaks ties); the final run is judged strictly and every
    # earlier run is listed as a check, whatever its result or runner, so history never has to be deleted
    want = [s for s in story_ids(sl['e2e']) if s not in ctx['dropped']]
    runs = [{k: CS.plain(v) for k, v in r.items()} for r in CS.table(sections.get('End-to-end pass', ''))[0]]
    if not sl['e2e']:
        O.add('G06', 'gap', 'slice UAT plan', 'The slice has no "End-to-end pass:" line, so the pass has nothing to match.')
        return
    if not runs:
        O.add('G06', 'gap', 'UAT record', 'The end-to-end pass is not recorded.')
        return
    dated = []
    for i, r in enumerate(runs):
        d = a_date(CS.col(r, 'date'))
        if d is None or d > today:
            O.add('G06', 'gap', f'end-to-end pass, row {i + 1}', f'The date "{CS.col(r, "date") or "blank"}" is not a past '
                  'calendar date, so the run can\'t be placed in order. Fix the date; the run is never treated as an earlier one.')
        else:
            dated.append((d, i))
    O.seen += len(runs)
    if not dated:
        return
    dated.sort()
    e = runs[dated[-1][1]]
    ctx['uat_dates'].append(dated[-1][0])
    where = f'end-to-end pass, final run ({CS.col(e, "date")})'
    got = story_ids(CS.col(e, 'stories'))
    if got != want:
        O.add('G06', 'gap', where, f'Stories recorded {", ".join(got) or "none"}; the slice asks for {", ".join(want)} in that order.')
    elif not RESULT_PASS.match(CS.col(e, 'result') or ''):
        O.add('G06', 'gap', where, f'The result is "{CS.col(e, "result") or "blank"}", not "pass".')
    else:
        v = runner_verdict(ctx, CS.col(e, 'run by'), where, O, 'G06')
        if v == 'waived':
            O.add('G06', 'waived', where, f'Run by {CS.col(e, "run by")} under the waiver in the G5 record.')
    earlier = [runs[i] for _, i in dated[:-1]]
    if earlier:
        O.add('G06', 'check', 'end-to-end pass', f'{len(earlier)} earlier run(s), not judged; only the final run is: '
              + '; '.join(f'{CS.col(r, "date")}, {CS.col(r, "result") or "no result"}, run by '
                          f'{CS.col(r, "run by") or "nobody"}: {CS.col(r, "evidence") or "no note"}' for r in earlier) + '.')
    # UAT that predates the newest review of the code it tested
    newest = max(ctx['review_dates'].values(), default=None)
    if newest:
        old = sorted({d for d in ctx['uat_dates'] if d < newest})
        if old:
            st = max(ctx['review_dates'], key=lambda k: ctx['review_dates'][k])
            O.add('G07', 'check', 'UAT record', f'UAT run on {", ".join(d.isoformat() for d in old)} is older than the newest '
                  f'review-code record ({st}, reviewed on {newest.isoformat()}): the code may have changed after it was tested.')


def check_trace(ctx, text, O):
    root, app_dir = ctx['root'], ctx['app_dir']
    for s in ctx['stories']:
        p = os.path.join(app_dir, 'reviews', 'code', f'{s}.review.json')
        where = rel(p, root)
        if not os.path.isfile(p):
            O.add('G08', 'gap', where, f'{s} has no review-code record.')
            continue
        d, prob = read_json(p)
        O.seen += 1
        if prob or not isinstance(d, dict):
            O.add('G08', 'gap', where, f'{s}: the review-code record {prob or "is not a JSON object"}.')
            continue
        counts = d.get('counts')
        listed = d.get('findings') if isinstance(d.get('findings'), list) else []
        fixes = [f for f in listed if isinstance(f, dict) and str(f.get('grade', '')).lower() == 'fix']
        fix = counts.get('fix', counts.get('Fix')) if isinstance(counts, dict) else None
        if d.get('schema') != 'review-code/1':
            O.add('G08', 'gap', where, f'{s}: the record\'s schema is "{d.get("schema")}", not review-code/1.')
        elif d.get('story') != s:
            O.add('G08', 'gap', where, f'{s}: the record reviews "{d.get("story")}", not {s}.')
        elif not isinstance(fix, int) or isinstance(fix, bool):
            O.add('G08', 'gap', where, f'{s}: the record has no Fix count.')
        elif d.get('status') != 'Ready' or fix != 0:
            O.add('G08', 'gap', where, f'{s}: review-code reads "{d.get("status")}" with Fix {fix}; it must read Ready with Fix 0.')
        elif fixes:
            O.add('G08', 'gap', where, f'{s}: the record counts Fix 0 but lists {len(fixes)} finding(s) graded Fix '
                  f'("{str(fixes[0].get("message", ""))[:80]}"). The counts do not match the findings.')
    reports = ctx['reports']
    if not reports['files']:
        O.add('G09', 'gap', rel(ctx['evidence'], root), 'No test report in the evidence folder (vitest*.json, playwright*.json, '
              '*junit*.xml), so no test is known to pass.')
    elif ctx['stories']:
        O.seen += len(reports['results'])
        bc = R.by_criterion(ctx['prd'], reports['results'], ctx['stories'])
        for k, v in sorted({**bc['criteria'], **bc['rows']}.items()):
            if v != 'passed':
                O.add('G09', 'gap', k, f'{k}: {v} in the test reports.')
        flaky = R.summary(reports['results']).get('flaky', [])
        if flaky:
            O.add('G19', 'check', 'test reports', f'{len(flaky)} flaky result(s) passed only on a retry: '
                  + '; '.join(flaky[:8]) + (' …' if len(flaky) > 8 else '') + '.')
    srcs = [os.path.join(root, d) for d in ('app', 'supabase', 'tests') if os.path.isdir(os.path.join(root, d))]
    if not srcs:
        O.add('G18', 'gap', 'app/, supabase/, tests/', 'No test source folder, so the trace from criterion to test name cannot be read.')
    elif ctx['stories']:
        cov = T.coverage(ctx['prd'], T.scan_files(srcs), ctx['stories'])
        ctx['trace'] = {k: cov[k] for k in ('criteria', 'rows')}
        if not cov['ok']:
            bits = []
            miss = cov['criteria']['missing']
            if miss:
                bits.append(f'{len(miss)} criteria with no test ({", ".join(miss[:8])}{", …" if len(miss) > 8 else ""})')
            if cov['rows']['missing']:
                bits.append(f'{len(cov["rows"]["missing"])} cited row(s) with no test')
            if cov['only']:
                bits.append(f'{len(cov["only"])} .only left in')
            if cov['fix']:
                bits.append(f'{len(cov["fix"])} test name(s) citing an id the PRD does not have, or malformed')
            O.add('G18', 'gap', 'test sources', 'The trace is not N of N: ' + '; '.join(bits or ['see ac_tests.py']) + '.')
    # deferrals a build record names: each must be closed at G5
    for f, d in ctx['build_records']:
        deferred = d.get('deferred') or []
        if not isinstance(deferred, list):
            O.add('G21', 'gap', os.path.basename(f), f'"deferred" is not a list: {deferred!r:.80}.')
            continue
        for x in deferred:
            if not isinstance(x, dict) or not re.fullmatch(r'AC-\d{2}\.\d+', str(x.get('ac', ''))):
                O.add('G21', 'gap', os.path.basename(f), f'A deferral can\'t be read: {x!r}.')
                continue
            ac, closes = x['ac'], str(x.get('closes_with', ''))
            v = R.verdict([r for r in reports['results'] if r['ac'] == ac])
            if closes and closes not in ctx['stories']:
                O.add('G21', 'gap', ac, f'{ac} was deferred until {closes}, which is not counted in this release.')
            elif v != 'passed':
                O.add('G21', 'gap', ac, f'{ac} was deferred until {closes or "a later story"}; at G5 it reads "{v}" in the test reports.')
    # the number the criterion states
    n = {'stories': len(ctx['stories']),
         'requirements': len({r for s in ctx['stories'] for r in ctx['prd']['stories'].get(s, {}).get('requirements', [])}),
         'acceptance criteria': sum(len(ctx['prd']['stories'].get(s, {}).get('criteria', [])) for s in ctx['stories'])}
    listed = len(ctx['slice']['ins'])
    for a, b, what in re.findall(r'(\d+) of (\d+) (stories|requirements|acceptance criteria)', text):
        actual = n[what]
        if int(a) == actual and int(b) == actual:
            continue
        changed = ctx['dropped'] or ctx['added']
        if what == 'stories' and changed and int(b) == listed:
            O.add('G17', 'check', 'release criteria', f'The criterion says "{a} of {b} {what}"; after {len(ctx["dropped"])} drop(s) and '
                  f'{len(ctx["added"])} addition(s) the slice counts {actual}. A change request amends the release criteria too.')
        else:
            O.add('G17', 'gap', 'release criteria', f'The criterion says "{a} of {b} {what}"; the slice counts {actual}, and no '
                  'decided change request explains the difference.')


def check_measure(ctx, text, O):
    unit = [r for r in ctx['reports']['results'] if r['format'] in ('vitest', 'junit')]
    for m in dict.fromkeys(re.findall(r'\bM-\d{2}\b', text)):
        mine = [r for r in unit if re.search(rf'\b{m}\b', r['name'])]
        O.seen += 1
        v = R.verdict(mine)
        if v != 'passed':
            O.add('G10', 'gap', m, f'No passing unit test (vitest or JUnit) whose name cites {m} ({v}).')
        else:
            ctx['measure_tests'][m] = [r['name'] for r in mine if r['status'] == 'passed']


def check_readiness(ctx, text, O):
    adr = os.path.join(ctx['app_dir'], 'adr')
    if not os.path.isdir(adr):
        O.add('G11', 'gap', rel(adr, ctx['root']), 'No ADR folder, so no infra-readiness checklist.')
        return
    cmd = [sys.executable, '-I', READINESS, adr, '--gate', '--json', '--today', ctx['today'].isoformat()]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ctx['root'], timeout=READINESS_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise CantRead(f'readiness.py did not finish within {READINESS_TIMEOUT} seconds')
    if p.returncode == 2 or not p.stdout.strip():
        raise CantRead(f'readiness.py could not read {rel(adr, ctx["root"])}: {p.stderr.strip()[-300:] or "no output"}')
    try:
        d = json.loads(p.stdout)
        s = d['summary']
    except (ValueError, KeyError, TypeError):
        raise CantRead('readiness.py printed something that is not its JSON report')
    ctx['readiness'] = {k: s.get(k) for k in ('lines', 'done', 'planned', 'n/a', 'overdue', 'gate_ok', 'missing')}
    O.seen += max(1, len(d.get('lines') or []))
    before = len(O.items)
    for x in d['lines']:
        if not x.get('superseded') and not x['gate_ok']:
            why = x.get('why') or f'{x["status"]}, not done'
            O.add('G11', 'gap', f'{x["area"]}/{x["item"]}', why[0].upper() + why[1:]
                  + (f' (evidence {x["evidence"]})' if x.get('evidence') else ''))
    for m in s.get('missing', []):
        O.add('G11', 'gap', m, 'The checklist item has no line in any architecture ADR.')
    exempt = set()
    m = re.search(r'\bexcept\s+([\w\s,\-]+?)\s*\(n/a\)', text)
    if m:
        exempt = {w.strip() for w in re.split(r',|\band\b', m.group(1)) if w.strip()}
    for x in d['lines']:
        if not x.get('superseded') and x['status'] == 'n/a' and x['gate_ok'] and x['item'] not in exempt:
            O.add('G11', 'gap', f'{x["area"]}/{x["item"]}', 'Marked n/a, but the release criterion exempts only '
                  + (', '.join(sorted(exempt)) or 'nothing') + '; it must read done with its evidence.')
    if (p.returncode != 0 or s.get('gate_ok') is not True) and len(O.items) == before:
        O.add('G11', 'gap', 'readiness', f'readiness.py --gate exited {p.returncode} with gate_ok {s.get("gate_ok")!r}; '
              'the gate is met only on exit 0 and gate_ok true.')


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_audit(ctx, text, O):
    p = os.path.join(ctx['evidence'], 'npm-audit.json')
    where = rel(p, ctx['root'])
    if not os.path.isfile(p):
        O.add('G14', 'gap', where, 'No npm audit report (npm audit --json > npm-audit.json).')
        return
    d, prob = read_json(p)
    if prob:
        O.add('G14', 'gap', where, f'The npm audit report {prob}.')
        return
    v = d.get('metadata', {}).get('vulnerabilities') if isinstance(d, dict) and isinstance(d.get('metadata'), dict) else None
    if not isinstance(v, dict) or not _int(v.get('high')) or not _int(v.get('critical')):
        O.add('G14', 'gap', where, 'The npm audit report has no whole-number "high" and "critical" counts under '
              'metadata.vulnerabilities' + (f' (it reports an error: {d["error"].get("code")})' if isinstance(d, dict)
                                            and isinstance(d.get('error'), dict) else '') + '.')
        return
    high, crit = v['high'], v['critical']
    # cross-check against the per-package (npm 7+) or per-advisory (npm 6) severities
    per = 0
    for key in ('vulnerabilities', 'advisories'):
        block = d.get(key)
        if isinstance(block, dict):
            per += sum(1 for x in block.values() if isinstance(x, dict) and str(x.get('severity', '')).lower() in ('high', 'critical'))
    ctx['audit'] = {'high': high, 'critical': crit, 'high_or_critical_entries': per}
    O.seen += 1
    if high or crit:
        O.add('G14', 'gap', where, f'npm audit reports {high} high and {crit} critical.')
    elif per:
        O.add('G14', 'gap', where, f'The counts say 0 high and 0 critical, but {per} package or advisory entry(ies) in the same '
              'report are high or critical.')


def axe_pages(d):
    """[(url, violations list)] from one axe report, or raise ValueError naming the shape problem. Accepted: an
    axe-core result {violations: [...], url}; a list of them; {results: [...]} of them."""
    if isinstance(d, list):
        entries = d
    elif isinstance(d, dict) and 'results' in d:
        if 'violations' in d:
            raise ValueError('it has both "results" and a top-level "violations"; one shape only')
        if not isinstance(d['results'], list):
            raise ValueError('"results" is not a list')
        entries = d['results']
    elif isinstance(d, dict):
        entries = [d]
    else:
        raise ValueError('it is not an axe result')
    out = []
    for e in entries:
        if not isinstance(e, dict) or 'violations' not in e:
            raise ValueError('an entry has no "violations"')
        if not isinstance(e['violations'], list) or not all(isinstance(v, dict) for v in e['violations']):
            raise ValueError(f'"violations" of {e.get("url") or "an entry"} is not a list of violations')
        out.append((e.get('url', ''), e['violations']))
    return out


def check_ui(ctx, text, O):
    root, ev = ctx['root'], ctx['evidence']
    if re.search(r'\bPlaywright\b', text, re.I):
        wm = re.search(r'(\d{3,4})\s*CSS\s*pixels', text)
        phone = int(wm.group(1)) if wm else PHONE_WIDTH
        pw = [f for f in ctx['reports']['files'] if os.path.basename(f).startswith('playwright')]
        if not pw:
            O.add('G12', 'gap', rel(ev, root), 'No Playwright report (playwright*.json) in the evidence folder.')
        else:
            widths, unknown = {}, []
            for f in pw:
                d, _ = read_json(f)
                projects = d.get('config', {}).get('projects', []) if isinstance(d, dict) and isinstance(d.get('config'), dict) else []
                for pr in projects if isinstance(projects, list) else []:
                    if not isinstance(pr, dict):
                        continue
                    w = (pr.get('metadata') or {}).get('viewportWidth') if isinstance(pr.get('metadata'), dict) else None
                    if _int(w):
                        widths[pr.get('name')] = w
                    else:
                        unknown.append(str(pr.get('name')))
            res = [r for r in ctx['reports']['results'] if r['format'] == 'playwright']
            ctx['playwright'] = {'projects': widths, 'no_width': unknown}
            O.seen += len(res)
            for label, ok, size in (('phone', lambda w: w == phone, f'{phone} CSS pixels wide'),
                                    ('laptop', lambda w: w >= LAPTOP_MIN_WIDTH, f'at least {LAPTOP_MIN_WIDTH} CSS pixels wide')):
                names = [n for n, w in widths.items() if ok(w)]
                if not names:
                    O.add('G12', 'gap', 'Playwright projects', f'No project at {label} size ({size}). The width is read from each '
                          'project\'s metadata.viewportWidth' + (f'; these projects have none: {", ".join(unknown)}' if unknown else '') + '.')
                    continue
                mine = [r for r in res if r['project'] in names]
                bad = [r for r in mine if r['status'] != 'passed']
                if not mine:
                    O.add('G12', 'gap', f'Playwright {label}', f'Project {", ".join(names)} ran no test.')
                elif bad:
                    O.add('G12', 'gap', f'Playwright {label}', f'{len(bad)} of {len(mine)} results did not pass, e.g. "{bad[0]["name"]}" ({bad[0]["status"]}).')
    if re.search(r'\baxe\b', text, re.I):
        files = sorted(glob.glob(os.path.join(ev, 'axe*.json')))
        if not files:
            O.add('G13', 'gap', rel(ev, root), 'No axe report (axe*.json) in the evidence folder.')
            return
        pages, violations = 0, 0
        for f in files:
            d, prob = read_json(f)
            try:
                if prob:
                    raise ValueError(prob)
                got = axe_pages(d)
            except ValueError as e:
                O.add('G13', 'gap', rel(f, root), f'The axe report can\'t be read: {e}.')
                continue
            if not got:
                O.add('G13', 'gap', rel(f, root), 'The axe report scanned no page.')
            pages += len(got)
            O.seen += len(got)
            for url, vs in got:
                for v in vs:
                    violations += 1
                    if violations <= 20:
                        n = len(v.get('nodes', [])) if isinstance(v.get('nodes'), list) else 0
                        O.add('G13', 'gap', url or rel(f, root), f'Violation "{v.get("id", "?")}" on {n} element(s).')
        if violations > 20:
            O.add('G13', 'gap', 'axe', f'{violations - 20} more violation(s) in the axe reports.')
        ctx['axe'] = {'pages': pages, 'violations': violations}


def check_rollout(ctx, O):
    p = os.path.join(ctx['app_dir'], '05-rollout.md')
    r = os.path.join(ctx['app_dir'], 'reviews', '05-rollout.review.json')
    where = rel(r, ctx['root'])
    if not os.path.isfile(p):
        O.add('G15', 'gap', rel(p, ctx['root']), 'No rollout document (written in Stage 6, reviewed by review-doc type rollout).')
        return
    if not os.path.isfile(r):
        O.add('G15', 'gap', where, 'The rollout has no judged review-doc record.')
        return
    d, prob = read_json(r)
    if prob or not isinstance(d, dict):
        O.add('G15', 'gap', where, f'The rollout review record {prob or "is not a JSON object"}.')
        return
    try:
        version = parse_doc(p)[1].get('version')
    except UnicodeDecodeError:
        version = None
    want_doc = rel(p, ctx['root'])
    if d.get('doc_type') != 'rollout' or str(d.get('document', '')).replace('\\', '/') != want_doc:
        O.add('G15', 'gap', where, f'The review is of "{d.get("document")}" ({d.get("doc_type")}), not {want_doc}.')
    elif str(d.get('version')) != str(version):
        O.add('G15', 'gap', where, f'The review is of version {d.get("version")}; the rollout is version {version}. Review it again.')
    elif d.get('status') != 'Ready':
        O.add('G15', 'gap', where, f'The rollout review reads "{d.get("status")}", not Ready.')


# ── the run ─────────────────────────────────────────────────────────────────────────────────────────────────────
CHECKS = {'uat': check_uat, 'trace': check_trace, 'measure': check_measure, 'readiness': check_readiness,
          'audit': check_audit, 'ui': check_ui}


def collect_reports(ev):
    files = sorted(set(glob.glob(os.path.join(ev, 'vitest*.json')) + glob.glob(os.path.join(ev, 'playwright*.json'))
                       + glob.glob(os.path.join(ev, '*junit*.xml'))))
    try:
        results = R.load_all(files)
    except R.ReportError as e:
        raise CantRead(str(e))
    except UnicodeDecodeError as e:
        raise CantRead(f'a test report is not UTF-8 text ({e.reason})')
    except (TypeError, AttributeError, KeyError, ValueError) as e:
        raise CantRead(f'a test report has a shape the reader does not know ({type(e).__name__}: {e})')
    return {'files': files, 'results': results}


def inverted_results(root, reports):
    """Drop, in place, every report result that is not a counted, non-inverted test: a Playwright result whose
    expectedStatus is "failed" (status "inverted" from test_report), and any result whose name is the name of a
    source test marked expected-to-fail (test.fails / it.failing / test.fail(), read by ac_tests) when no ordinary
    test carries the same name. Vitest reports such a test as "passed", so only the source can tell. Returns the
    names dropped."""
    srcs = [os.path.join(root, d) for d in ('app', 'supabase', 'tests') if os.path.isdir(os.path.join(root, d))]
    tests = T.scan_files(srcs)['tests'] if srcs else []
    plain = {t['name'] for t in tests if not t.get('inverted')}
    inv = {t['name'] for t in tests if t.get('inverted')} - plain
    keep, dropped = [], []
    for r in reports['results']:
        if r['status'] == 'inverted' or r['name'] in inv:
            dropped.append(r['name'] + (f' [{r["project"]}]' if r.get('project') else ''))
        else:
            keep.append(r)
    reports['results'] = keep
    return dropped


def unchecked_parts(text, kinds, sl):
    """What no script checks in an item: the known phrases in UNCHECKED, then every clause left once the phrases of
    the item's kinds are taken out."""
    out = []
    rest = text
    for rx, msg in UNCHECKED:
        m = rx.search(rest)
        if m:
            out.append(msg.format(*m.groups()))
            rest = rest[:m.start()] + ' ' + rest[m.end():]
    if 'uat' in kinds and sl['e2e']:
        m = E2E_DEVICES.search(sl['e2e'])
        if m:
            out.append(f'that the end-to-end pass ran on {m.group(1).strip()} (the record\'s note is not verified)')
    for kind in sorted(kinds, key=lambda x: x == 'uat'):      # the bare word "UAT" goes last, after longer phrases
        for ph in PHRASES.get(kind, []):
            rest = re.sub(ph, ' ', rest, flags=re.I)
    rest = rest.replace('`', '')

    def paren(m):
        inner = ' '.join(m.group(1).split())
        if CITATION_TOKEN.sub('', inner).strip() == '':
            return ' '
        words = [w for w in re.findall(r"[A-Za-z][\w'’-]*", inner) if w.lower() not in FILLER]
        if len(words) >= 2:
            out.append(f'"{inner}"')                 # a clause inside a parenthesis is listed whole, never dropped
        return ' '
    while PAREN.search(rest):
        rest = PAREN.sub(paren, rest)
    for frag in re.split(r'[,;:.]\s*|\s\band\b\s|\s\bplus\b\s', rest):
        frag = re.sub(r'(?i)^(?:and|plus|or|then|but)\s+', '', ' '.join(frag.split()).strip(' -·'))
        words = [w for w in re.findall(r"[A-Za-z][\w'’-]*", frag) if w.lower() not in FILLER]
        if len(words) >= 2:
            out.append(f'"{frag}"')
    return out


def run(app, root, evidence=None, today=None, extra_builders=()):
    root = os.path.abspath(root)
    app_dir = os.path.join(root, 'docs', app)
    sl = read_slice(os.path.join(app_dir, '03-mvp-slice.md'))
    prd_rel = sl['head'].get('prd') if isinstance(sl['head'].get('prd'), str) else ''
    prd_path = next((p for p in (os.path.join(root, prd_rel) if prd_rel else '', os.path.join(app_dir, '01-prd.md'))
                     if p and os.path.isfile(p)), None)
    if not prd_path:
        raise CantRead(f'the PRD the slice names ("{prd_rel}") is not there')
    try:
        prd = P.parse_prd(prd_path)
    except P.PrdError as e:
        raise CantRead(f'{rel(prd_path, root)}: the PRD can\'t be read ({e})')
    except UnicodeDecodeError:
        raise CantRead(f'{rel(prd_path, root)}: the PRD is not UTF-8 text')
    plan = plan_facts(os.path.join(root, 'program', 'plan.yaml'))
    dropped, added = scope_changes(sl, plan)
    stories = [s for s in sl['ins'] if s not in dropped] + [s for s in added if s not in sl['ins']]
    unknown = [s for s in stories if s not in prd['stories']]
    if unknown:
        raise CantRead(f'{", ".join(unknown)} counts in this release, and the PRD has no such story')
    ev = os.path.abspath(evidence) if evidence else os.path.join(app_dir, 'release', 'evidence')
    O = Out()
    real_root = os.path.realpath(root)
    if os.path.exists(ev) and not (os.path.realpath(ev) + os.sep).startswith(real_root + os.sep):
        O.add('G09', 'gap', rel(ev, root), f'The evidence folder resolves outside the repo ({os.path.realpath(ev)}); evidence '
              'is read only from inside the repo, so nothing in it was read.', crit='—', kind='evidence')
        ev = os.path.join(app_dir, 'release', 'evidence (outside the repo, not read)')
    if not stories:
        O.add('G17', 'gap', rel(sl['path'], root), 'No story is counted in this release (after drops and additions), so '
              'there is nothing to release.', crit='—', kind='slice')
    review_dates = {}
    for st in stories:
        d, prob = read_json(os.path.join(app_dir, 'reviews', 'code', f'{st}.review.json'))
        day = a_date(d.get('reviewed_on')) if isinstance(d, dict) and isinstance(d.get('reviewed_on'), str) else None
        if day:
            review_dates[st] = day
    people, agents, roles, rmap = builders(sl, plan, app_dir, extra_builders, O)
    records = []
    for f in sorted(glob.glob(os.path.join(app_dir, 'build', '*.build.json'))):
        d, prob = read_json(f)
        if not prob and isinstance(d, dict):
            records.append((f, d))
    reports = collect_reports(ev) if os.path.isdir(ev) else {'files': [], 'results': []}
    inverted = inverted_results(root, reports)
    if inverted:
        O.add('G09', 'check', 'test reports', f'{len(inverted)} result(s) come from tests marked expected-to-fail '
              '(test.fails, it.failing, test.fail()); a runner reports them "passed" when the code fails, so they are not '
              'counted: ' + '; '.join(sorted(set(inverted))[:8]) + (' …' if len(set(inverted)) > 8 else '') + '.',
              crit='—', kind='evidence')
    spec = waiver_spec(sl)
    rec_ok, rec_detail = waiver_recorded(os.path.join(app_dir, 'gates', 'G5.md'))
    ctx = {'root': root, 'app': app, 'app_dir': app_dir, 'slice': sl, 'prd': prd, 'today': today or dt.date.today(),
           'stories': stories, 'dropped': dropped, 'added': added, 'evidence': ev, 'people': people, 'agents': agents,
           'owner': sl['owner'], 'role_map': rmap, 'review_dates': review_dates, 'uat_dates': [],
           'build_roles': roles, 'build_records': records,
           'uat_path': os.path.join(app_dir, 'uat', 'uat-record.md'), 'waived_steps': [], 'measure_tests': {},
           'waiver': {'item': spec['criterion'] if spec else None, 'people': spec['people'] if spec else [],
                      'recorded': rec_ok, 'detail': rec_detail},
           'reports': reports, 'role_names': role_names(sl)}
    if str(sl['head'].get('status', '')).lower() != 'approved':
        O.add('G20', 'gap', rel(sl['path'], root), f'The slice\'s header reads `status: {sl["head"].get("status") or ""}`, not '
              '`status: approved`: G5 checks against the scope the owner locked at G4.', crit='—', kind='slice')
    # every kind an item names runs on that item's own text; a finding raised by several items is kept once and
    # lists each of them, so a later item never reads "met" on another item's check
    crits, seen = [], {}

    def merge(found, cid):
        for f in found:
            key = (f['rule'], f['grade'], f['where'], f['message'])
            if key in seen:
                if cid not in seen[key]['criteria']:
                    seen[key]['criteria'].append(cid)
                continue
            f = dict(f, criterion=cid, criteria=[cid])
            seen[key] = f
            O.items.append(f)
    for f in O.items:                        # findings about the inputs (slice status, build records) so far
        f['criteria'] = [f['criterion']]
        seen[(f['rule'], f['grade'], f['where'], f['message'])] = f
    for i, text in enumerate(sl['criteria'], 1):
        cid = f'RC-{i}'
        k = kinds_of(text)
        crits.append({'id': cid, 'text': text, 'kinds': k, 'unchecked': unchecked_parts(text, k, sl)})
        if not k:
            merge([{'rule': 'G16', 'grade': 'gap', 'kind': 'none', 'where': 'release criteria',
                    'message': 'This script has no check for this criterion, so its evidence is not verified. Name a kind it '
                               'knows (UAT, trace, M-nn test, readiness, npm audit, Playwright, axe), or check it by hand and '
                               'record it in the G5 record.'}], cid)
        for kind in k:
            if kind not in CHECKS:
                continue
            tmp = Out()
            tmp.crit, tmp.kind = cid, kind
            try:
                CHECKS[kind](ctx, text, tmp)
            except CantRead:
                raise
            except (ValueError, TypeError, AttributeError, KeyError, UnicodeDecodeError) as e:
                tmp.add('G00', 'gap', kind, f'The {kind} evidence could not be read ({type(e).__name__}: {e}).')
            if not tmp.items and tmp.seen == 0:
                tmp.add('G00', 'gap', kind, f'The {kind} check ran on nothing: it found no evidence to read and raised no '
                        'finding, so this item is not shown to hold.')
            merge(tmp.items, cid)
        if k == ['decider'] and crits[-1]['unchecked']:
            merge([{'rule': 'G22', 'grade': 'check', 'kind': 'decider', 'where': 'release criteria',
                    'message': 'The go / no-go item carries more than who decides; no script checks it: '
                               + '; '.join(crits[-1]['unchecked']) + '.'}], cid)
    tmp = Out()
    tmp.crit, tmp.kind = 'X1', 'rollout'
    check_rollout(ctx, tmp)
    merge(tmp.items, 'X1')
    for c in crits:
        mine = [f for f in O.items if c['id'] in f['criteria']]
        grades = {f['grade'] for f in mine}
        if c['kinds'] == ['decider']:
            c['verdict'] = 'owner decides'
        elif 'gap' in grades:
            c['verdict'] = 'gap'
        elif 'waived' in grades or ('waiver' in c['kinds'] and ctx['waived_steps']):
            c['verdict'] = 'waived'
        elif 'waiver' in c['kinds']:
            c['verdict'] = 'not used'         # a waiver item whose waiver nobody used; its other kinds ran clean
        else:
            c['verdict'] = 'met (checked parts)' if c['unchecked'] else 'met'
        c['gaps'] = sum(1 for f in mine if f['grade'] == 'gap')
    extra = {'id': 'X1', 'text': 'Not in the slice, checked for G5: the rollout document exists and its review-doc record '
             'of that document and version reads Ready.', 'kinds': ['rollout'], 'unchecked': []}
    xg = [f for f in O.items if f['criterion'] == 'X1']
    extra['verdict'], extra['gaps'] = ('gap' if xg else 'met'), len(xg)
    gaps = sum(1 for f in O.items if f['grade'] == 'gap')
    counts = {v: sum(1 for c in crits if c['verdict'] == v) for v in ('met', 'met (checked parts)', 'gap', 'waived')}
    counts.update({'gap_findings': gaps, 'check_findings': sum(1 for f in O.items if f['grade'] == 'check'),
                   'criteria': len(crits)})
    status = 'Evidence complete' if gaps == 0 else f'Evidence incomplete: {gaps} gap{"s" if gaps != 1 else ""}'
    return {
        'schema': SCHEMA, 'app': app, 'checked_on': ctx['today'].isoformat(), 'status': status, 'counts': counts,
        'slice': {'path': rel(sl['path'], root), 'version': sl['head'].get('version'), 'status': sl['head'].get('status')},
        'prd': {'path': rel(prd_path, root), 'version': prd['version'], 'sha256': prd['sha256']},
        'stories': {'listed_in': sl['ins'], 'dropped': [{'story': s, 'by': b} for s, b in sorted(dropped.items())],
                    'added': [{'story': s, 'by': b} for s, b in sorted(added.items())], 'counted': stories},
        'builders': {'people': people, 'agents': agents, 'roles': roles, 'role_holders': rmap, 'owner': sl['owner']},
        'waiver': {'criterion': ctx['waiver']['item'], 'people': ctx['waiver']['people'],
                   'recorded': rec_ok, 'detail': rec_detail, 'steps': ctx['waived_steps']},
        'evidence': {'folder': rel(ev, root), 'reports': [rel(f, root) for f in ctx['reports']['files']],
                     'results': len(ctx['reports']['results']), 'readiness': ctx.get('readiness'), 'axe': ctx.get('axe'),
                     'npm_audit': ctx.get('audit'), 'playwright': ctx.get('playwright'), 'measure_tests': ctx['measure_tests'],
                     'trace': ctx.get('trace')},
        'criteria': crits, 'extra': [extra], 'findings': O.items,
        'not_checked': [
            'Whether a UAT step was really walked as written: the record says so; a person at the gate reads it.',
            'Whether the runner named in "Run by" is who they say: names are matched, not verified.',
            'Whether each review-code record still matches the code being released: its head is not compared with the release head.',
            'Whether UAT ran on the code being released: UAT dates are compared only with review-code dates (reviewed_on), not with commits.',
            'Whether the test reports come from the commit being released: their dates and commit are not read.',
        ],
        'owner_line': OWNER_LINE,
    }


# ── the record ──────────────────────────────────────────────────────────────────────────────────────────────────
def cell(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def render_md(res):
    tpl = read_text(TEMPLATE)
    rows = ['| Id | Release criterion (the slice\'s words) | Verdict | Gaps | Not checked by any script |', '|---|---|---|---|---|']
    for c in res['criteria'] + res['extra']:
        nc = '; '.join(c['unchecked']) or '—'
        rows.append(f'| {c["id"]} | “{cell(c["text"])}” | {c["verdict"]} | {c["gaps"]} | {cell(nc)} |')
    fnd = []
    for g in ('gap', 'waived', 'check'):
        for f in res['findings']:
            if f['grade'] == g:
                fnd.append(f'- **{g}** · {f["rule"]} · {", ".join(f["criteria"])} · {cell(f["where"])}: {cell(f["message"])}')
    st, ev = res['stories'], res['evidence']
    evl = [f'- Evidence folder: `{ev["folder"]}` · test reports: {len(ev["reports"])} ({ev["results"]} results)']
    if ev['readiness']:
        r = ev['readiness']
        evl.append(f'- Readiness: {r["done"]} of {r["lines"]} done · {r["planned"]} planned · {r["n/a"]} n/a')
    if ev['axe'] is not None:
        evl.append(f'- axe: {ev["axe"]["violations"]} violations on {ev["axe"]["pages"]} page(s)')
    if ev['npm_audit'] is not None:
        evl.append(f'- npm audit: {ev["npm_audit"]["high"]} high · {ev["npm_audit"]["critical"]} critical')
    if ev['trace']:
        t = ev['trace']
        evl.append(f'- Trace by test name: criteria {t["criteria"]["covered"]} of {t["criteria"]["total"]} · rows {t["rows"]["covered"]} of {t["rows"]["total"]}')
    for m, names in ev['measure_tests'].items():
        evl.append(f'- {m} test: “{cell(names[0])}”')
    b = res['builders']
    story_line = f'{len(st["counted"])} counted ({", ".join(st["counted"])})'
    story_line += (' · dropped: ' + ', '.join(d['story'] + ' by ' + d['by'] for d in st['dropped'])) if st['dropped'] else ' · none dropped'
    if st['added']:
        story_line += ' · added: ' + ', '.join(d['story'] + ' by ' + d['by'] for d in st['added'])
    vals = {
        'app': res['app'], 'checked_on': res['checked_on'], 'status': res['status'],
        'met': res['counts']['met'] + res['counts']['met (checked parts)'], 'gap': res['counts']['gap'],
        'waived': res['counts']['waived'], 'gap_findings': res['counts']['gap_findings'], 'criteria': res['counts']['criteria'],
        'slice': f'`{res["slice"]["path"]}` v{res["slice"]["version"]} (`status: {res["slice"]["status"]}`)',
        'prd': f'`{res["prd"]["path"]}` v{res["prd"]["version"]}', 'stories': story_line,
        'builders': (', '.join(b['people']) or 'no person named') + (f'; agents and sessions: {", ".join(b["agents"])}' if b['agents'] else ''),
        'roles': ', '.join(b['roles']),
        'criteria_table': '\n'.join(rows), 'findings': '\n'.join(fnd) or '- none', 'evidence': '\n'.join(evl),
        'not_checked': '\n'.join(f'- {x}' for x in res['not_checked']), 'owner_line': res['owner_line'],
    }
    return re.sub(r'\{\{(\w+)\}\}', lambda m: str(vals[m.group(1)]), tpl)


def summary_text(res, limit=25):
    c = res['counts']
    L = [f'{res["status"]} · release criteria met {c["met"] + c["met (checked parts)"]} of {c["criteria"]} · gap {c["gap"]}'
         f' · waived {c["waived"]} · rollout (X1) {res["extra"][0]["verdict"]} · stories counted {len(res["stories"]["counted"])}']
    main = [f for f in res['findings'] if f['grade'] != 'check']
    for f in main[:limit]:
        L.append(f'  {f["grade"]:6} {f["rule"]} {",".join(f["criteria"])} · {f["where"]}: {f["message"]}')
    if len(main) > limit:
        L.append(f'  … {len(main) - limit} more gap or waived finding(s) in the record')
    for f in res['findings']:
        if f['grade'] == 'check':
            L.append(f'  check  {f["rule"]} {",".join(f["criteria"])} · {f["where"]}: {f["message"]}')
    L.append(res['owner_line'])
    return '\n'.join(L)


def a_date_arg(s):
    d = a_date(s)
    if d is None:
        raise argparse.ArgumentTypeError(f'"{s}" is not a calendar date (YYYY-MM-DD)')
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--app', required=True)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--evidence')
    ap.add_argument('--today', type=a_date_arg)
    ap.add_argument('--builder', action='append', default=[])
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--no-write', action='store_true')
    a = ap.parse_args(argv)
    try:
        res = run(a.app, a.repo, a.evidence, a.today, a.builder)
    except (CantRead, OSError) as e:
        print(f'!! {e}. No evidence record written.', file=sys.stderr)
        return 2
    if not a.no_write:
        d = os.path.join(os.path.abspath(a.repo), 'docs', a.app, 'release')
        os.makedirs(d, exist_ok=True)
        for name, text in (('G5-evidence.json', json.dumps(res, indent=1, ensure_ascii=False) + '\n'),
                           ('G5-evidence.md', render_md(res))):
            tmp = os.path.join(d, name + '.tmp')
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(text)
            os.replace(tmp, os.path.join(d, name))
    print(json.dumps(res, indent=1, ensure_ascii=False) if a.json else summary_text(res))
    return 0 if res['counts']['gap_findings'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
