#!/usr/bin/env python3
"""review-doc: the rule pass, the judgment merge and the review record. Deterministic: same artifact in, same
findings out. Python 3 standard library only.

  check_doc.py <target>                         rule pass only  → reviews/<name>.rules.json + .rules.md
  check_doc.py <target> --stub                  print the judgment criteria to answer (for the reviewer)
  check_doc.py <target> --judgments <j.json>    rule pass + the reviewer's judgments (schema- and quote-checked)
                                                → reviews/<name>.review.json + .review.md
  check_doc.py <target> --today YYYY-MM-DD      pin the date (tests)

<target> is a document with a header (`doc_type: brief | prd | adr | wireframes | mvp-slice | rollout`), an ADR
folder, a prototype folder (or its WALKTHROUGH.md), or a program plan (routed by file name: *.yaml / *.yml, because
a YAML plan has no Markdown header).

Brief and PRD rules live here (C01-C05, B01-B04, P01-P13). Every other type's rule pass is its maker skill's own
checker, run as a subprocess; its findings are folded in with their own ids (D, W, PT, S, PR, RO). See REGISTRY.

Grades: Fix = the gate sends it back · Check = worth a look · Note = for information.
Status: a rule-only run says `Rules pass` or `Needs work`, never `Ready`. A judged run says `Ready` only when the
rule pass ran with 0 Fix, the artifact is not empty, and every criterion of the type's rubric has an accepted
judgment (0 missing, 0 rejected). The script never edits what it reviews.
Exit code: 0 Ready or Rules pass, 1 Needs work, 2 the target, its rule checker or the judgments could not be read.
"""
import argparse, datetime as dt, decimal, glob, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, '..', 'reference')
SKILLS = os.path.normpath(os.path.join(HERE, '..', '..'))

# Types whose rules live in this file. (Maker checkers that import this module add their own type here in memory,
# so that check_common's C02 knows their sections. Keep it a plain dict.)
REQUIRED = {
    'brief': ['Problem', 'Who it affects', 'How it works today', 'Evidence', 'Success metric', 'Constraints',
              'Out of scope', 'Assumptions to confirm', 'Risks'],
    'prd': ['Summary', 'Users and jobs', 'Requirements', 'User stories', 'Non-functional requirements',
            'Non-goals', 'Open questions', 'Dependencies'],
}
# Types checked by their maker's own checker. Nothing from those checkers is copied here: the rule pass is a
# subprocess, its JSON report is folded into the finding list.
#   checker  tool path under .claude/skills/        json     how the tool hands over its report: 'stdout' (--json
#   needs    'yaml' = the tool needs PyYAML                  prints it) or 'file' (--json <path> writes it)
#   units    what the artifact must hold at least one of     per_unit  judgments are answered once per unit
REGISTRY = {
    'adr': {'checker': 'log-decision/tools/check_adr.py', 'json': 'stdout', 'needs': None, 'gate': 'G3',
            'units': 'ADRs', 'per_unit': True},
    'wireframes': {'checker': 'draw-wireframes/tools/check_wireframes.py', 'json': 'stdout', 'needs': None,
                   'gate': 'G3', 'units': 'frames', 'per_unit': False},
    'prototype': {'checker': 'build-prototype/tools/check_prototype.py', 'json': 'file', 'needs': None, 'gate': 'G3',
                  'units': 'screens', 'per_unit': False},
    'mvp-slice': {'checker': 'slice-mvp/tools/check_slice.py', 'json': 'file', 'needs': None, 'gate': 'G4',
                  'units': 'stories in', 'per_unit': False},
    'program': {'checker': 'run-program/tools/check_plan.py', 'json': 'file', 'needs': 'yaml', 'gate': 'G4',
                'units': 'milestones', 'per_unit': False},
    'rollout': {'checker': 'run-program/tools/check_rollout.py', 'json': 'file', 'needs': 'yaml', 'gate': 'G5',
                'units': None, 'per_unit': False},
}
HEADER_KEYS = ['doc_type', 'app', 'version', 'status', 'owner']
BLANK_RX = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|\[fill[^\]]*\]|lorem ipsum', re.I)
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
# A judgment quote must be long enough to point at one place in the artifact (2026-11-29: a one-character quote
# was accepted, and "a" is found in every document).
MIN_QUOTE_CHARS = 12
MIN_QUOTE_WORDS = 2
SAME_QUOTE_NOTE = 3          # this many passes resting on one quote is worth telling the person at the gate
# PRD table rows: two letters + two digits (sdlc/ids.md). These two-letter prefixes are other id families.
ADR_NAME = re.compile(r'^adr[-_ ]?\d.*\.md$', re.I)      # the file names log-decision's checker picks up, any letter case
ROW_ID = re.compile(r'\b([A-Z]{2})-(\d{2})\b')
ROW_RANGE = re.compile(r'\b([A-Z]{1,2})-(\d{2})\s*(?:to|through|–|—|-)\s*([A-Z]{1,2})-(\d{2})\b')
NOT_ROW_PREFIX = {'ST', 'AC', 'WS', 'MS', 'CR'}
MAX_CRITERIA = 7


def die(msg, code=2):
    print(f'!! {msg}', file=sys.stderr)
    sys.exit(code)


def as_date(s):
    """A real calendar date, or None (2026-02-30 is not one)."""
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


# ── reading ──────────────────────────────────────────────────────────────────
def parse(path):
    return parse_text(open(path, encoding='utf-8').read())


def parse_text(raw):
    m = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    head, body = {}, raw
    if m:
        body = raw[m.end():]
        key = None
        for line in m.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            item = re.match(r'^\s+-\s+(.*)$', line)
            if item and key:
                head.setdefault(key, [])
                if isinstance(head[key], list):
                    head[key].append(item.group(1).split('  #')[0].strip())
                continue
            kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
            if kv:
                key, val = kv.group(1), kv.group(2).split('  #')[0].strip()
                head[key] = val if val else []
    sections, order, cur = {}, [], None
    for line in body.splitlines():
        h = re.match(r'^##\s+(.*?)\s*$', line)
        if h and not line.startswith('###'):
            cur = h.group(1)
            order.append(cur)
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    sections = {k: '\n'.join(v).strip() for k, v in sections.items()}
    return raw, head, body, sections, order


def line_of(raw, needle):
    i = raw.find(needle)
    return raw.count('\n', 0, i) + 1 if i >= 0 else None


def table_rows(text):
    rows = []
    for line in text.splitlines():
        if line.strip().startswith('|') and not re.match(r'^\s*\|[\s:\-|]+\|\s*$', line):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            rows.append(cells)
    return rows[1:] if rows else []   # drop the header row


# ── findings ─────────────────────────────────────────────────────────────────
class Findings:
    def __init__(self):
        self.items = []

    def add(self, rule, grade, where, message, fix=None, quote=None):
        fid = hashlib.sha1(f'{rule}|{where}|{message}'.encode()).hexdigest()[:8]
        self.items.append({'id': fid, 'rule': rule, 'grade': grade, 'where': where, 'message': message,
                           'suggested': fix, 'quote': quote, 'source': 'rule'})


def check_common(raw, head, body, sections, order, kind, today, F, path):
    for k in HEADER_KEYS:
        if k not in head or head[k] in ('', []):
            F.add('C01', 'Fix', 'header', f'Header field `{k}` is missing.', f'Add `{k}:` to the header (see sdlc/ids.md).')
    for name in REQUIRED.get(kind, []):
        if name not in sections:
            F.add('C02', 'Fix', name, f'Section "## {name}" is missing.', f'Add a "## {name}" section.')
        elif not re.sub(r'<!--.*?-->', '', sections[name], flags=re.S).strip():
            F.add('C02', 'Fix', name, f'Section "## {name}" is empty.', 'Fill it, or write `None` and say why.')
    for i, line in enumerate(raw.splitlines(), 1):
        if line.startswith('#') or line.strip().startswith('<!--'):
            continue
        for m in BLANK_RX.finditer(line):
            F.add('C03', 'Fix', f'line {i}', f'"{m.group(0)}" counts as blank.',
                  'Answer it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
    for i, line in enumerate(raw.splitlines(), 1):
        unfinished = False
        for lm in CONFIRM_LOOSE.finditer(line):
            m = CONFIRM_RX.match(line, lm.start())
            if not m:
                # The placeholder is written in lower case. A capitalized "Confirm — sends the request" with no
                # `<who>, by <date>` after it is ordinary text (a button label), not an unfinished placeholder.
                if line[lm.start()] == 'c' and not unfinished:
                    unfinished = True
                    F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder is missing its owner or date.',
                          'Write it as `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
                continue
            who, date = m.group('who').strip(), m.group('date')
            if not who or who.lower() in ('who', '<who>', 'someone', 'tbd'):
                F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder has no named owner.',
                      'Name the person who will confirm it.', quote=line.strip()[:160])
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{date}" is not a date.',
                      'Use YYYY-MM-DD.', quote=line.strip()[:160])
            elif as_date(date) is None:
                F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{date}" is not a day in the calendar.',
                      'Use a real date, YYYY-MM-DD.', quote=line.strip()[:160])
            elif as_date(date) < today:
                F.add('C04', 'Check', f'line {i}', f'The confirm-by date {date} has passed.',
                      'Get the answer, or move the date and say why.', quote=line.strip()[:160])
    srcs = head.get('sources', [])
    if isinstance(srcs, str):
        srcs = [srcs] if srcs else []
    if not srcs:
        F.add('C05', 'Check', 'header', 'No sources listed.', 'List every source the content relies on under `sources:`.')
    root = repo_root(path)
    for s in srcs:
        if not re.match(r'^https?://', s) and not os.path.exists(os.path.join(root, s)):
            F.add('C05', 'Fix', 'header', f'Source `{s}` does not exist in the repo.', 'Fix the path or remove it.')
    return srcs


def repo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while d != '/' and not os.path.isdir(os.path.join(d, 'sdlc')):
        d = os.path.dirname(d)
    return d if d != '/' else os.path.dirname(os.path.abspath(path))


def check_brief(raw, sections, F):
    prob = sections.get('Problem', '') + '\n' + sections.get('Evidence', '')
    if prob.strip() and not re.search(r'\d', prob) and not CONFIRM_RX.search(prob):
        F.add('B01', 'Check', 'Evidence', 'The problem has no number behind it.',
              'Add one measured fact (how many, how long, how often), or a `confirm —` placeholder for it.')
    rows = [r for r in table_rows(sections.get('Success metric', '')) if r and re.match(r'M-\d{2}$', r[0])]
    if not rows:
        F.add('B02', 'Fix', 'Success metric', 'No metric row with an `M-nn` id.',
              'One row: | M-01 | metric | baseline | target | by date |')
    for r in rows:
        if len(r) < 5 or any(not c for c in r[:5]):
            F.add('B02', 'Fix', r[0], f'{r[0]} needs a metric, a baseline, a target and a by-date.',
                  'Fill all five columns; an unknown baseline is a `confirm —` placeholder.')
        elif not re.search(r'\d{4}-\d{2}-\d{2}', r[4]) and not CONFIRM_RX.search(r[4]):
            F.add('B02', 'Fix', r[0], f'{r[0]} "by" is not a date.', 'Use YYYY-MM-DD.')
    if len(rows) > 3:
        F.add('B02', 'Check', 'Success metric', f'{len(rows)} metrics. A brief leads with one.', 'Keep one primary metric; move the rest to the PRD.')
    arows = [r for r in table_rows(sections.get('Assumptions to confirm', '')) if r and r[0]]
    for r in arows:
        if not re.match(r'A-\d{2}$', r[0]):
            F.add('B03', 'Fix', 'Assumptions to confirm', f'Assumption id "{r[0]}" is not `A-nn`.', 'Number assumptions A-01, A-02…')
        if len(r) < 4 or not r[2] or not re.search(r'\d{4}-\d{2}-\d{2}', r[3]):
            F.add('B03', 'Fix', r[0], f'{r[0]} needs an owner and a confirm-by date.', 'Fill Owner and Confirm by (YYYY-MM-DD).')
    who = sections.get('Who it affects', '')
    if who and not re.search(r'^\s*[-*|]', who, re.M):
        F.add('B04', 'Check', 'Who it affects', 'Users are not listed one per line.', 'List each role on its own line or row.')


# ── PRD: cited ids, story size, inline numbers (rules P09-P12, owner-approved 2026-11-28, G2 "owed" item 4) ────
def _cell(s):
    return re.sub(r'[*`]', '', s or '').strip()


def all_table_cells(body):
    """Every table row in the document as a list of cells (header and separator rows included as they come)."""
    return [[c.strip() for c in line.strip().strip('|').split('|')]
            for line in body.splitlines() if line.strip().startswith('|')]


def row_ids(body):
    """Ids of table rows anywhere in the document: a first cell that is exactly `XX-nn` (RF-05, PM-17, NL-16)."""
    out = set()
    for cells in all_table_cells(body):
        m = ROW_ID.fullmatch(_cell(cells[0])) if cells else None
        if m and m.group(1) not in NOT_ROW_PREFIX:
            out.add(m.group(0))
    return out


def question_ids(sections):
    """`Q-nn` ids that are rows of a table under "## Open questions"."""
    return {_cell(c[0]) for c in all_table_cells(sections.get('Open questions', ''))
            if c and re.fullmatch(r'Q-\d{2}', _cell(c[0]))}


def limits_table(body):
    """{row id: value cell} of the table under a "Numbers and limits" heading or bold label; {} when there is none."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if re.sub(r'[#*_:\s]+', ' ', line).strip().lower() != 'numbers and limits':
            continue
        tbl = []
        for nxt in lines[i + 1:]:
            s = nxt.strip()
            if s.startswith('|'):
                if not re.match(r'^\|[\s:\-|]+\|$', s):
                    tbl.append([c.strip() for c in s.strip('|').split('|')])
            elif tbl or s.startswith('#') or re.fullmatch(r'\*\*[^*]+\*\*', s):
                break
        if not tbl:
            return {}
        head = [_cell(c).lower() for c in tbl[0]]
        vi = head.index('value') if 'value' in head else 2
        return {_cell(r[0]): r[vi] for r in tbl[1:] if len(r) > vi and ROW_ID.fullmatch(_cell(r[0]))}
    return {}


def numbers(text):
    """The numbers written in digits in a piece of text, as (Decimal, as written). Ids, dates and `confirm —`
    placeholders are not numbers; neither is a digit glued to a letter (room 4A, 390x844)."""
    t = CONFIRM_RX.sub(' ', text or '')
    t = re.sub(r'\b\d{4}-\d{2}-\d{2}\b', ' ', t)
    t = re.sub(r'\b[A-Z]{1,3}-\d{2,3}(?:\.\d+)?\b', ' ', t)
    out = []
    for m in re.finditer(r'(?<![\w.,])\d+(?:,\d{3})*(?:\.\d+)?(?!\w)', t):
        try:
            out.append((decimal.Decimal(m.group(0).replace(',', '')), m.group(0)))
        except decimal.InvalidOperation:
            pass
    return out


def criteria_of(block):
    """[(AC id, text)] of one story block: a line that carries an AC id starts a criterion (the first id on the line
    is the criterion's own), and indented lines after it continue it."""
    out, cur = [], None
    for line in block.splitlines()[1:]:
        m = re.search(r'(AC-\d{2}\.\d+)\**\s*(.*)', line)
        if m:
            cur = [m.group(1), m.group(2)]
            out.append(cur)
        elif cur is not None and line.startswith((' ', '\t')) and line.strip():
            cur[1] += ' ' + line.strip()
        else:
            cur = None
    return [(a, t) for a, t in out]


CLAUSE_EDGE = re.compile(r'\*\*(?:Given|When|Then|And)\*\*|\b(?:Given|When|Then)\b|[,;:]\s|\.\s|\b[A-Z]{2}-\d{2}\b')


def check_citations(ac, text, rows, limits, F):
    """P09: every row id the criterion cites exists, and a cited range exists end to end.
    P11: a number written with a citation of a "Numbers and limits" row equals that row."""
    prefixes = {r[:2] for r in rows}
    done, in_range = set(), []

    def missing(rid):
        if rid in rows or rid in done:
            return
        done.add(rid)
        if rid[:2] in prefixes:
            F.add('P09', 'Fix', ac, f'{ac} cites {rid}, which is not a row of any table in the document.',
                  'Cite a row that exists, or add the row to its table.', quote=text.strip()[:160])
        else:
            F.add('P09', 'Check', ac, f'{ac} cites {rid}, and no table in the document has `{rid[:2]}-nn` rows.',
                  'If it is a table row, add the table (first column `Id`); if it is not an id, reword it.',
                  quote=text.strip()[:160])

    for m in ROW_RANGE.finditer(text):
        p1, n1, p2, n2 = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        if len(p1) != 2 or p1 in NOT_ROW_PREFIX:
            continue
        in_range.append(m.span())
        if p1 != p2 or n1 > n2:
            F.add('P09', 'Fix', ac, f'{ac} cites the range "{m.group(0)}", which does not run from a lower to a higher row of one table.',
                  'Write the range as `XX-01 to XX-12`, both ends in the same table.', quote=text.strip()[:160])
            continue
        if p1 not in prefixes:
            missing(f'{p1}-{n1:02d}')
            continue
        gone = [f'{p1}-{n:02d}' for n in range(n1, n2 + 1) if f'{p1}-{n:02d}' not in rows]
        if gone:
            done.update(gone)
            F.add('P09', 'Fix', ac, f'{ac} cites the range {p1}-{n1:02d} to {p1}-{n2:02d}; {", ".join(gone)} '
                  + ('does' if len(gone) == 1 else 'do') + ' not exist.',
                  'Cite only rows that exist (list them, or shorten the range), or add the missing rows.',
                  quote=text.strip()[:160])
    cited = []
    for m in ROW_ID.finditer(text):
        if m.group(1) in NOT_ROW_PREFIX:
            continue
        if not any(a <= m.start() < b for a, b in in_range):
            missing(m.group(0))
            cited.append(m)
    everywhere = {n for n, _ in numbers(text)}
    for m in cited:
        rid = m.group(0)
        want = numbers(limits.get(rid, ''))
        if not want:
            continue                       # not a limits row, or its value is still an open `confirm —`
        wset = {n for n, _ in want}
        near = numbers(CLAUSE_EDGE.split(text[:m.start()])[-1])
        value = _cell(limits[rid])
        if near:
            if not ({n for n, _ in near} & wset):
                F.add('P11', 'Fix', ac, f'{ac} writes {", ".join(s for _, s in near)} with its citation of {rid}, '
                      f'whose value in "Numbers and limits" is "{value}".',
                      'Make the two agree. The "Numbers and limits" table is the one that is right.',
                      quote=text.strip()[:160])
        elif everywhere and not wset <= everywhere:
            F.add('P11', 'Check', ac, f'{ac} cites {rid} ("{value}") and writes other numbers, but not '
                  f'{", ".join(s for n, s in want if n not in everywhere)}.',
                  'If the criterion repeats the limit, repeat it exactly; if its numbers are other quantities, no change.',
                  quote=text.strip()[:160])


def check_questions(raw, sections, F):
    """P12: every `Q-nn` cited anywhere in the PRD is a row under "## Open questions"."""
    known, first, story = question_ids(sections), {}, None
    for i, line in enumerate(raw.splitlines(), 1):
        h = re.match(r'^(#{2,3})\s+(.*)$', line)
        if h:
            sm = re.match(r'(ST-\d{2})\b', h.group(2)) if h.group(1) == '###' else None
            story = sm.group(1) if sm else None
        text = line
        if line.strip().startswith('|'):
            cells = line.strip().strip('|').split('|')
            if re.fullmatch(r'Q-\d{2}', _cell(cells[0])):
                text = '|'.join(cells[1:])               # the row's own id is a definition, not a citation
        ids = []
        for m in ROW_RANGE.finditer(text):
            if m.group(1) == 'Q' and m.group(3) == 'Q' and int(m.group(2)) <= int(m.group(4)):
                ids += [f'Q-{n:02d}' for n in range(int(m.group(2)), int(m.group(4)) + 1)]
        ids += re.findall(r'\bQ-\d{2}\b', text)
        for q in ids:
            first.setdefault(q, story or f'line {i}')
    for q in sorted(first):
        if q not in known:
            F.add('P12', 'Fix', first[q], f'{q} is cited ({first[q]}) but is not a row under "Open questions".',
                  'Cite an open question that exists, or add the row with its owner and answer-by date.')


def _shared_prd():
    """The one PRD reader in .claude/skills/_shared/prd.py, loaded by path (this tool runs under python3 -I)."""
    key = '_shared_prd'
    if key not in sys.modules:
        import importlib.util
        sys.dont_write_bytecode = True           # never leave a __pycache__ in _shared
        here = os.path.dirname(os.path.abspath(__file__))
        spec = importlib.util.spec_from_file_location(key, os.path.join(here, '..', '..', '_shared', 'prd.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


def check_shared_reader(path, F):
    """P13: the shared reader (_shared/prd.py) reads the PRD whole. The build tools (prd_json, story_pack, the
    wireframe, prototype and slice checkers) read it through that reader, so a PRD it refuses must not pass G2."""
    try:
        _shared_prd().parse_prd(path, strict=True)
    except _shared_prd().PrdError as e:
        for p in e.problems:
            where = f"line {p['line']}" if p.get('line') else p.get('where') or 'file'
            F.add('P13', 'Fix', where, f"The shared PRD reader can't read this: {p['message']} [{p['code']}]",
                  'Fix the line so `python3 -I .claude/skills/_shared/prd.py <prd>` exits 0.')


def check_prd(raw, head, sections, F, path):
    reqs = {}
    for r in table_rows(sections.get('Requirements', '')):
        if not r or not r[0]:
            continue
        rid = r[0]
        if not re.match(r'REQ-\d{2}$', rid):
            F.add('P01', 'Fix', 'Requirements', f'Requirement id "{rid}" is not `REQ-nn`.', 'Use REQ-01, REQ-02…')
            continue
        if rid in reqs:
            F.add('P01', 'Fix', rid, f'{rid} is used twice.', 'Give each requirement its own id; never reuse one.')
        reqs[rid] = r
        prio = r[2] if len(r) > 2 else ''
        if prio not in ('Must', 'Should', 'Could'):
            F.add('P05', 'Fix', rid, f'{rid} priority "{prio}" is not Must, Should or Could.', 'Set the priority.')
        if len(r) < 4 or not r[3]:
            F.add('P05', 'Check', rid, f'{rid} does not trace to the brief.', 'Name the brief item it serves (M-01, a pain point, a constraint).')
    stories_txt = sections.get('User stories', '')
    blocks = re.split(r'(?m)^###\s+', stories_txt)[1:]
    sids, covered, per_story = set(), {}, []
    for b in blocks:
        head_line = b.splitlines()[0]
        sm = re.match(r'(ST-\d{2})\b', head_line)
        if not sm:
            F.add('P01', 'Fix', head_line[:40], f'Story heading "{head_line[:40]}" has no `ST-nn` id.', 'Start the heading with ST-nn.')
            continue
        sid = sm.group(1)
        if sid in sids:
            F.add('P01', 'Fix', sid, f'{sid} is used twice.', 'Give each story its own id.')
        sids.add(sid)
        rm = re.findall(r'Requirement[s]?:\s*([^\n]+)', b)
        cited = re.findall(r'REQ-\d{2}', ' '.join(rm))
        if not cited:
            F.add('P02', 'Fix', sid, f'{sid} names no requirement.', 'Add a line `Requirement: REQ-nn`.')
        for c in cited:
            if c not in reqs:
                F.add('P02', 'Fix', sid, f'{sid} cites {c}, which does not exist.', 'Cite an existing requirement or add it.')
            covered.setdefault(c, []).append(sid)
        acs = re.findall(r'(AC-(\d{2})\.(\d+))\**\s*(.*)', b)
        if not acs:
            F.add('P04', 'Fix', sid, f'{sid} has no acceptance criteria.', 'Add at least one `AC-nn.m` written as Given … When … Then ….')
        seen_ac, crits = set(), criteria_of(b)
        for k, (full, snum, _, text) in enumerate(acs):
            if k < len(crits) and crits[k][0] == full:
                text = crits[k][1]          # the whole criterion, when it wraps onto indented lines
            if f'ST-{snum}' != sid:
                F.add('P01', 'Fix', full, f'{full} sits under {sid}; its number must match the story.', f'Renumber it AC-{sid[3:]}.x.')
            if full in seen_ac:
                F.add('P01', 'Fix', full, f'{full} is used twice.', 'Number criteria .1, .2, .3…')
            seen_ac.add(full)
            if not (re.search(r'\bGiven\b', text) and re.search(r'\bWhen\b', text) and re.search(r'\bThen\b', text)):
                F.add('P04', 'Fix', full, f'{full} is not written as Given … When … Then ….',
                      'Rewrite: Given <state>, When <action>, Then <observable result>.', quote=text.strip()[:160])
        per_story.append((sid, len(seen_ac), crits))
    uncovered = sorted(r for r in reqs if r not in covered)
    for r in uncovered:
        F.add('P03', 'Fix', r, f'{r} has no story.', 'Write a story for it, or move it to Non-goals.')
    ng = sections.get('Non-goals', '')
    if ng and len(re.findall(r'^\s*[-*]', ng, re.M)) < 2:
        F.add('P06', 'Check', 'Non-goals', 'Fewer than two non-goals.', 'Say what this release deliberately will not do.')
    nfr = sections.get('Non-functional requirements', '').lower()
    for word, rule in (('accessib', 'accessibility'), ('privacy', 'privacy'), ('security', 'security')):
        if nfr and word not in nfr:
            F.add('P07', 'Check', 'Non-functional requirements', f'No {rule} requirement.', f'State the {rule} requirement, even if it is short.')
    brief = head.get('brief')
    if not brief:
        F.add('P08', 'Fix', 'header', 'The header does not name the brief this PRD builds on.', 'Add `brief: docs/<app>/00-brief.md`.')
    else:
        bp = os.path.join(repo_root(path), brief)
        if not os.path.exists(bp):
            F.add('P08', 'Fix', 'header', f'Brief `{brief}` not found.', 'Fix the path.')
        else:
            _, bh, *_ = parse(bp)
            if bh.get('status') != 'approved':
                F.add('P08', 'Fix', 'header', 'The brief is not approved (gate G1 not passed).', 'Pass G1 before the PRD goes to G2.')
    # P09-P12, after the older rules so their findings keep their place and their ids
    rows, limits = row_ids(raw), limits_table(raw)
    over = []
    for sid, n, crits in per_story:
        for ac, text in crits:
            check_citations(ac, text, rows, limits, F)
        if n > MAX_CRITERIA:
            over.append(sid)
            F.add('P10', 'Check', sid, f'{sid} has {n} acceptance criteria; a story reads in one pass with at most {MAX_CRITERIA}.',
                  'Split the story, or move the cases of one rule into a rules table and cite its rows.')
    check_questions(raw, sections, F)
    check_shared_reader(path, F)
    if not reqs:
        F.add('R01', 'Fix', 'Requirements', 'Nothing to review: the PRD has 0 requirements with a `REQ-nn` id.',
              'Add the requirements table: | Id | Requirement | Priority | Traces to |')
    if not sids:
        F.add('R01', 'Fix', 'User stories', 'Nothing to review: the PRD has 0 stories with an `ST-nn` heading.',
              'Write each story under a `### ST-nn — Title` heading.')
    return {'requirements': len(reqs), 'stories': len(sids), 'covered': len(reqs) - len(uncovered),
            'criteria': sum(n for _, n, _ in per_story), 'stories_over_limit': over}


# ── the artifact: which text a quote may come from, and what it must hold ────
def read_text(path):
    try:
        return open(path, encoding='utf-8').read()
    except (OSError, UnicodeDecodeError):
        return ''


INLINE_TAGS = r'(?:a|abbr|b|code|em|i|kbd|mark|small|span|strong|sub|sup|u)'


def visible_text(src):
    """What a person reads on an HTML or SVG page, in two spellings (a tag break as a space; inline tags as nothing),
    so "Booked by Dana Example." is found whether or not the name sits in a <strong>."""
    src = re.sub(r'(?is)<(script|style)\b.*?</\1\s*>', ' ', src)
    src = re.sub(r'(?s)<!--.*?-->', ' ', src)
    spaced = html.unescape(re.sub(r'<[^>]+>', ' ', src))
    tight = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(rf'(?i)</?{INLINE_TAGS}\b[^>]*>', '', src)))
    return [spaced, tight]


def file_texts(path, label):
    """[(label, text)] a quote from this file may match: the source as written, plus the visible text of a page."""
    raw = read_text(path)
    out = [(label, raw)]
    if path.lower().endswith(('.html', '.htm', '.svg')):
        out += [(label, t) for t in visible_text(raw)]
    return out


def adr_head(path):
    """The header of one ADR, read the way log-decision reads it: BOM dropped, CRLF as LF, leading blank lines and a
    first-line legacy marker skipped."""
    raw = open(path, encoding='utf-8', errors='replace', newline='').read()
    raw = raw.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n').lstrip('\n')
    if re.match(r'<!--\s*legacy-adr:', raw):
        raw = (raw.split('\n', 1) + [''])[1].lstrip('\n')
    return parse_text(raw)[1]


def artifact(kind, target, root, rep=None):
    """What is under review: the header, the files whose text a judgment may quote, the units the artifact must
    hold at least one of, and where the review record goes. `target` comes from resolve(); `rep` is the rule
    checker's report, which says which ADR files it checked."""
    rel = lambda p: os.path.relpath(p, root)
    a = {'head': {}, 'texts': [], 'units': None, 'unit_texts': None}
    if kind == 'adr':
        single = os.path.isfile(target)
        folder = os.path.dirname(os.path.abspath(target)) if single else os.path.abspath(target)
        files = [os.path.abspath(target)] if single else sorted(
            os.path.join(folder, n) for n in os.listdir(folder) if ADR_NAME.match(n) and os.path.isfile(os.path.join(folder, n)))
        # A unit is an ADR the rule checker checked. A file it lists as legacy on purpose is not under review; a
        # file with no header is (the checker fails it, and it still has to be judged once it is fixed).
        checked = rep.get('checked') if isinstance(rep, dict) and isinstance(rep.get('checked'), list) else None
        if checked is not None:
            files = [p for p in files if os.path.basename(p) in checked]
        else:
            files = [p for p in files if not re.match(r'\ufeff?\s*<!--\s*legacy-adr:', read_text(p))]
        stems = [os.path.splitext(os.path.basename(p))[0] for p in files]
        short = [m.group(0).upper().replace('_', '-').replace(' ', '-') if m else st
                 for st, m in ((st, re.match(r'(?i)adr[-_ ]?\d+', st)) for st in stems)]
        a['units'], a['unit_texts'] = [], {}
        for p, st, uid in zip(files, stems, short):
            uid = uid if short.count(uid) == 1 else st          # two files that claim one id are two units
            a['units'].append(uid)
            a['unit_texts'][uid] = file_texts(p, rel(p))
            a['texts'] += file_texts(p, rel(p))
            if single:
                a['head'] = adr_head(p)
        a['outdir'] = os.path.join(os.path.dirname(folder), 'reviews')
        a['base'] = os.path.splitext(os.path.basename(target))[0] if single else os.path.basename(folder)
    elif kind == 'prototype':
        folder = os.path.abspath(target)
        walk = os.path.join(folder, 'WALKTHROUGH.md')
        if os.path.isfile(walk):
            _, a['head'], *_ = parse(walk)
            a['texts'] += file_texts(walk, rel(walk))
        screens = []
        for d, _, names in sorted(os.walk(folder)):
            for n in sorted(names):
                if n.lower().endswith(('.html', '.htm')):
                    p = os.path.join(d, n)
                    a['texts'] += file_texts(p, rel(p))
                    for tag in re.findall(r'<[a-zA-Z][^>]*\bclass\s*=\s*["\'][^"\']*(?<![\w-])screen(?![\w-])[^"\']*["\'][^>]*>', read_text(p)):
                        im = re.search(r'\bid\s*=\s*["\']([^"\']+)["\']', tag)
                        screens.append(im.group(1) if im else f'{n}#{len(screens) + 1}')
        a['units'] = screens
        a['outdir'], a['base'] = os.path.join(os.path.dirname(folder), 'reviews'), os.path.basename(folder)
    else:
        path = os.path.abspath(target)
        a['outdir'] = os.path.join(os.path.dirname(path), 'reviews')
        a['base'] = os.path.splitext(os.path.basename(path))[0]
        a['texts'] += file_texts(path, rel(path))
        if kind == 'program':
            a['units'] = sorted({x or y for x, y in re.findall(      # where a milestone is defined, not where it is cited
                r'''(?m)\bid:\s*["']?(MS-\d{2})\b|^\s*["']?(MS-\d{2})["']?\s*:''', read_text(path))})
        else:
            raw, a['head'], _, sections, _ = parse(path)
        if kind == 'wireframes':
            fdir = a['head'].get('frames') if isinstance(a['head'].get('frames'), str) else ''
            fdir_p = os.path.join(root, fdir) if fdir else ''
            frames = sorted(p for p in glob.glob(os.path.join(fdir_p, '*')) if p.lower().endswith(('.html', '.svg'))) \
                if fdir_p and os.path.isdir(fdir_p) else []
            for p in frames:
                a['texts'] += file_texts(p, rel(p))
            a['units'] = [os.path.basename(p) for p in frames]
        elif kind == 'mvp-slice':
            a['units'] = [_cell(r[0]) for r in table_rows(sections.get('Stories in', ''))
                          if r and re.fullmatch(r'ST-\d{2}', _cell(r[0]))]
    a['files'] = list(dict.fromkeys(label for label, _ in a['texts']))
    return a


ONE = {'ADRs': 'ADR', 'frames': 'frame', 'screens': 'screen', 'stories in': 'story in', 'milestones': 'milestone'}
NOTHING = {
    'adr': ('there is no ADR with a `doc_type: adr` header (0 ADRs).',
            'Write the ADR from log-decision/assets/adr_template.md. A record written before the template is listed, not reviewed.'),
    'wireframes': ('the frames folder named in the header holds 0 frames.', 'Draw one frame per story, then run the review again.'),
    'prototype': ('the prototype has 0 screens (no element with class "screen" in its pages).', 'Build the screens, then run the review again.'),
    'mvp-slice': ('"Stories in" lists 0 stories.', 'An MVP with no story in it cannot be reviewed; list the stories that are in.'),
    'program': ('the plan has 0 milestones (no `MS-nn` id).', 'Add the milestones, each with one owner and a date or an open question.'),
}


# ── the rule pass of a registered type: the maker's own checker, as a subprocess ─────────────────────────────
def python_for(needs):
    if needs != 'yaml':
        return [sys.executable]
    if subprocess.run([sys.executable, '-c', 'import yaml'], capture_output=True).returncode == 0:
        return [sys.executable]
    uv = shutil.which('uv')
    if uv:
        return [uv, 'run', '--quiet', '--with', 'pyyaml', 'python3']
    die('this rule checker needs PyYAML and neither PyYAML nor uv is available; run as: '
        'uv run --with pyyaml python3 .claude/skills/review-doc/tools/check_doc.py <plan.yaml>')


def rule_pass(kind, target, today_arg):
    """Run the type's checker and return (report, record). Exits 2 if it did not produce a report: no rule pass,
    no verdict."""
    spec = REGISTRY[kind]
    tool = os.path.join(SKILLS, spec['checker'])
    if not os.path.isfile(tool):
        die(f'the rule checker for doc type "{kind}" is missing: {tool}')
    # -I: no sibling or user imports leak in; -B: no __pycache__ is left in the maker's folder
    cmd = python_for(spec['needs']) + ['-I', '-B', tool, target] + (['--today', today_arg] if today_arg else [])
    tmp = None
    if spec['json'] == 'stdout':
        cmd.append('--json')
    else:
        fd, tmp = tempfile.mkstemp(suffix='.json', prefix='review-doc-')
        os.close(fd)
        os.unlink(tmp)                     # the checker writes it; a file that never appears means it did not finish
        cmd += ['--json', tmp]
    p = subprocess.run(cmd, capture_output=True, text=True)
    text = p.stdout
    if tmp:
        text = read_text(tmp) if os.path.exists(tmp) else ''
        for leftover in (tmp, tmp + '.tmp'):
            if os.path.exists(leftover):
                os.unlink(leftover)
    err = (p.stderr or '').strip().splitlines()
    if p.returncode == 2:
        die(f'{spec["checker"]} could not read the {kind}: ' + (err[-1] if err else 'exit 2'))
    try:
        rep = json.loads(text)
        assert isinstance(rep, dict) and isinstance(rep.get('findings'), list)
    except Exception:
        die(f'{spec["checker"]} gave no report (exit {p.returncode}' + (f': {err[-1]}' if err else '')
            + '). The rule pass did not run, so there is no verdict.')
    if p.returncode not in (0, 1):
        die(f'{spec["checker"]} ended with exit {p.returncode}; its report is not used.')
    return rep, {'checker': spec['checker'], 'exit': p.returncode, 'schema': rep.get('schema'), 'status': rep.get('status')}


def fold(rep, record, F):
    """The maker's findings join the review's list under their own rule ids."""
    for f in rep['findings']:
        rule, grade = str(f.get('rule')), f.get('grade')
        if grade not in ('Fix', 'Check', 'Note'):
            grade = 'Fix'                 # an unknown grade is never read as harmless
        where, msg = str(f.get('where') or ''), str(f.get('message') or '')
        F.items.append({'id': f.get('id') or hashlib.sha1(f'{rule}|{where}|{msg}'.encode()).hexdigest()[:8],
                        'rule': rule, 'grade': grade, 'where': where, 'message': msg,
                        'suggested': f.get('suggested') or None, 'quote': f.get('quote'), 'source': 'rule'})
    if record['exit'] == 1 and not any(f['grade'] == 'Fix' for f in F.items):
        F.add('R02', 'Fix', record['checker'], 'The rule checker ended with "Needs work" (exit 1) but reported no Fix finding.',
              'Run the checker by hand and read its output; its result cannot be folded in as it stands.')


def summary(kind, rep, art):
    """One short line of counts for the status line: units first, then the maker's own coverage numbers."""
    cov = rep.get('coverage') if isinstance(rep.get('coverage'), dict) else {}
    has = lambda *ks: all(k in cov for k in ks)
    parts = []
    if art['units'] is not None:
        n, plural = len(art['units']), REGISTRY[kind]['units']
        parts.append(f'{n} {ONE.get(plural, plural) if n == 1 else plural}')
    if kind == 'adr' and rep.get('legacy'):
        parts.append(f'legacy {len(rep["legacy"])}')
    if kind == 'wireframes' and has('covered', 'stories', 'shown', 'acs'):
        parts.append(f'stories with a frame {cov["covered"]} of {cov["stories"]} · AC shown {cov["shown"]} of {cov["acs"]}')
    if kind == 'prototype' and has('covered', 'stories'):
        parts.append(f'stories with a screen {cov["covered"]} of {cov["stories"]}')
    if kind == 'mvp-slice' and has('must_in', 'must', 'uat_covered', 'acs_in'):
        parts.append(f'Must in {cov["must_in"]} of {cov["must"]} · UAT {cov["uat_covered"]} of {cov["acs_in"]}')
    return ' · '.join(parts)


# ── judgments (the model's layer) ───────────────────────────────────────────
def criteria(kind):
    p = os.path.join(REF, f'rubric_{kind}.md')
    if not os.path.exists(p):
        return []
    return re.findall(r'^###\s+(J\d+)\s+[·—-]\s+(.+)$', open(p, encoding='utf-8').read(), re.M)


def norm(s):
    return re.sub(r'\s+', ' ', s.replace('’', "'").replace('“', '"').replace('”', '"')).strip().lower()


def found_in(quote, texts):
    """The label of the first text that holds the quote word for word (case and line breaks aside), or None."""
    q = norm(quote)
    for label, text in texts:
        if q in norm(text):
            return label
    return None


def merge_judgments(jpath, kind, raw, F, texts=None, units=None, unit_texts=None, evidence=False):
    """Keep a judgment only if its criterion exists, its verdict is valid and its quote is in the artifact.
    texts       [(label, text)] a quote may come from (default: the document)
    units       when set, every criterion is answered once per unit and each judgment names its `unit`
    evidence    a `pass` must also quote the passage it rests on (every registered type)"""
    try:
        js = json.load(open(jpath, encoding='utf-8'))
    except Exception as e:
        print(f'!! judgments file unreadable: {e}', file=sys.stderr)
        sys.exit(2)
    ids = {c[0]: c[1] for c in criteria(kind)}
    texts = texts if texts is not None else [('document', raw)]
    slots = [(u, j) for u in units for j in ids] if units is not None else [(None, j) for j in ids]
    name = lambda u, j: f'{u} {j}' if u else j
    seen, rejected, passed = set(), [], []
    for j in js if isinstance(js, list) else []:
        if not isinstance(j, dict):
            rejected.append('an entry is not a JSON object'); continue
        jid, verdict, unit = j.get('id'), j.get('verdict'), j.get('unit')
        if jid not in ids:
            rejected.append(f'{jid}: not a {kind} criterion'); continue
        if units is not None:
            if unit is None and len(units) == 1:
                unit = units[0]
            if unit not in units:
                rejected.append(f'{jid}: `unit` must name what is judged, one of {", ".join(units) or "(nothing to review)"}'); continue
        else:
            unit = None
        label = name(unit, jid)
        if verdict not in ('pass', 'check', 'fix'):
            rejected.append(f'{label}: verdict must be pass, check or fix'); continue
        quote = (j.get('quote') or '').strip() if isinstance(j.get('quote'), str) else ''
        if verdict == 'pass' and not evidence:
            seen.add((unit, jid))
            continue
        if not quote:
            rejected.append(f'{label}: a {verdict} finding must quote the document' if verdict != 'pass' else
                            f'{label}: a pass must quote the passage it rests on (for "does not apply": the line that shows why)'); continue
        nq = norm(quote)
        if len(nq) < MIN_QUOTE_CHARS or len(nq.split()) < MIN_QUOTE_WORDS:
            rejected.append(f'{label}: the quote is too short to point at one place (at least {MIN_QUOTE_CHARS} '
                            f'characters and {MIN_QUOTE_WORDS} words)'); continue
        where = found_in(quote, unit_texts[unit] if unit_texts and unit else texts)
        if not where:
            rejected.append(f'{label}: quote not found in the document (a finding must quote it word for word)'); continue
        seen.add((unit, jid))   # only a valid answer counts; a rejected one leaves the criterion unanswered
        if verdict == 'pass':
            passed.append({'id': jid, 'unit': unit, 'quote': quote, 'file': where})
            continue
        f = {'id': hashlib.sha1((f'{unit}|' if unit else '').encode() + f'{jid}|{quote}'.encode()).hexdigest()[:8],
             'rule': jid, 'grade': 'Fix' if verdict == 'fix' else 'Check',
             'where': f'{unit} · {ids[jid]}' if unit else ids[jid],
             'message': (j.get('finding') or '').strip(), 'suggested': j.get('suggested'),
             'quote': quote, 'source': 'judgment'}
        if texts and not (len(texts) == 1 and texts[0][0] == 'document'):
            f['file'] = where
        F.items.append(f)
    missing = [name(u, j) for u, j in slots if (u, j) not in seen]
    out = {'criteria': len(slots), 'answered': len(slots) - len(missing), 'missing': missing, 'rejected': rejected}
    if evidence:
        out['passed'] = passed
        same = {}
        for p in passed:
            same.setdefault((p['unit'], norm(p['quote'])), []).append(p['id'])
        for (unit, _), js_ in same.items():
            if len(set(js_)) >= SAME_QUOTE_NOTE:
                F.add('R03', 'Note', unit or 'judgments', f'{len(set(js_))} passes ({", ".join(sorted(set(js_), key=lambda x: int(x[1:])))}) rest on one and the same quote.',
                      'A pass quotes the passage that shows its own criterion is met; the person at the gate may want to ask how these were judged.')
    return out


# ── output ───────────────────────────────────────────────────────────────────
def write_outputs(path, kind, head, F, stats, jstats, today, outdir=None, base=None, extra=None):
    base = base or os.path.splitext(os.path.basename(path))[0]
    outdir = outdir or os.path.join(os.path.dirname(os.path.abspath(path)), 'reviews')
    os.makedirs(outdir, exist_ok=True)
    # A rule-only run writes <doc>.rules.*; only a judged run writes <doc>.review.*. So a maker's self-check can never
    # overwrite a judged review, and "since last run" always compares judged review to judged review.
    # (corrections.jsonl, 2026-11-23: a rule-only run wiped the v1 travel-brief review.)
    kind_out = 'review' if jstats else 'rules'
    jp, mp = os.path.join(outdir, f'{base}.{kind_out}.json'), os.path.join(outdir, f'{base}.{kind_out}.md')
    prev_p = os.path.join(outdir, base + '.review.json')
    prev, had_prev = {}, bool(jstats) and os.path.exists(prev_p)
    if had_prev:
        try:
            prev = {f['id']: f for f in json.load(open(prev_p, encoding='utf-8'))['findings']}
        except Exception:
            prev = {}
    cur = {f['id'] for f in F.items}
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    # Ready needs every judgment criterion answered, so a rule-only run can at best say "Rules pass". A rejected
    # judgment may be a dropped finding, and a rubric with no criteria judges nothing: neither is ever Ready.
    if counts['Fix']:
        status = 'Needs work'
    elif not jstats:
        status = 'Rules pass'
    else:
        status = 'Needs work' if jstats['missing'] or jstats['rejected'] or not jstats['criteria'] else 'Ready'
    out = {'schema': 'review-doc/1', 'document': os.path.relpath(path, repo_root(path)), 'doc_type': kind,
           'version': head.get('version'), 'reviewed_on': today.isoformat(), 'status': status, 'counts': counts,
           'coverage': stats, 'judgments': jstats,
           'since_last_run': {'new': len(cur - set(prev)), 'resolved': len(set(prev) - cur)} if had_prev else None,
           'findings': F.items}
    out.update(extra or {})
    tmp = jp + '.tmp'
    json.dump(out, open(tmp, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    os.replace(tmp, jp)
    ver = f' (v{head.get("version")})' if head.get('version') or kind in REQUIRED else ''
    L = [f'# {"Review" if jstats else "Rule checks"}: {out["document"]}{ver}', '',
         f'**Status: {status}** · Fix {counts["Fix"]} · Check {counts["Check"]} · Note {counts["Note"]} · reviewed {today}', '']
    if kind in REGISTRY:
        rp = out['rule_pass']
        L.append(f'Rule pass: `{rp["checker"]}` (exit {rp["exit"]})' + (f' · {out["summary"]}' if out.get('summary') else '') + '.')
        if jstats:
            L.append(f'Quotes are checked against: {", ".join(out["artifact_files"])}.')
    elif stats:
        L.append(f'Coverage: {stats.get("covered")} of {stats.get("requirements")} requirements have a story · {stats.get("stories")} stories.')
    if jstats:
        L.append(f'Judgment criteria answered: {jstats["answered"]} of {jstats["criteria"]}.'
                 + (f' Missing: {", ".join(jstats["missing"])}.' if jstats['missing'] else '')
                 + (f' Rejected: {len(jstats["rejected"])}.' if jstats['rejected'] else ''))
        for r in jstats['rejected']:
            L.append(f'- ⛔ rejected judgment — {r}')
    else:
        L.append('Judgment criteria: not run (rule checks only). This file never says Ready; the judged review is <doc>.review.md.')
    if out['since_last_run']:
        L.append(f'Since last run: {out["since_last_run"]["new"]} new, {out["since_last_run"]["resolved"]} resolved.')
    L.append('')
    for g in ('Fix', 'Check', 'Note'):
        items = [f for f in F.items if f['grade'] == g]
        if not items:
            continue
        L += [f'## {g} ({len(items)})', '']
        for f in items:
            L.append(f'- **{f["rule"]} · {f["where"]}** — {f["message"]}')
            if f.get('quote'):
                L.append(f'  > {f["quote"]}' + (f'  ({f["file"]})' if f.get('file') else ''))
            if f.get('suggested'):
                L.append(f'  Suggested: {f["suggested"]}')
        L.append('')
    if jstats and jstats.get('passed'):
        L += [f'## Passed, with the passage each pass rests on ({len(jstats["passed"])})', '']
        for p in jstats['passed']:
            L.append(f'- **{(p["unit"] + " · ") if p["unit"] else ""}{p["id"]}** ({p["file"]})')
            L.append(f'  > {p["quote"]}')
        L.append('')
    open(mp, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    return out, jp, mp


def stub(kind, units=None, evidence=False):
    rows = []
    for u in (units if units is not None else [None]):
        for cid, title in criteria(kind):
            row = {'id': cid}
            if u:
                row['unit'] = u
            row.update({'criterion': title, 'verdict': 'pass|check|fix', 'quote': '', 'finding': '', 'suggested': ''})
            rows.append(row)
    print(json.dumps(rows, indent=1, ensure_ascii=False))
    if evidence:
        print(f'Every verdict needs a `quote` copied word for word, a pass included (at least {MIN_QUOTE_CHARS} characters '
              f'and {MIN_QUOTE_WORDS} words). check and fix also need `finding` and `suggested`.', file=sys.stderr)


def resolve(target):
    """(doc type, target for the checker). A folder is a prototype or a set of ADRs; a YAML file is a program plan;
    anything else says what it is in its header."""
    if os.path.isdir(target):
        if os.path.isfile(os.path.join(target, 'WALKTHROUGH.md')):
            return 'prototype', target
        if any(ADR_NAME.match(n) for n in os.listdir(target)) or os.path.basename(os.path.abspath(target)) == 'adr':
            return 'adr', target
        die(f'{target} is a folder with no WALKTHROUGH.md (a prototype) and no ADR-*.md (decision records)')
    if target.lower().endswith(('.yaml', '.yml')):
        return 'program', target
    try:
        kind = parse(target)[1].get('doc_type')
    except (OSError, UnicodeDecodeError) as e:
        die(f'{target} could not be read: {e}')
    if kind not in REQUIRED and kind not in REGISTRY and ADR_NAME.match(os.path.basename(target)):
        return 'adr', target               # named like an ADR, header missing or unreadable: its checker says so
    if kind == 'prototype':
        return 'prototype', os.path.dirname(os.path.abspath(target))
    if kind in REQUIRED or kind in REGISTRY:
        return kind, target
    die(f'unknown or missing doc_type "{kind}" (expected one of {", ".join(list(REQUIRED) + list(REGISTRY))})')


def review_registered(kind, target, a, today):
    spec = REGISTRY[kind]
    root = repo_root(target)
    if (a.stub or a.judgments) and not criteria(kind):
        die(f'no judgment criteria for doc type "{kind}" (reference/rubric_{kind}.md)')
    rep = record = None
    if not a.stub or spec['per_unit']:      # the ADR checker says which files are under review, so the stub asks it too
        rep, record = rule_pass(kind, target, a.today)
    art = artifact(kind, target, root, rep)
    per_unit = spec['per_unit'] and art['units'] is not None
    if a.stub:
        stub(kind, art['units'] if per_unit else None, evidence=True)
        return
    F = Findings()
    fold(rep, record, F)
    if art['units'] is not None and not art['units']:
        F.add('R01', 'Fix', os.path.basename(os.path.abspath(target)), 'Nothing to review: ' + NOTHING[kind][0], NOTHING[kind][1])
    jstats = None
    if a.judgments:
        jstats = merge_judgments(a.judgments, kind, '', F, texts=art['texts'], evidence=True,
                                 units=art['units'] if per_unit else None,
                                 unit_texts=art['unit_texts'] if per_unit else None)
    line = summary(kind, rep, art)
    extra = {'rule_pass': record, 'summary': line, 'artifact_files': art['files'],
             'units': None if art['units'] is None else {'name': spec['units'], 'count': len(art['units']), 'ids': art['units']}}
    cov = rep.get('coverage') if isinstance(rep.get('coverage'), dict) else None
    out, jp, mp = write_outputs(target, kind, art['head'], F, cov, jstats, today,
                                outdir=art['outdir'], base=art['base'], extra=extra)
    if not a.quiet:
        c = out['counts']
        print(f'{out["status"]}: Fix {c["Fix"]} · Check {c["Check"]} · Note {c["Note"]}' + (f' · {line}' if line else '')
              + (f' · judgments {jstats["answered"]}/{jstats["criteria"]}, rejected {len(jstats["rejected"])}' if jstats else ' · judgments not run'))
        print(f'→ {os.path.relpath(mp)}')
    sys.exit(0 if out['status'] in ('Ready', 'Rules pass') else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('doc')
    ap.add_argument('--judgments')
    ap.add_argument('--stub', action='store_true')
    ap.add_argument('--today')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.doc):
        print(f'!! {a.doc} not found', file=sys.stderr); sys.exit(2)
    today = as_date(a.today) if a.today else dt.date.today()
    if today is None:
        die(f'--today "{a.today}" is not a date (YYYY-MM-DD)')
    kind, target = resolve(a.doc)
    if kind in REGISTRY:
        return review_registered(kind, target, a, today)
    raw, head, body, sections, order = parse(a.doc)
    if a.stub:
        stub(kind)
        return
    F = Findings()
    check_common(raw, head, body, sections, order, kind, today, F, a.doc)
    stats = None
    if kind == 'brief':
        check_brief(raw, sections, F)
    elif kind == 'prd':
        stats = check_prd(raw, head, sections, F, a.doc)
    jstats = merge_judgments(a.judgments, kind, raw, F) if a.judgments else None
    out, jp, mp = write_outputs(a.doc, kind, head, F, stats, jstats, today)
    if not a.quiet:
        c = out['counts']
        print(f'{out["status"]}: Fix {c["Fix"]} · Check {c["Check"]} · Note {c["Note"]}'
              + (f' · coverage {stats["covered"]} of {stats["requirements"]}' if stats else '')
              + (f' · judgments {jstats["answered"]}/{jstats["criteria"]}, rejected {len(jstats["rejected"])}' if jstats else ' · judgments not run'))
        print(f'→ {os.path.relpath(mp)}')
    sys.exit(0 if out['status'] in ('Ready', 'Rules pass') else 1)


if __name__ == '__main__':
    main()
