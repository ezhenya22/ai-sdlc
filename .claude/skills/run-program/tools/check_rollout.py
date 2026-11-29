#!/usr/bin/env python3
"""run-program checker for docs/<app>/05-rollout.md (rules RO01–RO08). Deterministic; never edits the document.

  check_rollout.py docs/<app>/05-rollout.md [--today YYYY-MM-DD] [--json out.json]

Exit code: 0 no Fix, 1 any Fix, 2 the document could not be read.
The template it checks against is plan-program/assets/rollout_template.md.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402

REQUIRED = ['Pilot org', 'Comms', 'Training', 'Metric baseline and target', 'Feedback loop',
            'Go / no-go for the next wave', 'Rollback', 'Open questions']
HEADER_KEYS = ['doc_type', 'app', 'version', 'status', 'owner']
BLANK_WORDS = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|<[^>]*>', re.I)


def parse(raw):
    head, body = {}, raw
    m = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    if m:
        body = raw[m.end():]
        for line in m.group(1).splitlines():
            kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
            if kv:
                head[kv.group(1)] = kv.group(2).strip()
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    sections, cur = {}, None
    for line in body.splitlines():
        h = re.match(r'^##\s+(.*?)\s*$', line)
        if h:
            cur = h.group(1)
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    return head, body, {k: '\n'.join(v).strip() for k, v in sections.items()}


def rows(text):
    out = [[c.strip() for c in ln.strip().strip('|').split('|')] for ln in text.splitlines()
           if ln.strip().startswith('|') and not re.match(r'^\s*\|[\s:\-|]+\|\s*$', ln)]
    return (out[0], out[1:]) if out else ([], [])


def check(raw, today):
    F = P.Findings()
    head, body, sec = parse(raw)
    if not head:
        F.add('RO01', 'Fix', 'header', 'No document header.', 'Start from plan-program/assets/rollout_template.md.')
    else:
        miss = [k for k in HEADER_KEYS if P.is_blank(head.get(k))]
        if head.get('doc_type') != 'rollout':
            miss.append('doc_type: rollout')
        if miss:
            F.add('RO01', 'Fix', 'header', f'Header is missing: {", ".join(miss)}.', 'Fill the header from sdlc/ids.md.')
    for s in REQUIRED:
        if s not in sec:
            F.add('RO02', 'Fix', s, f'Section "{s}" is missing.', f'Add "## {s}" from the template.')
        elif not sec[s].strip():
            F.add('RO03', 'Fix', s, f'Section "{s}" is empty.', 'Fill it, or write a `confirm — <who>, by <date>` line.')
    for name, text in sec.items():
        hdr, rs = rows(text)
        for i, r in enumerate(rs, 1):
            for col, cell in zip(hdr, r):
                if not cell.strip() or BLANK_WORDS.search(cell):
                    F.add('RO03', 'Fix', f'{name} row {i}', f'Blank cell under "{col}".',
                          'Fill it, or write `confirm — <who>, by <YYYY-MM-DD>`.')
    for i, line in enumerate(body.splitlines(), 1):
        if not line.startswith('|') and BLANK_WORDS.search(line):
            F.add('RO03', 'Fix', f'body line {i}', f'Blank marker: {line.strip()[:80]!r}.', 'Replace it with the fact or a confirm.')
        if P.CONFIRM_LOOSE.search(line):
            found = list(P.CONFIRM_RX.finditer(line))
            if not found or any(not P.as_date(m.group('date')) or not m.group('who').strip() for m in found):
                F.add('RO04', 'Fix', f'body line {i}', 'A `confirm —` placeholder is missing its owner or its date.',
                      'Write it as `confirm — <who>, by <YYYY-MM-DD>`.')
            for m in found:
                d = P.as_date(m.group('date'))
                if d and d < today:
                    F.add('RO08', 'Check', f'body line {i}', f'The confirm-by date {d} has passed.',
                          'Get the answer, or agree a new date with that owner.')
    hdr, rs = rows(sec.get('Metric baseline and target', ''))
    cols = {c.lower(): k for k, c in enumerate(hdr)}
    if 'Metric baseline and target' in sec and not rs:
        F.add('RO05', 'Fix', 'Metric baseline and target', 'No metric row.', 'Add the brief\'s M-nn with its baseline and target.')
    for i, r in enumerate(rs, 1):
        def cell(c):
            k = cols.get(c)
            return r[k] if k is not None and k < len(r) else ''
        if not re.match(r'^M-\d{2}$', cell('id')) or not cell('baseline') or not cell('target'):
            F.add('RO05', 'Fix', f'Metric row {i}', 'A metric row needs an M-nn id, a baseline and a target.',
                  'Copy the metric from the brief; an unknown baseline is a confirm, not a blank.')
    for name in ('Comms', 'Training'):
        hdr, rs = rows(sec.get(name, ''))
        cols = {c.lower(): k for k, c in enumerate(hdr)}
        for i, r in enumerate(rs, 1):
            when = r[cols['when']] if 'when' in cols and cols['when'] < len(r) else ''
            owner = r[cols['owner']] if 'owner' in cols and cols['owner'] < len(r) else ''
            dated = re.search(r'\d{4}-\d{2}-\d{2}', when) or P.CONFIRM_RX.search(when)
            if 'when' not in cols or 'owner' not in cols or not dated or P.is_blank(owner):
                F.add('RO06', 'Fix', f'{name} row {i}', 'Each row needs a When (a date or a confirm) and an Owner role.',
                      'Write the date and the role that sends or runs it.')
    hdr, rs = rows(sec.get('Go / no-go for the next wave', ''))
    cols = {c.lower(): k for k, c in enumerate(hdr)}
    for i, r in enumerate(rs, 1):
        th = r[cols['threshold']] if 'threshold' in cols and cols['threshold'] < len(r) else ''
        if th and not (re.search(r'\d', th) or re.search(r'\bM-\d{2}\b', th)):
            F.add('RO07', 'Check', f'Go / no-go row {i}', f'Threshold {th!r} has no number and cites no metric.',
                  'Write a number someone can check ("≥ 80% of requests decided in 1 business day").')
    return F


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('doc')
    ap.add_argument('--today')
    ap.add_argument('--json', dest='json_out')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(argv)
    try:
        raw = open(a.doc, encoding='utf-8').read()
    except OSError as e:
        print(f'Cannot read {a.doc}: {e}', file=sys.stderr)
        return 2
    today = P.as_date(a.today) if a.today else dt.date.today()
    F = check(raw, today)
    c = F.counts()
    status = 'Needs work' if c['Fix'] else 'Rules pass'
    if a.json_out:
        with open(a.json_out, 'w', encoding='utf-8') as f:
            json.dump({'schema': 'run-program/rollout-check/1', 'doc': a.doc, 'today': today.isoformat(),
                       'status': status, 'counts': c, 'findings': F.items}, f, indent=1, ensure_ascii=False)
    if not a.quiet:
        print(f'{a.doc} · today {today} · {status} · Fix {c["Fix"]} · Check {c["Check"]}')
        for f in F.items:
            print(f'  {f["grade"]:5} {f["rule"]}  {f["where"]}: {f["message"]}')
    return 1 if c['Fix'] else 0


if __name__ == '__main__':
    sys.exit(main())
