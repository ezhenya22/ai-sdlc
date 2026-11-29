#!/usr/bin/env python3
"""Turns the build-order table of docs/<app>/03-mvp-slice.md into milestone skeletons for program/plan.yaml.

  slice_to_plan.py docs/<app>/03-mvp-slice.md [--start 2] [--after MS-01]

Reads the table whose header has the columns Order, ST, Title, Depends on, Workstream. Prints YAML to stdout, one
milestone per story ("ST-nn accepted"), with `after:` mapped from "Depends on". It never writes plan.yaml and never
guesses: every owner and date is a placeholder that run-program/tools/check_plan.py reports as Fix (PR03, PR06)
until the owner interview fills it. A workstream that is not a WS-nn id is kept as written, with a comment.
Exit code: 0 printed, 2 no build-order table found.
"""
import argparse
import json
import re
import sys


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


def skeleton(rows, start, after_root):
    rows = sorted(rows, key=lambda r: int(re.sub(r'\D', '', r.get('order', '0')) or 0))
    ms_of = {r['st']: f'MS-{start + k:02d}' for k, r in enumerate(rows)}
    out = ['# Drafted by plan-program/tools/slice_to_plan.py from the MVP slice build order.',
           '# A draft, not a plan: owners and dates are placeholders until the owner interview fills them.',
           'milestones:']
    for r in rows:
        deps = re.findall(r'ST-\d{2}', r.get('depends on', ''))
        after = [ms_of[d] for d in deps if d in ms_of] or ([after_root] if after_root else [])
        unknown = [d for d in deps if d not in ms_of]
        ws = r.get('workstream', '')
        lead = re.match(r'^(WS-\d{2})\b', ws)
        ws = lead.group(1) if lead else ws          # "WS-01 App" → WS-01
        out += [f'  - id: {ms_of[r["st"]]}',
                f'    title: {json.dumps(r["st"] + " accepted: " + r.get("title", ""), ensure_ascii=False)}',
                f'    workstream: {ws if re.match(r"^WS-[0-9]{2}$", ws) else json.dumps(ws)}'
                + ('' if re.match(r'^WS-\d{2}$', ws) else '   # map to a WS-nn id'),
                '    owner: "<owner role>"',
                '    open: "confirm — <owner role>, by <YYYY-MM-DD>"',
                f'    after: [{", ".join(after)}]' + (f'   # not in this table: {", ".join(unknown)}' if unknown else ''),
                f'    stories: [{r["st"]}]']
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slice')
    ap.add_argument('--start', type=int, default=1, help='number of the first new MS id')
    ap.add_argument('--after', help='milestone every story with no dependency waits on (e.g. the G4 milestone)')
    a = ap.parse_args(argv)
    rows = read_table(open(a.slice, encoding='utf-8').read())
    if not rows:
        print('No build-order table (Order | ST | Title | Depends on | Workstream) found.', file=sys.stderr)
        return 2
    sys.stdout.write(skeleton(rows, a.start, a.after))
    return 0


if __name__ == '__main__':
    sys.exit(main())
