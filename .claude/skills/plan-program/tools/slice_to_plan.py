#!/usr/bin/env python3
"""Turns the build-order table of docs/<app>/03-mvp-slice.md into milestone skeletons for program/plan.yaml.

  slice_to_plan.py docs/<app>/03-mvp-slice.md [--start 2] [--after MS-01] [--prd docs/<app>/01-prd.md]

Reads the table whose header has the columns Order, ST, Title, Depends on, Workstream. Prints YAML to stdout, one
milestone per story ("ST-nn accepted"), with `after:` mapped from the ST-nn ids in "Depends on". A `DEP-nn` in
"Depends on" becomes a dependency skeleton that blocks the story's milestone; an `ADR-nnn` is kept as a comment on it.

The PRD is the source for titles: the title printed is the PRD's (`### ST-nn — Title`), found through the slice
header's `prd:` line or --prd. When the slice's title differs, the PRD's is printed and the difference is named on
stderr and in a comment. When no PRD can be read, the slice's title is printed and marked as not checked.

It never writes plan.yaml and never guesses: every owner and date is a placeholder that
run-program/tools/check_plan.py reports as Fix (PR03, PR06) until the owner interview fills it. A workstream that is
not a WS-nn id is kept as written, with a comment. Python 3 standard library only; it imports no other skill's code.

Exit code: 0 printed · 1 the build order cannot be planned (a dependency cycle, named on stderr; a repeated or
malformed ST id): nothing is printed · 2 the slice or its build-order table was not found.
"""
import argparse
import json
import os
import re
import sys

ID = r'\b(?:ST-\d{2}|DEP-\d{2}|ADR-\d{3})(?!\d)'


def plain(s):
    return re.sub(r'[*_`]', '', s or '').strip()


def norm(s):
    s = plain(s).translate({0x2019: "'", 0x2018: "'", 0x201c: '"', 0x201d: '"', 0x2013: '-', 0x2014: '-'})
    return re.sub(r'\s+', ' ', s).lower()


def read_table(text):
    lines = [ln for ln in text.splitlines()]
    for i, ln in enumerate(lines):
        if not ln.strip().startswith('|'):
            continue
        head = [c.strip().lower() for c in ln.strip().strip('|').split('|')]
        if {'order', 'st', 'title', 'depends on', 'workstream'} <= set(head):
            rows = []
            for body in lines[i + 1:]:
                if not body.strip().startswith('|'):
                    break
                if re.match(r'^\s*\|[\s:\-|]+\|\s*$', body):
                    continue
                cells = [c.strip() for c in body.strip().strip('|').split('|')]
                rows.append(dict(zip(head, cells)))
            return rows
    return None


def find_prd(slice_path, text, given=None):
    """The PRD the slice names: --prd, else the header's `prd:` line read from the repo root (the folder that holds
    sdlc/) or from any folder above the slice, else 01-prd.md beside the slice. None when there is none."""
    if given:
        return given if os.path.exists(given) else None
    here = os.path.dirname(os.path.abspath(slice_path))
    head = re.match(r'^---\n(.*?)\n---\n', text, re.S)
    m = re.search(r'(?m)^prd:\s*(\S+)', head.group(1)) if head else None
    if m:
        d = here
        while True:
            p = os.path.join(d, m.group(1))
            if os.path.exists(p):
                return p
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
    p = os.path.join(here, '01-prd.md')
    return p if os.path.exists(p) else None


def prd_titles(path):
    text = open(path, encoding='utf-8').read().replace('\r\n', '\n')
    return {m.group(1): m.group(2).strip() for m in re.finditer(r'(?m)^###\s+(ST-\d{2})(?!\d)\s*[—–:-]?\s*(.*)$', text)}


def find_cycle(edges):
    """edges: {node: [deps]}. One cycle as a list of nodes (first == last), or None. Deterministic."""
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


def problems(rows):
    """Why this build order cannot be planned, as a list of sentences. Empty when it can."""
    out, seen = [], set()
    for r in rows:
        st = plain(r.get('st', ''))
        if not re.fullmatch(r'ST-\d{2}', st):
            out.append(f'"{st}" in the ST column is not an ST-nn id.')
        elif st in seen:
            out.append(f'{st} appears twice in the build order.')
        seen.add(st)
    edges = {plain(r.get('st', '')): [d for d in re.findall(ID, plain(r.get('depends on', ''))) if d.startswith('ST-')] for r in rows}
    cyc = find_cycle(edges)
    if cyc:
        out.append(f'The build order has a cycle: {" → ".join(cyc)}.')
    return out


def skeleton(rows, start, after_root, titles=None, warn=None):
    warn = warn if warn is not None else []
    rows = sorted(rows, key=lambda r: int(re.sub(r'\D', '', r.get('order', '0')) or 0))
    ms_of = {plain(r['st']): f'MS-{start + k:02d}' for k, r in enumerate(rows)}
    out = ['# Drafted by plan-program/tools/slice_to_plan.py from the MVP slice build order.',
           '# A draft, not a plan: owners and dates are placeholders until the owner interview fills them.',
           'milestones:']
    owed = {}                                       # DEP-nn → {'blocks': [MS…], 'to': workstream of the first story that waits}
    for r in rows:
        st = plain(r['st'])
        cell = plain(r.get('depends on', ''))
        ids = list(dict.fromkeys(re.findall(ID, cell)))
        deps = [d for d in ids if d.startswith('ST-')]
        after = [ms_of[d] for d in deps if d in ms_of] or ([after_root] if after_root else [])
        unknown = [d for d in deps if d not in ms_of]
        ws = r.get('workstream', '')
        lead = re.search(r'\bWS-\d{2}(?!\d)', ws)
        ws = lead.group(0) if lead else ws          # "WS-01 App", "Data (WS-02)" → the id
        said = plain(r.get('title', ''))
        title, note = said, ''
        if titles is None:
            note = '   # title from the slice: no PRD was read, so it is not checked'
        elif st not in titles:
            note = f'   # {st} is not in the PRD: title from the slice, not checked'
            warn.append(f'{st} is not a story of the PRD; its title "{said}" could not be checked.')
        elif norm(said) != norm(titles[st]):
            title = titles[st]
            note = f'   # the slice says {json.dumps(said, ensure_ascii=False)}; the PRD title is printed'
            warn.append(f'{st}: the slice\'s build order says "{said}", the PRD says "{title}". The PRD title was printed; fix the slice.')
        else:
            title = titles[st]
        deps_owed = [d for d in ids if d.startswith('DEP-')]
        adrs = [d for d in ids if d.startswith('ADR-')]
        for d in deps_owed:
            owed.setdefault(d, {'blocks': [], 'to': ws})['blocks'].append(ms_of[st])
        out += [f'  - id: {ms_of[st]}',
                f'    title: {json.dumps(st + " accepted: " + title, ensure_ascii=False)}' + note,
                f'    workstream: {ws if re.match(r"^WS-[0-9]{2}$", ws) else json.dumps(ws)}'
                + ('' if re.match(r'^WS-\d{2}$', ws) else '   # map to a WS-nn id'),
                '    owner: "<owner role>"',
                '    open: "confirm — <owner role>, by <YYYY-MM-DD>"',
                f'    after: [{", ".join(after)}]' + (f'   # not in this table: {", ".join(unknown)}' if unknown else ''),
                f'    stories: [{st}]']
        if deps_owed:
            out.append(f'    # waits on {", ".join(deps_owed)}: see dependencies below')
        if adrs:
            out.append(f'    # relies on {", ".join(adrs)}: its readiness checklist may owe a DEP-nn')
    if owed:
        out += ['', '# From "Depends on" in the build order. Who owes it, what and by when come from the owing team, never from the maker.',
                'dependencies:']
        for d in sorted(owed):
            to = owed[d]['to']
            out += [f'  - id: {d}',
                    '    from: "<WS-nn that owes it>"',
                    f'    owed_to: {to if re.match(r"^WS-[0-9]{2}$", to) else json.dumps(to)}',
                    '    what: "<the thing handed over>"',
                    '    need: "<YYYY-MM-DD>"',
                    '    promise: "confirm — <owing role>, by <YYYY-MM-DD>"',
                    '    status: open',
                    f'    blocks: [{", ".join(owed[d]["blocks"])}]']
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slice')
    ap.add_argument('--start', type=int, default=1, help='number of the first new MS id')
    ap.add_argument('--after', help='milestone every story with no dependency waits on (e.g. the G4 milestone)')
    ap.add_argument('--prd', help='the PRD to take titles from (default: the `prd:` line of the slice header)')
    a = ap.parse_args(argv)
    if not os.path.exists(a.slice):
        print(f'{a.slice} not found.', file=sys.stderr)
        return 2
    text = open(a.slice, encoding='utf-8').read().replace('\r\n', '\n')
    rows = read_table(text)
    if not rows:
        print('No build-order table (Order | ST | Title | Depends on | Workstream) found.', file=sys.stderr)
        return 2
    bad = problems(rows)
    if bad:
        print('\n'.join(bad) + '\nNothing printed: there is no order to plan. Fix the slice (check_slice.py reports it as S06).',
              file=sys.stderr)
        return 1
    prd = find_prd(a.slice, text, a.prd)
    titles = prd_titles(prd) if prd else None
    warn = []
    if titles is None:
        warn.append('No PRD found (--prd, the slice header\'s `prd:` line, or 01-prd.md beside the slice): titles are the slice\'s, not checked.')
    sys.stdout.write(skeleton(rows, a.start, a.after, titles, warn))
    for w in warn:
        print('!! ' + w, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
