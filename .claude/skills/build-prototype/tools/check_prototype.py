#!/usr/bin/env python3
"""build-prototype's rule checks. Deterministic: same prototype in, same findings out. Python 3 stdlib only.

  check_prototype.py docs/<app>/prototype                   rule checks, summary and findings to stdout
  check_prototype.py docs/<app>/prototype --json out.json    also write them as JSON (schema check-prototype/1)
  check_prototype.py docs/<app>/prototype --today YYYY-MM-DD pin the date (tests)

It reads the prototype folder, its WALKTHROUGH.md (whose header names the PRD and the wireframes), the PRD and the
wireframes, and checks what code can decide. Rule ids are PT01–PT10 (P01–P08 are review-doc's PRD rules) plus the
common C03/C04 placeholder rules from review-doc. Full rule list: ../reference/review_rules.md.

Grades: Fix = the gate sends it back · Check = worth a look. Status: Rules pass (no Fix) · Needs work (any Fix).
A rule-only run never says Ready: the judgment criteria are review-doc's job. The script never edits the prototype.
Exit code: 0 Rules pass, 1 Needs work, 2 the prototype folder or the PRD could not be read.
"""
import argparse, datetime as dt, hashlib, html.parser, json, os, re, sys
from urllib.parse import unquote

FOOTER = 'Independent work, not affiliated with Walmart.'
PALETTE_HEX = re.compile(r'#(0053e2|001e60|ffc220)(?:[0-9a-f]{2})?(?![0-9a-f])', re.I)        # with or without alpha
PALETTE_RGB = {(0, 83, 226), (0, 30, 96), (255, 194, 32)}
RGB_RX = re.compile(r'rgba?\(\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})')              # commas or spaces
TEXT_EXT = {'.html', '.htm', '.css', '.js', '.mjs', '.json', '.webmanifest', '.svg', '.md', '.txt'}
CODE_EXT = {'.html', '.htm', '.css', '.js', '.mjs', '.svg'}
FONT_EXT = {'.woff', '.woff2', '.ttf', '.otf', '.eot'}
SVG_NUMBERS_RX = re.compile(r'''\b(?:d|points|viewBox|transform|values)\s*=\s*(?:"[^"]*"|'[^']*')''')   # path data is not a phone number
# walmart and wordmark anywhere in a name; spark only as a word of its own (spark-logo, walmartSpark), not sparkline
BRAND_NAME_RX = re.compile(r'[Ww][Aa][Ll][Mm][Aa][Rr][Tt]|[Ww][Oo][Rr][Dd][Mm][Aa][Rr][Kk]'
                           r'|(?<![A-Za-z])[Ss]park(?![a-z])|(?<=[a-z])Spark(?![a-z])|(?<![A-Za-z])SPARK(?![A-Za-z])')
WALMART_RX = re.compile(r'walmart', re.I)
EVERYDAY_RX = re.compile(r'everyday\s*-?\s*sans', re.I)
EMAIL_RX = re.compile(r'(?<![\w.%+-])[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})')
SAFE_EMAIL_DOMAIN = re.compile(r'(?:^|\.)example\.(?:com|org|net)$|\.(?:example|test|invalid|localhost)$', re.I)
# icon@2x.png is a file name, not an address: the "domain" ends in a file extension or starts with a pixel density
FILE_EXT_RX = re.compile(r'\.(?:png|jpe?g|gif|svg|webp|avif|ico|bmp|css|m?js|json|html?|md|txt|pdf|woff2?|ttf|otf|map|webmanifest|mp4|webm)$', re.I)
DENSITY_RX = re.compile(r'^[1-9]x\.', re.I)
PHONE_RXS = [
    re.compile(r'(?<![\w#.\-+])(?:\+1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])'),   # US style
    re.compile(r'(?<![\w#+])\+\d{1,3}(?:[\s.-]?\(?\d{2,4}\)?){2,5}(?![\w-])'),                          # international
]
FICTIONAL_PHONE = re.compile(r'555[\s.-]?01\d\d')          # 555-0100…0199 is reserved for fiction
# A number that directly follows a reference label is a reference, not a phone number ("Confirmation 482-915-3307").
# A phone word just before it wins ("Phone number 415-…", "Confirmation line: call 415-…").
REF_LABEL_RX = re.compile(r'(?:confirmation|booking|reservation|reference|ref|record|locator|pnr|ticket|itinerary|order|invoice'
                          r'|receipt|case|claim|tracking|cost\s+cent(?:er|re))\b(?:\s+(?:reference|ref|number|no|code|id|locator)\b){0,2}[\s.:#-]*$', re.I)
PHONE_WORD_RX = re.compile(r'\b(?:call|phone|tel|telephone|mobile|fax|dial|sms|whatsapp|hotline|helpline)\b', re.I)
# XML namespace names look like URLs and are never fetched: createElementNS("http://www.w3.org/2000/svg", …)
XML_NS_RX = re.compile(r'http://www\.w3\.org/(?:2000/svg|1999/xlink|1999/xhtml|1998/Math/MathML|XML/1998/namespace|2000/xmlns/)(?![\w/.-])')
URL_LITERAL_RX = re.compile(r'(?:https?|wss?|ftp)://', re.I)      # any scheme fragment, so "https://" + host is caught too
PROTO_REL_RX = re.compile(r'''['"`(]\s*//[A-Za-z0-9-]+\.[A-Za-z]''')
REMOTE_VALUE_RX = re.compile(r'^\s*(?:[a-z][a-z0-9+.-]*:|//)', re.I)
NET_JS = [(re.compile(r'\bfetch\s*\('), 'fetch()'), (re.compile(r'\bXMLHttpRequest\b'), 'XMLHttpRequest'),
          (re.compile(r'\bnew\s+WebSocket\b'), 'WebSocket'), (re.compile(r'\bEventSource\b'), 'EventSource'),
          (re.compile(r'\bsendBeacon\b'), 'sendBeacon'), (re.compile(r'\bimportScripts\s*\('), 'importScripts()'),
          (URL_LITERAL_RX, 'a remote URL (an http:// or https:// literal, whole or as a part)'),
          (PROTO_REL_RX, 'a remote URL')]
NET_CSS = [re.compile(r'''url\(\s*['"]?\s*(?:https?:)?//''', re.I), re.compile(r'''@import\s+(?:url\()?\s*['"]?\s*(?:https?:)?//''', re.I),
           URL_LITERAL_RX]
NAV_ATTRS = ('href', 'src', 'action', 'formaction', 'poster', 'data', 'xlink:href', 'data-frame')
SCREEN_ATTRS = ('data-goto', 'data-next', 'data-fail', 'data-target')   # only those the prototype's router reads count
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
BLANK_RX = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|\[fill[^\]]*\]|lorem ipsum', re.I)
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
MD_PLACEHOLDER = re.compile(r'<([A-Za-z][^<>\n]*)>|<(?:…|\.\.\.)>')     # <app-folder>, <person who decides>, <label>
QUOTED_PLACEHOLDER = re.compile(r'"<[A-Za-z][^<>"\n]*>"')                 # Tap "<label>"
HTML_PLACEHOLDER = re.compile(r'\{\{[^{}\n]*\}\}')                        # {{App name}} in the html and manifest templates
HTML_TAGS = set("""a abbr article aside b blockquote body br button caption code col dd del details div dl dt em fieldset
figcaption figure footer form g h1 h2 h3 h4 h5 h6 head header hr html i iframe img input ins kbd label legend li line link
main mark meta nav ol optgroup option p path pre rect s script section select small span strong style sub summary sup svg
table tbody td template text textarea tfoot th thead title tr u ul""".split())
WALK_SECTIONS = ['How to run it', 'Paths']
FONT_KEYWORDS = {'inherit', 'initial', 'unset', 'revert', 'caption', 'icon', 'menu', 'message-box', 'small-caption', 'status-bar'}
_SIZE = (r'(?:\d*\.?\d+(?:px|em|rem|%|pt|pc|vw|vh|vmin|vmax|ch|ex|cm|mm|in)|xx-small|x-small|small|medium|large|x-large'
         r'|xx-large|xxx-large|larger|smaller|(?:calc|clamp|min|max|var)\([^)]*\))')
SIZE_FONT_RX = re.compile(rf'(?:^|\s){_SIZE}(?:\s*/\s*[\w.%()-]+)?\s+(.+)$', re.I)
STACK_LIKE_RX = re.compile(r'''["',]|\b(?:serif|sans-serif|monospace|system-ui|cursive|fantasy)\b''', re.I)
DECL_RX = re.compile(r'(?:^|;)\s*([a-zA-Z-]+)\s*:\s*([^;]+)')
# what a PRD story heading and an AC bullet look like, and what a broken one looks like (same reading as draw-wireframes)
STORY_HEAD_RX = re.compile(r'(ST-\d{2})(?![\d.])\s*[—–:-]?\s*(.*)')
STORY_LIKE_RX = re.compile(r'st[\s_-]*\d', re.I)
AC_BULLET_RX = re.compile(r'(?m)^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(?:\*\*|__)?[ \t]*(AC(?=[-–.\s]?\d)[-–.\s]?\d[\d.–-]*)', re.I)
AC_RX = re.compile(r'^AC-(\d{2})\.\d+$')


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


# ── markdown reading (same header and section rules as review-doc/tools/check_doc.py) ─────────────────────────
def read_text(path):
    """The file's text, or None when it is not UTF-8 (the caller reports that as a finding, never a traceback)."""
    try:
        return open(path, encoding='utf-8').read()
    except UnicodeDecodeError:
        return None


def parse_md(path):
    raw = open(path, encoding='utf-8').read()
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


def table_rows(text):
    rows = []
    for line in text.splitlines():
        if line.strip().startswith('|') and not re.match(r'^\s*\|[\s:\-|]+\|\s*$', line):
            rows.append([c.strip() for c in line.strip().strip('|').split('|')])
    return rows[1:] if rows else []


def read_prd(path):
    """(header, requirements, stories, problems). Stories are the `### ST-nn` blocks under "## User stories". A story's
    own criteria are the ids that OPEN its bullets (`- **AC-nn.m** …`): an AC id mentioned inside another criterion's
    text is a cross-reference. problems lists every story or AC id the script cannot count, so a malformed id is a
    finding and never just a smaller denominator."""
    raw, head, sections = parse_md(path)
    reqs = {}
    for r in table_rows(sections.get('Requirements', '')):
        if r and re.match(r'REQ-\d{2}$', r[0]):
            reqs[r[0]] = {'text': r[1] if len(r) > 1 else '', 'priority': r[2] if len(r) > 2 else ''}
    stories, problems, seen_ac = {}, [], set()
    parts = re.split(r'(?m)^###\s+', sections.get('User stories', ''))
    indexed = [r[0] for r in table_rows(parts[0]) if r and re.fullmatch(r'ST-\d{2}', r[0])]
    for b in parts[1:]:
        first = b.splitlines()[0].strip() if b.strip() else ''
        openers = [re.sub(r'[.–-]+$', '', t) for t in AC_BULLET_RX.findall(b)]
        m = STORY_HEAD_RX.match(first)
        if not m:
            if STORY_LIKE_RX.match(first) or openers:
                problems.append(f'PRD story heading "### {first[:60]}" has no valid story id (ST-nn, two digits): the story cannot be counted.')
            continue
        sid = m.group(1)
        if sid in stories:
            problems.append(f'The PRD has two "### {sid}" story blocks; ids are never reused.')
            continue
        acs = []
        for tok in openers:
            am = AC_RX.match(tok)
            if not am:
                problems.append(f'{sid}: a criterion opens with "{tok}", which is not a valid id (AC-nn.m): it cannot be counted.')
            elif f'ST-{am.group(1)}' != sid:
                problems.append(f'{sid}: a criterion opens with {tok}, whose number belongs to ST-{am.group(1)}: it cannot be counted.')
            elif tok in seen_ac:
                problems.append(f'{tok} opens two criteria in the PRD; ids are never reused.')
            else:
                seen_ac.add(tok)
                acs.append(tok)
        cited = re.findall(r'REQ-\d{2}', ' '.join(re.findall(r'Requirement[s]?:\s*([^\n]+)', b)))
        stories[sid] = {'title': m.group(2).strip(), 'reqs': cited, 'acs': acs}
    for sid in dict.fromkeys(indexed):
        if sid not in stories:
            problems.append(f'{sid} is in the PRD\'s story index but has no "### {sid}" block: the story cannot be counted.')
    return head, reqs, stories, problems


def load_prd(path):
    head, reqs, stories, _ = read_prd(path)
    return head, reqs, stories


def repo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while d != '/' and not os.path.isdir(os.path.join(d, 'sdlc')):
        d = os.path.dirname(d)
    return d if d != '/' else None


def resolve_doc(start, rel):
    """A header path is repo-relative (sdlc/ids.md). Fall back to each folder above `start`, so fixtures run in place."""
    root = repo_root(start)
    tries = ([os.path.join(root, rel)] if root else [])
    d = os.path.dirname(os.path.abspath(start))
    while True:
        tries.append(os.path.join(d, rel))
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    return next((t for t in tries if os.path.exists(t)), None)


def is_placeholder(m):
    """True when a <...> match is template text left in, not an HTML tag or a link."""
    inner = m.group(1)
    if inner is None:
        return True                                   # <…>
    if '://' in inner or '@' in inner:
        return False                                  # <https://example.com>
    first, _, rest = inner.strip().partition(' ')
    return not (first.lower().strip('/') in HTML_TAGS and (not rest or '=' in rest or rest.strip() == '/'))


def md_common(path, raw, today, F, label):
    """C03 (blanks and leftover template placeholders) and C04 (`confirm —` format), as in review-doc. HTML comments
    are not read, whole comments and not just their first line, so a kept template comment is never a finding."""
    src = raw.splitlines()
    text = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), raw, flags=re.S)
    fence = False
    for i, line in enumerate(text.splitlines(), 1):
        quote = src[i - 1].strip()[:160]
        if line.strip().startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        probe = re.sub(r'confirm\s*[—–-]\s*<who>,\s*by\s*<[^<>]*>', '', line)
        left = [m.group(0) for m in QUOTED_PLACEHOLDER.finditer(probe)]
        left += [m.group(0) for m in MD_PLACEHOLDER.finditer(QUOTED_PLACEHOLDER.sub('', probe)) if is_placeholder(m)]
        for ph in left:
            F.add('C03', 'Fix', f'{label} line {i}', f'Template placeholder {ph} was left in.',
                  'Fill it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=quote)
        if line.startswith('#'):
            continue
        clean = re.sub(r'`[^`]*`', '', line)
        for m in BLANK_RX.finditer(clean):
            F.add('C03', 'Fix', f'{label} line {i}', f'"{m.group(0)}" counts as blank.',
                  'Answer it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=quote)
        if not CONFIRM_LOOSE.search(line):
            continue
        ms = list(CONFIRM_RX.finditer(line))
        if not ms:
            F.add('C04', 'Fix', f'{label} line {i}', 'A `confirm —` placeholder is missing its owner or date.',
                  'Write it as `confirm — <who>, by <YYYY-MM-DD>`.', quote=quote)
        for m in ms:
            who, date = m.group('who').strip(), m.group('date')
            if not who or who.lower() in ('who', '<who>', 'someone', 'tbd'):
                F.add('C04', 'Fix', f'{label} line {i}', 'A `confirm —` placeholder has no named owner.',
                      'Name the person who will confirm it.', quote=quote)
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                F.add('C04', 'Fix', f'{label} line {i}', f'Confirm-by date "{date}" is not a date.', 'Use YYYY-MM-DD.')
                continue
            try:
                due = dt.date.fromisoformat(date)
            except ValueError:
                F.add('C04', 'Fix', f'{label} line {i}', f'Confirm-by date "{date}" is not a calendar date.', 'Use a real date, YYYY-MM-DD.', quote=quote)
                continue
            if due < today:
                F.add('C04', 'Check', f'{label} line {i}', f'The confirm-by date {date} has passed.',
                      'Get the answer, or move the date and say why.', quote=quote)


# ── html reading ─────────────────────────────────────────────────────────────
class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.els, self.ids, self.text, self.footer = [], {}, [], []
        self.owner = []                       # for each entry of els: the id of the screen it sits in ('' = in none)
        self.scripts, self.styles, self.title = [], [], []
        self._footer, self._in, self._buf, self._at, self._stack = 0, None, [], 0, []

    def _screen(self):
        return next((sid for _, sid in reversed(self._stack) if sid is not None), '')

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        line = self.getpos()[0]
        own = a.get('id', '') if 'screen' in a.get('class', '').split() else None
        self.els.append((tag, a, line))
        self.owner.append(own if own else self._screen())
        if tag not in VOID:
            self._stack.append((tag, own or None))
        if a.get('id'):
            self.ids[a['id']] = self.ids.get(a['id'], 0) + 1
        if a.get('style'):
            self.styles.append((line, a['style']))
        if tag == 'footer':
            self._footer += 1
        if tag in ('script', 'style', 'title'):
            self._in, self._buf, self._at = tag, [], line

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if any(t == tag for t, _ in self._stack):
            while self._stack and self._stack.pop()[0] != tag:
                pass
        if tag == 'footer' and self._footer:
            self._footer -= 1
        if tag == self._in:
            {'script': self.scripts, 'style': self.styles, 'title': self.title}[tag].append((self._at, ''.join(self._buf)))
            self._in = None

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)
        elif self._footer:
            self.footer.append(data)
        elif data.strip():
            self.text.append((self.getpos()[0], data))


def read_page(text):
    p = Page()
    p.feed(text)
    p.close()
    return p


def norm_ws(s):
    return re.sub(r'\s+', ' ', s).strip()


def js_code(text):
    """Script text with its comments blanked out (line numbers kept), so a comment that mentions fetch() or a URL is
    not a finding. Strings are kept whole: "https://" inside a string is code, not a comment."""
    out, i, n, quote = [], 0, len(text), None
    while i < n:
        c, two = text[i], text[i:i + 2]
        if quote:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(text[i + 1]); i += 2
                continue
            if c == quote or (c == '\n' and quote != '`'):
                quote = None
        elif c in '"\'`':
            quote = c
            out.append(c)
        elif two == '//':
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i)); i = j
            continue
        elif two == '/*':
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r'[^\n]', ' ', text[i:j])); i = j
            continue
        else:
            out.append(c)
        i += 1
    return ''.join(out)


def no_ns(text):
    return XML_NS_RX.sub('', text)


def css_rules(css):
    """[(selector, [(property, value)])] for every declaration block; only text inside { } is read as declarations.
    A style attribute (no braces) is one block with an empty selector."""
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    if '{' not in css:
        return [('', [(p.lower(), v.strip()) for p, v in DECL_RX.findall(css)])]
    return [(sel.strip(), [(p.lower(), v.strip()) for p, v in DECL_RX.findall(body)]) for sel, body in re.findall(r'([^{}]*)\{([^{}]*)\}', css)]


def resolve_vars(value, props, depth=0):
    """Replace var(--x) and var(--x, fallback) by the custom property's value: a stack is judged by what it stands for."""
    def sub(m):
        return props.get(m.group(1), (m.group(2) or '').strip())
    out = re.sub(r'var\(\s*(--[\w-]+)\s*(?:,([^()]*(?:\([^()]*\)[^()]*)*))?\)', sub, value)
    return resolve_vars(out, props, depth + 1) if out != value and depth < 4 else out


def font_stack(prop, value, props):
    """The font stack a declaration sets, or None when it sets none (a size, a weight, `inherit`). An unreadable
    `font:` shorthand comes back as itself, so it fails the brand rule instead of passing unread."""
    v = re.sub(r'!\s*important', '', value).strip()
    if prop == 'font-family':
        return resolve_vars(v, props).strip()
    if prop == 'font':
        if v.lower() in FONT_KEYWORDS:
            return None
        m = SIZE_FONT_RX.search(v)
        return resolve_vars(m.group(1), props).strip() if m else v
    if prop.startswith('--font') and STACK_LIKE_RX.search(v) and not re.match(r'\s*(?:calc|clamp|min|max)\(', v):
        return resolve_vars(v, props).strip()
    return None


# ── the checks ───────────────────────────────────────────────────────────────
def check(proto, today):
    F = Findings()
    proto = os.path.abspath(proto)
    if not os.path.isdir(proto):
        print(f'!! {proto} is not a folder', file=sys.stderr); sys.exit(2)
    app_dir = os.path.dirname(proto)
    rel = lambda p: os.path.relpath(p, app_dir)
    line_at = lambda t, pos: t.count('\n', 0, pos) + 1

    # PT01 · the walkthrough header and the inputs it names
    walk_p = os.path.join(proto, 'WALKTHROUGH.md')
    whead, wsec, wraw = {}, {}, ''
    if not os.path.exists(walk_p):
        F.add('PT01', 'Fix', 'WALKTHROUGH.md', 'The prototype has no WALKTHROUGH.md.',
              'Write it from assets/walkthrough_template.md: header, how to run it, one path per story.')
    elif read_text(walk_p) is None:
        F.add('PT01', 'Fix', 'WALKTHROUGH.md', 'WALKTHROUGH.md is not UTF-8 text: it cannot be read.', 'Save it as UTF-8.')
    else:
        wraw, whead, wsec = parse_md(walk_p)
        for k in ('doc_type', 'app', 'version', 'status', 'owner', 'prd', 'wireframes'):
            if k not in whead or whead[k] in ('', []):
                F.add('PT01', 'Fix', 'WALKTHROUGH.md header', f'Header field `{k}` is missing.',
                      f'Add `{k}:` to the header (see assets/walkthrough_template.md).')
        if whead.get('doc_type') not in (None, [], 'prototype'):
            F.add('PT01', 'Fix', 'WALKTHROUGH.md header', f'doc_type is "{whead.get("doc_type")}", expected "prototype".', 'Set `doc_type: prototype`.')
        if whead.get('status') == 'approved':
            F.add('PT01', 'Check', 'WALKTHROUGH.md header', 'status is approved: only the owner\'s words at G3 change it.',
                  'Check docs/<app>/gates/G3.md holds the owner\'s words.')
        md_common(walk_p, wraw, today, F, 'WALKTHROUGH.md')
    prd_rel = whead.get('prd') if isinstance(whead.get('prd'), str) else None
    prd_p = resolve_doc(walk_p, prd_rel) if prd_rel else None
    if prd_rel and not prd_p:
        F.add('PT01', 'Fix', 'WALKTHROUGH.md header', f'PRD `{prd_rel}` not found.', 'Fix the path.')
    if not prd_p:
        fallback = os.path.join(app_dir, '01-prd.md')
        prd_p = fallback if os.path.exists(fallback) else None
    if not prd_p:
        print('!! no PRD found (WALKTHROUGH.md `prd:` or ../01-prd.md): nothing to check the prototype against', file=sys.stderr)
        sys.exit(2)
    if read_text(prd_p) is None:
        print(f'!! {prd_p} is not UTF-8 text: the PRD cannot be read', file=sys.stderr); sys.exit(2)
    phead, reqs, stories, prd_problems = read_prd(prd_p)
    if not stories:
        print(f'!! {prd_p} has no ST-nn stories' + ''.join(f'\n   {p}' for p in prd_problems), file=sys.stderr); sys.exit(2)
    for p in prd_problems:
        F.add('PT03', 'Fix', 'PRD', p, 'The PRD is malformed here: send it back to write-prd; a story the script cannot count is never just left out.')
    if phead.get('status') != 'approved':
        F.add('PT01', 'Fix', 'PRD', f'The PRD ({rel(prd_p)}) is not approved: G2 has not passed.', 'Pass G2 before the prototype goes to G3.')
    wf_rel = whead.get('wireframes') if isinstance(whead.get('wireframes'), str) else None
    wf_p = resolve_doc(walk_p, wf_rel) if wf_rel else None
    if wf_rel and not wf_p:
        F.add('PT01', 'Fix', 'WALKTHROUGH.md header', f'Wireframes `{wf_rel}` not found.', 'Fix the path.')
    if not wf_p and os.path.exists(os.path.join(app_dir, '02-wireframes.md')):
        wf_p = os.path.join(app_dir, '02-wireframes.md')
    if not wf_p:
        F.add('PT01', 'Fix', 'wireframes', 'No 02-wireframes.md: the prototype has no frames to be built from.',
              'Run draw-wireframes first (Stage 3), then build from its frames.')
    wf_raw, wf_head = '', {}
    if wf_p:
        if read_text(wf_p) is None:
            F.add('PT01', 'Fix', 'wireframes', f'{rel(wf_p)} is not UTF-8 text: it cannot be read.', 'Save it as UTF-8.')
        else:
            wf_raw, wf_head, _ = parse_md(wf_p)

    # read every file once
    files, pages = [], {}
    for root, dirs, names in os.walk(proto):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
        for n in sorted(names):
            if not n.startswith('.'):
                files.append(os.path.join(root, n))
    texts = {}
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext not in TEXT_EXT:
            continue
        t = read_text(f)
        if t is None:
            if f != walk_p:
                F.add('PT05', 'Fix', rel(f), f'{os.path.basename(f)} is not UTF-8 text: the checks for network calls, personal data and brand cannot read it.',
                      'Save it as UTF-8. What cannot be read cannot be cleared.')
            continue
        texts[f] = t
        if ext in ('.html', '.htm'):
            pages[f] = read_page(t)

    # C03 · template placeholders left in ({{App name}}), in any file: markup, attributes, the manifest
    for f, t in texts.items():
        if os.path.splitext(f)[1].lower() in ('.js', '.mjs'):
            continue
        for m in HTML_PLACEHOLDER.finditer(t):
            F.add('C03', 'Fix', f'{rel(f)} line {line_at(t, m.start())}', f'Template placeholder "{m.group(0)}" was left in.', 'Fill it.')

    # PT08 · phone viewport and installable look
    index = os.path.join(proto, 'index.html')
    if index not in pages:
        if not os.path.exists(index):
            F.add('PT08', 'Fix', 'index.html', 'The prototype has no index.html.', 'Start from assets/index.html.')
    else:
        pg = pages[index]
        metas = {a.get('name', '').lower(): a.get('content', '') for t, a, _ in pg.els if t == 'meta'}
        if 'width=device-width' not in metas.get('viewport', '').replace(' ', ''):
            F.add('PT08', 'Fix', 'index.html', 'No `<meta name="viewport" content="width=device-width, …">`: it will not lay out at phone width.',
                  'Add the viewport meta from assets/index.html.')
        if 'theme-color' not in metas:
            F.add('PT08', 'Fix', 'index.html', 'No `<meta name="theme-color">`.', 'Add it (a neutral color, not a palette hex).')
        man = [a.get('href', '') for t, a, _ in pg.els if t == 'link' and 'manifest' in a.get('rel', '').lower().split()]
        if not man:
            F.add('PT08', 'Fix', 'index.html', 'No `<link rel="manifest">`: it will not look installable.', 'Link manifest.webmanifest.')
        else:
            mp = os.path.normpath(os.path.join(proto, man[0].split('#')[0]))
            try:
                mj = json.load(open(mp, encoding='utf-8'))
            except Exception as e:
                mj = None
                F.add('PT08', 'Fix', man[0], f'The manifest cannot be read ({type(e).__name__}).', 'Start from assets/manifest.webmanifest.')
            if mj is not None and not isinstance(mj, dict):
                F.add('PT08', 'Fix', man[0], f'The manifest is a JSON {type(mj).__name__}, not an object.', 'Start from assets/manifest.webmanifest.')
            if isinstance(mj, dict):
                for k in ('name', 'short_name', 'start_url', 'display', 'icons'):
                    if not mj.get(k):
                        F.add('PT08', 'Fix', man[0], f'Manifest field `{k}` is missing.', f'Add `{k}`.')
                for k in ('name', 'short_name', 'start_url', 'display'):
                    if mj.get(k) and not isinstance(mj[k], str):
                        F.add('PT08', 'Fix', man[0], f'Manifest field `{k}` must be text, not a {type(mj[k]).__name__}.', f'Write `{k}` as a string.')
                if isinstance(mj.get('display'), str) and mj['display'] not in ('standalone', 'fullscreen', 'minimal-ui'):
                    F.add('PT08', 'Fix', man[0], f'Manifest display "{mj["display"]}" does not look like an installed app.', 'Use "standalone".')
                icons = mj.get('icons') or []
                good = [ic for ic in icons if isinstance(ic, dict) and isinstance(ic.get('src'), str) and ic['src']] if isinstance(icons, list) else []
                if not isinstance(icons, list) or len(good) != len(icons):
                    F.add('PT08', 'Fix', man[0], 'Manifest `icons` must be a list of objects, each with a `src` (found something else).',
                          'Write it as [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml"}].')
                for ic in good:
                    src = ic['src']
                    if REMOTE_VALUE_RX.match(src) and not src.lower().startswith('data:'):
                        F.add('PT05', 'Fix', man[0], f'Manifest icon `{src}` is remote.', 'Ship the icon in the prototype folder.')
                    elif not src.lower().startswith('data:') and not os.path.exists(os.path.join(os.path.dirname(mp), src.split('?')[0])):
                        F.add('PT04', 'Fix', man[0], f'Manifest icon `{src}` does not exist.', 'Add the file or fix the path.')

                def strings(v, key):                       # every text value in the manifest, with its field name
                    if isinstance(v, str):
                        yield key, v
                    elif isinstance(v, dict):
                        for k2, v2 in v.items():
                            yield from strings(v2, f'{key}.{k2}' if key else str(k2))
                    elif isinstance(v, list):
                        for v2 in v:
                            yield from strings(v2, key)
                for key, val in strings(mj, ''):
                    if key != 'icons.src' and REMOTE_VALUE_RX.match(val) and not val.lower().startswith('data:'):
                        F.add('PT05', 'Fix', man[0], f'Manifest `{key}` is a remote address: "{val[:80]}".',
                              'Keep every manifest address inside the prototype folder (start_url "./index.html").')
                su = mj.get('start_url') if isinstance(mj.get('start_url'), str) else ''
                su = su.split('?')[0].split('#')[0]
                if su and not REMOTE_VALUE_RX.match(su) and not os.path.exists(os.path.join(os.path.dirname(mp), su or '.')):
                    F.add('PT04', 'Fix', man[0], f'Manifest start_url `{su}` does not exist.', 'Point it at ./index.html.')
                for k in ('name', 'short_name'):
                    if isinstance(mj.get(k), str) and WALMART_RX.search(mj[k]):
                        F.add('PT07', 'Fix', man[0], f'The app {k.replace("_", " ")} "{mj[k]}" carries the Walmart name: as an app name it reads as a wordmark.',
                              'Name the app for what it does ("Travel requests"); the Walmart name stays in the footer sentence.')

    # PT02 · screens carry machine-readable ids · PT03 · every story has a screen
    screens = {}         # id -> {'file', 'st': [...], 'frame', 'line'}
    for f, pg in pages.items():
        for tag, a, line in pg.els:
            if 'screen' not in a.get('class', '').split():
                continue
            sid = a.get('id', '')
            where = f'{rel(f)} line {line}'
            if not sid:
                F.add('PT02', 'Fix', where, 'A screen has no id.', 'Give it a unique id (kebab-case) the walkthrough can name.')
                continue
            if sid in screens:
                F.add('PT02', 'Fix', where, f'Screen id "{sid}" is used twice.', 'Give each screen its own id.')
            sts = re.findall(r'ST-\d{2}', a.get('data-st', ''))
            junk = re.sub(r'ST-\d{2}|[\s,]', '', a.get('data-st', ''))
            if not sts:
                F.add('PT02', 'Fix', where, f'Screen "{sid}" has no `data-st`.', 'Add data-st="ST-nn" naming the story (or stories) it shows.')
            if junk:
                F.add('PT02', 'Fix', where, f'Screen "{sid}" data-st has text that is not an ST id: "{a.get("data-st")}".', 'List ST-nn ids separated by spaces.')
            for s in sts:
                if s not in stories:
                    F.add('PT02', 'Fix', where, f'Screen "{sid}" cites {s}, which is not in the PRD.', 'Cite an existing story, or take the screen out.')
            if sid not in screens:
                screens[sid] = {'file': f, 'st': sts, 'frame': a.get('data-frame', ''), 'line': line}
    shown = {s for sc in screens.values() for s in sc['st']}
    for s in stories:
        if s not in shown:
            F.add('PT03', 'Fix', s, f'{s} ({stories[s]["title"]}) has no screen.', f'Build its frame as a screen with data-st="{s}".')

    # what the prototype's own router handles: a data-* attribute counts as navigation only when a shipped script
    # reads it ([data-goto] in a selector or 'data-goto' in getAttribute); href="#id" counts when a script follows the hash
    script_text = '\n'.join([js_code(t) for f, t in texts.items() if os.path.splitext(f)[1].lower() in ('.js', '.mjs')]
                            + [js_code(js) for pg in pages.values() for _, js in pg.scripts])
    router_attrs = [x for x in SCREEN_ATTRS if re.search(r'''\[\s*%s\b|['"`]%s['"`]''' % (x, x), script_text)]
    hash_nav = bool(re.search(r'hashchange|location\.hash', script_text))
    handled = ' and '.join([f'`{x}`' for x in router_attrs] + (['`href="#id"`'] if hash_nav else [])) or 'nothing'

    # PT04 · every link and target resolves · PT05 · no network
    def local_target(base_file, tag, value, where, attr):
        v = value.strip()
        if attr in SCREEN_ATTRS:
            sid = v.lstrip('#')
            if attr not in router_attrs:
                F.add('PT04', 'Fix', where, f'{attr}="{value}" is not navigation: the prototype\'s router handles {handled}, and ignores {attr}.',
                      'Use data-goto="<screen id>" or href="#<screen id>".')
            elif not sid or sid not in pages[base_file].ids:
                F.add('PT04', 'Fix', where, f'{attr}="{value}" names no element in {os.path.basename(base_file)}.', 'Point it at an existing screen id.')
            elif sid not in screens:
                F.add('PT04', 'Fix', where, f'{attr}="{value}" names an element that is not a screen.', 'Point it at a `.screen` id.')
            return
        if v in ('', '#'):
            F.add('PT04', 'Fix', where, f'{attr}="{value}" goes nowhere.', 'Point it at a screen, or make it a plain label.')
            return
        if v.lower().startswith('data:'):
            if URL_LITERAL_RX.search(no_ns(v)):
                F.add('PT05', 'Fix', where, f'{attr} is a data: URL that holds a remote address.', 'Ship the content as a local file with no remote address in it.')
            return
        if v.lower().startswith('javascript:'):
            F.add('PT04', 'Fix', where, f'{attr} uses a javascript: URL.', 'Use data-goto="<screen id>".')
            return
        if REMOTE_VALUE_RX.match(v):
            F.add('PT05', 'Fix', where, f'{attr}="{v[:80]}" leaves the prototype (external or mail/phone link).',
                  'Ship the file locally, or show the hand-off as a screen. The prototype makes no network calls.')
            return
        path, _, frag = v.partition('#')
        path = unquote(path.split('?')[0])
        if not path:
            if frag not in pages[base_file].ids:
                F.add('PT04', 'Fix', where, f'{attr}="{v}" names no element in {os.path.basename(base_file)}.', 'Point it at an existing screen id.')
            elif tag in ('a', 'area') and frag not in screens and any(s['file'] == base_file for s in screens.values()):
                F.add('PT04', 'Fix', where, f'{attr}="{v}" names an element that is not a screen: the router would show the first screen instead.',
                      'Point it at a `.screen` id.')
            return
        tgt = os.path.normpath(os.path.join(os.path.dirname(base_file), path))
        if os.path.commonpath([tgt, app_dir]) != app_dir:
            F.add('PT04', 'Fix', where, f'{attr}="{v}" points outside the app folder.', 'Keep every target inside docs/<app>/.')
        elif not os.path.exists(tgt):
            F.add('PT04', 'Fix', where, f'{attr}="{v}" does not exist.', 'Add the file or fix the path.')
        elif frag and tgt in pages and frag not in pages[tgt].ids:
            F.add('PT04', 'Fix', where, f'{attr}="{v}": #{frag} is not in {os.path.basename(tgt)}.', 'Fix the anchor.')

    frames_used = set()
    for f, pg in pages.items():
        for tag, a, line in pg.els:
            where = f'{rel(f)} line {line}'
            for attr in NAV_ATTRS + SCREEN_ATTRS:
                if attr in a:
                    local_target(f, tag, a[attr], where, attr)
            if a.get('data-frame'):
                frames_used.add(os.path.normpath(os.path.join(os.path.dirname(f), a['data-frame'].split('#')[0])))
            for attr, val in a.items():
                if attr.startswith('on') and len(attr) > 2:
                    for rx, what in NET_JS:
                        if rx.search(no_ns(val)):
                            F.add('PT05', 'Fix', where, f'Inline {attr} uses {what}.', 'The prototype has no backend and opens nothing outside itself: show the result as a screen.')
                elif attr in NAV_ATTRS or attr == 'style' or attr.startswith('xmlns'):
                    continue                          # targets are resolved above; styles are read below; a namespace is a name
                elif URL_LITERAL_RX.search(no_ns(val)) or re.search(r'(?:^|[\s,;=])//[A-Za-z0-9-]+\.[A-Za-z]', val):
                    F.add('PT05', 'Fix', where, f'{attr}="{norm_ws(val)[:80]}" holds a remote address (<{tag}>).',
                          'Ship the file locally. No attribute of the prototype may point outside it: srcset, meta refresh, data, srcdoc included.')
        for line, js in pg.scripts:
            code = no_ns(js_code(js))
            for rx, what in NET_JS:
                if rx.search(code):
                    F.add('PT05', 'Fix', f'{rel(f)} line {line}', f'An inline script uses {what}.', 'No backend: drive the demo with data-goto and demo data in the page.')
        for line, css in pg.styles:
            css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
            if any(rx.search(css) for rx in NET_CSS) or PROTO_REL_RX.search(css):
                F.add('PT05', 'Fix', f'{rel(f)} line {line}', 'A style loads a remote resource (url(), @import or another remote address).', 'Ship fonts and images locally, or drop them.')
    for f, t in texts.items():
        ext = os.path.splitext(f)[1].lower()
        if ext in ('.js', '.mjs'):
            code = no_ns(js_code(t))
            for rx, what in NET_JS:
                for m in rx.finditer(code):
                    F.add('PT05', 'Fix', f'{rel(f)} line {line_at(code, m.start())}', f'The script uses {what}.',
                          'No backend: drive the demo with data-goto and demo data in the page.')
        if ext == '.css':
            css = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), t, flags=re.S)
            for rx in NET_CSS + [PROTO_REL_RX]:
                for m in rx.finditer(css):
                    F.add('PT05', 'Fix', f'{rel(f)} line {line_at(css, m.start())}', 'The stylesheet loads a remote resource.',
                          'Ship fonts and images locally, or drop them.')
            for m in re.finditer(r'''url\(\s*['"]?([^'")]+)['"]?\s*\)''', css):
                u = m.group(1).strip()
                if not re.match(r'^[a-z][a-z0-9+.-]*:|^//|^#', u, re.I) and not os.path.exists(os.path.join(os.path.dirname(f), u.split('?')[0].split('#')[0])):
                    F.add('PT04', 'Fix', f'{rel(f)} line {line_at(css, m.start())}', f'url({u}) does not exist.', 'Add the file or fix the path.')
        if ext == '.svg':
            body = re.sub(r'<!--.*?-->|<!DOCTYPE[^>]*>|<\?xml[^>]*\?>|\bxmlns(?::[\w-]+)?\s*=\s*(?:"[^"]*"|\'[^\']*\')', ' ', t, flags=re.S | re.I)
            if URL_LITERAL_RX.search(no_ns(body)) or re.search(r'''(?:href|src)\s*=\s*["']\s*//''', body, re.I):
                F.add('PT05', 'Fix', rel(f), 'The SVG links a remote resource.', 'Inline it or ship it locally.')

    # PT04 · every screen can be reached from the start screen by navigation the router handles (a graph walk)
    start, reach, edges = None, set(), {}
    if index in pages:
        start = next((a.get('id') for t, a, _ in pages[index].els if 'screen' in a.get('class', '').split() and a.get('id')), None)
    first_screen = {}
    for sid, sc in screens.items():
        first_screen.setdefault(sc['file'], sid)
    for f, pg in pages.items():
        for (tag, a, line), own in zip(pg.els, pg.owner):
            targets = [a[x].strip().lstrip('#') for x in router_attrs if x in a]
            targets = [t for t in targets if t in screens and screens[t]['file'] == f]
            if tag in ('a', 'area') and a.get('href') and not REMOTE_VALUE_RX.match(a['href']):
                path, _, frag = a['href'].strip().partition('#')
                path = unquote(path.split('?')[0])
                if not path:
                    if hash_nav and frag in screens and screens[frag]['file'] == f:
                        targets.append(frag)
                else:
                    tgt = os.path.normpath(os.path.join(os.path.dirname(f), path))
                    if tgt in pages and frag in screens and screens[frag]['file'] == tgt:
                        targets.append(frag)
                    elif tgt in pages and not frag and tgt in first_screen:
                        targets.append(first_screen[tgt])
            if targets:
                edges.setdefault((f, own), set()).update(targets)     # own '' = outside every screen: on every screen

    def taps(sid):
        f = screens[sid]['file']
        return edges.get((f, sid), set()) | edges.get((f, ''), set())
    if start:
        todo = [start]
        while todo:
            s = todo.pop()
            if s not in reach:
                reach.add(s)
                todo += [t for t in taps(s) if t not in reach]
        for sid, sc in screens.items():
            if sid not in reach:
                F.add('PT04', 'Fix', f'{rel(sc["file"])} line {sc["line"]}',
                      f'Screen "{sid}" cannot be reached from the start screen "{start}": nothing on a reachable screen leads to it (the router follows {handled}).',
                      f'Add data-goto="{sid}" or href="#{sid}" to the control that opens it, on a screen a viewer can get to.')

    # PT06 · no real-looking personal data (every text file, the walkthrough too)
    for f, t in texts.items():
        for i, line in enumerate(t.splitlines(), 1):
            for m in EMAIL_RX.finditer(line):
                if SAFE_EMAIL_DOMAIN.search(m.group(1)) or FILE_EXT_RX.search(m.group(1)) or DENSITY_RX.match(m.group(1)):
                    continue
                F.add('PT06', 'Fix', f'{rel(f)} line {i}', f'"{m.group(0)}" looks like a real email address.',
                      'Use a reserved demo domain: name@example.com (RFC 2606).', quote=line.strip()[:160])
            scan = SVG_NUMBERS_RX.sub(lambda x: ' ' * len(x.group(0)), line)
            for rx in PHONE_RXS:
                for m in rx.finditer(scan):
                    before = line[:m.start()]
                    labeled = REF_LABEL_RX.search(before) and not PHONE_WORD_RX.search(before[-40:])
                    if FICTIONAL_PHONE.search(m.group(0)) or labeled:
                        continue
                    F.add('PT06', 'Fix', f'{rel(f)} line {i}', f'"{m.group(0).strip()}" looks like a real phone number.',
                          'Drop it, or use the fictional range 555-0100 to 555-0199. If it is a booking reference, label it '
                          '("Confirmation 482-915-3307") or write it in the demo format DEMO-7Q4K2M.', quote=line.strip()[:160])

    # PT07 · brand
    for f in files:
        if BRAND_NAME_RX.search(os.path.basename(f)):
            F.add('PT07', 'Fix', rel(f), 'A file name suggests a Walmart logo, wordmark or Spark.', 'Remove it: no Walmart logo, wordmark or Spark, ever.')
        if EVERYDAY_RX.search(os.path.basename(f)):
            F.add('PT07', 'Fix', rel(f), 'A file name says Everyday Sans: it is licensed to Walmart only.', 'Remove the file. DM Sans stands in.')
        elif os.path.splitext(f)[1].lower() in FONT_EXT:
            F.add('PT07', 'Check', rel(f), 'A font file is embedded: a script cannot tell which typeface it holds.',
                  'Confirm it is DM Sans (open license) and never Everyday Sans, or drop it and let the stack fall back to system-ui.')
    sheets = []          # (file, css text) for every stylesheet, <style> block and style attribute
    for f, t in texts.items():
        ext = os.path.splitext(f)[1].lower()
        if ext == '.css':
            sheets.append((f, t))
        elif f in pages:
            sheets += [(f, c) for _, c in pages[f].styles]
    rules = [(f, sel, decls) for f, css in sheets for sel, decls in css_rules(css)]
    props = {p: v for _, _, decls in rules for p, v in decls if p.startswith('--')}
    for f, t in texts.items():
        ext = os.path.splitext(f)[1].lower()
        if ext not in CODE_EXT:
            continue
        for m in EVERYDAY_RX.finditer(t):
            F.add('PT07', 'Fix', f'{rel(f)} line {line_at(t, m.start())}', 'Everyday Sans appears: it is licensed to Walmart only.',
                  'Use the stack "DM Sans", system-ui, sans-serif.')
        for m in list(PALETTE_HEX.finditer(t)) + [x for x in RGB_RX.finditer(t) if tuple(int(g) for g in x.groups()) in PALETTE_RGB]:
            start_at = max(t.rfind(';', 0, m.start()), t.rfind('{', 0, m.start()), t.rfind('\n', 0, m.start()), t.rfind('"', 0, m.start()) if ext != '.css' else -1)
            if ext == '.svg' or not re.search(r'--[\w-]+\s*:\s*$', t[start_at + 1:m.start()]):
                F.add('PT07', 'Fix', f'{rel(f)} line {line_at(t, m.start())}', f'Palette color {m.group(0)} is used outside a design token.',
                      'Declare it once as a custom property on :root (e.g. --blue: #0053e2;) and use var(--blue).')
    for f, sel, decls in rules:
        if sel.lower().startswith('@font-face'):
            continue                                  # the face being declared, not a stack in use (Everyday Sans is caught above)
        for p, v in decls:
            stack = font_stack(p, v, props)
            if not stack:
                continue
            low = stack.lower()
            if low in ('inherit', 'initial', 'unset', 'revert') or 'monospace' in low:
                continue
            first = stack.split(',')[0].strip().strip('"\'').lower()
            if first != 'dm sans' or 'system-ui' not in low:
                F.add('PT07', 'Fix', rel(f), f'Font stack `{stack[:60]}` (from `{p}: {v[:40]}`) is not "DM Sans", system-ui.', 'Use --font: "DM Sans", system-ui, sans-serif.')
    for f, pg in pages.items():
        if FOOTER.lower() not in norm_ws(''.join(pg.footer)).lower():
            F.add('PT07', 'Fix', rel(f), f'No <footer> saying "{FOOTER}"', f'Add <footer>{FOOTER}</footer> to the page.')
        for tag, a, line in pg.els:
            for attr, val in a.items():
                if attr in ('src', 'href', 'alt', 'id', 'class', 'aria-label', 'title') or attr.startswith('data-'):
                    if val and not re.match(r'^(?:https?:)?//', val) and BRAND_NAME_RX.search(val):
                        F.add('PT07', 'Fix', f'{rel(f)} line {line}', f'{attr}="{val[:60]}" suggests a Walmart logo, wordmark or Spark.',
                              'Remove it: no Walmart logo, wordmark or Spark, ever.')
            if tag == 'meta' and a.get('name', '').lower() in ('application-name', 'apple-mobile-web-app-title') and WALMART_RX.search(a.get('content', '')):
                F.add('PT07', 'Fix', f'{rel(f)} line {line}', f'The app name "{a["content"][:60]}" carries the Walmart name: as an app name it reads as a wordmark.',
                      'Name the app for what it does; the Walmart name stays in the footer sentence.')
        for line, txt in pg.title:
            if WALMART_RX.search(txt):
                F.add('PT07', 'Fix', f'{rel(f)} line {line}', f'The page title "{norm_ws(txt)[:60]}" carries the Walmart name: as an app name it reads as a wordmark.',
                      'Name the app for what it does; the Walmart name stays in the footer sentence.')
        for line, txt in pg.text:
            if WALMART_RX.search(txt):
                F.add('PT07', 'Check', f'{rel(f)} line {line}', 'The word Walmart appears outside the footer: it can read as a wordmark or a claim of affiliation.',
                      'Keep the name to the footer, or say why it is there.', quote=norm_ws(txt)[:160])

    # PT09 · the walkthrough: one path per story, a failure path, every screen and AC it names exists
    stats_paths, failures, walked_acs = 0, 0, set()
    if wsec or wraw:
        for name in WALK_SECTIONS:
            if name not in wsec or not wsec[name].strip():
                F.add('PT09', 'Fix', 'WALKTHROUGH.md', f'Section "## {name}" is missing or empty.', f'Add "## {name}" (see assets/walkthrough_template.md).')
        path_story = {}
        for b in re.split(r'(?m)^###\s+', wsec.get('Paths', ''))[1:]:
            title = b.splitlines()[0].strip()
            stats_paths += 1
            sm = re.search(r'Story:\s*(ST-\d+)', b)
            km = re.search(r'Kind:\s*([A-Za-z-]+)', b)
            shm = re.search(r'Shows:\s*([^\n]+)', b)
            where = f'WALKTHROUGH.md "{title[:50]}"'
            if not sm:
                F.add('PT09', 'Fix', where, 'The path names no story.', 'Add a line `Story: ST-nn · Kind: happy|failure · Shows: AC-nn.m`.')
                continue
            sid = sm.group(1)
            if sid not in stories:
                F.add('PT09', 'Fix', where, f'{sid} is not in the PRD.', 'Cite an existing story.')
                continue
            path_story.setdefault(sid, []).append(title)
            kind = km.group(1).lower() if km else ''
            if kind not in ('happy', 'failure'):
                F.add('PT09', 'Fix', where, f'Kind "{kind}" is not happy or failure.', 'Write `Kind: happy` or `Kind: failure`.')
            failures += kind == 'failure'
            acs = re.findall(r'AC-\d{2}\.\d+', shm.group(1)) if shm else []
            if not acs:
                F.add('PT09', 'Fix', where, 'The path shows no acceptance criterion.', 'Add `Shows: AC-nn.m` for the criteria a viewer will see.')
            for ac in acs:
                if ac not in stories[sid]['acs']:
                    F.add('PT09', 'Fix', where, f'{ac} is not a criterion of {sid}.', f'Cite one of {", ".join(stories[sid]["acs"]) or "its criteria"}.')
                else:
                    walked_acs.add(ac)
            steps = re.findall(r'(?m)^\s*\d+\.\s+(.*)$', b)
            if not steps:
                F.add('PT09', 'Fix', where, 'The path has no numbered steps.', 'Write 1., 2., 3. — each starts with the screen, e.g. `#home`.')
            seen_st, visited, prev = False, [], None
            for n, step in enumerate(steps, 1):
                refs = re.findall(r'`#([\w-]+)`', step)
                if not refs:
                    F.add('PT09', 'Check', f'{where} step {n}', 'The step names no screen.', 'Start it with the screen id in backticks, e.g. `#home`.')
                for r in refs:
                    if r not in screens:
                        F.add('PT09', 'Fix', f'{where} step {n}', f'Screen `#{r}` does not exist in the prototype.', 'Name an existing screen id.')
                    else:
                        visited.append(r)
                        if sid in screens[r]['st']:
                            seen_st = True
                here = next((r for r in refs if r in screens), None)
                if here and prev and here != prev and here not in taps(prev):
                    F.add('PT09', 'Check', f'{where} step {n}', f'`#{here}` is not one tap from `#{prev}` (step {n - 1}): nothing on that screen leads to it.',
                          'Add the missing step, or the control that opens it.')
                prev = here or prev
            if steps and not seen_st:
                F.add('PT09', 'Check', where, f'No step lands on a screen tagged {sid}.', f'Walk through at least one screen with data-st="{sid}".')
            if kind == 'failure' and start and visited and set(visited) <= {start}:
                F.add('PT09', 'Fix', where, f'The failure path never leaves the start screen `#{start}`: the failure it claims has no screen of its own.',
                      'Walk to the screen that shows the refusal or the error, and name it in a step.')
        for s in stories:
            if s not in path_story:
                F.add('PT09', 'Fix', s, f'{s} has no walkthrough path.', f'Add "### Path n — {s} …" with its steps.')
        if stats_paths and not failures:
            F.add('PT09', 'Fix', 'WALKTHROUGH.md', 'No failure path: the gate never sees what happens when it goes wrong.',
                  'Add a path with `Kind: failure` that walks a refusal, an error or a missing permission.')
        for s in stories:
            for ac in stories[s]['acs']:
                if ac not in walked_acs:
                    F.add('PT09', 'Check', ac, f'{ac} is not shown by any path.', 'Add it to a path\'s `Shows:` line, or say in the path why it cannot be clicked.')

    # PT10 · built from the wireframes (the frames folder is the one the wireframes doc names in `frames:`)
    frames_rel = wf_head.get('frames') if isinstance(wf_head.get('frames'), str) else None
    frames_dir = (resolve_doc(wf_p, frames_rel) if frames_rel and wf_p else None) or os.path.join(app_dir, 'wireframes')
    if os.path.isdir(frames_dir):
        for n in sorted(os.listdir(frames_dir)):
            fp = os.path.normpath(os.path.join(frames_dir, n))
            if n.startswith('.') or os.path.isdir(fp):
                continue
            if fp not in frames_used:
                F.add('PT10', 'Check', f'{os.path.relpath(fp, app_dir)}', f'Frame {n} is not built: no screen has data-frame pointing at it.',
                      f'Add data-frame="{os.path.relpath(fp, proto)}" to the screen that builds it, or say why the frame was dropped.')
    for s in sorted(set(re.findall(r'ST-\d{2}', wf_raw))):
        if s in stories and s not in shown:
            F.add('PT10', 'Check', s, f'{s} has a wireframe but no screen.', f'Build it with data-st="{s}".')

    covered = sum(1 for s in stories if s in shown)
    all_acs = sum(len(v['acs']) for v in stories.values())
    stats = {'stories': len(stories), 'covered': covered, 'screens': len(screens), 'paths': stats_paths,
             'failure_paths': failures, 'acs': all_acs, 'acs_walked': len(walked_acs),
             'reachable': len(reach & set(screens)), 'start': start, 'requirements': len(reqs)}
    return F, stats, rel(prd_p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('prototype')
    ap.add_argument('--json')
    ap.add_argument('--today')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        print(f'!! --today {a.today} is not a calendar date (YYYY-MM-DD)', file=sys.stderr); sys.exit(2)
    F, stats, prd = check(a.prototype, today)
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    status = 'Needs work' if counts['Fix'] else 'Rules pass'
    out = {'schema': 'check-prototype/1', 'prototype': a.prototype, 'prd': prd, 'checked_on': today.isoformat(),
           'status': status, 'counts': counts, 'coverage': stats, 'findings': F.items}
    if a.json:
        tmp = a.json + '.tmp'
        json.dump(out, open(tmp, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        os.replace(tmp, a.json)
    if not a.quiet:
        print(f'{status}: Fix {counts["Fix"]} · Check {counts["Check"]} · stories with a screen {stats["covered"]} of {stats["stories"]}'
              f' · {stats["screens"]} screens ({stats["reachable"]} reachable) · {stats["paths"]} paths ({stats["failure_paths"]} failure)'
              f' · ACs walked {stats["acs_walked"]} of {stats["acs"]} · judgments not run')
        for g in ('Fix', 'Check'):
            for f in F.items:
                if f['grade'] == g:
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
    sys.exit(0 if status == 'Rules pass' else 1)


if __name__ == '__main__':
    main()
