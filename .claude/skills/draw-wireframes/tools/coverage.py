#!/usr/bin/env python3
"""draw-wireframes coverage: every PRD story has exactly one frame, and every id a frame cites is real.

  coverage.py docs/<app>/02-wireframes.md                 reads `prd:` and `frames:` from the doc's header
  coverage.py --prd docs/<app>/01-prd.md --frames docs/<app>/wireframes
  coverage.py docs/<app>/02-wireframes.md --write         rewrite the coverage table between the markers in the doc
  coverage.py docs/<app>/02-wireframes.md --check-table   exit 1 if that table differs from the frames, or coverage fails
  --json   machine-readable result

Frames are the .html / .svg files in the frames folder, named ST-nn-<slug>. Each one is tagged, machine-readably:
  data-story="ST-01"            exactly once, on the frame's root element
  data-ac="AC-01.1"             on the element (usually one phone state) that shows that criterion: one id per tag
  data-not-shown="AC-01.3"      on an element whose text says why that criterion is not drawn: one id per tag
An AC counts as shown only when its tag sits on a rendered element with visible content: at least 3 different words
of text that are not ids, or a labeled control. A tag on an empty or hidden element counts for nothing.
The PRD's stories are its `### ST-nn` blocks under "## User stories"; a story's own criteria are the ids that open
its bullets (`- **AC-nn.m** ...`), not every AC id its text mentions. A story or AC id the script cannot read is an
error, never a smaller denominator.
Prints "Stories with a frame: N of M". Deterministic; reads only, except --write.
Exit code: 0 every story has one frame, every cited id exists in the PRD and belongs to the frame's story, and every
AC is shown or not shown with a reason · 1 any of those fails (with --check-table: also when the table is stale) ·
2 an input can't be read.
"""
import argparse, glob, json, os, re, sys
from html.parser import HTMLParser

START = '<!-- coverage:start (written by .claude/skills/draw-wireframes/tools/coverage.py; do not edit by hand) -->'
END = '<!-- coverage:end -->'
FRAME_RX = re.compile(r'^(ST-\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.(html|svg)$')
ST_RX, AC_RX = re.compile(r'^ST-\d{2}$'), re.compile(r'^AC-(\d{2})\.\d+$')
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
MIN_WORDS = 3                      # visible words a shown state needs, and words a not-shown reason needs
ID_TOKEN_RX = re.compile(r'^(?:AC-\d+\.\d+|ST-\d+|REQ-\d+)$')
CONTROLS = {'input', 'textarea', 'select', 'button', 'option', 'meter', 'progress'}
CONTROL_LABELS = ('aria-label', 'placeholder', 'value', 'alt', 'title')
NEVER_RENDERED = {'template', 'script', 'style', 'noscript', 'title', 'head'}
HIDING_STYLE_RX = re.compile(r'display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?![.\d])|font-size\s*:\s*0(?![.\d])', re.I)
# what a PRD story heading and an AC bullet look like, and what a broken one looks like
STORY_HEAD_RX = re.compile(r'(ST-\d{2})(?![\d.])\s*[—–:-]?\s*(.*)')
STORY_LIKE_RX = re.compile(r'st[\s_-]*\d', re.I)
AC_BULLET_RX = re.compile(r'(?m)^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(?:\*\*|__)?[ \t]*(AC(?=[-–.\s]?\d)[-–.\s]?\d[\d.–-]*)', re.I)
NOT_A_REASON_RX = re.compile(r'(?:to be (?:decided|confirmed|defined|done|drawn)(?: later)?|not (?:yet )?(?:drawn|shown|done|needed)'
                             r'|later|n/?a|none|tbd|todo|tbc|coming soon|see above)[.!]?', re.I)


# ── reading ──────────────────────────────────────────────────────────────────
def header(raw):
    m = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    h = {}
    for line in (m.group(1).splitlines() if m else []):
        kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if kv:
            h[kv.group(1)] = kv.group(2).split('  #')[0].strip()
    return h


def repo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while d != '/' and not os.path.isdir(os.path.join(d, 'sdlc')):
        d = os.path.dirname(d)
    return d if d != '/' else os.path.dirname(os.path.abspath(path))


def read_prd(path):
    """(stories, header, problems). stories = {ST-nn: {'title': str, 'acs': [its own AC ids, in order]}} from the
    `### ST-nn` blocks under "## User stories". A story's own criteria are the ids that OPEN its bullets
    (`- **AC-nn.m** ...`); an AC id mentioned inside another criterion's text is a cross-reference, not a criterion.
    problems = [(rule, where, message)] for every story or AC id the script cannot count: these are errors, so a
    malformed id never just makes the denominator smaller."""
    raw = open(path, encoding='utf-8').read()
    m = re.search(r'(?ms)^##\s+User stories\s*$(.*?)(?=^##\s|\Z)', raw)
    section = m.group(1) if m else ''
    parts = re.split(r'(?m)^###\s+', section)
    stories, problems, seen_ac = {}, [], {}
    indexed = []                     # ST ids listed in a table before the first story block (the story index)
    for line in parts[0].splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if line.strip().startswith('|') else []
        if cells and ST_RX.match(cells[0]):
            indexed.append(cells[0])
    for block in parts[1:]:
        first = block.splitlines()[0].strip() if block.strip() else ''
        openers = [re.sub(r'[.–-]+$', '', t) for t in AC_BULLET_RX.findall(block)]
        sm = STORY_HEAD_RX.match(first)
        if not sm:
            if STORY_LIKE_RX.match(first) or openers:
                problems.append(('W03', 'PRD', f'PRD story heading "### {first[:60]}" has no valid story id (ST-nn, two digits): '
                                               f'the story cannot be counted or given a frame.'))
            continue
        sid = sm.group(1)
        if sid in stories:
            problems.append(('W03', 'PRD', f'The PRD has two "### {sid}" story blocks; ids are never reused.'))
            continue
        acs = []
        for tok in openers:
            am = AC_RX.match(tok)
            if not am:
                problems.append(('W05', 'PRD', f'{sid}: a criterion opens with "{tok}", which is not a valid id (AC-nn.m): it cannot be counted.'))
            elif f'ST-{am.group(1)}' != sid:
                problems.append(('W05', 'PRD', f'{sid}: a criterion opens with {tok}, whose number belongs to ST-{am.group(1)}: it cannot be counted.'))
            elif tok in seen_ac:
                problems.append(('W05', 'PRD', f'{tok} opens two criteria in the PRD; ids are never reused.'))
            else:
                seen_ac[tok] = sid
                acs.append(tok)
        if not openers:
            problems.append(('W05', 'PRD', f'{sid} has no acceptance criteria the script can read (expected bullets that open with `AC-nn.m`).'))
        stories[sid] = {'title': sm.group(2).strip(), 'acs': acs}
    for sid in dict.fromkeys(indexed):
        if sid not in stories:
            problems.append(('W03', 'PRD', f'{sid} is in the PRD\'s story index but has no "### {sid}" block: the story cannot be counted.'))
    return stories, header(raw), problems


def parse_prd(path):
    """{ST-nn: {'title': str, 'acs': [AC ids in order]}} and the PRD header. See read_prd for the problems list."""
    stories, head, _ = read_prd(path)
    return stories, head


def words(text):
    """The words of a text that can count as content: at least two letters or digits, and not an id."""
    out = []
    for w in text.split():
        core = re.sub(r'^\W+|\W+$', '', w)
        if core and not ID_TOKEN_RX.match(core) and len(re.findall(r'[^\W_]', core)) >= 2:
            out.append(core.lower())
    return out


def enough(text):
    return len(set(words(text))) >= MIN_WORDS


class Frame(HTMLParser):
    """Collects the tags coverage needs, plus what check_wireframes.py lints (styles, fonts, links, footer)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.story, self.ac, self.not_shown, self.viewport = [], [], [], []
        self.ac_tags, self.ns_tags = [], []      # one dict per data-ac / data-not-shown attribute (see _tag)
        self.els, self.text = [], []             # every element (tag, attrs, line) · the frame's visible text
        self.meta_viewport, self.unreadable = False, False
        self.styles, self.inline_styles, self.paint = [], [], []
        self.scripts, self.external, self.footer = 0, [], None
        self._stack, self._open, self._in_style = [], [], False   # open elements · open text captures

    @staticmethod
    def _ids(value):
        return [x for x in re.split(r'[\s,]+', value) if x]

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        line = self.getpos()[0]
        self.els.append((tag, a, line))
        up = self._stack[-1] if self._stack else {'hidden': False, 'classes': frozenset()}
        hidden = (up['hidden'] or tag in NEVER_RENDERED or 'hidden' in a or a.get('aria-hidden', '').lower() == 'true'
                  or bool(HIDING_STYLE_RX.search(a.get('style', ''))))
        classes = up['classes'] | frozenset(a.get('class', '').split())
        if 'data-story' in a:
            self.story.append(a['data-story'].strip())
        if 'data-viewport' in a:
            self.viewport.append(a['data-viewport'].strip())
        if tag == 'meta' and a.get('name', '').lower() == 'viewport':
            self.meta_viewport = True
        if tag == 'script':
            self.scripts += 1
        for k in ('src', 'href', 'xlink:href'):
            if re.match(r'^\s*(https?:)?//', a.get(k, ''), re.I):
                self.external.append(f'<{tag} {k}="{a[k]}">')
        if tag == 'link' and 'stylesheet' in a.get('rel', '').lower() and not re.match(r'^\s*(https?:)?//', a.get('href', ''), re.I):
            self.external.append(f'<link rel="stylesheet" href="{a.get("href", "")}">')
        if a.get('style'):
            self.inline_styles.append(a['style'])
        for k in ('fill', 'stroke', 'stop-color', 'flood-color', 'lighting-color', 'color', 'bgcolor'):
            if a.get(k):
                self.paint.append(a[k])
        if tag == 'style':
            self._in_style = True
        opened = []
        for attr, bucket in (('data-ac', self.ac_tags), ('data-not-shown', self.ns_tags)):
            if attr in a:
                cap = {'attr': attr, 'raw': a[attr], 'ids': self._ids(a[attr]), 'hidden': hidden, 'classes': classes,
                       'line': line, 'buf': [], 'text': ''}
                bucket.append(cap)
                opened.append(cap)
        if tag == 'footer' and self.footer is None:
            self.footer = ''
            opened.append({'attr': 'footer', 'buf': [], 'hidden': hidden})
        if tag in CONTROLS and not hidden:        # a labeled control is visible content
            label = ' '.join(a[k] for k in CONTROL_LABELS if a.get(k))
            for c in self._open + opened:
                c['buf'].append(' ' + label + ' ')
        if tag in VOID:
            for c in opened:
                self._close(c)
            return
        self._open += opened
        self._stack.append({'tag': tag, 'hidden': hidden, 'classes': classes, 'opened': opened})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def _close(self, cap):
        text = re.sub(r'\s+', ' ', ''.join(cap['buf'])).strip()
        if cap['attr'] == 'footer':
            self.footer = (self.footer + ' ' + text).strip()
        else:
            cap['text'] = text

    def handle_endtag(self, tag):
        if tag in VOID or not any(e['tag'] == tag for e in self._stack):
            return
        if tag == 'style':
            self._in_style = False
        while self._stack:
            e = self._stack.pop()
            for c in e['opened']:
                self._close(c)
                self._open.remove(c)
            if e['tag'] == tag:
                break

    def handle_data(self, data):
        if self._in_style:
            self.styles.append(data)
            return
        if self._stack and self._stack[-1]['hidden']:
            return
        self.text.append(data)
        for c in self._open:
            c['buf'].append(data)

    def finish(self):
        while self._stack:                            # unclosed elements at end of file
            for c in self._stack.pop()['opened']:
                self._close(c)
        self._open = []
        css = re.sub(r'/\*.*?\*/', '', '\n'.join(self.styles), flags=re.S)
        hidden_classes = set()                        # .x { display: none } hides every element of class x
        for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
            if HIDING_STYLE_RX.search(body):
                for s in sel.split(','):
                    cm = re.fullmatch(r'\s*[A-Za-z0-9]*\.([\w-]+)\s*', s)
                    if cm:
                        hidden_classes.add(cm.group(1))
        for t in self.ac_tags + self.ns_tags:
            t['hidden'] = t['hidden'] or bool(t['classes'] & hidden_classes)
            if t['hidden']:
                t['text'] = ''
        self.ac = [i for t in self.ac_tags for i in t['ids']]
        self.not_shown = [(t['ids'][0], t['text']) for t in self.ns_tags if len(t['ids']) == 1]
        self.visible_text = re.sub(r'\s+', ' ', ''.join(self.text)).strip()
        self.footer = re.sub(r'\s+', ' ', self.footer).strip() if self.footer is not None else None


def parse_frame(path):
    p = Frame()
    try:
        p.raw = open(path, encoding='utf-8').read()
    except UnicodeDecodeError:
        p.raw, p.unreadable = '', True
    p.feed(p.raw)
    p.close()
    p.finish()
    return p


def frame_files(folder):
    return sorted(f for f in glob.glob(os.path.join(folder, '*')) if f.lower().endswith(('.html', '.svg')) and os.path.isfile(f))


def reason(ac, text):
    """The why, without a leading "AC-nn.m is not drawn:" the frame shows for people."""
    t = re.sub(rf'^{re.escape(ac)}\s*[·:—–-]?\s*', '', text)
    t = re.sub(r'^(is\s+)?not\s+(drawn|shown)\s*[.:—–-]?\s*', '', t, flags=re.I)
    return t[:1].upper() + t[1:]


def is_reason(ac, text):
    """A not-shown note gives a reason when, past the "AC-nn.m is not drawn" opener, at least 3 words say why."""
    r = reason(ac, text).strip()
    return enough(r) and not NOT_A_REASON_RX.fullmatch(r)


# ── computing ────────────────────────────────────────────────────────────────
def compute(prd_path, frames_dir):
    stories, prd_head, problems = read_prd(prd_path)
    all_acs = {ac for s in stories.values() for ac in s['acs']}
    errors, frames, by_story = list(problems), [], {}
    for fp in frame_files(frames_dir):
        name = os.path.basename(fp)
        fr = parse_frame(fp)
        rec = {'file': fp, 'name': name, 'story': None, 'ac': [], 'tagged': list(dict.fromkeys(fr.ac)), 'weak': {},
               'not_shown': fr.not_shown, 'parsed': fr}
        frames.append(rec)
        fm = FRAME_RX.match(name)
        if fr.unreadable:
            errors.append(('W04', name, f'{name} is not UTF-8 text: its tags cannot be read.'))
            continue
        if len(fr.story) != 1:
            errors.append(('W04', name, f'{name} has {len(fr.story)} data-story tags; a frame has exactly one.'))
            continue
        sid = fr.story[0]
        rec['story'] = sid
        if not ST_RX.match(sid) or sid not in stories:
            errors.append(('W04', name, f'{name} cites {sid}, which is not a story in the PRD.'))
            continue
        if not fm or fm.group(1) != sid:
            errors.append(('W04', name, f'File name {name} does not start with its story id {sid} (ST-nn-<slug>.html).'))
        by_story.setdefault(sid, []).append(rec)
        for t in fr.ac_tags + fr.ns_tags:
            if len(t['ids']) != 1:
                errors.append(('W04', name, f'{name} line {t["line"]}: {t["attr"]}="{t["raw"]}" names {len(t["ids"])} criteria; '
                                            f'one tag names one criterion, on the element that shows it.'))
            for ac in t['ids']:
                am = AC_RX.match(ac)
                if ac not in all_acs:
                    errors.append(('W04', name, f'{name} cites {ac}, which is not an acceptance criterion in the PRD.'))
                elif am and f'ST-{am.group(1)}' != sid:
                    errors.append(('W04', name, f'{name} is the {sid} frame but cites {ac}, which belongs to ST-{am.group(1)}.'))
        shown = []
        for t in fr.ac_tags:
            if len(t['ids']) != 1 or t['ids'][0] not in stories[sid]['acs']:
                continue
            ac = t['ids'][0]
            if t['hidden']:
                rec['weak'].setdefault(ac, 'its tag sits on a hidden element')
            elif not enough(t['text']):
                n = len(set(words(t['text'])))
                rec['weak'].setdefault(ac, f'its tag sits on an element with {n} word{"" if n == 1 else "s"} of visible content '
                                           f'(a shown state needs at least {MIN_WORDS}, or a labeled control)')
            else:
                shown.append(ac)
        rec['ac'] = list(dict.fromkeys(shown))
    for sid, s in stories.items():
        fl = by_story.get(sid, [])
        if not fl:
            errors.append(('W03', sid, f'{sid} has no frame.'))
            continue
        if len(fl) > 1:
            errors.append(('W03', sid, f'{sid} has {len(fl)} frames ({", ".join(f["name"] for f in fl)}); draw one per story, with its states inside.'))
        shown = {a for f in fl for a in f['ac']}
        tagged = {a for f in fl for a in f['tagged']}
        weak = {a: w for f in fl for a, w in f['weak'].items()}
        ns = {}
        for f in fl:
            for i, text in f['not_shown']:
                ns.setdefault(i, []).append(text)
        for ac in s['acs']:
            if ac in tagged and ac in ns:
                errors.append(('W05', ac, f'{ac} is tagged both shown and not shown.'))
            elif ac in ns and not any(is_reason(ac, t) for t in ns[ac]):
                errors.append(('W05', ac, f'{ac} is marked not shown with no reason (after "{ac} is not drawn", the note needs at least '
                                          f'{MIN_WORDS} words saying why).'))
            elif ac not in shown and ac in weak:
                errors.append(('W05', ac, f'{ac} is not shown: {weak[ac]}.'))
            elif ac not in shown and ac not in ns:
                errors.append(('W05', ac, f'{ac} is neither shown in the {sid} frame nor marked data-not-shown with a reason.'))
    covered = sum(1 for sid in stories if by_story.get(sid))
    shown_n = sum(1 for sid, s in stories.items() for ac in s['acs'] if any(ac in f['ac'] for f in by_story.get(sid, [])))
    ns_n = sum(1 for sid, s in stories.items() for ac in s['acs']
               if any(ac == i and is_reason(ac, t) for f in by_story.get(sid, []) for i, t in f['not_shown']) and
               not any(ac in f['tagged'] for f in by_story.get(sid, [])))
    total = len(all_acs)
    return {'stories': stories, 'prd_head': prd_head, 'frames': frames, 'by_story': by_story, 'errors': errors,
            'stats': {'stories': len(stories), 'covered': covered, 'frames': len(frames), 'acs': total,
                      'shown': shown_n, 'not_shown': ns_n, 'unaccounted': total - shown_n - ns_n,
                      'prd_problems': len(problems)}}


def render_table(res, doc_dir):
    def cell(s):
        return s.replace('|', '\\|')
    T = [START, '| Story | Frame | AC shown | Not shown (why) |', '|---|---|---|---|']
    for sid, s in res['stories'].items():
        fl = res['by_story'].get(sid, [])
        frame = ', '.join(f'[{f["name"]}]({os.path.relpath(f["file"], doc_dir)})' for f in fl) or '**no frame**'
        shown = ', '.join(a for a in s['acs'] if any(a in f['ac'] for f in fl)) or '—'
        ns = '; '.join(f'{i}: {reason(i, t)}' for f in fl for i, t in f['not_shown'] if i in s['acs']) or '—'
        T.append(f'| {sid} {cell(s["title"])} | {frame} | {shown} | {cell(ns)} |')
    st = res['stats']
    T += ['', f'Stories with a frame: {st["covered"]} of {st["stories"]} · AC shown: {st["shown"]} of {st["acs"]} · '
              f'not shown with a reason: {st["not_shown"]} · unaccounted: {st["unaccounted"]}', END]
    return '\n'.join(T)


def table_block(raw):
    i, j = raw.find(START), raw.find(END)
    return raw[i:j + len(END)] if i >= 0 and j > i else None


def resolve(args):
    if args.doc:
        raw = open(args.doc, encoding='utf-8').read()
        h = header(raw)
        root = repo_root(args.doc)
        if not h.get('prd') or not h.get('frames'):
            raise SystemExit(f'!! {args.doc}: header needs `prd:` and `frames:`')
        return os.path.join(root, h['prd']), os.path.join(root, h['frames']), raw
    if not (args.prd and args.frames):
        raise SystemExit('!! give a wireframes doc, or --prd and --frames')
    return args.prd, args.frames, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('doc', nargs='?')
    ap.add_argument('--prd')
    ap.add_argument('--frames')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check-table', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    try:
        prd, frames, raw = resolve(a)
    except SystemExit as e:
        print(e, file=sys.stderr); sys.exit(2)
    if not os.path.isfile(prd) or not os.path.isdir(frames):
        print(f'!! PRD {prd} or frames folder {frames} not found', file=sys.stderr); sys.exit(2)
    try:
        res = compute(prd, frames)
    except UnicodeDecodeError:
        print(f'!! {prd} is not UTF-8 text', file=sys.stderr); sys.exit(2)
    if not res['stories']:
        print(f'!! no ST-nn stories found in {prd}', file=sys.stderr)
        for r, w, m in res['errors']:
            print(f'   {r} · {m}', file=sys.stderr)
        sys.exit(2)
    st = res['stats']
    if (a.write or a.check_table) and raw is None:
        print('!! --write and --check-table need the wireframes doc', file=sys.stderr); sys.exit(2)
    if a.write or a.check_table:
        want = render_table(res, os.path.dirname(os.path.abspath(a.doc)))
        have = table_block(raw)
        if a.check_table:
            if have != want:
                print('stale: the coverage table differs from the frames; run coverage.py --write'); sys.exit(1)
            if res['errors']:
                print(f'current: coverage table matches the frames, but coverage fails with {len(res["errors"])} error(s):')
                for r, w, m in res['errors']:
                    print(f'  ✗ {r} · {m}')
                sys.exit(1)
            print('current: coverage table matches the frames'); sys.exit(0)
        if have is None:
            print(f'!! no coverage markers in {a.doc}; put the two marker lines under "## Coverage"', file=sys.stderr); sys.exit(2)
        tmp = a.doc + '.tmp'
        open(tmp, 'w', encoding='utf-8').write(raw.replace(have, want))
        os.replace(tmp, a.doc)
        print(f'wrote the coverage table in {a.doc}')
    if a.json:
        print(json.dumps({'schema': 'draw-wireframes-coverage/1', 'stats': st,
                          'errors': [{'rule': r, 'where': w, 'message': m} for r, w, m in res['errors']],
                          'frames': [{'file': f['name'], 'story': f['story'], 'ac': f['ac'], 'tagged': f['tagged'],
                                      'not_shown': [i for i, _ in f['not_shown']]} for f in res['frames']]},
                         indent=1, ensure_ascii=False))
    elif not a.write:
        print(f'Stories with a frame: {st["covered"]} of {st["stories"]} · AC shown: {st["shown"]} of {st["acs"]} · '
              f'not shown with a reason: {st["not_shown"]} · unaccounted: {st["unaccounted"]}')
        for sid, s in res['stories'].items():
            fl = res['by_story'].get(sid, [])
            print(f'  {sid}  {", ".join(f["name"] for f in fl) or "NO FRAME":40} {" ".join(a for a in s["acs"] if any(a in f["ac"] for f in fl)) or "—"}')
        for r, w, m in res['errors']:
            print(f'  ✗ {r} · {m}')
    sys.exit(1 if res['errors'] else 0)


if __name__ == '__main__':
    main()
