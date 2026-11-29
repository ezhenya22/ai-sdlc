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

FOOTER = 'Independent work, not affiliated with Walmart.'
PALETTE_HEX = re.compile(r'#(0053e2|001e60|ffc220)(?![0-9a-f])', re.I)
PALETTE_RGB = {(0, 83, 226), (0, 30, 96), (255, 194, 32)}
RGB_RX = re.compile(r'rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})')
TEXT_EXT = {'.html', '.htm', '.css', '.js', '.mjs', '.json', '.webmanifest', '.svg', '.md', '.txt'}
CODE_EXT = {'.html', '.htm', '.css', '.js', '.mjs', '.svg'}
BRAND_NAME_RX = re.compile(r'walmart|spark|wordmark', re.I)
EVERYDAY_RX = re.compile(r'everyday\s*-?\s*sans', re.I)
EMAIL_RX = re.compile(r'(?<![\w.%+-])[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})')
SAFE_EMAIL_DOMAIN = re.compile(r'(?:^|\.)example\.(?:com|org|net)$|\.(?:example|test|invalid|localhost)$', re.I)
PHONE_RXS = [
    re.compile(r'(?<![\w#.\-+])(?:\+1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])'),   # US style
    re.compile(r'(?<![\w#+])\+\d{1,3}(?:[\s.-]?\(?\d{2,4}\)?){2,5}(?![\w-])'),                          # international
]
FICTIONAL_PHONE = re.compile(r'555[\s.-]?01\d\d')          # 555-0100…0199 is reserved for fiction
NET_JS = [(re.compile(r'\bfetch\s*\('), 'fetch()'), (re.compile(r'\bXMLHttpRequest\b'), 'XMLHttpRequest'),
          (re.compile(r'\bnew\s+WebSocket\b'), 'WebSocket'), (re.compile(r'\bEventSource\b'), 'EventSource'),
          (re.compile(r'\bsendBeacon\b'), 'sendBeacon'), (re.compile(r'\bimportScripts\s*\('), 'importScripts()'),
          (re.compile(r'''['"`]\s*(?:https?:)?//[A-Za-z0-9-]+\.[A-Za-z]'''), 'a remote URL')]
NET_CSS = [re.compile(r'''url\(\s*['"]?\s*(?:https?:)?//''', re.I), re.compile(r'''@import\s+(?:url\()?\s*['"]?\s*(?:https?:)?//''', re.I)]
NET_SVG = re.compile(r'''(?:href|src)\s*=\s*["']\s*(?:https?:)?//''', re.I)
NAV_ATTRS = ('href', 'src', 'action', 'poster', 'data-frame')
SCREEN_ATTRS = ('data-goto', 'data-next', 'data-fail', 'data-target')
BLANK_RX = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|\[fill[^\]]*\]|lorem ipsum', re.I)
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
MD_PLACEHOLDER = re.compile(r'<[a-z][a-z0-9]*(?:[ -][a-z0-9/]+)+>')     # <app-folder>, <person who decides>
HTML_PLACEHOLDER = re.compile(r'\{\{[^}]+\}\}')                          # {{App name}} in the html template
WALK_SECTIONS = ['How to run it', 'Paths']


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


def load_prd(path):
    raw, head, sections = parse_md(path)
    reqs = {}
    for r in table_rows(sections.get('Requirements', '')):
        if r and re.match(r'REQ-\d{2}$', r[0]):
            reqs[r[0]] = {'text': r[1] if len(r) > 1 else '', 'priority': r[2] if len(r) > 2 else ''}
    stories = {}
    for b in re.split(r'(?m)^###\s+', sections.get('User stories', ''))[1:]:
        m = re.match(r'(ST-\d{2})\b\s*[—–-]?\s*(.*)', b.splitlines()[0])
        if not m:
            continue
        cited = re.findall(r'REQ-\d{2}', ' '.join(re.findall(r'Requirement[s]?:\s*([^\n]+)', b)))
        acs = [a for a in re.findall(r'(AC-\d{2}\.\d+)', b)]
        stories[m.group(1)] = {'title': m.group(2).strip(), 'reqs': cited, 'acs': list(dict.fromkeys(acs))}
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


def md_common(path, raw, today, F, label):
    """C03 (blanks and leftover template placeholders) and C04 (`confirm —` format), as in review-doc."""
    fence = False
    for i, line in enumerate(raw.splitlines(), 1):
        if line.strip().startswith('```'):
            fence = not fence
            continue
        if fence or line.startswith('#') or line.strip().startswith('<!--'):
            continue
        clean = re.sub(r'`[^`]*`', '', line)
        for m in list(BLANK_RX.finditer(clean)) + list(MD_PLACEHOLDER.finditer(clean)):
            F.add('C03', 'Fix', f'{label} line {i}', f'"{m.group(0)}" counts as blank.',
                  'Answer it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        if not CONFIRM_LOOSE.search(line):
            continue
        ms = list(CONFIRM_RX.finditer(line))
        if not ms:
            F.add('C04', 'Fix', f'{label} line {i}', 'A `confirm —` placeholder is missing its owner or date.',
                  'Write it as `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        for m in ms:
            who, date = m.group('who').strip(), m.group('date')
            if not who or who.lower() in ('who', '<who>', 'someone', 'tbd'):
                F.add('C04', 'Fix', f'{label} line {i}', 'A `confirm —` placeholder has no named owner.',
                      'Name the person who will confirm it.', quote=line.strip()[:160])
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                F.add('C04', 'Fix', f'{label} line {i}', f'Confirm-by date "{date}" is not a date.', 'Use YYYY-MM-DD.')
            elif dt.date.fromisoformat(date) < today:
                F.add('C04', 'Check', f'{label} line {i}', f'The confirm-by date {date} has passed.',
                      'Get the answer, or move the date and say why.', quote=line.strip()[:160])


# ── html reading ─────────────────────────────────────────────────────────────
class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.els, self.ids, self.text, self.footer = [], {}, [], []
        self.scripts, self.styles = [], []
        self._footer, self._in, self._buf, self._at = 0, None, [], 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        line = self.getpos()[0]
        self.els.append((tag, a, line))
        if a.get('id'):
            self.ids[a['id']] = self.ids.get(a['id'], 0) + 1
        if a.get('style'):
            self.styles.append((line, a['style']))
        if tag == 'footer':
            self._footer += 1
        if tag in ('script', 'style'):
            self._in, self._buf, self._at = tag, [], line

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == 'footer':
            self._footer -= 1

    def handle_endtag(self, tag):
        if tag == 'footer' and self._footer:
            self._footer -= 1
        if tag == self._in:
            (self.scripts if tag == 'script' else self.styles).append((self._at, ''.join(self._buf)))
            self._in = None

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)
        elif self._footer:
            self.footer.append(data)
        elif data.strip():
            self.text.append((self.getpos()[0], data))


def read_page(path):
    p = Page()
    p.feed(open(path, encoding='utf-8').read())
    p.close()
    return p


def norm_ws(s):
    return re.sub(r'\s+', ' ', s).strip()


# ── the checks ───────────────────────────────────────────────────────────────
def check(proto, today):
    F = Findings()
    proto = os.path.abspath(proto)
    if not os.path.isdir(proto):
        print(f'!! {proto} is not a folder', file=sys.stderr); sys.exit(2)
    app_dir = os.path.dirname(proto)
    rel = lambda p: os.path.relpath(p, app_dir)

    # PT01 · the walkthrough header and the inputs it names
    walk_p = os.path.join(proto, 'WALKTHROUGH.md')
    whead, wsec, wraw = {}, {}, ''
    if not os.path.exists(walk_p):
        F.add('PT01', 'Fix', 'WALKTHROUGH.md', 'The prototype has no WALKTHROUGH.md.',
              'Write it from assets/walkthrough_template.md: header, how to run it, one path per story.')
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
    phead, reqs, stories = load_prd(prd_p)
    if not stories:
        print(f'!! {prd_p} has no ST-nn stories', file=sys.stderr); sys.exit(2)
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
        if ext in TEXT_EXT:
            try:
                texts[f] = open(f, encoding='utf-8').read()
            except UnicodeDecodeError:
                pass
        if ext in ('.html', '.htm'):
            pages[f] = read_page(f)

    # PT08 · phone viewport and installable look
    index = os.path.join(proto, 'index.html')
    if index not in pages:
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
            if isinstance(mj, dict):
                for k in ('name', 'short_name', 'start_url', 'display', 'icons'):
                    if not mj.get(k):
                        F.add('PT08', 'Fix', man[0], f'Manifest field `{k}` is missing.', f'Add `{k}`.')
                if mj.get('display') and mj['display'] not in ('standalone', 'fullscreen', 'minimal-ui'):
                    F.add('PT08', 'Fix', man[0], f'Manifest display "{mj["display"]}" does not look like an installed app.', 'Use "standalone".')
                for ic in mj.get('icons') or []:
                    src = (ic or {}).get('src', '')
                    if re.match(r'^[a-z][a-z0-9+.-]*:|^//', src, re.I):
                        F.add('PT05', 'Fix', man[0], f'Manifest icon `{src}` is remote.', 'Ship the icon in the prototype folder.')
                    elif not os.path.exists(os.path.join(os.path.dirname(mp), src.split('?')[0])):
                        F.add('PT04', 'Fix', man[0], f'Manifest icon `{src}` does not exist.', 'Add the file or fix the path.')
                su = str(mj.get('start_url') or '').split('?')[0].split('#')[0]
                if su and not re.match(r'^[a-z][a-z0-9+.-]*:|^//', su, re.I) and not os.path.exists(os.path.join(os.path.dirname(mp), su or '.')):
                    F.add('PT04', 'Fix', man[0], f'Manifest start_url `{su}` does not exist.', 'Point it at ./index.html.')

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
            screens[sid] = {'file': f, 'st': sts, 'frame': a.get('data-frame', ''), 'line': line}
    shown = {s for sc in screens.values() for s in sc['st']}
    for s in stories:
        if s not in shown:
            F.add('PT03', 'Fix', s, f'{s} ({stories[s]["title"]}) has no screen.', f'Build its frame as a screen with data-st="{s}".')

    # PT04 · every link and target resolves · PT05 · no network
    def local_target(base_file, value, where, attr):
        v = value.strip()
        if attr in SCREEN_ATTRS:
            sid = v.lstrip('#')
            if not sid or sid not in pages[base_file].ids:
                F.add('PT04', 'Fix', where, f'{attr}="{value}" names no element in {os.path.basename(base_file)}.', 'Point it at an existing screen id.')
            elif sid not in screens:
                F.add('PT04', 'Fix', where, f'{attr}="{value}" names an element that is not a screen.', 'Point it at a `.screen` id.')
            return
        if v in ('', '#'):
            F.add('PT04', 'Fix', where, f'{attr}="{value}" goes nowhere.', 'Point it at a screen, or make it a plain label.')
            return
        if v.lower().startswith('data:'):
            return
        if v.lower().startswith('javascript:'):
            F.add('PT04', 'Fix', where, f'{attr} uses a javascript: URL.', 'Use data-goto="<screen id>".')
            return
        if re.match(r'^[a-z][a-z0-9+.-]*:|^//', v, re.I):
            F.add('PT05', 'Fix', where, f'{attr}="{v[:80]}" leaves the prototype (external or mail/phone link).',
                  'Ship the file locally, or show the hand-off as a screen. The prototype makes no network calls.')
            return
        path, _, frag = v.partition('#')
        path = path.split('?')[0]
        if not path:
            if frag not in pages[base_file].ids:
                F.add('PT04', 'Fix', where, f'{attr}="{v}" names no element in {os.path.basename(base_file)}.', 'Point it at an existing screen id.')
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
                    local_target(f, a[attr], where, attr)
            if a.get('data-frame'):
                frames_used.add(os.path.normpath(os.path.join(os.path.dirname(f), a['data-frame'].split('#')[0])))
            for attr, val in a.items():
                if attr.startswith('on') and re.search(r'\bfetch\s*\(|XMLHttpRequest', val):
                    F.add('PT05', 'Fix', where, f'Inline {attr} makes a network call.', 'The prototype has no backend: show the result as a screen.')
        for line, js in pg.scripts:
            for rx, what in NET_JS:
                if rx.search(js):
                    F.add('PT05', 'Fix', f'{rel(f)} line {line}', f'An inline script uses {what}.', 'No backend: drive the demo with data-goto and demo data in the page.')
        for line, css in pg.styles:
            for rx in NET_CSS:
                if rx.search(css):
                    F.add('PT05', 'Fix', f'{rel(f)} line {line}', 'A style loads a remote resource (url() or @import).', 'Ship fonts and images locally, or drop them.')
    for f, t in texts.items():
        ext = os.path.splitext(f)[1].lower()
        if ext in ('.js', '.mjs'):
            for rx, what in NET_JS:
                for m in rx.finditer(t):
                    F.add('PT05', 'Fix', f'{rel(f)} line {t.count(chr(10), 0, m.start()) + 1}', f'The script uses {what}.',
                          'No backend: drive the demo with data-goto and demo data in the page.')
        if ext == '.css':
            for rx in NET_CSS:
                for m in rx.finditer(t):
                    F.add('PT05', 'Fix', f'{rel(f)} line {t.count(chr(10), 0, m.start()) + 1}', 'The stylesheet loads a remote resource.',
                          'Ship fonts and images locally, or drop them.')
            for m in re.finditer(r'''url\(\s*['"]?([^'")]+)['"]?\s*\)''', t):
                u = m.group(1).strip()
                if not re.match(r'^[a-z][a-z0-9+.-]*:|^//|^#', u, re.I) and not os.path.exists(os.path.join(os.path.dirname(f), u.split('?')[0].split('#')[0])):
                    F.add('PT04', 'Fix', f'{rel(f)} line {t.count(chr(10), 0, m.start()) + 1}', f'url({u}) does not exist.', 'Add the file or fix the path.')
        if ext == '.svg' and NET_SVG.search(t):
            F.add('PT05', 'Fix', rel(f), 'The SVG links a remote resource.', 'Inline it or ship it locally.')

    # PT06 · no real-looking personal data (every text file, the walkthrough too)
    for f, t in texts.items():
        for i, line in enumerate(t.splitlines(), 1):
            for m in EMAIL_RX.finditer(line):
                if not SAFE_EMAIL_DOMAIN.search(m.group(1)):
                    F.add('PT06', 'Fix', f'{rel(f)} line {i}', f'"{m.group(0)}" looks like a real email address.',
                          'Use a reserved demo domain: name@example.com (RFC 2606).', quote=line.strip()[:160])
            for rx in PHONE_RXS:
                for m in rx.finditer(line):
                    if not FICTIONAL_PHONE.search(m.group(0)):
                        F.add('PT06', 'Fix', f'{rel(f)} line {i}', f'"{m.group(0).strip()}" looks like a real phone number.',
                              'Drop it, or use the fictional range 555-0100 to 555-0199.', quote=line.strip()[:160])

    # PT07 · brand
    for f in files:
        if BRAND_NAME_RX.search(os.path.basename(f)):
            F.add('PT07', 'Fix', rel(f), 'A file name suggests a Walmart logo, wordmark or Spark.', 'Remove it: no Walmart logo, wordmark or Spark, ever.')
    for f, t in texts.items():
        ext = os.path.splitext(f)[1].lower()
        if ext not in CODE_EXT:
            continue
        for m in EVERYDAY_RX.finditer(t):
            F.add('PT07', 'Fix', f'{rel(f)} line {t.count(chr(10), 0, m.start()) + 1}', 'Everyday Sans appears: it is licensed to Walmart only.',
                  'Use the stack "DM Sans", system-ui, sans-serif.')
        for m in list(PALETTE_HEX.finditer(t)) + [x for x in RGB_RX.finditer(t) if tuple(int(g) for g in x.groups()) in PALETTE_RGB]:
            start = max(t.rfind(';', 0, m.start()), t.rfind('{', 0, m.start()), t.rfind('\n', 0, m.start()), t.rfind('"', 0, m.start()) if ext != '.css' else -1)
            if ext == '.svg' or not re.search(r'--[\w-]+\s*:\s*$', t[start + 1:m.start()]):
                F.add('PT07', 'Fix', f'{rel(f)} line {t.count(chr(10), 0, m.start()) + 1}', f'Palette color {m.group(0)} is used outside a design token.',
                      'Declare it once as a custom property on :root (e.g. --blue: #0053e2;) and use var(--blue).')
        css_bits = [t] if ext == '.css' else []
        if ext in ('.html', '.htm') and f in pages:
            css_bits += [c for _, c in pages[f].styles]
        for css in css_bits:
            for m in re.finditer(r'(?:font-family|--font[\w-]*)\s*:\s*([^;{}]+)', css, re.I):
                v = m.group(1).strip()
                low = v.lower()
                if low.startswith('var(') or low in ('inherit', 'initial', 'unset', 'revert') or 'monospace' in low:
                    continue
                first = v.split(',')[0].strip().strip('"\'').lower()
                if first != 'dm sans' or 'system-ui' not in low:
                    F.add('PT07', 'Fix', rel(f), f'Font stack `{v[:60]}` is not "DM Sans", system-ui.', 'Use --font: "DM Sans", system-ui, sans-serif.')
    for f, pg in pages.items():
        if FOOTER.lower() not in norm_ws(' '.join(pg.footer)).lower():
            F.add('PT07', 'Fix', rel(f), f'No <footer> saying "{FOOTER}"', f'Add <footer>{FOOTER}</footer> to the page.')
        for tag, a, line in pg.els:
            for attr, val in a.items():
                if attr in ('src', 'href', 'alt', 'id', 'class', 'aria-label', 'title') or attr.startswith('data-'):
                    if val and not re.match(r'^(?:https?:)?//', val) and BRAND_NAME_RX.search(val):
                        F.add('PT07', 'Fix', f'{rel(f)} line {line}', f'{attr}="{val[:60]}" suggests a Walmart logo, wordmark or Spark.',
                              'Remove it: no Walmart logo, wordmark or Spark, ever.')
        for line, txt in pg.text:
            if re.search(r'walmart', txt, re.I):
                F.add('PT07', 'Check', f'{rel(f)} line {line}', 'The word Walmart appears outside the footer: it can read as a wordmark or a claim of affiliation.',
                      'Keep the name to the footer, or say why it is there.', quote=norm_ws(txt)[:160])
            for m in HTML_PLACEHOLDER.finditer(txt):
                F.add('C03', 'Fix', f'{rel(f)} line {line}', f'Template placeholder "{m.group(0)}" was left in.', 'Fill it.')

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
            sm = re.search(r'Story:\s*(ST-\d{2})', b)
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
            seen_st = False
            for n, step in enumerate(steps, 1):
                refs = re.findall(r'`#([\w-]+)`', step)
                if not refs:
                    F.add('PT09', 'Check', f'{where} step {n}', 'The step names no screen.', 'Start it with the screen id in backticks, e.g. `#home`.')
                for r in refs:
                    if r not in screens:
                        F.add('PT09', 'Fix', f'{where} step {n}', f'Screen `#{r}` does not exist in the prototype.', 'Name an existing screen id.')
                    elif sid in screens[r]['st']:
                        seen_st = True
            if steps and not seen_st:
                F.add('PT09', 'Check', where, f'No step lands on a screen tagged {sid}.', f'Walk through at least one screen with data-st="{sid}".')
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

    # PT10 · built from the wireframes
    frames_dir = os.path.join(app_dir, 'wireframes')
    if os.path.isdir(frames_dir):
        for n in sorted(os.listdir(frames_dir)):
            fp = os.path.normpath(os.path.join(frames_dir, n))
            if n.startswith('.') or os.path.isdir(fp):
                continue
            if fp not in frames_used:
                F.add('PT10', 'Check', f'wireframes/{n}', f'Frame {n} is not built: no screen has data-frame pointing at it.',
                      f'Add data-frame="../wireframes/{n}" to the screen that builds it, or say why the frame was dropped.')
    if wf_p:
        for s in sorted(set(re.findall(r'ST-\d{2}', open(wf_p, encoding='utf-8').read()))):
            if s in stories and s not in shown:
                F.add('PT10', 'Check', s, f'{s} has a wireframe but no screen.', f'Build it with data-st="{s}".')

    covered = sum(1 for s in stories if s in shown)
    all_acs = sum(len(v['acs']) for v in stories.values())
    stats = {'stories': len(stories), 'covered': covered, 'screens': len(screens), 'paths': stats_paths,
             'failure_paths': failures, 'acs': all_acs, 'acs_walked': len(walked_acs)}
    return F, stats, rel(prd_p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('prototype')
    ap.add_argument('--json')
    ap.add_argument('--today')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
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
              f' · {stats["screens"]} screens · {stats["paths"]} paths ({stats["failure_paths"]} failure)'
              f' · ACs walked {stats["acs_walked"]} of {stats["acs"]} · judgments not run')
        for g in ('Fix', 'Check'):
            for f in F.items:
                if f['grade'] == g:
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
    sys.exit(0 if status == 'Rules pass' else 1)


if __name__ == '__main__':
    main()
