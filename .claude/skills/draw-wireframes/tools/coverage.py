#!/usr/bin/env python3
"""draw-wireframes coverage: every PRD story has exactly one frame, and every id a frame cites is real.

  coverage.py docs/<app>/02-wireframes.md                 reads `prd:` and `frames:` from the doc's header
  coverage.py --prd docs/<app>/01-prd.md --frames docs/<app>/wireframes
  coverage.py docs/<app>/02-wireframes.md --write         rewrite the coverage table between the markers in the doc
  coverage.py docs/<app>/02-wireframes.md --check-table   exit 1 if that table differs from the frames
  --json   machine-readable result

Frames are the .html / .svg files in the frames folder, named ST-nn-<slug>. Each one is tagged, machine-readably:
  data-story="ST-01"            exactly once, on the frame's root element
  data-ac="AC-01.1 AC-01.2"     on each element (usually one phone state) that shows those criteria
  data-not-shown="AC-01.3"      on an element whose text says why that criterion is not drawn
Prints "Stories with a frame: N of M". Deterministic; reads only, except --write.
Exit code: 0 every story has one frame, every cited id exists in the PRD and belongs to the frame's story, and every
AC is shown or not shown with a reason · 1 any of those fails · 2 an input can't be read.
"""
import argparse, glob, json, os, re, sys
from html.parser import HTMLParser

START = '<!-- coverage:start (written by .claude/skills/draw-wireframes/tools/coverage.py; do not edit by hand) -->'
END = '<!-- coverage:end -->'
FRAME_RX = re.compile(r'^(ST-\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.(html|svg)$')
ST_RX, AC_RX = re.compile(r'^ST-\d{2}$'), re.compile(r'^AC-(\d{2})\.\d+$')
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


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


def parse_prd(path):
    """{ST-nn: {'title': str, 'acs': [AC ids in order]}} from the PRD's User stories section."""
    raw = open(path, encoding='utf-8').read()
    m = re.search(r'(?ms)^##\s+User stories\s*$(.*?)(?=^##\s|\Z)', raw)
    stories = {}
    for block in re.split(r'(?m)^###\s+', m.group(1) if m else '')[1:]:
        first = block.splitlines()[0]
        sm = re.match(r'(ST-\d{2})\b\s*[—–-]?\s*(.*)', first)
        if not sm:
            continue
        acs = list(dict.fromkeys(re.findall(r'\b(AC-\d{2}\.\d+)\b', block)))
        stories[sm.group(1)] = {'title': sm.group(2).strip(), 'acs': acs}
    return stories, header(raw)


class Frame(HTMLParser):
    """Collects the tags coverage needs, plus what check_wireframes.py lints (styles, fonts, links, footer)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.story, self.ac, self.not_shown, self.viewport = [], [], [], []
        self.meta_viewport = False
        self.styles, self.inline_styles, self.paint = [], [], []
        self.scripts, self.external, self.footer = 0, [], None
        self.depth, self._caps, self._in_style, self._in_footer = 0, [], False, None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        if 'data-story' in a:
            self.story.append(a['data-story'].strip())
        if 'data-viewport' in a:
            self.viewport.append(a['data-viewport'].strip())
        if 'data-ac' in a:
            self.ac += [x for x in re.split(r'[\s,]+', a['data-ac']) if x]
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
        for k in ('fill', 'stroke', 'stop-color', 'color', 'bgcolor'):
            if a.get(k):
                self.paint.append(a[k])
        if tag == 'style':
            self._in_style = True
        if tag in VOID:
            return
        self.depth += 1
        if 'data-not-shown' in a:
            ids = [x for x in re.split(r'[\s,]+', a['data-not-shown']) if x]
            self._caps.append([self.depth, ids, []])
        if tag == 'footer' and self._in_footer is None:
            self._in_footer = self.depth
            self.footer = ''

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag == 'style':
            self._in_style = False
        while self._caps and self._caps[-1][0] >= self.depth:
            d, ids, buf = self._caps.pop()
            text = re.sub(r'\s+', ' ', ''.join(buf)).strip()
            self.not_shown += [(i, text) for i in ids]
        if self._in_footer is not None and self.depth <= self._in_footer:
            self._in_footer = None
        self.depth -= 1

    def handle_data(self, data):
        if self._in_style:
            self.styles.append(data)
            return
        for c in self._caps:
            c[2].append(data)
        if self._in_footer is not None:
            self.footer += data


def parse_frame(path):
    p = Frame()
    p.feed(open(path, encoding='utf-8').read())
    p.close()
    while p._caps:                                    # unclosed element at end of file
        d, ids, buf = p._caps.pop()
        p.not_shown += [(i, re.sub(r'\s+', ' ', ''.join(buf)).strip()) for i in ids]
    p.footer = re.sub(r'\s+', ' ', p.footer).strip() if p.footer is not None else None
    return p


def frame_files(folder):
    return sorted(f for f in glob.glob(os.path.join(folder, '*')) if f.endswith(('.html', '.svg')) and os.path.isfile(f))


# ── computing ────────────────────────────────────────────────────────────────
def compute(prd_path, frames_dir):
    stories, prd_head = parse_prd(prd_path)
    all_acs = {ac for s in stories.values() for ac in s['acs']}
    errors, frames, by_story = [], [], {}
    for fp in frame_files(frames_dir):
        name = os.path.basename(fp)
        fr = parse_frame(fp)
        rec = {'file': fp, 'name': name, 'story': None, 'ac': [], 'not_shown': fr.not_shown, 'parsed': fr}
        frames.append(rec)
        fm = FRAME_RX.match(name)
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
        for ac in fr.ac + [i for i, _ in fr.not_shown]:
            am = AC_RX.match(ac)
            if ac not in all_acs:
                errors.append(('W04', name, f'{name} cites {ac}, which is not an acceptance criterion in the PRD.'))
            elif am and f'ST-{am.group(1)}' != sid:
                errors.append(('W04', name, f'{name} is the {sid} frame but cites {ac}, which belongs to ST-{am.group(1)}.'))
        rec['ac'] = list(dict.fromkeys(a for a in fr.ac if a in stories[sid]['acs']))
    for sid, s in stories.items():
        fl = by_story.get(sid, [])
        if not fl:
            errors.append(('W03', sid, f'{sid} has no frame.'))
            continue
        if len(fl) > 1:
            errors.append(('W03', sid, f'{sid} has {len(fl)} frames ({", ".join(f["name"] for f in fl)}); draw one per story, with its states inside.'))
        shown = {a for f in fl for a in f['ac']}
        ns = {}
        for f in fl:
            for i, text in f['not_shown']:
                ns.setdefault(i, []).append(text)
        for ac in s['acs']:
            if ac in shown and ac in ns:
                errors.append(('W05', ac, f'{ac} is tagged both shown and not shown.'))
            elif ac in ns and not any(len(t.split()) >= 3 for t in ns[ac]):
                errors.append(('W05', ac, f'{ac} is marked not shown with no reason (the element needs at least 3 words saying why).'))
            elif ac not in shown and ac not in ns:
                errors.append(('W05', ac, f'{ac} is neither shown in the {sid} frame nor marked data-not-shown with a reason.'))
    covered = sum(1 for sid in stories if by_story.get(sid))
    shown_n = sum(1 for sid, s in stories.items() for ac in s['acs'] if any(ac in f['ac'] for f in by_story.get(sid, [])))
    ns_n = sum(1 for sid, s in stories.items() for ac in s['acs']
               if any(ac == i and len(t.split()) >= 3 for f in by_story.get(sid, []) for i, t in f['not_shown']) and
               not any(ac in f['ac'] for f in by_story.get(sid, [])))
    total = len(all_acs)
    return {'stories': stories, 'prd_head': prd_head, 'frames': frames, 'by_story': by_story, 'errors': errors,
            'stats': {'stories': len(stories), 'covered': covered, 'frames': len(frames), 'acs': total,
                      'shown': shown_n, 'not_shown': ns_n, 'unaccounted': total - shown_n - ns_n}}


def reason(ac, text):
    """The why, without a leading "AC-nn.m is not drawn:" the frame shows for people."""
    t = re.sub(rf'^{re.escape(ac)}\s*[·:—–-]?\s*', '', text)
    t = re.sub(r'^(is\s+)?not\s+drawn\s*[:—–-]?\s*', '', t, flags=re.I)
    return t[:1].upper() + t[1:]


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
    res = compute(prd, frames)
    if not res['stories']:
        print(f'!! no ST-nn stories found in {prd}', file=sys.stderr); sys.exit(2)
    st = res['stats']
    if (a.write or a.check_table) and raw is None:
        print('!! --write and --check-table need the wireframes doc', file=sys.stderr); sys.exit(2)
    if a.write or a.check_table:
        want = render_table(res, os.path.dirname(os.path.abspath(a.doc)))
        have = table_block(raw)
        if a.check_table:
            if have != want:
                print('stale: the coverage table differs from the frames; run coverage.py --write'); sys.exit(1)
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
                          'frames': [{'file': f['name'], 'story': f['story'], 'ac': f['ac'],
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
