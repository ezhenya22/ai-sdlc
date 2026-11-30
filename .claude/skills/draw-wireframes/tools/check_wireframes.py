#!/usr/bin/env python3
"""draw-wireframes rule checks (W01-W12) plus the common header rules (C01-C05, from review-doc's check_doc.py).
The maker's structure self-check, and the rule layer review-doc adopts for doc_type: wireframes
(reference/review_rules.md). It checks structure and lo-fi hygiene only; the judgment criteria J1-J8 belong to
review-doc, run separately.

  check_wireframes.py docs/<app>/02-wireframes.md [--today YYYY-MM-DD] [--json] [--quiet]

Grades: Fix = the gate sends it back · Check = worth a look · Note = for information. Prints; never writes a file.
Exit code: 0 Rules pass (no Fix), 1 Needs work, 2 the document can't be read.
"""
import argparse, datetime as dt, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


cd = _load('check_doc', os.path.normpath(os.path.join(HERE, '..', '..', 'review-doc', 'tools', 'check_doc.py')))
CV = _load('coverage', os.path.join(HERE, 'coverage.py'))
REQUIRED = ['Summary', 'Coverage', 'Frames', 'Design notes', 'Open questions']
cd.REQUIRED['wireframes'] = REQUIRED       # in memory only: check_common's C02 then knows the sections

# ── lo-fi lint: what a frame may contain ────────────────────────────────────
ACHROMATIC = {'black', 'white', 'gray', 'grey', 'silver', 'gainsboro', 'dimgray', 'dimgrey', 'darkgray', 'darkgrey',
              'lightgray', 'lightgrey', 'whitesmoke', 'transparent', 'currentcolor'}
CHROMATIC = set('''aliceblue antiquewhite aqua aquamarine azure beige bisque blanchedalmond blue blueviolet brown burlywood
cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgreen
darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray
darkslategrey darkturquoise darkviolet deeppink deepskyblue dodgerblue firebrick floralwhite forestgreen fuchsia
ghostwhite gold goldenrod green greenyellow honeydew hotpink indianred indigo ivory khaki lavender lavenderblush
lawngreen lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgreen lightpink lightsalmon
lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon
mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise
mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered
orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple
rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna skyblue slateblue
slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat yellow yellowgreen'''.split())
SYSTEM_FONTS = {'system-ui', '-apple-system', 'blinkmacsystemfont', 'segoe ui', 'roboto', 'helvetica', 'helvetica neue',
                'arial', 'sans-serif', 'serif', 'monospace', 'ui-sans-serif', 'ui-serif', 'ui-monospace', 'ui-rounded',
                'sfmono-regular', 'menlo', 'consolas', 'liberation mono', 'courier new', 'inherit', 'initial'}
SYSTEM_COLORS = {'accentcolor', 'accentcolortext', 'highlight', 'highlighttext', 'linktext', 'visitedtext', 'activetext',
                 'selecteditem', 'selecteditemtext', 'mark', 'marktext'}       # the browser or the OS picks the hue
OTHER_COLOR_FN_RX = re.compile(r'\b(?:oklch|oklab|lch|lab|hwb|color|color-mix|light-dark|device-cmyk)\([^)]*\)?', re.I)
FOOTER = 'Independent work, not affiliated with Walmart.'
PHONE_W, PHONE_H = (320, 430), (568, 932)
DECL_RX = re.compile(r'(?:^|;)\s*([a-zA-Z-]+)\s*:\s*([^;]+)')
FONT_KEYWORDS = {'inherit', 'initial', 'unset', 'revert', 'caption', 'icon', 'menu', 'message-box', 'small-caption', 'status-bar'}
_SIZE = (r'(?:\d*\.?\d+(?:px|em|rem|%|pt|pc|vw|vh|vmin|vmax|ch|ex|cm|mm|in)|xx-small|x-small|small|medium|large|x-large'
         r'|xx-large|xxx-large|larger|smaller|(?:calc|clamp|min|max)\([^)]*\))')
SIZE_FONT_RX = re.compile(rf'(?:^|\s){_SIZE}(?:\s*/\s*[\w.%]+)?\s+(.+)$', re.I)
EVERYDAY_RX = re.compile(r'everyday\s*-?\s*sans', re.I)
REMOTE_RX = re.compile(r'(?:^|[\s,(=;\'"])(?:https?:)?//[A-Za-z0-9\[]', re.I)
IMAGE_TAGS = {'img', 'picture', 'image', 'video', 'canvas'}
EMBED_TAGS = {'iframe', 'frame', 'object', 'embed', 'portal', 'applet'}
PLACEHOLDER_RX = re.compile(r'<([A-Za-z][^<>\n]*)>|<(?:…|\.\.\.)>')
HTML_TAGS = set("""a abbr article aside b blockquote body br button caption code col dd del details div dl dt em fieldset
figcaption figure footer form g h1 h2 h3 h4 h5 h6 head header hr html i iframe img input ins kbd label legend li line link
main mark meta nav ol optgroup option p path pre rect s script section select small span strong style sub summary sup svg
table tbody td template text textarea tfoot th thead title tr u ul""".split())


def non_gray(value):
    """Every color in a CSS value that is not a shade of gray. Grays are hex and rgb() with equal channels, hsl() with
    0 saturation and the achromatic names. Any other color function (oklch, lab, hwb, color…) is refused, gray or not:
    nothing here converts it, so the frame writes its grays as hex."""
    bad = []
    value = re.sub(r'url\([^)]*\)', ' ', value)                  # url(#fade) is a reference, not a hex color
    for m in OTHER_COLOR_FN_RX.finditer(value):
        bad.append(m.group(0))
    value = OTHER_COLOR_FN_RX.sub(' ', value)
    for m in re.finditer(r'#([0-9a-fA-F]{3,8})\b', value):
        h = m.group(1).lower()
        if len(h) in (3, 4):
            r, g, b = h[0], h[1], h[2]
        elif len(h) in (6, 8):
            r, g, b = h[0:2], h[2:4], h[4:6]
        else:
            continue
        if not (r == g == b):
            bad.append(m.group(0))
    for m in re.finditer(r'rgba?\(([^)]*)\)', value, re.I):
        ch = [c.strip() for c in re.split(r'[,\s/]+', m.group(1)) if c.strip()][:3]
        if len(ch) == 3 and len(set(ch)) != 1:
            bad.append(m.group(0))
    for m in re.finditer(r'hsla?\(([^)]*)\)', value, re.I):
        ch = [c.strip() for c in re.split(r'[,\s/]+', m.group(1)) if c.strip()]
        if len(ch) >= 2 and float(re.sub(r'[^\d.]', '', ch[1]) or 0) != 0:
            bad.append(m.group(0))
    for w in re.findall(r'\b[a-zA-Z]+\b', value):
        if w.lower() in CHROMATIC or w.lower() in SYSTEM_COLORS:
            bad.append(w)
    return bad


def font_families(prop, value):
    """The families a `font-family` value or a `font` shorthand names, lower-cased. A shorthand whose size the parser
    cannot find comes back as one unreadable entry, so it fails W08 instead of passing unread."""
    value = re.sub(r'!\s*important', '', value).strip()
    if prop == 'font-family':
        fam = value
    elif prop == 'font':
        if value.lower() in FONT_KEYWORDS:
            return []
        m = SIZE_FONT_RX.search(value)
        if not m:
            return [f'unreadable font shorthand "{value[:40]}"']
        fam = m.group(1)
    else:
        return []
    return [f.strip().strip('"\'').lower() for f in fam.split(',') if f.strip()]


def declarations(fr):
    """(property, value) for every declaration in the frame's <style> blocks and style attributes. Only the text
    inside { } is read, so a selector such as `.row:not(.gold)` is never mistaken for a declaration."""
    css = re.sub(r'/\*.*?\*/', '', '\n'.join(fr.styles), flags=re.S)
    bodies = re.findall(r'\{([^{}]*)\}', css) + list(fr.inline_styles)
    return [(p.lower(), v.strip()) for body in bodies for p, v in DECL_RX.findall(body)]


def resolve_vars(value, props, depth=0):
    """Replace var(--x) and var(--x, fallback) by the custom property's value, so `font-family: var(--font)` is judged
    by the stack it stands for."""
    def sub(m):
        return props.get(m.group(1), (m.group(2) or '').strip())
    out = re.sub(r'var\(\s*(--[\w-]+)\s*(?:,([^()]*(?:\([^()]*\)[^()]*)*))?\)', sub, value)
    return resolve_vars(out, props, depth + 1) if out != value and depth < 4 else out


def lint_frame(fr, name=''):
    """[(rule, message)] for one parsed frame."""
    out, svg = [], name.lower().endswith('.svg')
    css = '\n'.join(fr.styles + fr.inline_styles)
    decls = declarations(fr)
    props = {p: v for p, v in decls if p.startswith('--')}
    # W07 grayscale only
    colors = sorted({c for p, v in decls if p not in ('font', 'font-family', 'content') for c in non_gray(v)}
                    | {c for v in fr.paint for c in non_gray(v)})
    if colors:
        out.append(('W07', f'not grayscale: {", ".join(colors[:6])}'))
    if any(p in ('filter', 'backdrop-filter') and re.search(r'sepia|hue-rotate|saturate', v, re.I) for p, v in decls):
        out.append(('W07', 'a CSS filter adds color (sepia, hue-rotate or saturate)'))
    images = sorted({f'<{t}>' for t, a, _ in fr.els if t in IMAGE_TAGS})
    if re.search(r'url\(\s*[\'"]?(?!\s*#)(?!\s*(?:https?:)?//)', css, re.I):
        images.append('CSS url()')
    if images:
        out.append(('W07', f'embeds an image ({", ".join(images)}): a script cannot prove an image is gray; draw boxes and text'))
    # W08 system font only
    fonts = {f for p, v in decls for f in font_families(p, resolve_vars(v, props))}
    for t, a, _ in fr.els:
        if a.get('font-family'):
            fonts |= set(font_families('font-family', a['font-family']))
        if t == 'font' and a.get('face'):
            fonts |= set(font_families('font-family', a['face']))
    fonts = sorted(f for f in fonts if f not in SYSTEM_FONTS)
    if re.search(r'@font-face', css, re.I):
        out.append(('W08', 'declares @font-face'))
    if fonts:
        out.append(('W08', f'non-system font: {", ".join(fonts)}'))
    elif EVERYDAY_RX.search(css) or any(EVERYDAY_RX.search(v) for _, a, _ in fr.els for v in a.values()):
        out.append(('W08', 'names Everyday Sans, which is licensed to Walmart only'))
    # W09 phone viewport
    vp = [re.fullmatch(r'(\d+)\s*[x×]\s*(\d+)', v) for v in fr.viewport]
    if not fr.meta_viewport and not svg:
        out.append(('W09', 'no <meta name="viewport">'))
    if len(fr.viewport) != 1 or not vp[0]:
        out.append(('W09', 'needs exactly one data-viewport="WxH" on the frame root'))
    elif not (PHONE_W[0] <= int(vp[0].group(1)) <= PHONE_W[1] and PHONE_H[0] <= int(vp[0].group(2)) <= PHONE_H[1]):
        out.append(('W09', f'data-viewport {fr.viewport[0]} is not a phone (width {PHONE_W[0]}-{PHONE_W[1]}, height {PHONE_H[0]}-{PHONE_H[1]})'))
    wide = set()
    for p, v in decls:
        m = re.fullmatch(r'(\d+(?:\.\d+)?)px', re.sub(r'\s*!\s*important', '', v)) if p in ('width', 'min-width') else None
        if m and float(m.group(1)) > PHONE_W[1]:
            wide.add(f'{p}: {v}')
    if wide:
        out.append(('W09', f'a box is declared wider than a phone ({", ".join(sorted(wide)[:3])}; the limit is {PHONE_W[1]}px), '
                           f'whatever data-viewport says'))
    # W10 self-contained and static
    if fr.scripts:
        out.append(('W10', f'{fr.scripts} <script> element(s): frames are static'))
    handlers = sorted({k for _, a, _ in fr.els for k in a if k.startswith('on') and len(k) > 2})
    if handlers:
        out.append(('W10', f'inline event handler ({", ".join(handlers[:3])}): frames are static'))
    if any(re.match(r'\s*javascript:', a.get(k, ''), re.I) for _, a, _ in fr.els for k in ('href', 'src', 'action', 'formaction')):
        out.append(('W10', 'a javascript: URL: frames are static'))
    embeds = sorted({f'<{t}>' for t, a, _ in fr.els if t in EMBED_TAGS})
    if embeds:
        out.append(('W10', f'embeds another document ({", ".join(embeds)}): a frame is one file'))
    if any(t == 'meta' and a.get('http-equiv', '').lower() == 'refresh' for t, a, _ in fr.els):
        out.append(('W10', '<meta http-equiv="refresh">: frames are static'))
    ext, links = [x for x in fr.external if 'rel="stylesheet"' in x], []
    for t, a, _ in fr.els:
        for k, v in a.items():
            if k.startswith('xmlns') or k == 'style' or not REMOTE_RX.search(v):
                continue
            if t == 'a' and k == 'href':
                links.append(v.strip())
            else:
                ext.append(f'<{t} {k}="{v.strip()[:60]}">')
    if re.search(r'@import|url\(\s*[\'"]?\s*(https?:)?//', css, re.I):
        ext.append('CSS @import or remote url()')
    ext = list(dict.fromkeys(ext))
    if ext:
        out.append(('W10', f'loads from outside the file: {"; ".join(ext[:3])}'))
    if links:
        out.append(('W10', f'links out to {links[0][:60]}: a frame draws a link, it does not follow one (cite the source in 02-wireframes.md)'))
    # W11 the footer
    said = fr.visible_text if svg else (fr.footer or '')
    if fr.footer is None and not svg:
        out.append(('W11', 'no footer text'))
    elif FOOTER not in said:
        out.append(('W11', f'the footer does not say "{FOOTER}"'))
    return out


def bad_dates(raw):
    """[(line number, text)] for every YYYY-MM-DD in the document that is not a calendar date (2026-02-30)."""
    out = []
    for i, line in enumerate(raw.splitlines(), 1):
        for m in re.finditer(r'(?<![\d-])\d{4}-\d{2}-\d{2}(?![\d-])', line):
            try:
                dt.date.fromisoformat(m.group(0))
            except ValueError:
                out.append((i, m.group(0)))
    return out


def is_placeholder(m):
    """True when a <...> match is template text left in, not an HTML tag or a link."""
    inner = m.group(1)
    if inner is None:
        return True                                   # <…>
    if '://' in inner or '@' in inner:
        return False                                  # <https://example.com>
    first, _, rest = inner.strip().partition(' ')
    return not (first.lower().strip('/') in HTML_TAGS and (not rest or '=' in rest or rest.strip() == '/'))


def check_blanks(raw, F):
    """C03 for what the template leaves behind: `<...>` placeholders, a list item or a label with nothing after it,
    an empty table cell. HTML comments and fenced code are not read."""
    text = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), raw, flags=re.S)
    lines, src = text.splitlines(), raw.splitlines()
    head_end = 0
    if lines and lines[0].strip() == '---':
        head_end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), 0)
    fence = False
    already = {f['where'] for f in F.items if f['rule'] == 'C03'}

    def add(i, msg, fix):
        where = f'line {i}'
        if where not in already:
            already.add(where)
            F.add('C03', 'Fix', where, msg, fix, quote=src[i - 1].strip()[:160])
    for n, line in enumerate(lines):
        i = n + 1
        if line.strip().startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        probe = re.sub(r'confirm\s*[—–-]\s*<who>,\s*by\s*<[^<>]*>', '', line)
        for m in PLACEHOLDER_RX.finditer(probe):
            if is_placeholder(m):
                add(i, f'Template placeholder "{m.group(0)}" was left in.', 'Fill it, or write `confirm — <who>, by <YYYY-MM-DD>`.')
        if n <= head_end:
            continue
        if re.fullmatch(r'\s*(?:[-*+]|\d+[.)])\s*', line):
            add(i, 'An empty list item counts as blank.', 'Fill it, write `None` and say why, or remove it.')
        lab = re.fullmatch(r'(\s*)(?:[-*+]|\d+[.)])\s+([^:`|]{1,60}):\s*', line)
        if lab:
            nxt = next((x for x in lines[n + 1:] if x.strip()), '')
            deeper = re.match(r'(\s*)(?:[-*+]|\d+[.)])\s+\S', nxt)
            if not (deeper and len(deeper.group(1)) > len(lab.group(1))):
                add(i, f'"{lab.group(2).strip()}:" has nothing after it.', 'Fill it, or remove the line.')
        if line.strip().startswith('|') and not re.fullmatch(r'\s*\|[\s:|-]*-[\s:|-]*\|\s*', line):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if any(c == '' for c in cells):
                add(i, 'An empty table cell counts as blank.', 'Fill it, or write `confirm — <who>, by <YYYY-MM-DD>`.')


def run(path, today):
    try:
        raw, head, body, sections, order = cd.parse(path)
    except UnicodeDecodeError:
        print(f'!! {path} is not UTF-8 text', file=sys.stderr); sys.exit(2)
    if head.get('doc_type') != 'wireframes':
        print(f'!! {path}: doc_type is "{head.get("doc_type")}", expected wireframes', file=sys.stderr); sys.exit(2)
    F = cd.Findings()
    # a date that is not on the calendar (2026-02-30) is a finding, never a crash: report it here and hand the common
    # rules a copy in which it cannot trip a date parser
    safe = raw.splitlines(keepends=True)
    for i, d in bad_dates(raw):
        F.add('C04', 'Fix', f'line {i}', f'"{d}" is not a calendar date.', 'Use a real date, YYYY-MM-DD.', quote=safe[i - 1].strip()[:160])
        safe[i - 1] = safe[i - 1].replace(d, '9999-12-31')
    cd.check_common(''.join(safe), head, body, sections, order, 'wireframes', today, F, path)
    check_blanks(raw, F)
    root = cd.repo_root(path)
    stats = None
    # W01 the PRD exists and passed G2
    prd = head.get('prd') if isinstance(head.get('prd'), str) else ''
    prd_p = os.path.join(root, prd) if prd else ''
    if not prd:
        F.add('W01', 'Fix', 'header', 'The header names no PRD.', 'Add `prd: docs/<app>/01-prd.md`.')
    elif not os.path.isfile(prd_p):
        F.add('W01', 'Fix', 'header', f'PRD `{prd}` not found.', 'Fix the `prd:` path.')
    else:
        try:
            _, ph, *_ = cd.parse(prd_p)
        except UnicodeDecodeError:
            print(f'!! {prd_p} is not UTF-8 text', file=sys.stderr); sys.exit(2)
        if ph.get('doc_type') != 'prd':
            F.add('W01', 'Fix', 'header', f'`{prd}` is not a PRD (doc_type {ph.get("doc_type")}).', 'Point `prd:` at the PRD.')
        elif ph.get('status') != 'approved':
            F.add('W01', 'Fix', 'header', 'The PRD is not approved (gate G2 not passed).', 'Pass G2 before drawing; frames follow approved stories.')
    # W02 the frames folder
    fdir = head.get('frames') if isinstance(head.get('frames'), str) else ''
    fdir_p = os.path.join(root, fdir) if fdir else ''
    if not fdir:
        F.add('W02', 'Fix', 'header', 'The header names no frames folder.', 'Add `frames: docs/<app>/wireframes`.')
    elif not os.path.isdir(fdir_p) or not CV.frame_files(fdir_p):
        F.add('W02', 'Fix', 'header', f'Frames folder `{fdir}` is missing or has no .html / .svg frame.', 'Draw the frames there.')
    if os.path.isfile(prd_p) and fdir_p and os.path.isdir(fdir_p):
        res = CV.compute(prd_p, fdir_p)
        stats = res['stats']
        # W03-W05 from the coverage computation
        for rule, where, msg in res['errors']:
            F.add(rule, 'Fix', where, msg, {
                'W03': 'Draw one frame per story (ST-nn-<slug>.html); put every state of the story inside it.',
                'W04': 'Cite only ids from the PRD, and only the frame\'s own story and its ACs; one id per tag; name the file after its story.',
                'W05': 'Tag the state that shows it with data-ac (an element with real screen content), or add a data-not-shown note that says why it is not drawn.',
            }[rule] if where != 'PRD' else 'The PRD is malformed here: send it back to write-prd; do not draw around it.')
        # W06 the coverage table in the doc is the one the script writes
        want = CV.render_table(res, os.path.dirname(os.path.abspath(path)))
        have = CV.table_block(raw)
        if have is None:
            F.add('W06', 'Fix', 'Coverage', 'The coverage table markers are missing.', 'Restore the two coverage marker lines, then run coverage.py --write.')
        elif have != want:
            F.add('W06', 'Fix', 'Coverage', 'The coverage table does not match the frames.', f'Run `coverage.py {os.path.relpath(path, root)} --write`; never edit it by hand.')
        # W07-W11 lo-fi hygiene, per frame
        for f in res['frames']:
            for rule, msg in lint_frame(f['parsed'], f['name']):
                F.add(rule, 'Check' if rule == 'W11' else 'Fix', f['name'], f'{f["name"]}: {msg}.', {
                    'W07': 'Use gray tokens only, written as hex (equal red, green and blue), and no images; color invites a visual-design debate the frame is not for.',
                    'W08': 'Use the system font stack only: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif.',
                    'W09': 'Add <meta name="viewport" content="width=device-width, initial-scale=1"> and data-viewport="390x844" on <main>; keep every box at phone width.',
                    'W10': 'Remove scripts, handlers, embeds and remote addresses; a frame is one static file that opens offline and links nowhere.',
                    'W11': f'Add <footer>{FOOTER}</footer> (see the frame template).',
                }[rule])
        # W12 the Frames section describes every frame
        described = set(re.findall(r'(?m)^###\s+(ST-\d{2})\b', sections.get('Frames', '')))
        for sid in sorted(res['by_story']):
            if sid not in described:
                F.add('W12', 'Check', 'Frames', f'{sid} has a frame but no "### {sid}" entry under Frames.',
                      'Say what each state shows and which AC it proves.')
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    return {'schema': 'draw-wireframes/1', 'document': os.path.relpath(path, root),
            'status': 'Needs work' if counts['Fix'] else 'Rules pass', 'counts': counts,
            'coverage': stats, 'findings': F.items}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('doc')
    ap.add_argument('--today')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(a.doc):
        print(f'!! {a.doc} not found', file=sys.stderr); sys.exit(2)
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        print(f'!! --today {a.today} is not a calendar date (YYYY-MM-DD)', file=sys.stderr); sys.exit(2)
    out = run(a.doc, today)
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    else:
        c, s = out['counts'], out['coverage']
        print(f'{out["status"]}: Fix {c["Fix"]} · Check {c["Check"]} · Note {c["Note"]}'
              + (f' · stories with a frame {s["covered"]} of {s["stories"]} · AC shown {s["shown"]} of {s["acs"]}' if s else '')
              + ' · judgments not run (review-doc)')
        if not a.quiet:
            for g in ('Fix', 'Check', 'Note'):
                for f in (x for x in out['findings'] if x['grade'] == g):
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
    sys.exit(1 if out['counts']['Fix'] else 0)


if __name__ == '__main__':
    main()
