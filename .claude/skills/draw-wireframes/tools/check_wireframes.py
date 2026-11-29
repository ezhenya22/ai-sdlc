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
DECL_RX = re.compile(r'([a-zA-Z-]+)\s*:\s*([^;{}]+)')
SIZE_FONT_RX = re.compile(r'(?:^|\s)\d[\d.]*(?:px|em|rem|%|pt|vw|vh)(?:\s*/\s*[\d.]+[a-z%]*)?\s+(.+)$', re.I)


def non_gray(value):
    """Every color in a CSS value that is not a shade of gray."""
    bad = []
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
        if w.lower() in CHROMATIC:
            bad.append(w)
    return bad


def font_families(prop, value):
    if prop == 'font-family':
        fam = value
    elif prop == 'font':
        m = SIZE_FONT_RX.search(value.strip())
        if not m:
            return []
        fam = m.group(1)
    else:
        return []
    return [f.strip().strip('"\'').lower() for f in fam.split(',') if f.strip()]


def lint_frame(fr):
    """[(rule, message)] for one parsed frame."""
    out, css = [], '\n'.join(fr.styles + fr.inline_styles)
    decls = [(p.lower(), v) for p, v in DECL_RX.findall(css)]
    colors = sorted({c for p, v in decls if p not in ('font', 'font-family', 'content') for c in non_gray(v)}
                    | {c for v in fr.paint for c in non_gray(v)})
    if colors:
        out.append(('W07', f'not grayscale: {", ".join(colors[:6])}'))
    fonts = sorted({f for p, v in decls for f in font_families(p, v) if f not in SYSTEM_FONTS})
    if re.search(r'@font-face', css, re.I):
        out.append(('W08', 'declares @font-face'))
    if fonts:
        out.append(('W08', f'non-system font: {", ".join(fonts)}'))
    vp = [re.fullmatch(r'(\d+)x(\d+)', v) for v in fr.viewport]
    if not fr.meta_viewport:
        out.append(('W09', 'no <meta name="viewport">'))
    if len(fr.viewport) != 1 or not vp[0]:
        out.append(('W09', 'needs exactly one data-viewport="WxH" on the frame root'))
    elif not (320 <= int(vp[0].group(1)) <= 430 and 568 <= int(vp[0].group(2)) <= 932):
        out.append(('W09', f'data-viewport {fr.viewport[0]} is not a phone (width 320-430, height 568-932)'))
    if fr.scripts:
        out.append(('W10', f'{fr.scripts} <script> element(s): frames are static'))
    ext = list(fr.external)
    if re.search(r'@import|url\(\s*[\'"]?(https?:)?//', css, re.I):
        ext.append('CSS @import or remote url()')
    if ext:
        out.append(('W10', f'loads from outside the file: {"; ".join(ext[:3])}'))
    if not fr.footer:
        out.append(('W11', 'no footer text'))
    return out


def run(path, today):
    raw, head, body, sections, order = cd.parse(path)
    if head.get('doc_type') != 'wireframes':
        print(f'!! {path}: doc_type is "{head.get("doc_type")}", expected wireframes', file=sys.stderr); sys.exit(2)
    F = cd.Findings()
    cd.check_common(raw, head, body, sections, order, 'wireframes', today, F, path)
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
        _, ph, *_ = cd.parse(prd_p)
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
                'W04': 'Cite only ids from the PRD, and only the frame\'s own story and its ACs; name the file after its story.',
                'W05': 'Tag the state that shows it with data-ac, or add a data-not-shown note that says why it is not drawn.',
            }[rule])
        # W06 the coverage table in the doc is the one the script writes
        want = CV.render_table(res, os.path.dirname(os.path.abspath(path)))
        have = CV.table_block(raw)
        if have is None:
            F.add('W06', 'Fix', 'Coverage', 'The coverage table markers are missing.', 'Restore the two coverage marker lines, then run coverage.py --write.')
        elif have != want:
            F.add('W06', 'Fix', 'Coverage', 'The coverage table does not match the frames.', f'Run `coverage.py {os.path.relpath(path, root)} --write`; never edit it by hand.')
        # W07-W11 lo-fi hygiene, per frame
        for f in res['frames']:
            for rule, msg in lint_frame(f['parsed']):
                F.add(rule, 'Check' if rule == 'W11' else 'Fix', f['name'], f'{f["name"]}: {msg}.', {
                    'W07': 'Use gray tokens only (equal red, green and blue); color invites a visual-design debate the frame is not for.',
                    'W08': 'Use the system font stack only: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif.',
                    'W09': 'Add <meta name="viewport" content="width=device-width, initial-scale=1"> and data-viewport="390x844" on <main>.',
                    'W10': 'Remove scripts and remote links; a frame is one static file that opens offline.',
                    'W11': 'Add the footer from the frame template.',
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
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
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
