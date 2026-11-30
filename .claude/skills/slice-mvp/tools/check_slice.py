#!/usr/bin/env python3
"""slice-mvp's rule checks. Deterministic: same slice in, same findings out. Python 3 stdlib only.

  check_slice.py docs/<app>/03-mvp-slice.md                    rule checks, summary and findings to stdout
  check_slice.py docs/<app>/03-mvp-slice.md --json out.json     also write them as JSON (schema check-slice/1)
  check_slice.py docs/<app>/03-mvp-slice.md --uat-stub          print the UAT plan rows, one per AC of every in-story
  check_slice.py docs/<app>/03-mvp-slice.md --order             print the build order as JSON (for plan-program)
  check_slice.py ... --today YYYY-MM-DD                         pin the date (tests)
  check_slice.py ... --gates DIR                                folder that holds G3.md (default: gates/ beside the slice)

It reads the slice, the PRD its header names and the G3 gate record, and checks what code can decide: G2 and G3 have
passed, every Must requirement is in or waits with the owner's reason and the wave it moves to, every story is in or
out exactly once, the build order has no cycle and respects its dependencies, risks have owners, UAT covers every
acceptance criterion of every in-story, and a drop order strands nothing that stays (S12). Rule ids are S01–S12 plus the common C01–C04 rules from review-doc. Full rule
list: ../reference/review_rules.md.

A PRD that yields no requirement, no story or no criterion is a finding or exit 2, never a pass. --order and
--uat-stub exit 1 and name the cycle on stderr when the build order has one (there is no order to print).

Grades: Fix = the gate sends it back · Check = worth a look. Status: Rules pass (no Fix) · Needs work (any Fix).
A rule-only run never says Ready: the judgment criteria are review-doc's job. The script never edits the slice.
Exit code: 0 Rules pass, 1 Needs work, 2 the slice or its PRD could not be read.
"""
import argparse, datetime as dt, hashlib, importlib.util, json, os, re, sys

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))


def _shared(name):
    """A module of .claude/skills/_shared, loaded by path once (so `python3 -I` works and PrdError is one class)."""
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(_HERE, '..', '..', '_shared', name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P = _shared('prd')

REQUIRED = ['Summary', 'Stories in', 'Stories out', 'Cut line', 'Build order', 'Risks', 'Definition of done',
            'Release criteria', 'UAT plan', 'Change control', 'Open questions']
HEADER_KEYS = ['doc_type', 'app', 'version', 'status', 'owner', 'prd']
BLANK_RX = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|\[fill[^\]]*\]|lorem ipsum', re.I)
PLACEHOLDER_RX = re.compile(r'<([A-Za-z][^<>|\n]*)>')        # leftover template text: <app-folder>, <person who decides at gate G4>
MUSTACHE_RX = re.compile(r'\{\{[^{}\n]*\}\}')                 # leftover template text: {{App name}}
HTML_TAGS = {'a', 'abbr', 'b', 'blockquote', 'br', 'code', 'del', 'details', 'div', 'em', 'h1', 'h2', 'h3', 'h4', 'hr', 'i',
             'img', 'ins', 'kbd', 'li', 'mark', 'ol', 'p', 'pre', 's', 'small', 'span', 'strong', 'sub', 'summary', 'sup',
             'table', 'tbody', 'td', 'th', 'thead', 'tr', 'u', 'ul'}
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
NONE_CELL = re.compile(r'^(?:—|–|-|none|n/a|)$', re.I)
PRIORITIES = {'must': 'Must', 'should': 'Should', 'could': 'Could', "won't": "Won't", 'wont': "Won't"}
ROW_ID_NOT = {'ST', 'AC', 'WS', 'MS', 'CR'}          # two-letter ids that are not rows of a PRD rules table
SEP_ROW = re.compile(r'^\s*\|[\s:\-|]+\|\s*$')

# S10 · who counts as a builder. A runner is a role that did not build the story.
# 1. Words that say "did not build it" are taken out first, so "a non-builder" is never read as "builder".
NOT_BUILDER_RX = re.compile(
    r"non-?\s?builders?"
    r"|\b(?:did|does|do|has|have|had|will)\s*(?:not|n['’]t)\s+(?:build|built|write|written|code|coded|implement|implemented|author|authored)\b"
    r"(?:\s+(?:any\s+of\s+)?(?:it|this|them|the\s+(?:story|stories|code|app)))?"
    r"|\b(?:not|never)\s+(?:a|an|the|its|one\s+of\s+the)\s+(?:builders?|authors?|developers?)\b"
    r"|\bnever\s+(?:built|wrote|coded|implemented)\b(?:\s+(?:it|this|them))?"
    r"|\b(?:built|wrote|coded|implemented)\s+none\s+of\s+(?:it|this|them|the\s+\w+)\b", re.I)
# 2. Always a builder, whatever else the cell says: the build skill, an AI build agent, "the builder", "the author",
#    whoever wrote or built it.
BUILDER_RX = re.compile(
    r"\bbuild-story\b|\bclaude\b"
    r"|\b(?:ai|llm|build|builder|coding|code)\s+(?:agents?|models?|assistants?|bots?)\b"
    r"|\b(?:the|an)\s+(?:ai|model)\b|^\W*(?:an?\s+|the\s+)?(?:ai|agent|model|builders?|authors?)\W*$"
    r"|\b(?:that|who|whoever|which)\s+(?:built|wrote|coded|implemented|authored)\b"
    r"|\b(?:the|its|a|same)\s+builders?\b|\b(?:the|its|same|original|code|story)\s+authors?\b", re.I)
# 3. A builder unless the cell says they did not build it ("a developer from another team, did not build it").
BUILD_ROLE_RX = re.compile(r'\b(?:developers?|devs?|programmers?|coders?|implementers?)\b', re.I)
NOT_BUILDER_WORDS = r"non-builder|did not build|didn't build|not a builder|not the builder|never built|built none"

# S08 · a definition-of-done line counts only when it is affirmative ("no tests from the AC" names nothing).
NEGATION = r"(?:\b(?:no|not|never|without|none|skip|skips|skipped|skipping|waive|waives|waived|omit|omits|omitted|optional)\b|n['’]t\b)"
WAIVED = (r"(?:\b(?:not|never)|n['’]t)\s+(?:be\s+)?(?:required|needed|necessary|mandatory|expected|run|written|enforced|checked)\b"
          r"|\boptional\b|\b(?:may|can|might)\s+be\s+(?:skipped|waived|omitted|dropped)\b|\b(?:is|are)\s+(?:skipped|waived|omitted)\b")
NOT_DONE_UNTIL = re.compile(r"(?:\b(?:no\s+\w+|nothing)\s+(?:is|are|counts\s+as)\s+|(?:\bnot|\bnever|n['’]t)\s+(?:be\s+|counted\s+as\s+)?)"
                            r"(?:done|merged|accepted|closed|complete|completed|finished|shipped)\s+(?:until|unless|before|without)\b", re.I)
# S03 / S05 · a reason is a sentence, not a stock phrase; "comes back" names a wave, a release or a trigger.
STOCK_REASON = {'out of scope', 'not in scope', 'no time', 'not enough time', 'not now', 'later', 'deferred', 'descoped', 'postponed',
                'low priority', 'not a priority', 'nice to have', 'not needed', 'backlog', 'cut', 'no capacity', 'next release'}
STOCK_WHEN = {'later', 'someday', 'future', 'in the future', 'eventually', 'soon', 'backlog', 'next', 'not now', 'unknown'}
APPROVAL_RX = re.compile(r'^(?:approved|passed|accepted)\b', re.I)      # a gate decision that passes; "Sent back", "Pending" do not


# ── findings ─────────────────────────────────────────────────────────────────
class Findings:
    def __init__(self):
        self.items = []

    def add(self, rule, grade, where, message, fix=None, quote=None):
        fid = hashlib.sha1(f'{rule}|{where}|{message}'.encode()).hexdigest()[:8]
        if any(f['id'] == fid for f in self.items):
            return
        self.items.append({'id': fid, 'rule': rule, 'grade': grade, 'where': where, 'message': message,
                           'suggested': fix, 'quote': quote, 'source': 'rule'})


# ── reading (same header and section rules as review-doc/tools/check_doc.py) ──────────────────────────────────
def parse(path):
    raw = open(path, encoding='utf-8-sig').read().replace('\r\n', '\n')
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
    sections, cur = {}, None
    for line in body.splitlines():
        h = re.match(r'^##\s+(.*?)\s*$', line)
        if h and not line.startswith('###'):
            cur = h.group(1)
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    return raw, head, {k: '\n'.join(v).strip() for k, v in sections.items()}


def table(text):
    """Rows of the first table in `text` as dicts keyed by lower-cased header, plus the raw header."""
    rows, header = [], None
    for line in text.splitlines():
        if not line.strip().startswith('|'):
            if header is not None and rows:
                break
            continue
        if re.match(r'^\s*\|[\s:\-|]+\|\s*$', line):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if header is None:
            header = [c.lower() for c in cells]
        else:
            rows.append({header[i] if i < len(header) else f'col{i}': c for i, c in enumerate(cells)})
    return rows, header or []


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if k == n or k.startswith(n):
                return v
    return ''


def plain(s):
    return re.sub(r'[*_`]', '', s or '').strip()


def as_date(s):
    """A YYYY-MM-DD string as a date, or None when it is not a calendar date (2026-02-30)."""
    try:
        return dt.date.fromisoformat(s) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', s or '') else None
    except ValueError:
        return None


def cited_rows(text, known):
    """Row ids of the PRD's rules tables that `text` cites, ranges expanded ("RF-01 to RF-12"), in order, once each."""
    prefixes = {k[:2] for k in known}
    out = []

    def add(i):
        if i not in out:
            out.append(i)

    for m in re.finditer(r'\b([A-Z]{2})-(\d{2})\b(?!\.\d)(?:\s*(?:to|through|–|—|-)\s*\1-(\d{2})\b(?!\.\d))?', text):
        px, lo, hi = m.group(1), int(m.group(2)), m.group(3)
        if px not in prefixes:
            continue
        if hi is None:
            add(f'{px}-{lo:02d}')
        else:
            span = [k for k in known if k[:2] == px and lo <= int(k[3:]) <= int(hi)]
            for k in span or [f'{px}-{lo:02d}', f'{px}-{int(hi):02d}']:
                add(k)
    return out


def fmt_rows(ids):
    """RF-01, RF-02, RF-03 → "RF-01 to RF-03"; runs shorter than three stay a list."""
    out, i = [], 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1][:2] == ids[i][:2] and int(ids[j + 1][3:]) == int(ids[j][3:]) + 1:
            j += 1
        out += [f'{ids[i]} to {ids[j]}'] if j - i >= 2 else ids[i:j + 1]
        i = j + 1
    return ', '.join(out)


def load_prd_full(path):
    """The PRD's header, requirements and stories, plus `diag`, read through the one PRD reader, `_shared/prd.py`
    (moved there 2026-11-30, G2 owed item 1: this file had its own reader, so a PRD the shared reader refuses could
    pass here). `diag` holds what could not be counted: `bad_priority` (a priority that is not Must, Should, Could or
    Won't), `prd_problems` (every problem the shared reader lists, with the slice rule that owns it: S03 a requirement,
    S04 a story, S10 a criterion, S01 anything else) and `row_ids` (the PRD's table rows). A caller that ignores
    `diag` fails open."""
    prd, probs = P.check_read(path)
    diag = {'bad_priority': [], 'prd_problems': [], 'stray_acs': {}, 'row_ids': []}
    for p in probs:
        kind = P.problem_kind(p)
        where = str(p.get('where') or '')
        rule = ('S04' if kind == 'story' else 'S10' if kind == 'criterion'
                else 'S03' if where.startswith('REQ') or where == 'Requirements' else 'S01')
        diag['prd_problems'].append((rule, p))
    if prd is None:
        return {}, {}, {}, diag
    reqs = {}
    for rid, r in prd['requirements'].items():
        pr_raw = plain(r.get('priority') or '')
        first = re.match(r"[A-Za-z'’]+", pr_raw)
        pr = PRIORITIES.get(first.group(0).lower().replace('’', "'")) if first else None
        if pr is None:
            diag['bad_priority'].append((rid, pr_raw))
        reqs[rid] = {'text': r.get('text', ''), 'priority': pr or pr_raw}
    stories = {}
    for sid, st in prd['stories'].items():
        acs, rows = {}, {}
        for c in st['criteria']:
            if c['id'][3:5] != sid[3:]:
                diag['stray_acs'].setdefault(sid, []).append(c['id'])
                continue
            acs[c['id']] = c['text']
            rows[c['id']] = list(c.get('rows', []))
        stories[sid] = {'title': st['title'], 'reqs': list(st['requirements']), 'acs': acs, 'rows': rows}
    diag['row_ids'] = list(prd['rows'])
    return prd['head'], reqs, stories, diag


def load_prd(path):
    return load_prd_full(path)[:3]


def read_gate(path):
    """A gate record's latest decision. The record is a two-column table with a `Decision` row; an addendum adds a new
    table, so the last one counts. A `| Decision | … |` line that is a table header is not a decision."""
    lines = open(path, encoding='utf-8-sig').read().replace('\r\n', '\n').splitlines()
    decisions = []
    for i, ln in enumerate(lines):
        m = re.match(r'^\s*\|\s*\**Decision\**\s*\|(.*)\|\s*$', ln)
        if not m or '|' in m.group(1) or (i + 1 < len(lines) and SEP_ROW.match(lines[i + 1])):
            continue
        decisions.append(plain(m.group(1)))
    decision = decisions[-1] if decisions else None
    words = any(re.match(r'^\s*>\s*\S', ln) for ln in lines)
    return {'decision': decision, 'passed': bool(decision and APPROVAL_RX.match(decision)), 'owner_words': words}


def repo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while d != '/' and not os.path.isdir(os.path.join(d, 'sdlc')):
        d = os.path.dirname(d)
    return d if d != '/' else None


def resolve_doc(start, rel):
    """A header path is repo-relative (sdlc/ids.md). Fall back to each folder above `start`, so fixtures run in place."""
    root = repo_root(start)
    tries = [os.path.join(root, rel)] if root else []
    d = os.path.dirname(os.path.abspath(start))
    while True:
        tries.append(os.path.join(d, rel))
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    return next((t for t in tries if os.path.exists(t)), None)


def norm(s):
    s = s.translate({0x2019: "'", 0x2018: "'", 0x201c: '"', 0x201d: '"', 0x2013: '-', 0x2014: '-'})
    return re.sub(r'\s+', ' ', re.sub(r'[*_`]', '', s)).strip().lower()


def is_reason(text, confirm_ok=False):
    """A reason is a sentence: at least four words, and not a stock phrase such as "out of scope" or "no time"."""
    t = plain(text)
    if NONE_CELL.match(t) or BLANK_RX.search(t):
        return False
    if CONFIRM_RX.search(t):
        return confirm_ok
    words = re.findall(r"[A-Za-z0-9][\w'’-]*", t)
    return len(words) >= 4 and ' '.join(w.lower() for w in words) not in STOCK_REASON


def is_when(text):
    """"Comes back when" names a wave, a release or a trigger; "later" names nothing."""
    t = plain(text)
    if NONE_CELL.match(t) or BLANK_RX.search(t):
        return False
    return re.sub(r'[^a-z0-9 ]', '', t.lower()).strip() not in STOCK_WHEN


def placeholders(clean):
    """Leftover template text in a line: <person who decides at gate G4>, <label>, {{App name}}. Not HTML, not a link."""
    out = [m.group(0) for m in MUSTACHE_RX.finditer(clean)]
    for m in PLACEHOLDER_RX.finditer(clean):
        inner = m.group(1).strip()
        tag = re.split(r'[\s/]', inner, maxsplit=1)[0].lower()
        if '://' in inner or '@' in inner:
            continue                                    # <https://…>, <name@example.com>
        if tag in HTML_TAGS and (inner.lower() == tag or '=' in inner or inner.endswith('/')):
            continue                                    # <br>, <a href="…">, <br/>
        out.append(m.group(0))
    return out


def is_builder(runner):
    """True when the runner cell names someone who built the story (rule S10)."""
    t = plain(runner)
    says_not = bool(NOT_BUILDER_RX.search(t))
    rest = NOT_BUILDER_RX.sub(' ', t)
    return bool(BUILDER_RX.search(rest)) or (bool(BUILD_ROLE_RX.search(rest)) and not says_not)


def affirmed(text, rx):
    """True when `rx` matches in `text` and that match is not negated: no "no / not / never / without …" in the same
    clause within the three words before it, and no "… are not required / optional / may be skipped" after it."""
    for m in re.finditer(rx, text):
        before = re.split(r'[,;:.()]', text[:m.start()])[-1]
        after = re.split(r'[;.]\s|[;.]$', text[m.end():])[0]
        if not re.search(NEGATION + r"(?:\W+\w[\w'’-]*){0,3}\W*$", before) and not re.search(WAIVED, after):
            return True
    return False


# ── common rules (review-doc's ids; C03 also catches template leftovers, C04 dates that are not on the calendar) ──
def check_common(path, raw, head, sections, today, F):
    for k in HEADER_KEYS:
        if k not in head or head[k] in ('', []):
            F.add('C01', 'Fix', 'header', f'Header field `{k}` is missing.', f'Add `{k}:` to the header (see assets/mvp_slice_template.md).')
    if head.get('doc_type') not in (None, [], 'mvp-slice'):
        F.add('C01', 'Fix', 'header', f'doc_type is "{head.get("doc_type")}", expected "mvp-slice".', 'Set `doc_type: mvp-slice`.')
    for name in REQUIRED:
        if name not in sections:
            F.add('C02', 'Fix', name, f'Section "## {name}" is missing.', f'Add a "## {name}" section.')
        elif not re.sub(r'<!--.*?-->', '', sections[name], flags=re.S).strip():
            F.add('C02', 'Fix', name, f'Section "## {name}" is empty.', 'Fill it, or write `None` and say why.')
    # HTML comments are guidance, not content: blank them out (keeping line numbers) before looking for leftovers
    shown = re.sub(r'<!--.*?(?:-->|\Z)', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), raw, flags=re.S)
    for i, line in enumerate(shown.splitlines(), 1):
        clean = re.sub(r'`[^`]*`', '', line)
        blanks = [] if line.startswith('#') else [m.group(0) for m in BLANK_RX.finditer(clean)]
        for found in blanks + placeholders(clean):
            F.add('C03', 'Fix', f'line {i}', f'"{found}" counts as blank.',
                  'Answer it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        if not CONFIRM_LOOSE.search(line):
            continue
        ms = list(CONFIRM_RX.finditer(line))
        if not ms:
            F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder is missing its owner or date.',
                  'Write it as `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        for m in ms:
            who, date = m.group('who').strip(), m.group('date')
            if not who or who.lower() in ('who', '<who>', 'someone', 'tbd'):
                F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder has no named owner.', 'Name the person who will confirm it.',
                      quote=line.strip()[:160])
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{date}" is not a date.', 'Use YYYY-MM-DD.')
            elif as_date(date) is None:
                F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{date}" is not a calendar date.', 'Use a real date, YYYY-MM-DD.',
                      quote=line.strip()[:160])
            elif as_date(date) < today:
                F.add('C04', 'Check', f'line {i}', f'The confirm-by date {date} has passed.', 'Get the answer, or move the date and say why.',
                      quote=line.strip()[:160])
    # an "Answer by" date in Open questions is a calendar date (2026-02-30 is not)
    for row in table(sections.get('Open questions', ''))[0]:
        by = plain(col(row, 'answer by'))
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', by) and as_date(by) is None:
            F.add('C04', 'Fix', 'Open questions', f'Answer-by date "{by}" is not a calendar date.', 'Use a real date, YYYY-MM-DD.')


# ── the build-order graph ────────────────────────────────────────────────────
def find_cycle(edges):
    """edges: {node: [deps]}. Returns one cycle as a list of nodes (first == last), or None. Deterministic order."""
    state, stack = {}, []

    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in sorted(edges.get(n, [])):
            if d not in edges:
                continue
            if state.get(d) == 1:
                return stack[stack.index(d):] + [d]
            if not state.get(d):
                c = visit(d)
                if c:
                    return c
        stack.pop()
        state[n] = 2
        return None

    for n in sorted(edges):
        if not state.get(n):
            c = visit(n)
            if c:
                return c
    return None


# ── slice rules ──────────────────────────────────────────────────────────────
def check_slice(path, raw, head, sections, F, gates_dir=None):
    prd_rel = head.get('prd') if isinstance(head.get('prd'), str) else None
    prd_p = resolve_doc(path, prd_rel) if prd_rel else None
    if not prd_p:
        fb = os.path.join(os.path.dirname(os.path.abspath(path)), '01-prd.md')
        if prd_rel:
            F.add('S01', 'Fix', 'header', f'PRD `{prd_rel}` not found.', 'Fix the path.')
        prd_p = fb if os.path.exists(fb) else None
    if not prd_p:
        print('!! no PRD found (header `prd:` or ./01-prd.md): nothing to slice', file=sys.stderr); sys.exit(2)
    phead, reqs, stories, diag = load_prd_full(prd_p)
    if not stories:
        print(f'!! {prd_p} has no ST-nn stories', file=sys.stderr); sys.exit(2)
    if phead.get('status') != 'approved':
        F.add('S01', 'Fix', 'header', 'The PRD is not approved: G2 has not passed.', 'Pass G2 (and G3) before the slice goes to G4.')
    # S01 · G3 passed: the gate record beside the slice holds a decision that is an approval
    gate_p = os.path.join(gates_dir or os.path.join(os.path.dirname(os.path.abspath(path)), 'gates'), 'G3.md')
    g3 = 'no record'
    if not os.path.exists(gate_p):
        F.add('S01', 'Fix', 'gates/G3.md', 'Gate G3 has no record (gates/G3.md not found): the prototype walkthrough has not passed.',
              'Pass G3 first; the owner\'s words and decision go in docs/<app>/gates/G3.md.')
    else:
        gate = read_gate(gate_p)
        g3 = 'passed' if gate['passed'] else 'not passed'
        if gate['decision'] is None:
            F.add('S01', 'Fix', 'gates/G3.md', 'The G3 record has no `| Decision | … |` row.', 'Record the owner\'s decision at G3.')
        elif not gate['passed']:
            F.add('S01', 'Fix', 'gates/G3.md', f'G3 has not passed: its decision is "{gate["decision"][:80]}".',
                  'A passed gate\'s decision starts with "Approved". Resolve what G3 sent back before slicing.')
        elif not gate['owner_words']:
            F.add('S01', 'Check', 'gates/G3.md', 'The G3 record quotes no words of the owner (no `> "…"` line).',
                  'A gate is passed by the owner\'s words; add them to the record.')
    # a PRD part that could not be read is a finding, never a silent zero
    if not reqs:
        F.add('S03', 'Fix', 'PRD', 'No REQ-nn row could be read from the PRD\'s "## Requirements" table, so Must coverage cannot be computed.',
              'The table needs one row per requirement with its REQ-nn id and a Priority column.')
    for rid, pr in diag['bad_priority']:
        F.add('S03', 'Fix', rid, f'{rid} has priority "{pr}" in the PRD, which is not Must, Should or Could; it cannot be counted.',
              'Fix the Priority cell in the PRD.')
    lead = {'S03': 'PRD requirement that cannot be read, so Must coverage cannot be computed: ',
            'S04': 'PRD story that has no valid ST-nn id or block, so it cannot be put in or out: ',
            'S10': 'PRD criterion that cannot be read as a criterion of its story: ',
            'S01': 'The shared PRD reader (_shared/prd.py) refuses the PRD: '}
    for rule, p in diag['prd_problems']:
        F.add(rule, 'Fix', str(p.get('where') or 'PRD')[:40], lead[rule] + P.problem_text(p),
              'Fix the PRD (write-prd), then rerun: the slice is never checked against a PRD the build tools can\'t read.')
    if isinstance(head.get('app'), str) and isinstance(phead.get('app'), str) and head['app'] != phead['app']:
        F.add('S01', 'Fix', 'header', f'The slice is for app "{head["app"]}" but its PRD is for "{phead["app"]}".', 'Point `prd:` at this app\'s PRD.')
    if head.get('status') == 'approved':
        F.add('S01', 'Check', 'header', 'status is approved: only the owner\'s words at G4 change it.', 'Check docs/<app>/gates/G4.md holds the owner\'s words.')

    # S02 · in/out stories exist and match the PRD · S04 · each story exactly once
    def story_rows(sec, label):
        out = {}
        for r in table(sections.get(sec, ''))[0]:
            cell = col(r, 'st', 'story', 'id')
            if NONE_CELL.match(cell):
                continue
            m = re.fullmatch(r'(ST-\d{2})', cell)
            if not m:
                F.add('S02', 'Fix', sec, f'"{cell}" in {label} is not an ST-nn id.', 'One story per row, first column ST-nn.')
                continue
            sid = m.group(1)
            if sid in out:
                F.add('S04', 'Fix', sid, f'{sid} is listed twice in {label}.', 'List each story once.')
            out[sid] = r
            if sid not in stories:
                F.add('S02', 'Fix', sid, f'{sid} is in {label} but not in the PRD.', 'Slice only stories the approved PRD has; a new story is a PRD change.')
                continue
            title = col(r, 'title')
            for name, cell in (('title', title), ('requirement', col(r, 'requirement')), ('priority', col(r, 'priority'))):
                if not plain(cell):
                    F.add('S02', 'Fix', sid, f'{sid} has no {name} in {label}.', f'Copy the {name} from the PRD.')
            if title and norm(title) != norm(stories[sid]['title']):
                F.add('S02', 'Check', sid, f'{sid} title "{title}" differs from the PRD ("{stories[sid]["title"]}").', 'Copy the PRD title so readers and tools match.')
            rq = re.findall(r'REQ-\d{2}', col(r, 'requirement'))
            if rq and set(rq) != set(stories[sid]['reqs']):
                F.add('S02', 'Fix', sid, f'{sid} requirement {", ".join(rq)} differs from the PRD ({", ".join(stories[sid]["reqs"]) or "none"}).',
                      'Copy the requirement from the PRD.')
            pr = plain(col(r, 'priority'))
            prd_pr = sorted({reqs[q]['priority'] for q in stories[sid]['reqs'] if q in reqs})
            if pr and prd_pr and pr not in prd_pr:
                F.add('S02', 'Fix', sid, f'{sid} priority "{pr}" differs from the PRD ({", ".join(prd_pr)}).', 'Copy the priority from the PRD; a change is a PRD change.')
        return out

    ins, outs = story_rows('Stories in', 'Stories in'), story_rows('Stories out', 'Stories out')
    for s in sorted(set(ins) & set(outs)):
        F.add('S04', 'Fix', s, f'{s} is both in and out.', 'Decide: keep it in one table.')
    for s in stories:
        if s not in ins and s not in outs:
            F.add('S04', 'Fix', s, f'{s} ({stories[s]["title"]}) is neither in nor out.', 'Add it to Stories in, or to Stories out with a reason.')
    if not ins:
        F.add('S04', 'Fix', 'Stories in', 'No story is in MVP 1.', 'Put at least one end-to-end path in.')

    # S05 · every out row has a reason, and a reason is a sentence
    for s, r in outs.items():
        reason = col(r, 'reason')
        if NONE_CELL.match(plain(reason)) or BLANK_RX.search(reason):
            F.add('S05', 'Fix', s, f'{s} is out with no reason.', 'Say why it waits (what it costs, what it blocks), in the owner\'s words.')
        elif not is_reason(reason, confirm_ok=True):
            F.add('S05', 'Fix', s, f'{s} is out with "{plain(reason)[:40]}", which is not a reason.',
                  'A reason is a sentence: what waiting costs or unblocks, and who decided.')
        back = col(r, 'comes back', 'back', 'when')
        if NONE_CELL.match(plain(back)):
            F.add('S05', 'Check', s, f'{s} does not say when it comes back.', 'Name the release or the trigger (a metric, a date, a decision).')

    # S03 · no Must is dropped silently. A Must story may wait, when its Stories out row holds the owner's reason
    #       (a sentence) and the wave or release it moves to. That is a Check the owner signs at G4, never a Fix.
    must_out = []
    for rid, rq in reqs.items():
        if rq['priority'] != 'Must':
            continue
        its = [s for s in stories if rid in stories[s]['reqs']]
        if not its:
            F.add('S03', 'Fix', rid, f'Must {rid} ({rq["text"][:60]}) has no story in the PRD, so nothing can carry it into MVP 1.',
                  'That is a PRD defect: give the requirement a story (back through G2).')
            continue
        waiting = [s for s in its if s not in ins]
        if not waiting:
            continue
        gaps = 0
        for s in waiting:
            row = outs.get(s)
            why = ('is not in Stories out' if row is None
                   else 'has no reason that is a sentence' if not is_reason(col(row, 'reason'))
                   else 'does not name the wave or release it moves to' if not is_when(col(row, 'comes back', 'back', 'when'))
                   else None)
            if why:
                gaps += 1
                F.add('S03', 'Fix', rid, f'Must {rid} ({rq["text"][:60]}): {s} is not in MVP 1 and {why}.',
                      f'Put {s} in, or give its Stories out row the owner\'s reason (a sentence) and the wave or release it moves to.')
        if gaps:
            continue
        whole = len(waiting) == len(its)
        to = '; '.join(dict.fromkeys(plain(col(outs[s], 'comes back', 'back', 'when')) for s in waiting))
        must_out.append({'req': rid, 'out': waiting, 'in': [s for s in its if s in ins], 'whole': whole,
                         'reasons': {s: plain(col(outs[s], 'reason')) for s in waiting}, 'moves_to': to})
        F.add('S03', 'Check', rid, f'Must {rid} is {"out of" if whole else "only partly in"} MVP 1: {", ".join(waiting)} {"waits" if len(waiting) == 1 else "wait"} for "{to[:80]}".',
              'Not a defect: the owner signs each Must that waits at G4, and the G4 record lists it with its reason.')

    # S06 · build order
    rows, header = table(sections.get('Build order', ''))
    for need in ('order', 'st', 'title', 'depends on', 'workstream'):
        if header and need not in header:
            F.add('S06', 'Fix', 'Build order', f'The build-order table has no "{need}" column.', 'Columns: Order | ST | Title | Depends on | Workstream.')
    order, deps, seen_orders, other_deps = {}, {}, [], {}
    for r in rows:
        sid, o = plain(col(r, 'st')), plain(col(r, 'order'))
        if not re.fullmatch(r'ST-\d{2}', sid):
            F.add('S06', 'Fix', 'Build order', f'"{sid}" is not an ST-nn id.', 'One story per row.')
            continue
        if not re.fullmatch(r'\d+', o):
            F.add('S06', 'Fix', sid, f'{sid} order "{o}" is not a whole number.', 'Number the rows 1, 2, 3…')
            continue
        if sid in order:
            F.add('S06', 'Fix', sid, f'{sid} appears twice in the build order.', 'List each in-story once.')
        order[sid] = int(o)
        seen_orders.append(int(o))
        title = col(r, 'title')
        if sid in stories and not plain(title):
            F.add('S06', 'Fix', sid, f'{sid} has no title in the build order.', f'Copy the PRD title: "{stories[sid]["title"]}".')
        elif sid in stories and norm(title) != norm(stories[sid]['title']):
            F.add('S06', 'Fix', sid, f'{sid} title "{plain(title)}" in the build order differs from the PRD ("{stories[sid]["title"]}").',
                  'Copy the PRD title. The PRD is the source: --order and plan-program print its title, not this one.')
        cell = re.sub(r'\([^)]*\)', ' ', plain(col(r, 'depends on', 'depends')))        # "(needs the booking table)" is a note
        ID = r'\b(?:ST-\d{2}|DEP-\d{2}|ADR-\d{3})(?!\d)'
        ds = [d for d in re.findall(ID, cell) if d.startswith('ST-')]
        other_deps[sid] = [d for d in dict.fromkeys(re.findall(ID, cell)) if not d.startswith('ST-')]
        other = re.sub(ID + r'|[,;]|\band\b', ' ', cell, flags=re.I).strip()
        for tok in re.findall(r'\b[A-Za-z]{2,3}-\d+\b', other):
            F.add('S06', 'Fix', sid, f'{sid} depends on "{tok}", which is not an ST-nn, DEP-nn or ADR-nnn id.', 'Write the id in full (ST-01, DEP-03, ADR-002).')
        other = re.sub(r'\b[A-Za-z]{2,3}-\d+\b', '', other).strip()
        if other and not NONE_CELL.match(other):
            F.add('S06', 'Check', sid, f'{sid} depends on "{other[:60]}", which is not an id.', 'Name ST-nn (another story), DEP-nn (owed by another team) or ADR-nnn, or write —.')
        deps[sid] = list(dict.fromkeys(ds))
        ws = col(r, 'workstream')
        if not re.search(r'\bWS-\d{2}\b', ws):
            F.add('S06', 'Check', sid, f'{sid} workstream "{ws}" is not a WS-nn id.', 'Name the workstream as WS-nn (plan-program reads it).')
        if sid not in ins:
            F.add('S06', 'Fix', sid, f'{sid} is in the build order but not in Stories in.', 'Build only in-stories.')
    if sorted(seen_orders) != list(range(1, len(seen_orders) + 1)):
        F.add('S06', 'Fix', 'Build order', f'Order numbers {sorted(seen_orders)} are not 1 to {len(seen_orders)} with no gaps or repeats.', 'Number the rows 1, 2, 3…')
    for s in ins:
        if s not in order:
            F.add('S06', 'Fix', s, f'In-story {s} is not in the build order.', 'Give it a row and its dependencies.')
    for s, ds in deps.items():
        for d in ds:
            if d == s:
                F.add('S06', 'Fix', s, f'{s} depends on itself.', 'Remove it.')
            elif d not in ins:
                F.add('S06', 'Fix', s, f'{s} depends on {d}, which is not in MVP 1.', f'Put {d} in, or break the dependency and say how.')
            elif d in order and s in order and order[d] >= order[s]:
                F.add('S06', 'Fix', s, f'{s} (order {order[s]}) is built before or with its dependency {d} (order {order[d]}).',
                      f'Move {d} earlier than {s}.')
    cyc = find_cycle({s: [d for d in ds if d != s] for s, ds in deps.items()})
    if cyc:
        F.add('S06', 'Fix', 'Build order', f'The build order has a cycle: {" → ".join(cyc)}.', 'Break the cycle: split a story, or drop one dependency and say how.')

    # S12 · a drop order does not strand what stays (2026-11-30, corrections: the maker's drop order "let ST-09 and
    # ST-05 drop, though ST-07, ST-20 and G1 condition C1 need ST-09"; proposed rule: "list each candidate's in-story
    # dependents from the criteria text, not only from the build order"). Read only when the Cut line has one:
    # numbered `1. ST-nn` items in a paragraph that says "drop order", and sentences that say "never drop(s)".
    cut = sections.get('Cut line', '')
    para = next((pp for pp in re.split(r'\n\s*\n', cut) if re.search(r'drop order', pp, re.I)), '')
    drop_list = list(dict.fromkeys(re.findall(r'(?<![\d.])\d+\.\s+\**(ST-\d{2})\b', para)))
    never = set()
    for sent in re.split(r'(?<=[.!?])\s+(?=[A-Z*])', re.sub(r'\s+', ' ', cut)):
        if re.search(r'\bnever\s+drops?\b', sent, re.I):
            never |= set(re.findall(r'\bST-\d{2}\b', sent))
    for d in drop_list:
        if d not in ins:
            F.add('S12', 'Fix', d, f'{d} is in the drop order but not in Stories in.', 'Only an in-story can drop.')
            continue
        if d in never:
            F.add('S12', 'Fix', d, f'{d} is in the drop order and is also said to never drop.', 'Take it out of one of the two.')
        n = d[3:]
        cites = re.compile(rf'\b(?:ST-{n}|AC-{n}\.\d+)\b')
        later = drop_list[drop_list.index(d) + 1:]
        for s2 in ins:
            if s2 == d or s2 not in stories:
                continue
            why = [f'its build order depends on {d}'] if d in deps.get(s2, []) else []
            why += [a for a, t in stories[s2]['acs'].items() if cites.search(t)]
            for w in why:
                ac = w if w.startswith('AC-') else None
                if ac and re.search(rf'\b{re.escape(ac)}\b', cut):
                    F.add('S12', 'Note', ac, f'{ac} ({s2}) names {d}, which can drop; the Cut line names {ac}, so the drop '
                          'amends it.', 'Nothing to do: when the drop happens, its change request amends this criterion.')
                    continue
                what = f'{ac} names {d}' if ac else f'{s2}: {w}'
                if s2 in never:
                    F.add('S12', 'Fix', ac or s2, f'Dropping {d} strands {s2}, which never drops: {what}.',
                          f'Take {d} out of the drop order, or name {ac or s2} in the Cut line as amended when {d} drops.')
                else:
                    F.add('S12', 'Check', ac or s2, f'Dropping {d} strands {s2}{" (it drops later)" if s2 in later else ""}: {what}.',
                          f'Drop {s2} first, or name {ac or s2} in the Cut line as amended when {d} drops.')

    # S07 · risks have an owner
    rrows, _ = table(sections.get('Risks', ''))
    rrows = [r for r in rrows if any(v.strip() for v in r.values())]
    if not rrows:
        F.add('S07', 'Fix', 'Risks', 'No risk row.', 'Add | Risk | Owner | Mitigation | with at least the riskiest unknown.')
    for i, r in enumerate(rrows, 1):
        if NONE_CELL.match(plain(col(r, 'owner'))) or plain(col(r, 'owner')).lower() in ('someone', 'somebody', 'anyone', 'everyone', 'all', 'we', 'the team', 'team'):
            F.add('S07', 'Fix', f'Risks row {i}', f'Risk "{col(r, "risk")[:50]}" has no owner.', 'Name the person or role who will act on it.')
        if NONE_CELL.match(col(r, 'mitigation')):
            F.add('S07', 'Check', f'Risks row {i}', f'Risk "{col(r, "risk")[:50]}" has no mitigation.', 'Say what lowers it, or the trigger that makes the owner act.')

    # S08 · definition of done: each part named affirmatively, in one line of the list
    dod = re.sub(r'<!--.*?-->', '', sections.get('Definition of done', ''), flags=re.S)
    if dod.strip():
        items = []
        for line in dod.splitlines():
            if re.match(r'\s*(?:[-*+]|\d+[.)])\s', line) or not items or not line.strip():
                items.append(line)
            else:
                items[-1] += ' ' + line.strip()               # a wrapped bullet
        items = [NOT_DONE_UNTIL.sub(' requires ', i.lower()) for i in items if i.strip()]   # "not done until …" is a requirement
        # "tests named by AC": a test word, a naming word and an AC word in one clause (the trace's "AC → test" chain is not one)
        AC_WORDS = r'(?:\bacs?\b|\bac[- ]ids?\b|\bac-\d|\bac-nn|acceptance criteri\w+)'
        NAMING = r'\b(?:nam(?:e|ed|es|ing)|cit(?:e|es|ed|ing)|starts?|begins?|carr(?:y|ies)|prefix(?:ed)?|titled|label(?:l?ed)?)\b'
        NAMED_BY_AC = r'\btests?\b[^.;→]*?' + NAMING + r'[^.;→]*?' + AC_WORDS + r'|' + AC_WORDS + r'[^.;→]*?' + NAMING + r'[^.;→]*?\btests?\b'
        FRESH = r'\bfresh\b|(?:never|not)\s+(?:by\s+)?(?:the|its)\s+author'
        need = [('tests written from the acceptance criteria, named by AC id', lambda i: affirmed(i, NAMED_BY_AC)),
                ('review-code', lambda i: affirmed(i, r'review-code')),
                ('a fresh reviewer, never the author', lambda i: 'review' in i and affirmed(i, FRESH)),
                ('the trace reading N of N (requirement → story → AC → test → commit)',
                 lambda i: affirmed(i, r'\btrace') and re.search(r'\b(?:n|\d+)\s+of\s+(?:n|\d+)\b', i))]
        for what, ok in need:
            if not any(ok(i) for i in items):
                F.add('S08', 'Fix', 'Definition of done', f'The definition of done does not name {what}.',
                      f'Add a line that says it affirmatively ("no …" and "not …" name nothing): {what}.')

    # S09 · release criteria for G5
    rel = sections.get('Release criteria', '').lower()
    if rel:
        need = [('UAT', 'uat' in rel), ('one UAT step per acceptance criterion', re.search(r'step (?:per|for (?:each|every)) (?:ac\b|acceptance)|(?:each|every) (?:ac\b|acceptance criteri\w+)[^.\n]*\bstep\b', rel)),
                ('a runner who did not build it', re.search(NOT_BUILDER_WORDS, rel)),
                ('one end-to-end pass', re.search(r'end[- ]to[- ]end', rel)), ('the G5 go / no-go owner', 'g5' in rel or 'no-go' in rel)]
        for what, ok in need:
            if not ok:
                F.add('S09', 'Fix', 'Release criteria', f'The release criteria do not name {what}.', f'Add a line for {what}.')

    # S10 · UAT plan: one step per AC of every in-story, run by someone who did not build it, plus an end-to-end pass
    urows, _ = table(sections.get('UAT plan', ''))
    seen_ac, step_of = {}, {}
    for r in urows:
        ac = col(r, 'ac')
        acs = list(dict.fromkeys(re.findall(r'AC-\d{2}\.\d+', ac)))
        if not acs:
            continue
        where = ', '.join(acs)
        if len(acs) > 1:
            F.add('S10', 'Fix', where, f'One UAT row covers {len(acs)} criteria ({where}).', 'One step per AC: give each criterion its own row.')
        for a in acs:
            seen_ac[a] = seen_ac.get(a, 0) + 1
            step_of.setdefault(a, r)
            st = 'ST-' + a[3:5]
            if st not in stories or a not in stories[st]['acs']:
                F.add('S10', 'Fix', a, f'UAT step for {a}: no such criterion in the PRD.', 'Use the PRD\'s AC ids (check_slice.py --uat-stub prints them).')
            elif st not in ins:
                F.add('S10', 'Fix', a, f'UAT step for {a}, but {st} is not in MVP 1.', 'Drop the step, or put the story in.')
        if NONE_CELL.match(plain(col(r, 'what', 'step text', 'does'))):
            F.add('S10', 'Fix', where, 'The UAT step does not say what the tester does and sees.', 'Write the step: the action, then what must be seen.')
        runner = col(r, 'run by', 'runner', 'tester')
        if NONE_CELL.match(plain(runner)):
            F.add('S10', 'Fix', where, 'The UAT step has no runner.', 'Name the role (or person) who did not build it.')
        elif not CONFIRM_RX.search(runner) and is_builder(runner):
            F.add('S10', 'Fix', where, f'UAT runner "{plain(runner)}" built the story.',
                  'UAT is run by a role that did not build it: never the build agent, the developer or the author.')
    for a, n in seen_ac.items():
        if n > 1:
            F.add('S10', 'Check', a, f'{a} has {n} UAT steps.', 'One step per AC; put variations in the step text.')
    for s in ins:
        if s in stories:
            if not stories[s]['acs']:
                F.add('S10', 'Fix', s, f'No acceptance criterion of {s} could be read from the PRD, so UAT cannot cover it.',
                      'Each criterion starts its own line in the story block: `- **AC-nn.m** Given … When … Then …`.')
            for a in diag['stray_acs'].get(s, []):
                F.add('S10', 'Fix', a, f'The PRD lists {a} under {s}; it was not read as a criterion of {s}.', 'Fix the AC id in the PRD.')
            for a in stories[s]['acs']:
                if a not in seen_ac:
                    F.add('S10', 'Fix', a, f'{a} ({s}) has no UAT step.', 'Add a row (check_slice.py --uat-stub prints them).')
                    continue
                cites = stories[s]['rows'].get(a, [])
                named = cited_rows(' '.join(step_of[a].values()), diag['row_ids'])
                missing = [x for x in cites if x not in named]
                if missing:
                    F.add('S10', 'Check', a, f'The UAT step for {a} does not name {fmt_rows(missing)}, which the criterion cites.',
                          'Each cited table row is a case the tester runs: name the rows in the step (--uat-stub prints them).')
    uat = sections.get('UAT plan', '')
    e2e = re.search(r'(?im)^\s*[-*]?\s*\**end[- ]to[- ]end pass\**\s*:(.*)$', uat)
    if uat and not e2e:
        F.add('S10', 'Fix', 'UAT plan', 'No end-to-end pass line.', 'Add "End-to-end pass: <stories in order> · run by <role>".')
    elif e2e:
        by = re.search(r'\brun\s+by\b\s*:?\s*(.*)$', e2e.group(1), re.I)
        if not by or NONE_CELL.match(plain(by.group(1))):
            F.add('S10', 'Fix', 'UAT plan', 'The end-to-end pass has no runner.', 'End the line with "· run by <role who did not build it>".')
        elif not CONFIRM_RX.search(by.group(1)) and is_builder(by.group(1)):
            F.add('S10', 'Fix', 'UAT plan', f'End-to-end runner "{plain(by.group(1))}" built the story.',
                  'The end-to-end pass is run by a role that did not build it.')

    # S11 · change control after G4
    cc = sections.get('Change control', '')
    if cc:
        low = cc.lower()
        need = [('the CR-nn id', re.search(r'cr-nn|cr-\d{2}', low)), ('the computed critical-path impact', 'critical path' in low or 'critical-path' in low),
                ('that the owner decides', 'owner' in low and 'decid' in low)]
        for what, ok in need:
            if not ok:
                F.add('S11', 'Fix', 'Change control', f'The change-control rule does not name {what}.', f'Add {what}.')
        for r in table(cc)[0]:
            cid = col(r, 'id', 'cr')
            if NONE_CELL.match(cid):
                continue
            if not re.fullmatch(r'CR-\d{2}', cid):
                F.add('S11', 'Fix', 'Change control', f'"{cid}" is not a CR-nn id.', 'Number change requests CR-01, CR-02…')
                continue
            if NONE_CELL.match(col(r, 'impact', 'critical')):
                F.add('S11', 'Fix', cid, f'{cid} has no critical-path impact.', 'Paste the impact run-program computed (days, and which milestone moves).')
            if NONE_CELL.match(plain(col(r, 'decision', 'decided'))) or plain(col(r, 'decision', 'decided')).lower().rstrip('.') in ('pending', 'open', 'undecided', 'not decided', 'to be decided'):
                F.add('S11', 'Fix', cid, f'{cid} has no decision.', 'Write the owner\'s decision and date, or `confirm — <owner>, by <date>`.')

    must = [r for r in reqs if reqs[r]['priority'] == 'Must']
    must_in = [r for r in must if any(r in stories[s]['reqs'] for s in ins if s in stories)]
    in_acs = sum(len(stories[s]['acs']) for s in ins if s in stories)
    stats = {'stories': len(stories), 'in': len([s for s in ins if s in stories]), 'out': len([s for s in outs if s in stories]),
             'must': len(must), 'must_in': len(must_in), 'acs_in': in_acs,
             'uat_covered': len([a for s in ins if s in stories for a in stories[s]['acs'] if a in seen_ac]),
             'cycle': bool(cyc), 'cycle_path': cyc or [], 'must_out': len([m for m in must_out if m['whole']]),
             'must_partial': len([m for m in must_out if not m['whole']]), 'must_waiting': must_out, 'g3': g3}
    build = [{'order': order[s], 'st': s, 'title': stories.get(s, {}).get('title', ''), 'depends_on': deps.get(s, []),
              'deps': [d for d in other_deps.get(s, []) if d.startswith('DEP-')], 'adrs': [d for d in other_deps.get(s, []) if d.startswith('ADR-')],
              'workstream': (re.search(r'WS-\d{2}', col(next(r for r in rows if plain(col(r, 'st')) == s), 'workstream')) or [None])[0]}
             for s in sorted(order, key=order.get)]
    return stats, stories, ins, build, os.path.relpath(prd_p, os.path.dirname(os.path.abspath(path)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('slice')
    ap.add_argument('--json')
    ap.add_argument('--today')
    ap.add_argument('--uat-stub', action='store_true')
    ap.add_argument('--order', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--gates', help='folder that holds G3.md (default: gates/ beside the slice)')
    a = ap.parse_args()
    if not os.path.exists(a.slice):
        print(f'!! {a.slice} not found', file=sys.stderr); sys.exit(2)
    today = as_date(a.today) if a.today else dt.date.today()
    if today is None:
        print(f'!! --today "{a.today}" is not a calendar date (YYYY-MM-DD)', file=sys.stderr); sys.exit(2)
    raw, head, sections = parse(a.slice)
    F = Findings()
    check_common(a.slice, raw, head, sections, today, F)
    stats, stories, ins, build, prd = check_slice(a.slice, raw, head, sections, F, a.gates)
    waiting = stats.pop('must_waiting')
    if (a.uat_stub or a.order) and stats['cycle']:
        print(f'!! the build order has a cycle: {" → ".join(stats["cycle_path"])}. There is no order to print; break the cycle first.',
              file=sys.stderr)
        sys.exit(1)
    if a.uat_stub:
        # one row per AC of every in-story, in build order; the AC cell also cites the table rows the criterion cites
        print('| Step | AC | What the tester does and sees | Run by |\n|---|---|---|---|')
        n = 0
        built = [b['st'] for b in build]
        for s in built + sorted(x for x in ins if x not in built):     # build order first, so UAT follows the build
            for ac, text in stories.get(s, {}).get('acs', {}).items():
                n += 1
                rows = stories[s]['rows'].get(ac, [])
                cite = f'{ac} ({fmt_rows(rows)})' if rows else ac
                print(f'| {n} | {cite} | {re.sub(r"[*|]", "", text)} | <runner role> |')
        return
    if a.order:
        print(json.dumps(build, indent=1, ensure_ascii=False))
        return
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    status = 'Needs work' if counts['Fix'] else 'Rules pass'
    out = {'schema': 'check-slice/1', 'slice': a.slice, 'prd': prd, 'checked_on': today.isoformat(), 'status': status,
           'counts': counts, 'coverage': stats, 'must_out': waiting, 'build_order': build, 'findings': F.items}
    if a.json:
        tmp = a.json + '.tmp'
        json.dump(out, open(tmp, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        os.replace(tmp, a.json)
    if not a.quiet:
        print(f'{status}: Fix {counts["Fix"]} · Check {counts["Check"]} · stories in {stats["in"]} / out {stats["out"]} of {stats["stories"]}'
              f' · Must in {stats["must_in"]} of {stats["must"]} · UAT {stats["uat_covered"]} of {stats["acs_in"]} ACs'
              f' · cycle {"yes" if stats["cycle"] else "no"} · judgments not run'
              + (f' · {len(waiting)} Must {"waits" if len(waiting) == 1 else "wait"} (out or partly in): the owner signs at G4' if waiting else '')
              + ('' if stats['g3'] == 'passed' else f' · G3 {stats["g3"]}'))
        for g in ('Fix', 'Check'):
            for f in F.items:
                if f['grade'] == g:
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
    sys.exit(0 if status == 'Rules pass' else 1)


if __name__ == '__main__':
    main()
