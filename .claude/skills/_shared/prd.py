#!/usr/bin/env python3
"""The one PRD reader. Every tool that needs a requirement, a story, a criterion, a table row or an open question
reads the PRD through parse_prd(), so two tools can never count the same document differently.

  prd.py docs/<app>/01-prd.md            print the counts (exit 0), or every problem (exit 2)
  prd.py docs/<app>/01-prd.md --json     print what parse_prd() returns

  parse_prd(path, strict=True) -> dict   the keys: run `prd.py <prd> --json`
  PrdError                               raised when the document can't be read whole; .problems lists every one

What the parser owns: structure and references. An id that is malformed, used twice, cited but not defined, a story
heading that is not `### ST-nn — Title`, a bullet under a story that does not open with an AC id, a table row with the
wrong number of cells, a date that is not a calendar date, zero requirements or zero stories: each is a problem, all of
them are listed, and nothing is returned. It never returns a smaller count silently.
What it leaves to review-doc: content (allowed priorities, Given/When/Then form, every requirement has a story,
`confirm —` placeholders past their date).

Deterministic, standard library only, reads only. Runs under `python3 -I`.
"""
import datetime as dt, hashlib, json, os, re, sys

SCHEMA = 'prd/1'

# ── the id scheme (sdlc/ids.md) ──────────────────────────────────────────────────────────────────────────────────
KIND_OF_PREFIX = {'REQ': 'requirements', 'ST': 'stories', 'AC': 'criteria', 'Q': 'questions', 'M': 'measures',
                  'A': 'assumptions', 'ADR': 'adrs'}
PROGRAM_PREFIXES = {'WS', 'MS', 'CR'}        # program ids (plan.yaml); two letters, but never a PRD table row
RX_TOKEN = re.compile(r'\b(?:(AC)-(\d{2})\.(\d+)|(ADR)-(\d{3})|([A-Z]{1,3})-(\d{2}))\b(?!\.?\d)')
RX_RANGE_GAP = re.compile(r'\s+(?:to|through)\s+|\s*[–—]\s*')
RX_LOOSE = re.compile(r'(?<![A-Za-z0-9-])([A-Z]{1,3})-(\d+)((?:\.\d+)*)(?![\d-])')
RX_ROW_ID = re.compile(r'^[A-Z]{2}-\d{2}$')

RX_SECTION = re.compile(r'^##\s+(.*?)\s*$')
RX_H3 = re.compile(r'^###\s+(.*?)\s*$')
RX_STORY_HEAD = re.compile(r'^(ST-\d{2})\s+[—–-]\s+(\S.*?)$')
RX_CAPTION = re.compile(r'^\*\*([^*]+?)\*\*(?:\s*\(([^)]*)\))?\s*$')
RX_SEP = re.compile(r'^\s*\|(?=[^-]*-)[\s:\-|]+\|?\s*$')  # a separator has at least one '-': '| | |' is a blank header
RX_BULLET = re.compile(r'^[-*]\s+(.*)$')
RX_AC_OPEN = re.compile(r'^\**(AC-\d{2}\.\d+)\**(?:[:\s]+(.*))?$', re.S)
RX_AC_LOOSE = re.compile(r'^\s*(?:[-*]\s+)?\**AC-\d')
RX_DATE = re.compile(r'(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])')
RX_URL = re.compile(r'https?://\S+')
RX_CODE = re.compile(r'`[^`]*`')
RX_CONFIRM = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>\d{4}-\d{2}-\d{2})', re.I)
RX_BOLD_ITEM = re.compile(r'^[-*]\s+\*\*(.+?)[:.]?\*\*:?\s*(.*)$')


class PrdError(Exception):
    """The PRD could not be read whole. `problems` is a list of {code, line, where, message}, never empty."""

    def __init__(self, path, problems):
        self.path, self.problems = path, problems
        lines = [f'{path}: {len(problems)} problem{"s" if len(problems) != 1 else ""}; the PRD was not read.']
        for p in problems:
            at = f'line {p["line"]}: ' if p.get('line') else ''
            lines.append(f'  - {at}{p["message"]} [{p["code"]}]')
        super().__init__('\n'.join(lines))


def repo_root(path):
    """The folder above `path` that holds sdlc/, or None."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(d, 'sdlc')):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def plain(s):
    """Markdown bold markers and escaped pipes out, whitespace collapsed."""
    return re.sub(r'\s+', ' ', (s or '').replace('**', '').replace('\\|', '|')).strip()


def split_cells(line):
    s = line.strip()
    s = s[1:] if s.startswith('|') else s
    s = s[:-1] if s.endswith('|') and not s.endswith('\\|') else s
    return [plain(c) for c in re.split(r'(?<!\\)\|', s)]


def _header(lines):
    """(head, index of the first body line). Same rules as review-doc: `key: value`, and `  - item` lists."""
    head = {}
    if not lines or lines[0].strip() != '---':
        return head, 0
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    except StopIteration:
        return head, 0
    key = None
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        item = re.match(r'^\s+-\s+(.*)$', line)
        if item and key:
            if not isinstance(head.get(key), list):
                head[key] = []
            head[key].append(item.group(1).split('  #')[0].strip())
            continue
        kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if kv:
            key, val = kv.group(1), kv.group(2).split('  #')[0].strip()
            head[key] = val if val else []
    return head, end + 1


def _structural(lines):
    """A copy of the lines with HTML comments and fenced code blanked, so that a sample table or heading inside one is
    never read as the real thing. Line numbers stay the same."""
    out, in_comment, in_fence = [], False, False
    for line in lines:
        if in_fence:
            if line.strip().startswith('```'):
                in_fence = False
            out.append('')
            continue
        if not in_comment and line.strip().startswith('```'):
            in_fence = True
            out.append('')
            continue
        buf, rest = '', line
        while rest:
            if in_comment:
                j = rest.find('-->')
                if j < 0:
                    rest = ''
                else:
                    rest, in_comment = rest[j + 3:], False
            else:
                j = rest.find('<!--')
                if j < 0:
                    buf, rest = buf + rest, ''
                else:
                    buf, rest, in_comment = buf + rest[:j], rest[j + 4:], True
        out.append(buf)
    return out


def _gwt(md):
    """(given, when, then) of a criterion, or three empty strings when it is not written that way."""
    for rx in (r'^\*\*Given\*\*\s+(.*?)[,;]?\s+\*\*When\*\*\s+(.*?)[,;]?\s+\*\*Then\*\*\s+(.*)$',
               r'^Given\s+(.*?)[,;]?\s+When\s+(.*?)[,;]?\s+Then\s+(.*)$'):
        m = re.match(rx, md.strip(), re.S)
        if m:
            return tuple(plain(g) for g in m.groups())
    return '', '', ''


def _col(cells, columns, names, position):
    """The cell under the first column whose lower-cased name starts with one of `names`, else the one at `position`."""
    for n in names:
        for c in columns:
            if c.lower().startswith(n):
                return cells.get(c, '')
    return cells.get(columns[position], '') if position < len(columns) else ''


def parse_prd(path, strict=True):
    """Read a PRD. strict=True (the default) raises PrdError when anything is malformed. strict=False returns what
    could be read plus a `problems` list, for a checker that turns each problem into a finding; never use the counts
    of a non-strict read as the PRD's counts."""
    problems = []

    def bad(code, line, where, message):
        problems.append({'code': code, 'line': line, 'where': where, 'message': message})

    try:
        data = open(path, 'rb').read()
    except OSError as e:
        raise PrdError(path, [{'code': 'unreadable', 'line': None, 'where': 'file',
                               'message': f'the file can\'t be opened ({e.strerror or e})'}])
    try:
        raw = data.decode('utf-8')
    except UnicodeDecodeError as e:
        raise PrdError(path, [{'code': 'unreadable', 'line': None, 'where': 'file',
                               'message': f'the file is not UTF-8 text (byte {e.start})'}])
    lines = raw.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    head, body_at = _header(lines)
    S = _structural(lines)
    for i in range(body_at):
        S[i] = ''

    # ── header ───────────────────────────────────────────────────────────────
    if not head:
        bad('header', 1, 'header', 'no header block (`---` … `---`) at the top; see sdlc/ids.md.')
    else:
        for k in ('doc_type', 'app', 'version', 'status'):
            if head.get(k) in (None, '', []):
                bad('header', 1, 'header', f'header field `{k}` is missing.')
        if head.get('doc_type') not in (None, '', [], 'prd'):
            bad('header', 1, 'header', f'doc_type is "{head["doc_type"]}", not "prd".')
    version = None
    if isinstance(head.get('version'), str) and head['version']:
        if re.fullmatch(r'\d+', head['version']):
            version = int(head['version'])
        else:
            bad('header', 1, 'header', f'version "{head["version"]}" is not a whole number.')

    # ── dates: every YYYY-MM-DD in the file is a calendar date ───────────────
    for i, line in enumerate(lines):
        for m in RX_DATE.finditer(RX_URL.sub(lambda u: ' ' * len(u.group(0)), line)):
            try:
                dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                bad('invalid-date', i + 1, m.group(0), f'"{m.group(0)}" is not a calendar date.')

    # ── sections (## headings) ───────────────────────────────────────────────
    title, marks = '', []
    for i in range(body_at, len(lines)):
        if S[i].startswith('# ') and not title:
            title = S[i][2:].strip()
        m = RX_SECTION.match(S[i])
        if m and not S[i].startswith('###'):
            marks.append((m.group(1), i))
    sections, section_order, span = {}, [], {}
    for n, (name, i) in enumerate(marks):
        end = marks[n + 1][1] if n + 1 < len(marks) else len(lines)
        if name in sections:
            bad('duplicate-section', i + 1, name, f'section "## {name}" appears twice.')
            continue
        sections[name] = '\n'.join(lines[i + 1:end]).strip()
        section_order.append(name)
        span[name] = (i + 1, end)

    # ── walk every section: captions, tables, story blocks ───────────────────
    tables, other_tables, subsections, table_order = {}, [], {}, []
    requirements, measures, assumptions, questions, rows, terms = {}, {}, {}, {}, {}, {}
    stories, story_index, defined_at = {}, {}, {}
    prefix_table = {}
    raw_tables = []            # (name, section, caption, columns, [(line, cells)], line)

    def define(kind, ident, line):
        if ident in defined_at:
            bad('duplicate-id', line, ident, f'{ident} is used twice (first on line {defined_at[ident]}). '
                                             f'An id is never reused.')
            return False
        defined_at[ident] = line
        return True

    def read_table(i, hi):
        """The table that starts on line index i: (columns, [(line number, cells dict)], index after it)."""
        j = i
        while j < hi and S[j].lstrip().startswith('|'):
            j += 1
        columns = split_cells(S[i])
        body = []
        if RX_SEP.match(S[i]) or j - i < 2 or not RX_SEP.match(S[i + 1]):
            bad('table-shape', i + 1, 'table', 'a table needs a header row and then a `|---|` line; this one has '
                                               'lost one of them (a broken line?), so its rows can\'t be placed.')
            return columns, body, j
        for k in range(i + 2, j):                # only the line under the header is the separator: a later
                                                 # `| - | - |` is a placeholder row and is read, never dropped
            if not S[k].rstrip().endswith('|'):
                bad('table-shape', k + 1, 'table', 'this table row does not end with `|`: the line was cut short.')
                continue
            cells = split_cells(S[k])
            if len(cells) != len(columns):
                bad('table-shape', k + 1, 'table', f'this table row has {len(cells)} cells and its header has '
                                                    f'{len(columns)}; a cell would land under the wrong column.')
                continue
            body.append((k + 1, cells))
        return columns, body, j

    def unique(name):
        if name not in table_order:
            return name
        n = 2
        while f'{name} ({n})' in table_order:
            n += 1
        return f'{name} ({n})'

    def walk(section, lo, hi):
        caption, caps = None, []
        i = lo
        while i < hi:
            line = S[i]
            cm = RX_CAPTION.match(line)
            if cm:
                caption = cm.group(1).strip()
                caps.append((caption, i))
                i += 1
                continue
            if line.lstrip().startswith('|'):
                columns, body, j = read_table(i, hi)
                name = unique(caption or section)
                table_order.append(name)
                raw_tables.append((name, section, caption, columns, body, i + 1))
                caption = None
                i = j
                continue
            i += 1
        for n, (cap, at) in enumerate(caps):
            end = caps[n + 1][1] if n + 1 < len(caps) else hi
            if cap in subsections:
                continue           # a repeated caption keeps its first text; tables under it are still read
            subsections[cap] = {'section': section, 'line': at + 1, 'text': '\n'.join(lines[at + 1:end]).strip()}

    story_blocks = []          # (line index of the heading, heading text, end index)
    for name in section_order:
        lo, hi = span[name]
        h3 = [i for i in range(lo, hi) if RX_H3.match(S[i])]
        if name == 'User stories':
            first = h3[0] if h3 else hi
            walk(name, lo, first)
            for n, i in enumerate(h3):
                story_blocks.append((i, RX_H3.match(S[i]).group(1), h3[n + 1] if n + 1 < len(h3) else hi))
        else:
            walk(name, lo, hi)
            for i in h3:
                if re.match(r'^ST-\d', RX_H3.match(S[i]).group(1)):
                    bad('story-outside-section', i + 1, name,
                        f'story heading "{S[i].strip()}" sits under "## {name}", not under "## User stories"; '
                        f'it would not be counted.')
    if 'Requirements' not in sections:
        bad('no-requirements', None, 'Requirements', 'there is no "## Requirements" section.')
    if 'User stories' not in sections:
        bad('no-stories', None, 'User stories', 'there is no "## User stories" section.')

    # ── tables by what their first column holds ──────────────────────────────
    for name, section, caption, columns, body, line in raw_tables:
        first = columns[0].lower() if columns else ''
        notes = ''
        if caption and caption in subsections and subsections[caption]['section'] == section:
            notes = '\n'.join(l for l in subsections[caption]['text'].split('\n')
                              if not l.lstrip().startswith('|')).strip()
            notes = re.sub(r'\n{3,}', '\n\n', notes)
        # "| REQ | Requirement |" names the id column too, in the Requirements section only (slice-mvp read it so since
        # its 2026-11-28 review; kept when its reader moved here, 2026-11-30)
        if first == 'id' or (first in ('req', 'req id', 'requirement id') and section == 'Requirements'):
            kinds, ids = set(), []
            for ln, cells in body:
                rid = cells[0]
                c = dict(zip(columns[1:], cells[1:]))
                if re.fullmatch(r'REQ-\d{2}', rid):
                    kinds.add('requirements')
                    if section != 'Requirements':
                        bad('unplaced-id', ln, rid, f'{rid} is defined under "## {section}", not "## Requirements".')
                    elif define('requirements', rid, ln):
                        requirements[rid] = {'text': _col(c, columns[1:], ['requirement'], 0),
                                             'priority': _col(c, columns[1:], ['priority'], 1),
                                             'traces': _col(c, columns[1:], ['traces'], 2), 'line': ln}
                elif re.fullmatch(r'M-\d{2}', rid):
                    kinds.add('measures')
                    if define('measures', rid, ln):
                        measures[rid] = {'kind': _col(c, columns[1:], ['kind'], 0),
                                         'measure': _col(c, columns[1:], ['measure', 'metric'], 1),
                                         'target': _col(c, columns[1:], ['target'], 2), 'cells': c, 'line': ln}
                elif re.fullmatch(r'A-\d{2}', rid):
                    kinds.add('assumptions')
                    if define('assumptions', rid, ln):
                        assumptions[rid] = {'text': _col(c, columns[1:], ['assumption'], 0), 'cells': c, 'line': ln}
                elif re.fullmatch(r'Q-\d{2}', rid):
                    kinds.add('questions')
                    if define('questions', rid, ln):
                        by_text = _col(c, columns[1:], ['answer by', 'by', 'answer'], 2)
                        owner = _col(c, columns[1:], ['owner'], 1)
                        dm = RX_DATE.search(by_text)
                        by = dm.group(0) if dm else ''
                        if not dm:
                            bad('question-date', ln, rid, f'{rid} has no answer-by date (YYYY-MM-DD).')
                        if not owner:
                            bad('question-owner', ln, rid, f'{rid} has no owner.')
                        questions[rid] = {'text': _col(c, columns[1:], ['question'], 0), 'owner': owner, 'by': by,
                                          'by_text': by_text, 'group': caption or section, 'line': ln}
                elif RX_ROW_ID.match(rid) and rid[:2] not in ('ST', 'AC'):
                    kinds.add('rows:' + rid[:2])
                    pre = rid[:2]
                    if prefix_table.setdefault(pre, name) != name:
                        bad('prefix-reused', ln, rid, f'rows named {pre}-nn are in two tables: '
                                                      f'"{prefix_table[pre]}" and "{name}".')
                    elif define('rows', rid, ln):
                        rows[rid] = {'table': name, 'section': section, 'prefix': pre, 'cells': c, 'line': ln}
                        ids.append(rid)
                else:
                    bad('bad-id', ln, rid or '(empty)', f'"{rid}" in the Id column of table "{name}" is not an id '
                                                        f'(REQ-nn, M-nn, A-nn, Q-nn or two letters + two digits).')
            if len(kinds) > 1:
                bad('mixed-table', line, name, f'table "{name}" mixes ids of different kinds '
                                               f'({", ".join(sorted(k.split(":")[-1] for k in kinds))}).')
            if any(k.startswith('rows:') for k in kinds):
                tables[name] = {'section': section, 'prefix': ids[0][:2] if ids else '', 'columns': columns,
                                'rows': ids, 'notes': notes, 'line': line}
                continue
        elif first == 'story' and section == 'User stories':
            for ln, cells in body:
                c = dict(zip(columns, cells))
                sid = cells[0]
                if not re.fullmatch(r'ST-\d{2}', sid):
                    bad('bad-id', ln, sid or '(empty)', f'"{sid}" in the story index is not `ST-nn`.')
                elif sid in story_index:
                    bad('duplicate-id', ln, sid, f'{sid} is listed twice in the story index.')
                else:
                    story_index[sid] = {'title': _col(c, columns, ['title'], 1), 'role': _col(c, columns, ['role'], 2),
                                        'requirements': re.findall(r'REQ-\d{2}', _col(c, columns, ['requirement'], 3)),
                                        'priority': _col(c, columns, ['priority'], 4), 'line': ln}
        elif first == 'term' and section == 'Terms':
            for ln, cells in body:
                if cells[0] in terms:
                    bad('duplicate-id', ln, cells[0], f'the term "{cells[0]}" is defined twice.')
                terms[cells[0]] = cells[1] if len(cells) > 1 else ''
        other_tables.append({'name': name, 'section': section, 'columns': columns, 'line': line,
                             'rows': [dict(zip(columns, cells)) for _, cells in body]})

    # ── story blocks ─────────────────────────────────────────────────────────
    criteria_at, bullet_lines = {}, set()
    for at, heading, end in story_blocks:
        hm = RX_STORY_HEAD.match(heading)
        if not hm:
            bad('story-heading', at + 1, heading[:40],
                f'story heading "### {heading[:60]}" is not `### ST-nn — Title` (two digits, a dash, a title).')
            continue
        sid, stitle = hm.group(1), plain(hm.group(2))
        if not define('stories', sid, at + 1):
            continue
        story = {'title': stitle, 'role': '', 'sentence': '', 'requirements': [], 'priority': None,
                 'depends_on': [], 'criteria': [], 'line': at + 1}
        stories[sid] = story
        i = at + 1
        while i < end:
            line = S[i]
            stripped = plain(line)
            bm = RX_BULLET.match(line)
            if bm:
                j, parts = i + 1, [bm.group(1)]
                while j < end and S[j].strip() and not RX_BULLET.match(S[j]) and not S[j].startswith('#') \
                        and not S[j].lstrip().startswith('|') and not RX_AC_LOOSE.match(S[j]):
                    parts.append(S[j].strip())
                    j += 1
                md = ' '.join(parts)
                am = RX_AC_OPEN.match(md)
                if not am:
                    bad('criterion-id', i + 1, sid, f'a bullet under {sid} does not open with an `AC-nn.m` id: '
                                                    f'"{plain(md)[:60]}". It would not be counted.')
                else:
                    aid, body_md = am.group(1), (am.group(2) or '').strip()
                    if aid[3:5] != sid[3:]:
                        bad('criterion-story', i + 1, aid, f'{aid} sits under {sid}; its number must match the story.')
                    if define('criteria', aid, i + 1):
                        g, w, t = _gwt(body_md)
                        story['criteria'].append({'id': aid, 'text': plain(body_md), 'given': g, 'when': w,
                                                  'then': t, 'line': i + 1})
                        bullet_lines.update(range(i + 2, j + 1))
                        criteria_at[aid] = sid
                i = j
                continue
            if RX_AC_LOOSE.match(line):
                bad('criterion-id', i + 1, sid, f'"{stripped[:60]}" under {sid} starts like a criterion but is not '
                                                f'a `- **AC-nn.m** …` bullet. It would not be counted.')
            elif re.match(r'^As (?:a|an|the)\b', stripped) and not story['sentence']:
                j, parts = i + 1, [line.strip()]
                while j < end and S[j].strip() and not RX_BULLET.match(S[j]) \
                        and not re.match(r'^(?:Requirements?|Depends on|Acceptance criteria)\b', plain(S[j])):
                    parts.append(S[j].strip())
                    j += 1
                story['sentence'] = plain(' '.join(parts))
                i = j
                continue
            elif re.match(r'^Requirements?:', stripped):
                story['requirements'] = list(dict.fromkeys(re.findall(r'\bREQ-\d{2}\b', stripped)))
                pm = re.search(r'\b(Must|Should|Could)\b', stripped.split(':', 1)[1])
                story['priority'] = pm.group(1) if pm else None
                story['_req'] = (i + 1, stripped)
            elif re.match(r'^Depends on:', stripped):
                story['_dep'] = (i + 1, stripped.split(':', 1)[1])
            i += 1
        if not story['sentence']:
            bad('story-sentence', at + 1, sid, f'{sid} has no "As a … I want … so that …" sentence.')
        if not story['requirements']:
            bad('story-requirement', story['_req'][0] if '_req' in story else at + 1, sid,
                f'{sid} names no requirement (a line `Requirement: REQ-nn`).')
        if not story['criteria']:
            bad('no-criteria', at + 1, sid, f'{sid} has no acceptance criteria.')
        ix = story_index.get(sid)
        rm = re.match(r'^As (?:a|an|the)\s+(.+?),\s+I want\b', story['sentence'])
        story['role'] = ix['role'] if ix and ix['role'] else (rm.group(1) if rm else '')
        if ix:
            if ix['title'] != stitle:
                bad('index-mismatch', ix['line'], sid, f'{sid} is "{ix["title"]}" in the story index and '
                                                       f'"{stitle}" in its heading.')
            if set(ix['requirements']) != set(story['requirements']):
                bad('index-mismatch', ix['line'], sid,
                    f'{sid} names {", ".join(ix["requirements"]) or "no requirement"} in the story index and '
                    f'{", ".join(story["requirements"]) or "none"} in its block.')
            if ix['priority'] and story['priority'] and ix['priority'] != story['priority']:
                bad('index-mismatch', ix['line'], sid, f'{sid} is {ix["priority"]} in the story index and '
                                                       f'{story["priority"]} in its block.')
            if story['priority'] is None and ix['priority']:
                story['priority'] = ix['priority']
    if story_index:
        for sid, ix in story_index.items():
            if sid not in stories:
                bad('index-mismatch', ix['line'], sid, f'{sid} is in the story index but has no `### {sid} — …` block.')
        for sid, s in stories.items():
            if sid not in story_index:
                bad('index-mismatch', s['line'], sid, f'{sid} has a block but is not in the story index.')
    if 'Requirements' in sections and not requirements:
        bad('no-requirements', span['Requirements'][0], 'Requirements', 'no `REQ-nn` row in the Requirements table.')
    if 'User stories' in sections and not stories:
        bad('no-stories', span['User stories'][0], 'User stories', 'no `### ST-nn — Title` story under User stories.')

    # ── citations ────────────────────────────────────────────────────────────
    known = {'requirements': requirements, 'stories': stories, 'criteria': criteria_at, 'questions': questions,
             'rows': rows}

    def kind_of(prefix):
        if prefix in KIND_OF_PREFIX:
            return KIND_OF_PREFIX[prefix]
        if len(prefix) == 2 and prefix not in PROGRAM_PREFIXES:
            return 'rows'
        return None

    def tokens(text):
        out = []
        for m in RX_TOKEN.finditer(text):
            if m.group(1):
                out.append(('AC', f'AC-{m.group(2)}.{m.group(3)}', m))
            elif m.group(4):
                out.append(('ADR', f'ADR-{m.group(5)}', m))
            else:
                out.append((m.group(6), f'{m.group(6)}-{m.group(7)}', m))
        return out

    def between(prefix, lo, hi):
        """Ids of one kind from lo to hi inclusive, in document order; only the ones that exist (ids are never
        reused, so a table may have gaps). Kinds this document does not define are counted up by number."""
        kind = kind_of(prefix)
        if kind == 'criteria':
            st, a, b = lo[3:5], int(lo.split('.')[1]), int(hi.split('.')[1])
            return [f'AC-{st}.{n}' for n in range(a, b + 1) if f'AC-{st}.{n}' in criteria_at]
        a, b = int(lo.split('-')[1]), int(hi.split('-')[1])
        if kind in known:
            return [f'{prefix}-{n:02d}' for n in range(a, b + 1) if f'{prefix}-{n:02d}' in known[kind]]
        return [f'{prefix}-{n:02d}' for n in range(a, b + 1)]

    def cites(text, line, where, own=None, strict_rows=False):
        """Every id a text cites, by kind, ranges expanded. Problems for a bad range or an id that does not exist."""
        out = {'rows': [], 'questions': [], 'measures': [], 'criteria': [], 'stories': [], 'requirements': [],
               'assumptions': [], 'adrs': []}
        toks, n = tokens(text), 0
        while n < len(toks):
            prefix, ident, m = toks[n]
            kind = kind_of(prefix)
            ids = [ident]
            if n + 1 < len(toks) and RX_RANGE_GAP.fullmatch(text[m.end():toks[n + 1][2].start()]):
                p2, hi, _ = toks[n + 1]
                same = p2 == prefix and (prefix != 'AC' or hi[3:5] == ident[3:5])
                if kind and same:
                    lo_n = int(ident.split('.')[1]) if prefix == 'AC' else int(ident.split('-')[1])
                    hi_n = int(hi.split('.')[1]) if prefix == 'AC' else int(hi.split('-')[1])
                    if hi_n < lo_n:
                        bad('bad-range', line, where, f'{where}: the range "{ident} to {hi}" runs backwards.')
                    ids = [ident, hi]
                    if kind in known and ident in known[kind] and hi in known[kind] and hi_n >= lo_n:
                        ids = between(prefix, ident, hi)
                    elif kind not in known and hi_n >= lo_n:
                        ids = between(prefix, ident, hi)
                    n += 1
                elif kind and kind_of(p2):
                    bad('bad-range', line, where, f'{where}: "{ident} to {hi}" joins two different kinds of id.')
            n += 1
            if kind is None:
                if strict_rows and prefix not in PROGRAM_PREFIXES and prefix != 'DEP':
                    bad('unknown-id', line, where, f'{where} cites {ident}, and "{prefix}-" is not a kind of id '
                                                   f'this PRD uses.')
                continue
            for i in ids:
                if i == own:
                    continue
                if kind == 'rows' and i[:2] not in prefix_table:
                    if strict_rows:
                        bad('unknown-id', line, where, f'{where} cites {i}, and no table in this PRD has rows '
                                                       f'named {i[:2]}-nn.')
                    continue
                if kind in known and i not in known[kind]:
                    bad('unknown-id', line, where, f'{where} cites {i}, which does not exist in this PRD.')
                    continue
                if i not in out[kind]:
                    out[kind].append(i)
        return out

    def slim(c):
        return {k: v for k, v in c.items() if v}

    meta_lines = set(bullet_lines)

    for sid, story in stories.items():
        for c in story['criteria']:
            got = cites(c['text'], c['line'], c['id'], own=c['id'], strict_rows=True)
            c['rows'], c['questions'], c['measures'] = got['rows'], got['questions'], got['measures']
            c['refs'] = got['criteria'] + got['stories'] + got['requirements']
        dep, req = story.pop('_dep', None), story.pop('_req', None)
        if req:
            cites(req[1], req[0], sid)
            meta_lines.add(req[0])
        if dep:
            meta_lines.add(dep[0])
            got = cites(dep[1], dep[0], f'{sid} "Depends on"', strict_rows=True)
            story['depends_on'] = [i for k in ('questions', 'stories', 'requirements', 'criteria', 'rows',
                                               'assumptions', 'measures', 'adrs') for i in got[k]]
            if not story['depends_on'] and not any(p['line'] == dep[0] for p in problems):
                bad('depends-on', dep[0], sid, f'{sid} has a "Depends on:" line that names no id.')
    for rid, r in rows.items():
        r['cites'] = slim(cites(' · '.join(r['cells'].values()), r['line'], rid, own=rid))
        cm = RX_CONFIRM.search(' · '.join(r['cells'].values()))
        r['confirm'] = {'who': cm.group('who').strip(), 'by': cm.group('date')} if cm else None
    for qid, q in questions.items():
        q['cites'] = slim(cites(q['text'], q['line'], qid, own=qid))
    for mid, m in measures.items():
        m['cites'] = slim(cites(' · '.join(m['cells'].values()), m['line'], mid, own=mid))

    # everything else in the body: a cited requirement, story, criterion, question or row must exist
    seen = {(p['line'], p['message']) for p in problems}
    covered = {c['line'] for s in stories.values() for c in s['criteria']} | {r['line'] for r in rows.values()} \
        | {q['line'] for q in questions.values()} | {m['line'] for m in measures.values()} | meta_lines
    in_section = {}
    for name in section_order:
        for i in range(span[name][0], span[name][1]):
            in_section[i] = name
    for i in range(body_at, len(lines)):
        if (i + 1) in covered or not S[i].strip():
            continue
        before = len(problems)
        cites(RX_CODE.sub('', S[i]), i + 1,
              f'the text under "## {in_section[i]}"' if i in in_section else 'the text before the first section')
        problems[before:] = [p for p in problems[before:] if (p['line'], p['message']) not in seen]

    for i in range(body_at, len(lines)):
        for m in re.finditer(r'AC-\d{2}\.\d+', S[i] if (i + 1) in covered else RX_CODE.sub(' ', S[i])):
            if m.group(0) not in criteria_at and not any(p['line'] == i + 1 and m.group(0) in p['message']
                                                         for p in problems):
                bad('unknown-id', i + 1, m.group(0),
                    f'{m.group(0)} is named here but was not read as a criterion (no bullet opens with it).')

    # malformed ids anywhere: `ST-3`, `RF-5`, `AC-1.2`, `REQ-007`, `PF-A4`, `NL#09`, `PF 01` look like ids and
    # would be silently unread
    multi = '|'.join(sorted((p for p in list(KIND_OF_PREFIX) + list(prefix_table) if len(p) > 1), key=len,
                            reverse=True))
    rx_dash = re.compile(r'(?<![A-Za-z0-9])(' + multi + r')-([A-Za-z0-9.]*)')
    rx_glued = re.compile(r'(?<![A-Za-z0-9])(' + multi + r')(?:[^A-Za-z0-9\s-]?\d+|\s\d{2}(?![A-Za-z0-9]))')

    def flag(i, found, prefix):
        shape = 'AC-nn.m' if prefix == 'AC' else f'{prefix}-{"nnn" if prefix == "ADR" else "nn"}'
        if not any(p['line'] == i + 1 and (p['code'] in ('story-heading', 'bad-id', 'criterion-id')
                                           or (p['code'] == 'malformed-id' and found in p['message']))
                   for p in problems):
            bad('malformed-id', i + 1, found, f'"{found}" looks like an id but is not written `{shape}`.')

    for i in range(body_at, len(lines)):
        for m in RX_LOOSE.finditer(RX_URL.sub(' ', RX_CODE.sub(' ', S[i]) if (i + 1) not in covered else S[i])):
            prefix, digits, tail = m.group(1), m.group(2), m.group(3)
            if prefix not in KIND_OF_PREFIX and prefix not in prefix_table:
                continue
            want = 3 if prefix == 'ADR' else 2
            ok = len(digits) == want and (bool(re.fullmatch(r'\.\d+', tail)) if prefix == 'AC' else tail == '')
            if not ok:
                flag(i, m.group(0), prefix)
        text = RX_URL.sub(' ', RX_CODE.sub(' ', S[i]) if (i + 1) not in covered else S[i])
        for m in rx_dash.finditer(text):
            prefix, tail = m.group(1), m.group(2).rstrip('.')
            good = r'\d{2}\.\d+' if prefix == 'AC' else (r'\d{3}' if prefix == 'ADR' else r'\d{2}')
            if not re.fullmatch(good, tail) and (tail == '' or re.search(r'\d', tail)) \
                    and not re.fullmatch(r'[nm.]+', tail):
                flag(i, m.group(0), prefix)
        for m in rx_glued.finditer(text):
            flag(i, m.group(0), m.group(1))

    # ── the opening lines: what binds the build, how to cite it ──────────────
    binding, binding_text, cite_rule = [], '', ''
    first_section = marks[0][1] if marks else len(lines)
    paras, cur, cur_at = [], [], None
    for i in range(body_at, first_section):
        if S[i].strip() and not S[i].startswith('#'):
            if not cur:
                cur_at = i + 1
            cur.append(S[i].strip())
        elif cur:
            paras.append((cur_at, ' '.join(cur)))
            cur = []
    if cur:
        paras.append((cur_at, ' '.join(cur)))
    for at, p in paras:
        bm = re.match(r'^\*\*What binds the build:?\*\*:?\s*(.*)$', p)
        if bm:
            binding_text = plain(bm.group(1))
            sentence = re.split(r'\.(?:\s|$)', bm.group(1), maxsplit=1)[0]
            quoted = []

            def keep(q):
                quoted.append(q.group(1))
                return f'\x00{len(quoted) - 1}\x00'
            sentence = re.sub(r'["“]([^"”]+)["”]', keep, sentence)
            for part in re.split(r',\s*|\s+and\s+(?=[A-Z\x00])', sentence):
                part = re.split(r'\s+with\s+(?:its|their)\b', part)[0].strip()
                qm = re.fullmatch(r'\x00(\d+)\x00', part)
                name = quoted[int(qm.group(1))] if qm else part
                if not name:
                    continue
                pool = list(sections) + list(subsections)
                hit = name if name in pool else next((x for x in pool if x.lower() == name.lower()), None)
                if hit is None:
                    bad('binding-name', at, name, f'"What binds the build" names "{name}", which is neither a '
                                                  f'"## " section nor a bold-captioned part of this document.')
                elif hit not in binding:
                    binding.append(hit)
        cm = re.match(r'^\*\*How to cite it:?\*\*:?\s*(.*)$', p)
        if cm:
            cite_rule = plain(cm.group(1))

    # ── non-functional requirements, the rule about open questions, open confirms ─
    nfr = []
    if 'Non-functional requirements' in span:
        lo, hi = span['Non-functional requirements']
        item = None
        for i in range(lo, hi):
            m = RX_BOLD_ITEM.match(S[i])
            if m:
                item = {'name': plain(m.group(1)), 'parts': [m.group(2).strip()], 'line': i + 1}
                nfr.append(item)
            elif item and S[i].strip():
                sub = re.match(r'^\s+[-*]\s+(.*)$', S[i])
                if sub:
                    item['parts'].append('\n- ' + sub.group(1).strip())
                else:
                    item['parts'].append(' ' + S[i].strip())
        for item in nfr:
            item['text'] = re.sub(r'[ \t]+', ' ', ''.join(item.pop('parts')).replace('**', '')).strip()
            got = cites(item['text'], item['line'], item['name'])
            item['rows'], item['questions'] = got['rows'], got['questions']
    dependencies = []
    if 'Dependencies' in span:
        lo, hi = span['Dependencies']
        for i in range(lo, hi):
            m = RX_BULLET.match(S[i])
            if m:
                dependencies.append({'line': i + 1, 'parts': [m.group(1).strip()]})
            elif dependencies and S[i].strip() and S[i][:1] in ' \t':
                dependencies[-1]['parts'].append(S[i].strip())
        for d in dependencies:
            d['text'] = plain(' '.join(d.pop('parts')))
            got = cites(d['text'], d['line'], 'Dependencies')
            d['cites'] = [i for k in ('stories', 'requirements', 'criteria', 'rows', 'questions') for i in got[k]]
    open_question_rule = ''
    if 'Open questions' in sections:
        for para in re.split(r'\n\s*\n', sections['Open questions']):
            if 'Depends on' in para and not para.lstrip().startswith('|'):
                open_question_rule = plain(para)
                break
    confirms = []
    row_at = {r['line']: rid for rid, r in rows.items()}
    for i in range(body_at, len(lines)):
        for m in RX_CONFIRM.finditer(S[i]):
            confirms.append({'line': i + 1, 'who': m.group('who').strip(), 'by': m.group('date'),
                             'where': row_at.get(i + 1) or in_section.get(i, '')})

    once, unique_problems = set(), []
    for p in sorted(problems, key=lambda p: p['line'] or 0):
        if (p['line'], p['message']) not in once:
            once.add((p['line'], p['message']))
            unique_problems.append(p)
    problems = unique_problems

    warnings = []
    for t in other_tables:
        if t['section'] == 'Open questions' and t['columns'] and t['columns'][0].lower() != 'id' and t['rows']:
            warnings.append(f'Open questions has a table without an Id column ({len(t["rows"])} rows): its questions '
                            f'have no Q-nn id and are not in `questions`.')
    if not binding:
        warnings.append('No "What binds the build" line: `binding` is empty.')

    root = repo_root(path)
    rel = os.path.relpath(os.path.abspath(path), root).replace(os.sep, '/') if root else os.path.basename(path)
    n_criteria = sum(len(s['criteria']) for s in stories.values())
    prd = {
        'schema': SCHEMA, 'path': rel, 'title': title, 'head': head, 'app': head.get('app') or '',
        'version': version, 'status': head.get('status') or '', 'sha256': hashlib.sha256(data).hexdigest(),
        'requirements': requirements, 'stories': stories, 'tables': tables, 'rows': rows, 'questions': questions,
        'measures': measures, 'assumptions': assumptions, 'terms': terms, 'nfr': nfr,
        'dependencies': dependencies,
        'sections': sections, 'section_order': section_order, 'subsections': subsections, 'binding': binding,
        'binding_text': binding_text, 'cite_rule': cite_rule, 'open_question_rule': open_question_rule, 'confirms': confirms,
        'other_tables': [t for t in other_tables if t['name'] not in tables],
        'counts': {'requirements': len(requirements), 'stories': len(stories), 'criteria': n_criteria,
                   'rows': len(rows), 'tables': len(tables), 'questions': len(questions), 'measures': len(measures),
                   'assumptions': len(assumptions),
                   'row_citations': sum(len(c['rows']) for s in stories.values() for c in s['criteria'])},
        'warnings': warnings,
    }
    if strict:
        if problems:
            raise PrdError(path, problems)
    else:
        prd['problems'] = problems
    return prd


# ── for checkers: read what can be read, and list every problem as a finding (added 2026-11-30) ─────────────
# The defect this closes (G2 owed item 1, found 2026-11-29): each checker had its own PRD reader, so review-doc and the
# maker checkers passed PRDs this reader refuses. A checker now reads through check_read() and turns each problem into
# one of its own findings; problem_kind() says which of its rules owns it.
STORY_CODES = {'story-heading', 'story-outside-section', 'no-stories', 'index-mismatch'}
CRITERION_CODES = {'criterion-id', 'criterion-story', 'no-criteria'}


def problem_kind(p):
    """'story', 'criterion' or 'other' for one problem of parse_prd(strict=False)."""
    code, where = p.get('code', ''), str(p.get('where') or '')
    if code in STORY_CODES or (code in ('duplicate-id', 'bad-id') and where.startswith('ST')):
        return 'story'
    if code in CRITERION_CODES or (code in ('duplicate-id', 'bad-id') and where.startswith('AC')):
        return 'criterion'
    return 'other'


def problem_text(p):
    """One line a person can act on: where, what, and the reader's code."""
    at = f'line {p["line"]}: ' if p.get('line') else ''
    return f'{at}{p["message"]} [{p["code"]}]'


def check_read(path):
    """(prd, problems) for a checker. prd is parse_prd(strict=False) (its counts are not the PRD's counts when
    problems is not empty); a file that can't be opened or decoded gives (None, [its problem])."""
    try:
        prd = parse_prd(path, strict=False)
    except PrdError as e:
        return None, e.problems
    return prd, prd.pop('problems', [])


def read_head(path):
    """(header dict, text) of any lifecycle document; ({}, '') when it can't be read."""
    try:
        raw = open(path, encoding='utf-8-sig').read()
    except (OSError, UnicodeDecodeError):
        return {}, ''
    return _header(raw.replace('\r\n', '\n').split('\n'))[0], raw


def criteria_index(prd):
    """{AC id: (story id, criterion dict)} for every criterion in the PRD."""
    return {c['id']: (sid, c) for sid, s in prd['stories'].items() for c in s['criteria']}


def text_of(prd, name):
    """The text of a `## ` section or of a bold-captioned part, by name; '' when there is none."""
    if name in prd['sections']:
        return prd['sections'][name]
    return prd['subsections'].get(name, {}).get('text', '')


def summary(prd):
    c = prd['counts']
    return (f'{prd["path"]} v{prd["version"]} {prd["status"]} · {c["requirements"]} requirements · {c["stories"]} '
            f'stories · {c["criteria"]} criteria · {c["rows"]} table rows in {c["tables"]} tables · '
            f'{c["questions"]} questions · {c["measures"]} measures')


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = '--json' in args
    args = [a for a in args if a != '--json']
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        prd = parse_prd(args[0])
    except PrdError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    print(json.dumps(prd, indent=1, sort_keys=True, ensure_ascii=False) if as_json else summary(prd))
    for w in ([] if as_json else prd['warnings']):
        print(f'note: {w}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
