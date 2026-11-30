#!/usr/bin/env python3
"""Shared reading helpers for the log-decision tools. Stdlib only, no side effects on import beyond loading
review-doc's check_doc.py by path, so the header parser and the common rules (C01-C05) are exactly the ones the
checker uses. Loaded by path (importlib), so the tools also run under `python3 -I`.

Everything two tools must agree on lives here: what counts as evidence, what counts as a reason, what a legacy file
is, and how one readiness line is judged (`judge_line`), so the rule check (D10) and the G5 gate cannot drift apart."""
import datetime as dt, importlib.util, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder
CHECK_DOC = os.path.normpath(os.path.join(HERE, '..', '..', 'review-doc', 'tools', 'check_doc.py'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cd = load('check_doc', CHECK_DOC)

# ── the contract (mirrored in reference/review_rules.md; change both together) ──────────────────────────────────
KINDS = ('decision', 'tool-choice', 'architecture')
STATUSES = ('draft', 'in-review', 'approved', 'superseded')
DOORS = ('one-way', 'two-way')
REQUIRED = ['Context', 'Options', 'Decision', 'Door and cost to reverse', 'Consequences', 'Requirements served']
KIND_SECTION = {'tool-choice': 'Why this tool', 'architecture': 'Infra readiness'}
WHY_ROWS = ['Job', 'Needs', 'Runner-up', 'Lock-in and exit', 'Cost']
READINESS = {
    'CloudOps': ['hosting', 'region', 'cost-caps', 'keep-alive'],
    'DevOps': ['ci', 'tests', 'preview-deploys', 'release-freeze'],
    'SecOps': ['row-level-security', 'secrets', 'abuse-caps', 'threat-model', 'dependency-scan'],
}
READY_STATUS = ('done', 'planned', 'n/a')
READY_COLS = ['Area', 'Item', 'Plan', 'Status', 'Evidence', 'Owner', 'By']
FILE_RX = re.compile(r'^ADR-(\d{3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$')
ID_RX = re.compile(r'^ADR-\d{3}$')
DATE_RX = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_NUM = r'(?:\d+(?:\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half\s+an?)'
SIZE_RX = re.compile(r'\b' + _NUM + r'\s*(?:(?:-|–|to)\s*' + _NUM + r'\s*)?(?:person-)?'
                     r'(?:minutes?|hours?|days?|weeks?|months?|sprints?)\b|\$\s?\d', re.I)
NONE_CELL = ('', '—', '–', '-', 'none', 'n/a')          # compared in lowercase

# A file named like an ADR but without the header is checked like any ADR, unless its first line says, on purpose:
#   <!-- legacy-adr: <one sentence: why this record stays in its old format> -->
LEGACY_RX = re.compile(r'^<!--\s*legacy-adr:\s*(.*?)\s*-->\s*$')
ADR_NAME_RX = re.compile(r'^adr[-_ ]?\d.*\.md$', re.I)
# Words that carry no reason. "n/a", "None", "not applicable", "not needed for this app" are answers, not reasons.
STOCK_WORDS = frozenset("""n/a na n.a none no not nope nil null nothing skip skipped skipping applicable apply applies
needed need needs required require relevant irrelevant unneeded unnecessary does do don't doesn't is isn't it this that
here the a an for to us we our app project now yet later out of scope tbd todo""".split())
HTML_TAGS = frozenset("""a abbr b br button code dd del details div dl dt em h1 h2 h3 h4 hr i img input ins kbd li main
ol p pre s section small span strong sub summary sup table tbody td th thead tr u ul""".split())
PLACEHOLDER_RX = re.compile(r'<([A-Za-z][^<>\n]*)>')


def strip_md(s):
    """Drop bold/italic stars and code ticks (never underscores: paths use them)."""
    return re.sub(r'[*`]', '', s or '').strip()


def tables(text):
    """Every markdown table in text as (header, rows); cells stripped, separator rows dropped."""
    out, cur = [], []
    for line in (text or '').splitlines() + ['']:
        s = line.strip()
        if s.startswith('|'):
            if re.match(r'^\|[\s:\-|]+\|$', s):
                continue
            cur.append([c.strip() for c in s.strip('|').split('|')])
        elif cur:
            out.append((cur[0], cur[1:]))
            cur = []
    return out


def first_table(text):
    t = tables(text)
    return t[0] if t else ([], [])


def is_adr_file(path):
    return ADR_NAME_RX.match(os.path.basename(path)) is not None


def adr_files(folder):
    """Every file in the folder whose name starts like an ADR, in any letter case, so `adr-004-x.md` is checked
    (and fails D01 for its name) instead of being silently skipped."""
    return sorted(os.path.join(folder, n) for n in os.listdir(folder)
                  if ADR_NAME_RX.match(n) and os.path.isfile(os.path.join(folder, n)))


def parse_date(s):
    """A real calendar date or None. 2026-02-30 matches the pattern and is not a date: never a traceback."""
    s = (s or '').strip()
    if not DATE_RX.match(s):
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def is_reason(s):
    """True when the text is a sentence that says why: at least four words, at least two of them not stock
    ("n/a", "None", "no", "skip", "not applicable to this app" all fail). Whether the reason is a good one is
    review-doc's judgment (J8); this only refuses a token standing in for a reason."""
    words = re.findall(r"[A-Za-z][A-Za-z'/.-]*", strip_md(s))
    real = [w for w in words if w.lower().strip('.') not in STOCK_WORDS]
    return len(words) >= 4 and len(real) >= 2


def _template_placeholders():
    """The `<…>` texts of the template itself, so an exact leftover is always recognized."""
    out = {'who', 'date', 'yyyy-mm-dd', 'nnn', 'nn', 'app', 'app-folder', 'slug', 'option', 'letter', 'name', 'role'}
    try:
        tpl = open(os.path.join(HERE, '..', 'assets', 'adr_template.md'), encoding='utf-8').read()
    except OSError:
        return out
    tpl = re.sub(r'<!--.*?-->', '', tpl, flags=re.S)
    return out | {m.group(1).strip().lower() for m in PLACEHOLDER_RX.finditer(re.sub(r'`[^`\n]*`', '', tpl))}


TEMPLATE_PLACEHOLDERS = _template_placeholders()


def placeholders(raw):
    """(line number, text) for every `<…>` left from the template: in the header, a heading or any section.
    Skipped: HTML comments, fenced code, `code spans`, HTML tags, links in angle brackets."""
    text = re.sub(r'<!--.*?-->', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), raw, flags=re.S)
    out, fence = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if re.match(r'^\s*(```|~~~)', line):
            fence = not fence
            continue
        if fence:
            continue
        line = re.sub(r'`[^`\n]*`', lambda m: ' ' * len(m.group(0)), line)
        for m in PLACEHOLDER_RX.finditer(line):
            inner = re.sub(r'\s+', ' ', m.group(1)).strip()
            first = inner.split(' ')[0].lower()
            if inner.lower() in TEMPLATE_PLACEHOLDERS or (
                    ' ' in inner and '=' not in inner and first not in HTML_TAGS and '://' not in inner):
                out.append((i, '<' + inner + '>'))
    return out


def _parse_text(path, original, text):
    """review-doc's parser reads a path and needs the header at byte 0 with LF line ends. When the file is already
    in that shape (the usual case) it is parsed in place; otherwise the normalized text goes through a temp file,
    removed at once, so the parser stays exactly review-doc's."""
    if text == original:
        return cd.parse(path)
    fd, tmp = tempfile.mkstemp(suffix='.md')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        return cd.parse(tmp)
    finally:
        os.remove(tmp)


def read(path):
    """One document, normalized before parsing: BOM dropped, CRLF and CR turned into LF, leading blank lines
    ignored. `raw` keeps the leading blank lines so `line N` in a finding is line N of the file.
      headless  no front-matter header was found
      marker    the reason in a first-line `<!-- legacy-adr: … -->`, or None
      legacy    headless, and marked legacy with a reason that is a sentence: listed, not rule-checked"""
    original = open(path, encoding='utf-8', errors='replace', newline='').read()
    raw = original.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    lead = len(raw) - len(raw.lstrip('\n'))
    text, marker = raw[lead:], None
    m = LEGACY_RX.match(text.split('\n', 1)[0])
    if m:
        marker = m.group(1)
        text = (text.split('\n', 1) + [''])[1].lstrip('\n')     # the header, if any, starts after the marker
    _, head, body, sections, order = _parse_text(path, original, text)
    headless = re.match(r'^---\n(.*?)\n---\n', text, re.S) is None
    return {'path': path, 'raw': raw, 'head': head, 'body': body, 'sections': sections, 'order': order,
            'headless': headless, 'marker': marker,
            'legacy': headless and marker is not None and is_reason(marker)}


def door(sections):
    m = re.search(r'Door:\s*(\S+)', strip_md(sections.get('Door and cost to reverse', '')))
    return m.group(1).rstrip('.,;').lower() if m else ''


def door_line(sections):
    """The whole `Door:` line, lowercase: a line that names both doors has not chosen one."""
    m = re.search(r'Door:\s*(.*)', strip_md(sections.get('Door and cost to reverse', '')))
    return m.group(1).lower() if m else ''


def cost(sections):
    """The `Cost to reverse:` bullet, joined with its wrapped continuation lines."""
    lines = strip_md(sections.get('Door and cost to reverse', '')).splitlines()
    for i, line in enumerate(lines):
        m = re.match(r'^\s*[-*]?\s*Cost to reverse:\s*(.*)$', line)
        if m:
            parts = [m.group(1).strip()]
            for nxt in lines[i + 1:]:
                if not nxt.strip() or re.match(r'^\s*[-*]\s', nxt) or not nxt.startswith((' ', '\t')):
                    break
                parts.append(nxt.strip())
            return ' '.join(p for p in parts if p)
    return ''


def serves(sections):
    txt = sections.get('Requirements served', '')
    ids = list(dict.fromkeys(re.findall(r'\bREQ-\d{2}\b', txt)))
    lifecycle = re.search(r'^\s*[-*]?\s*Lifecycle:\s*\S', strip_md(txt), re.M) is not None
    return ids, lifecycle


def readiness(sections):
    """Rows of the Infra readiness table as dicts keyed by READY_COLS (missing cells are '')."""
    head, rows = first_table(sections.get('Infra readiness', ''))
    out = []
    for r in rows:
        r = [strip_md(c) for c in r] + [''] * len(READY_COLS)
        out.append(dict(zip(READY_COLS, r[:len(READY_COLS)])))
    return head, out


def evidence_path(cell):
    """The repo-relative path in an Evidence cell, without a #anchor; '' when there is none."""
    s = strip_md(cell)
    m = re.search(r'\]\(([^)]+)\)', s)          # a markdown link
    if m:
        s = m.group(1)
    s = s.split('#')[0].strip()
    return '' if s.lower() in NONE_CELL else s


def repo_root(path):
    return cd.repo_root(path)


def evidence_problem(root, evp, adr_path, must_exist=True):
    """'' when the path can stand as evidence, otherwise what is wrong with it (reads after "its evidence `x` …").
    Evidence is an existing, non-empty regular file inside the repo that is not the ADR itself. With
    must_exist=False (a planned line: where the proof will land) only the place is checked."""
    if not evp:
        return 'is not named'
    if re.match(r'^[a-z][a-z0-9+.-]*://', evp, re.I):
        return 'is a URL, not a file in the repo'
    if os.path.isabs(evp) or evp.startswith('~'):
        return 'is outside the repo'
    rr = os.path.realpath(root)
    full = os.path.realpath(os.path.join(rr, evp))
    try:
        inside = os.path.commonpath([rr, full]) == rr
    except ValueError:
        inside = False
    if not inside:
        return 'is outside the repo'
    if full == os.path.realpath(adr_path):
        return 'is this ADR itself'
    if os.path.isfile(full) and os.path.dirname(full) == os.path.dirname(os.path.realpath(adr_path)):
        return 'is another decision record or the decision index, not proof'
    if os.path.isdir(full):
        return 'is a folder, not a file'
    if not must_exist:
        return ''
    if not os.path.exists(full):
        return 'does not exist'
    if not os.path.isfile(full):
        return 'is not a regular file'
    with open(full, 'rb') as f:
        if not f.read(65536).strip():
            return 'is an empty file'
    return ''


def judge_line(r, root, adr_path):
    """One readiness row (a dict keyed by READY_COLS) judged once, for D10 and for the G5 gate alike.
    gate_ok: a known item that is `done` with real evidence, or `n/a` with a reason that is a sentence."""
    area, item, st = r['Area'], r['Item'], r['Status']
    known_item = area in READINESS and item in READINESS[area]
    known = known_item and st in READY_STATUS
    evp = evidence_path(r['Evidence'])
    problem = evidence_problem(root, evp, adr_path, must_exist=(st != 'planned'))
    plan_ok = bool(r['Plan']) and r['Plan'].lower() not in NONE_CELL
    reason_ok = plan_ok and is_reason(r['Plan'])
    by = parse_date(r['By'])
    gate_ok = known and ((st == 'done' and not problem) or (st == 'n/a' and reason_ok))
    if gate_ok:
        why = ''
    elif not known_item:
        why = 'not a readiness item'
    elif st not in READY_STATUS:
        why = f'status "{st}" is not done, planned or n/a'
    elif st == 'planned':
        why = 'planned, not done'
    elif st == 'n/a':
        why = 'n/a needs a reason in Plan: a sentence, not a token'
    else:
        why = 'evidence ' + problem
    return {'known_item': known_item, 'known': known, 'evidence': evp, 'evidence_problem': problem,
            'plan_ok': plan_ok, 'reason_ok': reason_ok, 'by': by,
            'by_valid': by is not None or not DATE_RX.match(r['By'] or ''), 'gate_ok': gate_ok, 'why': why}


def legacy_fields(raw):
    """Best-effort read of an ADR written before the template (bulleted Status / Door lines, no header)."""
    t = re.search(r'^#\s+(ADR-\d{3})\s*[—–:-]\s*(.+)$', raw, re.M)
    s = re.search(r'\*\*Status:\*\*\s*([^,\n.]+)', raw)
    d = re.search(r'\*\*Door:\*\*\s*(one-way|two-way)', raw, re.I)
    return {'id': t.group(1) if t else '', 'title': t.group(2).strip() if t else '',
            'status': s.group(1).strip().lower() if s else 'not recorded', 'door': d.group(1).lower() if d else 'not recorded'}
