#!/usr/bin/env python3
"""Builds the program dashboard: ONE static, self-contained HTML page with five tabs.

  build_dashboard.py [program/plan.yaml] [--repo .] [--out program/dashboard/index.html]
                     [--previous program/dashboard/snapshot.json] [--save-snapshot PATH|none]
                     [--today YYYY-MM-DD] [--no-records] [--trace PATH]

Tabs: 1 Exec (on track? path to green, decisions needed, lifecycle progress, burndown) · 2 Eng lead (needs
attention, every dependency once as "what · from → to · needed · status", next 14 days, blocked) · 3 Owner (gates,
open confirms grouped by who owes the answer, change requests with computed impact) · 4 Timeline (derived Gantt in
its own scroll box, with dependency links and the critical path) · 5 Changes and sources (diff against the last
snapshot, what was read and what was NOT read, plan check).

The page is written to be scanned: a row is one short line (an id chip, a short name, status chips) and opens in
place to the full sentence, the owner, the dates and the source. Dates read "3 Dec"; the ISO date stays in the
`datetime` attribute. Short names are cut from the plan's titles in code (program_lib.short); the plan is not edited.

Every number on the page is computed here from the plan and the lifecycle's own records:
docs/<app>/gates/G*.md, `confirm — who, by when` lines in docs/<app>/*.md, metrics/run_metrics.json and, when one
is given with --trace, the trace summary (otherwise the page says "trace: not built yet").
The page shows the state as of `today`: a gate decision or a metrics entry dated after today is not counted.
The burndown counts outcomes (stories on accepted milestones, gates passed), never ticket updates.
This tool is run by hand (or by a job the host sets up); no workflow in this repo rebuilds the page yet.
Nothing is sent; the page is written to disk and nobody is notified.
The look is the site's design system: the token values of site/tokens.css are written into this file for both themes,
the two font families load from the site's own font files (system fonts stand in when they are not there), and the
page links back to the site by relative path. It makes no other request.
"""
import argparse
import datetime as dt
import glob
import hashlib
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402
import change_impact as CI  # noqa: E402

def E(value, quote=True):
    """html.escape for any plan value: a malformed field (None, a date, a list) is shown as text and reported by
    check_plan.py as a finding; it never crashes the page."""
    return html.escape('' if value is None else str(value), quote)
MAX_ROWS = 6       # rows a list shows before its "show all N" control (one screen per view)
QUESTION_LIMIT = 70   # characters of an open question shown in its row; the whole line is in the row's fold


# ── lifecycle records ────────────────────────────────────────────────────────
def read_gates(app_dir, today=None):
    """Gate records as of today. The parser and the rule for "passed" live in program_lib (parse_gate, gate_state)."""
    return P.read_gates(app_dir, today)


def _question(lines, i, m):
    """What an open confirm asks, from the words in front of it: the last table cell, or the sentence it ends
    (read back over a wrapped line). Markdown marks are removed; nothing is added."""
    before = lines[i][:m.start()]
    if '|' in before:
        cells = [c.strip() for c in before.split('|')]
        q = cells[-1] or ' '.join(c for c in cells if c)
    else:
        k = i
        while not re.match(r'^\s*([-*+]|\d+\.)\s', lines[k]) and k > 0 and lines[k - 1].strip() \
                and not lines[k - 1].lstrip().startswith(('#', '|')) and i - k < 4:
            k -= 1                                   # a wrapped paragraph or list item: start from its first line
        q = re.split(r'(?<=[.!?])\s+(?=[A-Z"“(])', ' '.join(l.strip() for l in lines[k:i]) + ' ' + before)[-1]
    q = re.sub(r'[*_`]+', '', q)
    q = re.sub(r'^\s*(?:[-*+]|\d+\.)\s+', '', q)
    return re.sub(r'\s+', ' ', q).strip().rstrip(':(—–-').strip()


def read_confirms(app_dir, today):
    out = []
    for f in sorted(glob.glob(os.path.join(app_dir, '*.md'))):
        lines = open(f, encoding='utf-8').read().splitlines()
        for i, line in enumerate(lines, 1):
            for m in P.CONFIRM_RX.finditer(line):
                d = P.as_date(m.group('date'))
                if not d:
                    continue
                ctx = re.sub(r'[*_`|]+', ' ', line).strip()
                ctx = re.sub(r'\s+', ' ', ctx)
                out.append({'file': os.path.basename(f), 'line': i, 'who': m.group('who').strip(), 'date': d,
                            'overdue': d < today, 'text': ctx[:150] + ('…' if len(ctx) > 150 else ''),
                            'question': _question(lines, i - 1, m)})
    return out


CHECKER_SKILLS = {'review-doc', 'review-code', 'release-gate', 'run-program'}
MAKER_SKILLS = {'frame-problem', 'write-prd', 'log-decision', 'draw-wireframes', 'build-prototype', 'slice-mvp',
                'plan-program', 'build-story'}


def read_metrics(path, app=None, labeled=False, today=None):
    """The lifecycle numbers for ONE app, from metrics/run_metrics.json (a list of entries, or {"runs": [...]}).

    Which entries count: an entry whose `app` equals this plan's app. An entry with no `app` counts only for a live
    plan (one with no `label`); a labeled seed or fixture shows entries labeled for it, or no metrics line at all.
    Entries dated after today are not counted.
    Defects caught by checkers = `defects_caught` summed over entries whose skill is a checker (review-doc,
    review-code, release-gate, run-program). A maker's entry, a gate entry or a spike is never counted.
    Fix on first drafts = one number per draft: a maker's entry is one draft (its fix_first and fix_final). A stage
    with no maker entry is one draft per checker skill (the first review's fix_first, the last review's fix_final).
    A checker's entry is never added on top of its maker's, so no draft is counted twice.
    """
    if not os.path.exists(path):
        return None
    try:
        data = json.load(open(path, encoding='utf-8'))
    except ValueError as e:
        return {'error': f'not valid JSON ({e})'}
    rows = data if isinstance(data, list) else data.get('runs', []) if isinstance(data, dict) else []
    rows = [r for r in rows if isinstance(r, dict)]
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0  # noqa: E731
    is_int = lambda v: isinstance(v, int) and not isinstance(v, bool)  # noqa: E731
    mine = [r for r in rows if r.get('app') == app or (r.get('app') is None and not labeled)]
    future = [r for r in mine if today and P.as_date(r.get('date')) and P.as_date(r.get('date')) > today]
    mine = [r for r in mine if r not in future]
    checkers = [r for r in mine if r.get('skill') in CHECKER_SKILLS]
    both = lambda r: is_int(r.get('fix_first')) and is_int(r.get('fix_final'))  # noqa: E731
    drafts = [(r['fix_first'], r['fix_final']) for r in mine if r.get('skill') in MAKER_SKILLS and both(r)]
    maker_stages = {str(r.get('stage')) for r in mine if r.get('skill') in MAKER_SKILLS and both(r)}
    groups = {}
    for r in checkers:
        if both(r) and str(r.get('stage')) not in maker_stages:
            groups.setdefault((str(r.get('stage')), r.get('skill')), []).append(r)
    drafts += [(g[0]['fix_first'], g[-1]['fix_final']) for g in groups.values()]
    return {'runs': len(mine), 'entries_in_file': len(rows), 'other_app': len(rows) - len(mine) - len(future),
            'future': len(future), 'minutes': sum(num(r.get('minutes')) for r in mine),
            'defects': sum(num(r.get('defects_caught')) for r in checkers), 'checker_runs': len(checkers),
            'fix_first': sum(d[0] for d in drafts), 'fix_final': sum(d[1] for d in drafts),
            'with_fix': len(drafts), 'drafts': len(drafts),
            'stages': sorted({str(r.get('stage')) for r in mine if r.get('stage')})}


def read_trace(path):
    """Optional trace summary: a JSON object with whole numbers `covered` and `total` (and optionally `unit`,
    `built`). Returns None when no file was given or found: the page then says "trace: not built yet"."""
    if not path or not os.path.exists(path):
        return None
    try:
        d = json.load(open(path, encoding='utf-8'))
    except ValueError:
        d = None
    ok = isinstance(d, dict) and all(isinstance(d.get(k), int) and not isinstance(d.get(k), bool) for k in ('covered', 'total'))
    if not ok:
        return {'error': 'found, but it is not a JSON object with whole numbers `covered` and `total`'}
    return {'covered': d['covered'], 'total': d['total'], 'unit': str(d.get('unit') or 'items'),
            'built': P.iso(P.as_date(d.get('built')))}


def metrics_line(metrics, app, labeled):
    if metrics is None:
        return 'metrics/run_metrics.json not read.'
    if metrics.get('error'):
        return f'metrics/run_metrics.json: {metrics["error"]}.'
    if not metrics['runs']:
        return (f'No metrics entries are labeled for {app}: no metrics line is shown.' if labeled
                else 'metrics/run_metrics.json has no entries for this app yet.')
    return (f'{metrics["runs"]} recorded runs · {metrics["minutes"]} minutes · {metrics["defects"]} defects caught by '
            f'checkers ({metrics["checker_runs"]} checker runs) · Fix on first drafts {metrics["fix_first"]} → after '
            f'review {metrics["fix_final"]} ({metrics["drafts"]} drafts)')


def metrics_short(metrics):
    """The same numbers as metrics_line, as one short line. None when there is no number to show."""
    if not metrics or metrics.get('error') or not metrics['runs']:
        return None
    return (f'{metrics["runs"]} runs · {metrics["minutes"]:,} min · {metrics["defects"]} defects caught by checkers · '
            f'Fix {metrics["fix_first"]} → {metrics["fix_final"]} after review')


def trace_short(trace):
    if trace is None:
        return 'no trace yet'
    if trace.get('error'):
        return 'trace not readable'
    return f'trace {trace["covered"]} of {trace["total"]}'


def trace_line(trace):
    if trace is None:
        return 'Trace: not built yet.'
    if trace.get('error'):
        return f'Trace: {trace["error"]}.'
    return f'Trace: {trace["covered"]} of {trace["total"]} {trace["unit"]}' + (f' (built {trace["built"]}).' if trace['built'] else '.')


# ── computed views ───────────────────────────────────────────────────────────
def gate_done(g, node, gates, records_read):
    """When a gate counts as passed, in ONE place: the gate record when records were read (the plan's `done` alone
    is not the owner's words); the plan's `done` date when they were not read."""
    if records_read:
        rec = gates.get(g) or {}
        return P.as_date(rec.get('date')) if rec.get('passed') else None
    return node['done'] if node else None


def outcomes(plan, res, gates, today, records_read=True):
    """Burndown series over outcomes: stories on milestones (accepted when the milestone is done) and plan gates."""
    nodes, items = res['nodes'], []
    seen = set()
    for n in sorted((n for n in nodes.values() if n['kind'] == 'MS'), key=lambda n: n['id']):
        fc = n.get('fd') if not (n.get('open') and not n['done']) else None
        for s in n['stories']:
            if s not in seen:
                seen.add(s)
                items.append({'id': s, 'planned': n['pd'], 'forecast': fc, 'done': n['done']})
        g = n.get('gate')
        if g and g not in seen:
            seen.add(g)
            items.append({'id': g, 'planned': n['pd'], 'forecast': fc, 'done': gate_done(g, n, gates, records_read)})
    return items


def burndown_series(items, today):
    total = len(items)
    dates = sorted({d for i in items for d in (i['planned'], i['forecast'], i['done']) if d} | {today})
    def remaining(key, upto, cap=None):
        return [(d, total - sum(1 for i in items if i[key] and i[key] <= d)) for d in dates if cap is None or d <= cap]
    return {'total': total, 'planned': remaining('planned', None), 'forecast': remaining('forecast', None),
            'actual': remaining('done', None, today), 'done': sum(1 for i in items if i['done'] and i['done'] <= today)}


def snapshot(plan, text, res, status, gates, confirms, att):
    nodes = res['nodes']
    return {'schema': 'run-program/snapshot/1', 'built': res['today'],
            'plan_sha1': hashlib.sha1(text.encode('utf-8')).hexdigest()[:12], 'status': status,
            'go_live': {k: res['go_live'][k] for k in ('target', 'forecast')},
            'critical_path': res['critical_path'],
            'milestones': {k: {'forecast': P.iso(v.get('fd')) if (v['pd'] or v['done']) else None, 'done': P.iso(v['done']),
                               'open': bool(v.get('open'))} for k, v in sorted(nodes.items()) if v['kind'] == 'MS'},
            'dependencies': {k: {'status': v['status'], 'promise': P.iso(v['promise']),
                                 'slip': (v['promise'] - v['pd']).days if v['promise'] and v['pd'] and v['promise'] > v['pd'] else 0}
                             for k, v in sorted(nodes.items()) if v['kind'] == 'DEP'},
            'change_requests': {k: c.get('status') for k, c in P.index(plan)[3].items()},
            'gates': {g: (r['date'] if r['passed'] else None) for g, r in sorted(gates.items())},
            'attention': sorted(f'{a["id"]}:{a["category"]}' for a in att),
            'confirms_open': len(confirms)}


def diff(prev, cur):
    """What changed since the last snapshot: rows of (id or label, a few words). Dates stay ISO here; the page
    writes them as "3 Dec"."""
    if not prev:
        return None
    out = []
    if prev.get('status') != cur['status']:
        out.append(('Status', f'{prev.get("status")} → {cur["status"]}'))
    pg, cg = prev.get('go_live', {}), cur['go_live']
    none = 'no committed date'
    if pg.get('forecast') != cg['forecast']:
        d = (P.as_date(cg['forecast']) - P.as_date(pg['forecast'])).days if pg.get('forecast') and cg['forecast'] else None
        out.append(('Go-live', f'forecast {pg.get("forecast") or none} → {cg["forecast"] or none}'
                    + (f' ({d:+d} d)' if d is not None else '')))
    if pg.get('target') != cg['target']:
        out.append(('Go-live', f'target {pg.get("target") or none} → {cg["target"] or none}'))
    if prev.get('critical_path') != cur['critical_path']:
        out.append(('Path', f'critical path now {len(cur["critical_path"])} items', ' → '.join(cur['critical_path'])))
    for k, v in cur['milestones'].items():
        p = prev.get('milestones', {}).get(k)
        if p is None:
            out.append((k, 'added'))
        elif p.get('done') != v['done'] and v['done']:
            out.append((k, f'done {v["done"]}'))
        elif p.get('forecast') != v['forecast'] and v['forecast'] and p.get('forecast'):
            d = (P.as_date(v['forecast']) - P.as_date(p['forecast'])).days
            out.append((k, f'forecast {p["forecast"]} → {v["forecast"]} ({d:+d} d)'))
    for k, v in cur['dependencies'].items():
        p = prev.get('dependencies', {}).get(k)
        if p is None:
            out.append((k, 'added'))
            continue
        if p.get('status') != v['status']:
            out.append((k, f'{p.get("status")} → {v["status"]}'))
        if p.get('promise') != v['promise']:
            out.append((k, f'promise {p.get("promise") or "none"} → {v["promise"] or "none"}'))
        if p.get('slip', 0) != v['slip']:
            out.append((k, f'slip {p.get("slip", 0)} → {v["slip"]} d'))
    for k, v in cur['change_requests'].items():
        p = prev.get('change_requests', {}).get(k)
        if p != v:
            out.append((k, f'raised, {v}' if p is None else f'{p} → {v}'))
    for g, v in cur['gates'].items():
        if v and not prev.get('gates', {}).get(g):
            out.append((g, f'passed {v}'))
    pa, ca = set(prev.get('attention', [])), set(cur['attention'])
    for a in sorted(ca - pa):
        out.append((a.split(':')[0], f'needs attention: {a.split(":", 1)[1]}'))
    for a in sorted(pa - ca):
        out.append((a.split(':')[0], f'no longer needs attention: {a.split(":", 1)[1]}'))
    if prev.get('confirms_open') != cur['confirms_open']:
        out.append(('Confirms', f'open confirms in docs {prev.get("confirms_open")} → {cur["confirms_open"]}'))
    return out


# ── words and dates on the page ──────────────────────────────────────────────
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
ISO_RX = re.compile(r'\b\d{4}-\d{2}-\d{2}\b')
_ASOF = {'year': None}     # the year of the page's "as of" date; render() sets it before any text is written


def dtxt(d):
    """A date as people say it: "3 Dec". The year is added only when it is not the year the page is as of."""
    d = d if isinstance(d, dt.date) else P.as_date(d)
    if not d:
        return ''
    return f'{d.day} {MONTHS[d.month - 1]}' + ('' if d.year == _ASOF['year'] else f' {d.year}')


def D(d):
    """The same, as HTML: the ISO date stays in the datetime attribute."""
    d = d if isinstance(d, dt.date) else P.as_date(d)
    return f'<time datetime="{d.isoformat()}">{dtxt(d)}</time>' if d else ''


def plain(text):
    """Text with every ISO date written as "3 Dec" (for SVG labels and attributes, where a tag cannot go)."""
    return ISO_RX.sub(lambda m: dtxt(m.group(0)) or m.group(0), str(text))


def H(text):
    """Escaped text for the page with every ISO date as <time>: no ISO date is left in visible text."""
    return ISO_RX.sub(lambda m: D(m.group(0)) or m.group(0), E(text, False))


def days_s(n):
    """'+2 days', '−1 day', with a true minus sign."""
    return ('+' if n > 0 else '−' if n < 0 else '') + P.days(abs(n))


# ── charts ───────────────────────────────────────────────────────────────────
LANES = 6          # lane tokens --lane1 … --lane6: a workstream keeps one color everywhere on the page
ZOOM = {'weeks': 28, 'days': 56}     # Gantt pixels per day for two of the three zoom levels; "Fit" is measured in the browser


def lane_of(ws):
    """Workstream id → lane class (ln1 … ln6), in plan order."""
    return {wid: f'ln{i % LANES + 1}' for i, wid in enumerate(ws)}


def chip(inner, cls=''):
    return f'<span class="chip{" " + cls if cls else ""}">{inner}</span>'


def idc(i, cls=''):
    """An id, once per row: a small muted chip at the start."""
    return chip(E(i), 'id' + (' ' + cls if cls else ''))


def nm(full, limit=P.SHORT_LIMIT):
    """A plan title as its short label; the full title stays as the element's accessible description."""
    s = P.short(full, limit)
    t = f' title="{E(plain(full))}"' if s != ' '.join(str(full or '').split()) else ''
    return f'<span class="nm"{t}>{H(s)}</span>'


def fold(pairs):
    """The part of a row that opens in place: label and value pairs. Empty values are left out."""
    wide = lambda v: len(re.sub(r'<[^>]+>', '', v)) > 30  # noqa: E731
    return '<dl class="fold">' + ''.join(f'<div{" class=wide" if wide(v) else ""}><dt>{E(k)}</dt><dd>{v}</dd></div>'
                                         for k, v in pairs if v) + '</dl>'


def state_of(n, today, horizon):
    """(chip class, at most three words as HTML) for one plan item. The ONE place a row's status chip is decided:
    done and on track are green, due soon and at risk amber, late and gap red, not started hatched."""
    od = P.overdue_of(n, today)
    if n['kind'] == 'MS':
        if n['done']:
            return 'ok', 'done'
        if od:
            return ('gap', 'answer overdue') if od[0] == 'answer' else ('gap', f'{P.days((today - od[1]).days)} late')
        if not n['pd']:
            return 'warn', 'no date'
        if n.get('fd') and n['fd'] > n['pd']:
            return 'warn', f'{days_s((n["fd"] - n["pd"]).days)}'
        if (n.get('start_pd') or n['pd']) > today:
            return 'soon', f'due {D(n["pd"])}'
        if n['pd'] <= horizon:
            return 'warn', f'due {D(n["pd"])}'
        return 'ok', 'on track'
    if n['status'] == 'resolved':
        return 'ok', 'resolved'
    if n['status'] == 'blocked':
        return 'gap', 'blocked'
    if od:
        return 'gap', f'{P.days((today - od[1]).days)} late'
    if n['promise'] and n['pd'] and n['promise'] > n['pd']:
        return 'gap', f'slips {P.days((n["promise"] - n["pd"]).days)}'
    if not n['promise']:
        return 'warn', 'no promise'
    return '', 'promised'


def node_fold(n, ws, nodes, succs, extra=()):
    """Everything the plan and the schedule say about one item: what a row shows when it is opened."""
    names = lambda ids: ', '.join(f'{H(P.short(nodes[i]["title"], 40))} ({E(i)})' for i in ids if i in nodes)  # noqa: E731
    fl = f'{days_s(n["float"])}' + (' · critical' if n['float'] <= 0 else '') if n.get('float') is not None else ''
    if n['kind'] == 'MS':
        if n['pd']:
            start = n.get('start_pd') or n['pd']
            planned = D(n['pd']) if start == n['pd'] else f'{D(start)} → {D(n["pd"])}'
        else:
            planned = 'no committed date'
        pairs = [('Milestone', H(n['title'])), ('Owner', E(n['owner'])),
                 ('Workstream', E(P.ws_label(ws, n['workstream']))), ('Planned', planned),
                 ('Done', D(n['done'])) if n['done'] else ('Forecast', D(n.get('fd')) if n['pd'] else ''),
                 ('Open question', H(n['open']) if n.get('open') and not n['done'] else ''),
                 ('Stories', E(', '.join(n['stories']))), ('Gate', E(n['gate']))]
    else:
        pr = D(n['promise']) if n['promise'] else H(n.get('promise_raw') or 'none')
        pairs = [('Dependency', H(n['title'])),
                 ('Owed by → to', f'{E(P.ws_label(ws, n["from"]))} → {E(P.ws_label(ws, n["owed_to"]))}'),
                 ('Needed', D(n['pd']) or 'no date'), ('Promise', pr),
                 ('Status', E(n['status']) + (f' {D(n["resolved"])}' if n.get('resolved') else '')),
                 ('Slip', days_s((n['promise'] - n['pd']).days) if n['promise'] and n['pd'] and n['promise'] > n['pd'] else '')]
    pairs += [('Float', fl), ('After', names(dict.fromkeys(n['preds']))), ('Before', names(dict.fromkeys(succs.get(n['id'], []))))]
    return fold(pairs + list(extra))


def gantt_html(plan, res, today, horizon, gate_marks):
    """The timeline as HTML in its own scroll box. Every bar is placed by two numbers written on it, --start and
    --len in days, and one --ppd (pixels per day) on the box, so zoom changes one value. The left column, the status
    column and the date header stay in place while the box scrolls. One SVG layer over the rows holds the dependency
    links; the script draws it from the bars' positions (and the same links are written in each row's fold)."""
    ws, ms, deps, _ = P.index(plan)
    nodes, crit, succs = res['nodes'], set(res['critical']), res['succs']
    lanes = lane_of(ws)
    dates = [today] + [d for n in nodes.values() for d in (n['pd'], n.get('fd'), n.get('start_pd'), n.get('promise'),
                                                         n.get('done'), n.get('resolved')) if d] + [g[0] for g in gate_marks]
    d0, d1 = min(dates) - dt.timedelta(days=2), max(dates) + dt.timedelta(days=2)
    ndays = (d1 - d0).days + 1
    cell = lambda d: (d - d0).days                 # noqa: E731  the day's cell, counted from the left edge
    end = lambda d: (d - d0).days + 1              # noqa: E731  a date means the end of that day
    one = dt.timedelta(days=1)
    mark = lambda cls, a, n=0: f'<i class="mk {cls}" style="--start:{a};--len:{n}"></i>'  # noqa: E731

    # the header: months, weeks, days, gates, today
    mo = wk = dy = ''
    d = d0
    while d <= d1:
        nxt = min(d1 + one, (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1))
        mo += f'<span style="--start:{cell(d)};--len:{(nxt - d).days}"><b>{MONTHS[d.month - 1]} {d.year}</b></span>'
        d = nxt
    d = d0
    while d <= d1:
        nxt = min(d1 + one, d + dt.timedelta(days=7 - d.weekday()))
        wk += (f'<span style="--start:{cell(d)};--len:{(nxt - d).days}">'
               f'{f"{d.day} {MONTHS[d.month - 1]}" if (nxt - d).days >= 3 else ""}</span>')
        d = nxt
    bg = ''
    for i in range(ndays):
        d = d0 + i * one
        dy += f'<span class="{"we" if d.weekday() >= 5 else ""}" style="--start:{i}">{d.day}</span>'
        if d.weekday() == 5 or (d.weekday() == 6 and i == 0):
            bg += f'<i class="we" style="--start:{i};--len:{min(2 if d.weekday() == 5 else 1, ndays - i)}"></i>'
    gt = ''
    for gd, names, passed in gate_marks:
        gt += (f'<span class="g-gate{" ok" if passed else ""}" style="--at:{end(gd)}"><i></i>'
               f'<b>{E(" · ".join(names))} · {D(gd)}</b></span>')
        bg += f'<i class="gl" style="--at:{end(gd)}"></i>'
    now = cell(today) + .5
    head = (f'<div class="g-head"><div class="g-r"><div class="g-lab">Milestones by workstream</div>'
            f'<div class="g-tr g-axis"><div class="g-mo">{mo}</div><div class="g-wk">{wk}</div><div class="g-dy">{dy}</div>'
            f'<div class="g-gt">{gt}</div><div class="g-nr"><span class="g-now" style="--at:{now}">today {D(today)}</span></div></div>'
            f'<div class="g-st">Status</div></div></div>')

    body = ''
    for wid, w in ws.items():
        mine = sorted((n for n in nodes.values() if n['kind'] == 'MS' and n['workstream'] == wid),
                      key=lambda n: (n['pd'] or n.get('fd') or dt.date.max, n['id']))
        owed = sorted((n for n in nodes.values() if n['kind'] == 'DEP' and n['from'] == wid),
                      key=lambda n: (n['pd'] or dt.date.max, n['id']))
        rows = ''
        for n in mine + owed:
            rid, c = n['id'], ' crit' if n['id'] in crit else ''
            fin = P.finished(n)
            who = P.short_name(n['owner']) if n['kind'] == 'MS' else P.ws_short(ws, n['from'])
            fd = n.get('fd')
            if n['kind'] == 'MS' and (n['pd'] or n['done']):
                b = end(n['pd'] or n['done'])
                a = end(n.get('start_pd') or n['pd']) if n['pd'] else b    # done with no committed date: only the done mark
                ahead = not n['done'] and n['pd'] and (n.get('start_pd') or n['pd']) > today    # its window opens after today
                marks, at = mark('g-b' + (' done' if n['done'] else ' soon' if ahead and not c else '') + c, a, b - a), b
                if not n['done'] and fd and n['pd'] and fd > n['pd']:
                    marks += mark('g-slip', b, end(fd) - b)
                    at = end(fd)
                label = f'✓ {D(n["done"])}' if n['done'] else f'~{D(fd)}'
            elif n['kind'] == 'MS':                  # no committed date: never drawn as a date
                at = end(fd or today)
                marks, label = mark('g-nob', at), '<em>no committed date</em>'
            elif not n['pd']:
                at = end(fd or today)
                marks, label = mark('g-nob', at), '<em>no need date</em>'
            else:
                need = end(n['pd'])
                marks, at = mark('g-dm' + (' done' if fin else '') + c, need), need
                other = n.get('resolved') if fin else n['promise']
                if not fin and fd and fd > n['pd']:  # promised after its need, or overdue and still open
                    marks += mark('g-slip', need, end(fd) - need)
                    at = end(fd)
                elif other and other != n['pd']:
                    lo, hi = sorted((need, end(other)))
                    marks += mark('g-rule', lo, hi - lo) + mark('g-dot' + (' done' if fin else ''), end(other))
                    at = hi
                label = f'✓ {D(n.get("resolved") or n["pd"])}' if fin else f'~{D(fd)}' if n['promise'] else 'no promise'
            cls, words = state_of(n, today, horizon)
            pre = ' '.join(dict.fromkeys(p for p in n['preds'] if p in nodes))
            seg = ' '.join(s for s, on in (('open', not fin), ('crit', bool(c))) if on)
            search = ' '.join(str(v) for v in (rid, n['title'], who, P.ws_label(ws, wid))).lower()
            full = f' title="{E(plain(n["title"]))}"' if P.short(n['title']) != n['title'] else ''
            rows += (f'<details class="g-row{" done" if fin else ""}{c}" data-id="{E(rid)}" data-pre="{E(pre)}" data-seg="{seg}" data-ws="{E(wid)}" '
                     f'data-s="{E(search)}"><summary aria-pressed="false"><div class="g-r"><div class="g-lab">{idc(rid, "lane")}'
                     f'<span class="g-t"{full}>{H(P.short(n["title"]))}</span></div>'
                     f'<div class="g-tr">{marks}<span class="g-l" style="--at:{at}">{label} · {E(who)}</span></div>'
                     f'<div class="g-st">{chip(words, cls)}</div></div></summary>'
                     f'<div class="g-fold">{node_fold(n, ws, nodes, succs)}</div></details>')
        k = len(mine) + len(owed)
        done = sum(1 for n in mine + owed if P.finished(n))
        body += (f'<details class="g-grp {lanes[wid]}" open><summary><div class="g-r"><div class="g-lab"><b>{E(P.short_name(w.get("name") or wid))}</b>'
                 f'<span class="muted">{done} done · {k - done} open</span></div><div class="g-tr"></div><div class="g-st"></div></div>'
                 f'</summary>{rows}</details>')
    pairs = ' '.join(f'{a}>{b}' for a, b in zip(res['critical_path'], res['critical_path'][1:]))
    return (f'<div class="gantt dd" id="gantt" tabindex="-1" style="--days:{ndays};--ppd:{ZOOM["weeks"]}" data-days="{ndays}" '
            f'data-now="{now}" data-weeks="{ZOOM["weeks"]}" data-dd="{ZOOM["days"]}" data-cp="{E(pairs)}"><div class="g-in">{head}'
            f'<div class="g-bg" aria-hidden="true">{bg}</div><i class="g-today" style="--at:{now}" aria-hidden="true"></i>'
            '<svg class="g-links" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg"><defs>'
            '<marker id="ah" viewBox="0 0 8 8" markerWidth="7" markerHeight="7" refX="7" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0.5L8 4L0 7.5z"/></marker>'
            '<marker id="ah-on" viewBox="0 0 8 8" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0.5L8 4L0 7.5z"/></marker>'
            f'</defs></svg>{body}</div></div>')


def burndown_svg(series, today):
    # 500 units wide: the chart's width in its panel on a 1240px page, so 12 units of text are 12px there
    W, H_, L, B, T, R = 500, 236, 34, 28, 26, 96
    pts = [d for s in ('planned', 'forecast', 'actual') for d, _ in series[s]]
    if not pts or not series['total']:
        return '<p class="muted">No outcomes in the plan yet.</p>'
    d0, d1 = min(pts), max(pts)
    span = max(1, (d1 - d0).days)
    tot = series['total']
    x = lambda d: L + (W - L - R) * (d - d0).days / span  # noqa: E731
    y = lambda v: T + (H_ - T - B) * (1 - v / tot)  # noqa: E731

    def step(points):
        if not points:
            return ''
        p = [f'M{x(points[0][0]):.1f},{y(tot):.1f}', f'V{y(points[0][1]):.1f}']
        for (da, va), (db, vb) in zip(points, points[1:]):
            p.append(f'H{x(db):.1f}V{y(vb):.1f}')
        return ' '.join(p)
    out = [f'<svg class="burn" viewBox="0 0 {W} {H_}" role="img" aria-label="Outcomes remaining: planned, forecast, actual" xmlns="http://www.w3.org/2000/svg">']
    for v in sorted({0, tot // 2, tot}):
        out.append(f'<line class="grid" x1="{L}" y1="{y(v):.1f}" x2="{W - R}" y2="{y(v):.1f}"/>'
                   f'<text class="tick" x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    out.append(f'<text class="tick" x="{L}" y="{H_ - 8}">{dtxt(d0)}</text><text class="tick" x="{W - R}" y="{H_ - 8}" text-anchor="end">{dtxt(d1)}</text>')
    out.append(f'<line class="today" x1="{x(today):.1f}" y1="{T}" x2="{x(today):.1f}" y2="{H_ - B}"/>')
    gutter = []
    for name, cls in (('planned', 'l-plan'), ('forecast', 'l-fc'), ('actual', 'l-act')):
        s = series[name]
        if not s:
            continue
        out.append(f'<path class="{cls}" d="{step(s)}"/>')
        lx, lv = s[-1]
        if name == 'actual':                         # ends at today, mid-chart: its label sits above the today line
            room = W - x(lx)                         # the label goes right of the line when it fits there, else left
            ax, anchor = (x(lx) + 4, 'start') if room >= 226 or room >= x(lx) else (x(lx) - 4, 'end')
            out.append(f'<circle class="end" cx="{x(lx):.1f}" cy="{y(lv):.1f}" r="4"/>')
            out.append(f'<text class="dl" x="{ax:.1f}" y="{T - 8}" text-anchor="{anchor}">actual {lv} left · today {dtxt(today)}</text>')
        else:                                        # planned and forecast end at the right: labels in the right gutter
            gutter.append([y(lv) + 4, f'{name} {lv}'])
        for d, v in s:
            out.append(f'<circle class="hit" cx="{x(d):.1f}" cy="{y(v):.1f}" r="6"><title>{name}: {v} of {tot} outcomes left on {dtxt(d)}</title></circle>')
    gutter.sort()
    for i in range(len(gutter) - 2, -1, -1):         # never closer than one text line: push the upper label up
        if gutter[i + 1][0] - gutter[i][0] < 15:
            gutter[i][0] = gutter[i + 1][0] - 15
    for ly, text in gutter:
        out.append(f'<text class="dl" x="{W - R + 8}" y="{ly:.1f}">{text}</text>')
    out.append('</svg>')
    return '\n'.join(out)


# ── page ─────────────────────────────────────────────────────────────────────
# The look is the site's design system. The token values below are the ones in site/tokens.css, written here so the
# page stays one file: change a color there, change it here, re-render. Hex values live in these two blocks only;
# every rule and every tag below names a token. Lane, selected-control, link and on-band status tokens are added for this page.
SITE = '../..'     # from program/dashboard/ up to the site root: font files and the links back to the site
BYLINE = 'Eugene Tarasov'
SITE_PAGES = [('index.html', 'Overview'), ('site/app.html', 'Product'), ('site/lifecycle.html', 'Lifecycle'),
              ('site/skills.html', 'Skills'), ('site/docs/index.html', 'Documents'), ('site/how-i-decide.html', 'Decisions'),
              ('site/architecture.html', 'Architecture'), (None, 'Program'), ('site/present/index.html', 'Deck')]
VIEW_IDS = ['exec', 'eng', 'owner', 'timeline', 'sources']

FONTS = ''.join(
    f'@font-face{{font-family:"{fam}";src:url("{SITE}/site/assets/{f}") format("woff2");font-weight:{w};font-display:swap}}\n'
    for fam, f, w in (('DM Sans', 'dm-sans-latin.woff2', '400 700'), ('Plex Cond', 'plex-cond-600-latin.woff2', '600'),
                      ('Plex Cond', 'plex-cond-700-latin.woff2', '700')))

LIGHT = """color-scheme:light;
--band:#001e60;--band-line:#2f58b8;--band-tile:#0a2c78;--band-muted:#c9dbf7;--band-ink:#ffffff;--band-on:#001e60;--spark:#ffc220;
--band-red:#ff8a7c;--band-green:#3fd0a4;--band-amber:#f3a65a;
--ground:#e4f1fb;--panel:#ffffff;--panel2:#f3f8fd;--line:#cfe0f3;--line2:#a9c6e8;--th-bg:#e1eefb;--chip-bg:#e8f1fb;
--ink:#001e60;--ink2:#2e4479;--muted:#566894;--faint:#8696b8;--link:#0053e2;
--red:#b3332e;--red-bg:#fdeeec;--red-border:#eec4c0;--green:#1d6b4c;--green-bg:#e9f6f0;--green-border:#b7dfcd;
--amber:#8a5d12;--amber-bg:#fdf3e2;--amber-border:#e6d2a8;
--sh-panel:0 1px 2px rgba(0,30,96,.06),0 8px 22px rgba(0,30,96,.07);
--c1:#0053e2;--c2:#001e60;--c3:#4dbdf5;--c4:#ffc220;--track:#d3e9f9;
--lane1:#0053e2;--lane2:#4dbdf5;--lane3:#001e60;--lane4:#2f58b8;--lane5:#a9c6e8;--lane6:#566894;
--lane-ink1:#ffffff;--lane-ink2:#001e60;--lane-ink3:#ffffff;--lane-ink4:#ffffff;--lane-ink5:#001e60;--lane-ink6:#ffffff;
--sel-bg:#001e60;--sel-ink:#ffffff;--lk:#8696b8;--lk-on:#d99a00;"""

DARK = """color-scheme:dark;
--band:#000b2b;--band-line:#2f58b8;--band-tile:#001e60;--band-muted:#9db5e0;
--ground:#00123f;--panel:#001e60;--panel2:#082b74;--line:#1c3f8e;--line2:#2f58b8;--th-bg:#0e3690;--chip-bg:#0e3690;
--ink:#ffffff;--ink2:#d3e2fa;--muted:#9db5e0;--faint:#6f8ac0;--link:#8cc4ff;
--red:#ff8a7c;--red-bg:#3a1a2a;--red-border:#6a2a3a;--green:#3fd0a4;--green-bg:#06304a;--green-border:#1d5f6a;
--amber:#f3a65a;--amber-bg:#33264a;--amber-border:#7a5a3a;
--sh-panel:0 1px 0 rgba(0,0,0,.35),0 8px 22px rgba(0,0,0,.3);
--c1:#4dbdf5;--c2:#ffffff;--c3:#5b93ff;--c4:#ffc220;--track:#0e3690;
--lane1:#4dbdf5;--lane2:#5b93ff;--lane3:#ffffff;--lane4:#a9ddf7;--lane5:#6f8ac0;--lane6:#c9dbf7;
--lane-ink1:#001e60;--lane-ink2:#001e60;--lane-ink3:#001e60;--lane-ink4:#001e60;--lane-ink5:#001e60;--lane-ink6:#001e60;
--sel-bg:#ffc220;--sel-ink:#001e60;--lk:#6f8ac0;--lk-on:#ffc220;"""

BASE_CSS = """
:root{--f-sans:"DM Sans",system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;
--f-num:"Plex Cond","DM Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--f-mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;--r:12px}
*{box-sizing:border-box}html,body{margin:0}
body{background:var(--ground);color:var(--ink);font:14px/1.45 var(--f-sans);text-wrap:pretty;-webkit-font-smoothing:antialiased}
a{color:var(--link);text-underline-offset:3px}h1,h2{margin:0;line-height:1.2;text-wrap:balance}p{margin:0}
code{font:.9em var(--f-mono);background:var(--chip-bg);padding:1px 4px;border-radius:5px;overflow-wrap:anywhere}
[hidden]{display:none!important}.muted{color:var(--muted)}time{white-space:nowrap}
.in{max-width:1520px;margin:0 auto;padding-left:24px;padding-right:24px}

/* the band: navy in both themes. Logo, rule, kicker, title, one line, and a KPI strip with exactly one hero */
.band{background:var(--band);color:var(--band-ink)}.band .in{padding-top:14px;padding-bottom:20px}
.bar{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.logo{display:inline-flex;align-items:center;gap:9px;font:700 18px var(--f-num);color:var(--band-ink);text-decoration:none;letter-spacing:.02em}
.logo i{width:9px;height:22px;border-radius:3px;background:var(--spark)}
.bar .rule{width:1px;height:22px;background:var(--band-line)}
.kick{font:700 12.5px var(--f-num);letter-spacing:.1em;text-transform:uppercase;color:var(--spark)}
.label{font:700 12px/1.6 var(--f-num);letter-spacing:.05em;background:var(--spark);color:var(--band-on);padding:0 9px;border-radius:4px}
.bar .asof{margin-left:auto}.bar .asof,.bar .by{color:var(--band-muted);font:600 13px var(--f-num)}
.theme{display:inline-flex;border:1px solid var(--band-line);border-radius:999px;overflow:hidden}
.theme button{all:unset;cursor:pointer;font:600 12.5px var(--f-num);color:var(--band-muted);padding:4px 11px}
.theme button[aria-pressed="true"]{background:var(--spark);color:var(--band-on)}
.theme button:focus-visible{outline:2px solid var(--band-ink);outline-offset:-2px}
.band h1{font-size:clamp(26px,3vw,36px);font-weight:500;letter-spacing:-.015em;margin-top:16px}
.lede{font-size:16px;line-height:1.4;color:var(--band-muted);max-width:900px;margin-top:6px}
.kpis{display:grid;grid-template-columns:1.45fr 1.2fr repeat(4,minmax(0,1fr));gap:12px;margin-top:18px}
.kpi{border:1px solid var(--band-line);border-radius:12px;padding:11px 14px 10px;background:var(--band-tile);min-width:0}
.kpi span{display:block;font:700 11.5px/1.2 var(--f-num);letter-spacing:.1em;text-transform:uppercase;color:var(--band-muted)}
.kpi b{display:block;font:700 28px/1.25 var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.kpi i{display:block;font-style:normal;font-size:12.5px;line-height:1.3;color:var(--band-muted)}
.kpi.long b{font-size:20px;line-height:1.15;white-space:normal;margin:5px 0 4px}
.kpi.hero{border-color:var(--spark);border-top-width:4px}.kpi.hero span{color:var(--spark)}.kpi.hero b{font-size:40px;line-height:1.12}
.kpi.s-off b{color:var(--band-red)}.kpi.s-risk b{color:var(--band-amber)}.kpi.s-on b{color:var(--band-green)}.kpi.s-unk b{color:var(--band-muted)}

/* one navigation in two rows: the site's pages (links, light), then this board's five views (card tabs, sticky) */
.site{border-bottom:1px solid var(--line)}
.site .in{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding-top:9px;padding-bottom:9px}
.navk{font:700 11.5px var(--f-num);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin-right:6px}
.site a{font-size:13.5px;font-weight:600;color:var(--ink2);text-decoration:none;padding:3px 11px;border:1px solid var(--line);border-radius:9px;background:var(--panel);transition:border-color .12s ease-out}
.site a[aria-current="page"]{color:var(--ink);font-weight:700;border-color:var(--spark);border-bottom-width:3px;padding-bottom:1px;background:var(--panel2)}
.site .hint{margin-left:auto;font:600 12.5px var(--f-num);color:var(--muted)}
.ownf{display:inline-flex;align-items:center;gap:8px;margin-left:auto}.ownf select{font:600 14px var(--f-num);color:var(--ink);background:var(--panel);border:1.5px solid var(--line2);border-radius:999px;padding:5px 12px}.ownf select:focus-visible{outline:3px solid var(--c1);outline-offset:2px}html:not(.js) .ownf{display:none}
.tabs{position:sticky;top:0;z-index:20;background:var(--ground);border-bottom:1px solid var(--line)}
.tabs .in{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) minmax(0,1.3fr);gap:8px;padding-top:9px;padding-bottom:9px}
.tabs a{position:relative;display:block;text-decoration:none;color:var(--ink);border:1.5px solid var(--line);border-radius:11px;padding:7px 12px 8px;background:var(--panel);min-width:0;transition:border-color .12s ease-out}
.tabs a b{display:block;font-size:15px;line-height:1.2;padding-right:38px}
.tabs a small{display:block;font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tabs a .n{position:absolute;top:7px;right:10px;font:700 12.5px/1.5 var(--f-num);font-variant-numeric:tabular-nums;background:var(--chip-bg);border:1px solid var(--line2);border-radius:999px;padding:0 8px}
.tabs a .n.hot{background:var(--red-bg);border-color:var(--red-border);color:var(--red)}
.site a:hover,.tabs a:hover{border-color:var(--c1)}
.tabs a[aria-selected="true"]{border-color:var(--spark);border-bottom-width:4px;padding-bottom:5.5px;background:var(--panel2)}
.site a:focus-visible,.tabs a:focus-visible,.seg button:focus-visible,.fbar .reset:focus-visible,.more:focus-visible,.cp button:focus-visible{outline:3px solid var(--c1);outline-offset:2px}

/* views and panels: the title on the left, how to read it on the right */
main{max-width:1520px;margin:0 auto;padding:16px 24px 26px}
.js .view{display:none}.js .view.on{display:block}
.view>*+*{margin-top:14px}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:start}.pair.w{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)}
.stack{display:grid;gap:14px;min-width:0}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;box-shadow:var(--sh-panel);min-width:0}
.panel.lead{border-left:4px solid var(--spark)}
.ph{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:4px 14px;margin-bottom:10px}
.ph h2{font-size:16px;font-weight:700;white-space:nowrap}.ph .sub{flex:1 1 150px;min-width:0;font-size:12.5px;line-height:1.35;color:var(--muted);text-align:right}
.read{background:var(--green-bg);border:1px solid var(--green-border);border-left:4px solid var(--green);border-radius:8px;padding:7px 13px;font-size:13.5px;margin-top:10px}
.read b{color:var(--green)}

/* chips: a color always means the same thing */
.chip{display:inline-block;border-radius:999px;padding:0 9px;font:700 12px/1.6 var(--f-num);font-variant-numeric:tabular-nums;background:var(--chip-bg);color:var(--ink);border:1px solid var(--line2);white-space:nowrap}
.chip.ok{background:var(--green-bg);border-color:var(--green-border);color:var(--green)}
.chip.gap{background:var(--red-bg);border-color:var(--red-border);color:var(--red)}
.chip.warn{background:var(--amber-bg);border-color:var(--amber-border);color:var(--amber)}
.chip.proposed{background:transparent;border:1px dashed var(--line2);color:var(--muted)}
.chip.soon{background:repeating-linear-gradient(135deg,var(--chip-bg) 0 4px,var(--panel) 4px 8px);color:var(--ink2)}
.chip.crit{background:var(--spark);border-color:var(--spark);color:var(--band-on)}
.chip.id{background:transparent;border-color:var(--line2);color:var(--muted);font-weight:600;font-size:11.5px;border-radius:5px;padding:0 6px;justify-self:start}
.chip.id.lane{background:var(--lane);border-color:var(--lane);color:var(--lane-ink);font-weight:700;flex:none;min-width:54px;text-align:center}
.key{display:flex;gap:6px 8px;flex-wrap:wrap;align-items:center;margin-top:16px}
.ln1{--lane:var(--lane1);--lane-ink:var(--lane-ink1)}.ln2{--lane:var(--lane2);--lane-ink:var(--lane-ink2)}.ln3{--lane:var(--lane3);--lane-ink:var(--lane-ink3)}
.ln4{--lane:var(--lane4);--lane-ink:var(--lane-ink4)}.ln5{--lane:var(--lane5);--lane-ink:var(--lane-ink5)}.ln6{--lane:var(--lane6);--lane-ink:var(--lane-ink6)}

/* rows: one short line each. A row opens in place to the full record; nothing is cut, it is one click away */
summary{list-style:none;cursor:pointer}summary::-webkit-details-marker{display:none}
.list{border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--panel)}
.lh,.row>summary{display:grid;gap:3px 10px;align-items:center;padding:6px 12px 6px 28px;position:relative;font-size:13.5px;line-height:1.35}
.lh{background:var(--th-bg);font:700 11.5px/1.4 var(--f-num);letter-spacing:.06em;text-transform:uppercase;color:var(--ink2)}
.row{border-top:1px solid var(--line)}.list>.row:first-child{border-top:0}.row[class*="ln"]{border-left:4px solid var(--lane)}
.row>summary::before,.grp>summary::before,.note>summary::before,.g-grp>summary .g-lab::before{content:"\\25B8";color:var(--c1);font-size:12px;line-height:1}
.row[open]>summary::before,.grp[open]>summary::before,.note[open]>summary::before,.g-grp[open]>summary .g-lab::before{content:"\\25BE"}
.row>summary::before,.grp>summary::before{position:absolute;left:10px;top:50%;transform:translateY(-50%)}
.row>summary:hover{background:var(--panel2)}
.row>summary:focus-visible,.grp>summary:focus-visible,.note>summary:focus-visible,.g-row>summary:focus-visible,.g-grp>summary:focus-visible{outline:3px solid var(--c1);outline-offset:-3px}
.row .nm,.row .t{min-width:0;overflow-wrap:anywhere}.row .t b{font-family:var(--f-num);font-variant-numeric:tabular-nums}
.row .w,.lh .w{font:600 13px/1.35 var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink2);min-width:0}.lh .w{font:inherit}
.row .cs{display:flex;gap:5px;flex-wrap:wrap;justify-content:flex-end;align-items:center}
.row a.lnk,.fold a{font:600 12.5px var(--f-num);white-space:nowrap}
.fold{margin:0;padding:8px 14px 10px 28px;background:var(--panel2);border-top:1px dashed var(--line2);font-size:13px;display:grid;gap:3px 22px;grid-template-columns:repeat(auto-fit,minmax(250px,1fr))}
.fold div{display:grid;grid-template-columns:104px minmax(0,1fr);gap:10px}.fold .wide{grid-column:1/-1}
.fold dt{font:700 11px/1.75 var(--f-num);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.fold dd{margin:0;overflow-wrap:anywhere}
.more{all:unset;cursor:pointer;display:block;width:100%;box-sizing:border-box;padding:5px 12px 6px 28px;border-top:1px solid var(--line);font:600 13px var(--f-num);color:var(--link);background:var(--panel2)}
.k-ptg summary{grid-template-columns:62px minmax(0,1fr)}.k-ptg .t{font-size:14.5px}
.k-dec summary,.k-dec.lh{grid-template-columns:62px minmax(0,1fr) auto}
.k-att summary,.k-att.lh{grid-template-columns:58px 80px minmax(0,1fr) 110px 98px}
.k-dep summary,.k-dep.lh{grid-template-columns:62px minmax(0,1.6fr) minmax(0,1fr) 64px 200px}
.k-blk summary,.k-blk.lh{grid-template-columns:62px minmax(0,1fr) minmax(0,1fr) 120px}
.k-nxt summary,.k-nxt.lh{grid-template-columns:56px 62px minmax(0,1fr) 84px}
.k-gate summary,.k-gate.lh{grid-template-columns:40px minmax(0,1fr) 150px 52px}
.k-cr summary,.k-cr.lh{grid-template-columns:62px minmax(0,1fr) 92px 150px}
.k-conf summary{grid-template-columns:76px minmax(0,1fr) auto}
.k-chg summary,.k-chg.lh{grid-template-columns:78px minmax(0,1fr)}
.k-src summary{grid-template-columns:minmax(0,1fr) auto}
.k-fnd summary{grid-template-columns:96px 62px minmax(0,1fr)}
.grp{border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--panel)}.grp+.grp{margin-top:8px}
.grp>summary{display:flex;gap:10px;align-items:center;padding:7px 12px 7px 28px;position:relative;background:var(--th-bg);font-weight:700}
.grp>summary .n{font:700 12.5px/1.5 var(--f-num);background:var(--panel);border:1px solid var(--line2);border-radius:999px;padding:0 8px}
.grp>summary .chip{margin-left:auto}.grp>.list{border:0;border-radius:0;border-top:1px solid var(--line)}
.note{margin-top:8px;font-size:12.5px;color:var(--muted)}.note>summary{display:inline-flex;gap:6px;align-items:baseline;font:600 12.5px var(--f-num);color:var(--link)}
.note>p,.note>ul{margin:6px 0 0;padding:0;list-style:none;color:var(--ink2)}.note li+li{margin-top:3px}
.nums{font:600 13.5px/1.4 var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink2);margin-top:10px}.note.nums>summary{font:inherit;color:inherit;display:block}.note.nums>p{font:400 12.5px/1.45 var(--f-sans);color:var(--muted)}
.fbar{display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
.fbar input{font:inherit;padding:4px 12px;border:1px solid var(--line2);border-radius:999px;background:var(--panel);color:var(--ink);width:200px}
.seg{display:inline-flex;border:1px solid var(--line2);border-radius:999px;overflow:hidden}
.seg button,.fbar .reset{all:unset;cursor:pointer;padding:4px 12px;font:600 13px var(--f-num);color:var(--ink2)}
.seg button[aria-pressed="true"]{background:var(--sel-bg);color:var(--sel-ink)}
.fbar .reset{color:var(--link);padding:4px 2px}.fbar .lbl{font:700 11.5px var(--f-num);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.count{font:600 13px var(--f-num);font-variant-numeric:tabular-nums;color:var(--muted);margin-left:auto}.count.on{color:var(--amber);font-weight:700}
html:not(.js) .fbar input,html:not(.js) .seg,html:not(.js) .fbar .reset,html:not(.js) .fbar .lbl,html:not(.js) .more{display:none}

/* the gate strip: green top edge = passed, hatched = not passed yet */
.stages{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.stage{position:relative;border:1px solid var(--line);border-radius:9px;padding:10px 8px 8px;background:var(--panel2);font-size:12.5px;line-height:1.3;min-width:0;overflow:hidden;overflow-wrap:break-word}
.stage::before{content:"";position:absolute;left:0;right:0;top:0;height:5px;background:repeating-linear-gradient(135deg,var(--muted) 0 3px,var(--panel2) 3px 6px)}
.stage.passed::before{background:var(--green)}.stage b{font:700 17px/1.2 var(--f-num);margin-right:6px}
.stage .st{display:block;margin-top:3px;font:600 12.5px/1.35 var(--f-num);font-variant-numeric:tabular-nums}.stage.passed .st{color:var(--green)}

/* the burndown: hand-built SVG, colors from the tokens, a direct label on every line */
svg.burn{display:block;width:100%;height:auto;max-width:560px}
svg.burn text{font-family:var(--f-num);font-size:12px;font-variant-numeric:tabular-nums;fill:var(--ink2)}
.grid{stroke:var(--line);stroke-width:1}svg .tick{fill:var(--muted)}
.today{stroke:var(--ink);stroke-width:1.5}
.l-plan,.l-fc,.l-act{fill:none;stroke-width:2}
.l-plan{stroke:var(--muted);stroke-dasharray:2 4}.l-fc{stroke:var(--ink);stroke-dasharray:7 4}.l-act{stroke:var(--c1);stroke-width:3}
.hit{fill:transparent}.end{fill:var(--c1)}svg .dl{fill:var(--ink);font-weight:700}
.legend{display:flex;gap:5px 16px;flex-wrap:wrap;align-items:center;font-size:12.5px;color:var(--muted);margin-bottom:8px}
.legend i{display:inline-block;width:20px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.sw-bar{background:var(--c1)}.sw-crit{background:var(--spark);box-shadow:inset 0 0 0 1.5px var(--ink)}.sw-done{background:var(--line2)}
.sw-soon{background:repeating-linear-gradient(135deg,var(--c1) 0 2px,var(--panel) 2px 5px);border:1px solid var(--c1)}
.sw-slip{border:1.5px dashed var(--red)}
.legend i.sw-need{width:10px;height:10px;border-radius:0;transform:rotate(45deg);background:var(--panel);border:1.5px solid var(--ink);margin:0 9px 0 3px;vertical-align:0}
.legend i.sw-lk,.legend i.sw-lkc{height:0;border-radius:0;vertical-align:4px;border-top:1.5px solid var(--lk)}.legend i.sw-lkc{border-top:3px solid var(--lk-on)}
.legend i.sw-act{height:0;border-top:3px solid var(--c1);border-radius:0;vertical-align:4px}
.legend i.sw-fc{height:0;border-top:2px dashed var(--ink);border-radius:0;vertical-align:4px}
.legend i.sw-plan{height:0;border-top:2px dotted var(--muted);border-radius:0;vertical-align:4px}

/* the critical path, in one row */
.cp{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;border-left:5px solid var(--spark);background:var(--panel2);border-radius:0 9px 9px 0;padding:8px 14px}
.cp .navk{color:var(--ink);margin-right:4px}.cp .ar{color:var(--muted);font-weight:700}
.cp button{font:700 12px/1.6 var(--f-num);cursor:pointer}.cp .note{margin:0}.cp .note[open]{flex-basis:100%;order:9}.cp .when{margin-left:auto;font:600 13px var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink2)}
.bad{color:var(--red);font-weight:700}

/* the Gantt: its own scroll box. The left column, the status column and the date header stay put; bars are placed
   by --start and --len (days) times --ppd (pixels per day), so zoom is one value */
.gantt{position:relative;overflow:auto;max-height:70vh;border:1px solid var(--line2);border-radius:10px;background:var(--panel);--lw:340px;--sw:124px;--tail:236px;--ppd:28}
.g-in{position:relative;isolation:isolate;width:max-content;min-width:100%}
.g-r{display:grid;grid-template-columns:var(--lw) calc(var(--days)*var(--ppd)*1px + var(--tail)) minmax(var(--sw),1fr)}
.g-lab,.g-st{position:sticky;z-index:3;background:var(--panel);min-width:0}
.g-lab{left:0;display:flex;gap:8px;align-items:center;padding:5px 10px 5px 8px;border-right:1px solid var(--line2);border-left:4px solid var(--lane,transparent)}
.g-st{right:0;display:flex;align-items:center;justify-content:center;padding:4px 6px;border-left:1px solid var(--line2)}
.g-tr{position:relative;min-height:34px;min-width:0}
.g-row>summary,.g-grp>summary{display:block}
.g-row>summary .g-r{border-bottom:1px solid var(--line)}
.g-t{font-size:13px;line-height:1.28;font-weight:600;min-width:0;overflow-wrap:anywhere}
.g-row.done .g-t{font-weight:400;color:var(--muted)}.g-row.done .g-l{color:var(--muted)}
.g-grp>summary .g-r{background:var(--th-bg);border-bottom:1px solid var(--line2)}
.g-grp>summary .g-lab,.g-grp>summary .g-st{background:var(--th-bg)}.g-grp>summary .g-lab{font-size:13.5px;padding-top:6px;padding-bottom:6px}
.g-grp>summary .g-lab .muted{font:600 12.5px var(--f-num);margin-left:auto}
.g-head{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:2px solid var(--line2)}
.g-head .g-lab,.g-head .g-st{background:var(--th-bg);font:700 11.5px/1.4 var(--f-num);letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);align-items:flex-end;padding-bottom:6px}
.g-axis{overflow:clip}
.g-mo,.g-wk,.g-dy,.g-nr{position:relative;height:20px}.g-dy{height:17px}.g-gt{position:relative;height:calc(19px + var(--gl,1)*15px)}
.g-mo span,.g-wk span,.g-dy span{position:absolute;top:0;bottom:0;left:calc(var(--start)*var(--ppd)*1px);width:calc(var(--len,1)*var(--ppd)*1px);overflow:hidden;white-space:nowrap;font:600 11.5px/20px var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink2)}
.g-mo span{overflow:visible;border-left:1px solid var(--line2)}.g-mo b{position:sticky;left:calc(var(--lw) + 7px);display:inline-block;margin-left:6px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--ink)}
.g-wk{background:var(--panel2)}.g-wk span{text-align:center;border-left:1px solid var(--line2)}
.g-dy span{text-align:center;font-size:10.5px;line-height:17px;color:var(--muted)}.g-dy span.we{background:var(--panel2)}
.gantt:not(.dd) .g-dy{display:none}
.g-gate{position:absolute;top:5px;left:calc(var(--at)*var(--ppd)*1px)}
.g-gate i{position:absolute;left:-5px;top:0;width:10px;height:10px;transform:rotate(45deg);background:var(--spark);box-shadow:inset 0 0 0 1px var(--ink)}
.g-gate.ok i{background:var(--green);box-shadow:none}
.g-gate b{position:absolute;top:calc(13px + var(--row,0)*15px);left:var(--dx,0px);transform:translateX(-50%);white-space:nowrap;font:600 11.5px/1.3 var(--f-num);font-variant-numeric:tabular-nums}
.g-now{position:absolute;top:1px;left:calc(var(--at)*var(--ppd)*1px);transform:translateX(-50%);background:var(--ink);color:var(--panel);font:700 11.5px/1.55 var(--f-num);padding:0 7px;border-radius:4px;white-space:nowrap}
.g-bg{position:absolute;z-index:-1;top:0;bottom:0;left:var(--lw);width:calc(var(--days)*var(--ppd)*1px)}
.g-bg .we{position:absolute;top:0;bottom:0;left:calc(var(--start)*var(--ppd)*1px);width:calc(var(--len)*var(--ppd)*1px);background:var(--panel2)}
.g-bg .gl{position:absolute;top:0;bottom:0;left:calc(var(--at)*var(--ppd)*1px);border-left:1px dashed var(--line2)}
.g-today{position:absolute;top:0;bottom:0;left:calc(var(--lw) + var(--at)*var(--ppd)*1px);width:2px;margin-left:-1px;background:var(--ink);z-index:2;pointer-events:none}
.mk{position:absolute;top:50%;z-index:1}
.g-b{left:calc((var(--start) + var(--len))*var(--ppd)*1px - max(var(--len)*var(--ppd)*1px,10px));width:max(calc(var(--len)*var(--ppd)*1px),10px);height:14px;margin-top:-7px;border-radius:4px;background:var(--c1)}
.g-b.soon{background:repeating-linear-gradient(135deg,var(--c1) 0 2px,transparent 2px 6px);box-shadow:inset 0 0 0 1px var(--c1)}
.g-b.crit{background:var(--spark);box-shadow:inset 0 0 0 1.5px var(--ink)}
.g-b.done{background:var(--line2);box-shadow:none;opacity:.75}.g-b.done.crit{box-shadow:inset 0 0 0 2px var(--spark)}
.g-slip{left:calc(var(--start)*var(--ppd)*1px);width:calc(var(--len)*var(--ppd)*1px);height:14px;margin-top:-7px;border:1.5px dashed var(--red);border-radius:3px}
.g-dm{left:calc(var(--start)*var(--ppd)*1px - 6px);width:12px;height:12px;margin-top:-6px;transform:rotate(45deg);background:var(--panel);box-shadow:inset 0 0 0 1.5px var(--ink)}
.g-dm.crit{background:var(--spark)}.g-dm.done{background:var(--line2);box-shadow:none;opacity:.75}.g-dm.done.crit{box-shadow:inset 0 0 0 2px var(--spark)}
.g-rule{left:calc(var(--start)*var(--ppd)*1px);width:calc(var(--len)*var(--ppd)*1px);height:2px;margin-top:-1px;background:var(--faint)}
.g-dot{left:calc(var(--start)*var(--ppd)*1px - 4px);width:8px;height:8px;margin-top:-4px;border-radius:50%;background:var(--ink)}.g-dot.done{background:var(--line2)}
.g-nob{left:calc(var(--start)*var(--ppd)*1px);width:1px;height:14px;margin-top:-7px}
.g-l{position:absolute;top:50%;transform:translateY(-50%);left:calc(var(--at)*var(--ppd)*1px + 12px);z-index:1;white-space:nowrap;font:600 12px var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink2);text-shadow:0 0 3px var(--panel),0 0 3px var(--panel),0 0 3px var(--panel)}
.g-l em{color:var(--amber)}
.g-fold{position:sticky;left:0;width:var(--vw,100%);max-width:var(--vw,100%);border-bottom:1px solid var(--line);z-index:3}.g-fold .fold{border-top:0;padding-left:16px}
.g-links{position:absolute;left:0;top:0;z-index:2;pointer-events:none;overflow:visible}
.lk{transition:opacity .12s ease-out}
.lk .ln{fill:none;stroke:var(--lk);stroke-width:1.3;marker-end:url(#ah)}
.lk.cp .ln{stroke:var(--lk-on);stroke-width:2.4;marker-end:url(#ah-on)}
.lk.on .ln{stroke:var(--lk-on);stroke-width:2.8;marker-end:url(#ah-on)}
.lk.off{opacity:.25}
.lk .hit{fill:none;stroke:transparent;stroke-width:12;pointer-events:stroke;cursor:pointer}
#ah path{fill:var(--lk)}#ah-on path{fill:var(--lk-on)}
.g-row.cur .g-lab,.g-row.cur .g-st{background:color-mix(in srgb,var(--spark) 26%,var(--panel))}.g-row.cur .g-tr{background:color-mix(in srgb,var(--spark) 22%,transparent)}
.g-row.rel .g-lab,.g-row.rel .g-st{background:color-mix(in srgb,var(--spark) 11%,var(--panel))}.g-row.rel .g-tr{background:color-mix(in srgb,var(--spark) 9%,transparent)}
.gantt.pin .g-row:not(.cur):not(.rel) :is(.mk,.g-l,.g-t,.chip){opacity:.35}
.g-row>summary:hover .g-lab,.g-row>summary:hover .g-st{background:color-mix(in srgb,var(--spark) 14%,var(--panel))}

footer{max-width:1520px;margin:0 auto;padding:14px 24px 40px;color:var(--muted);font-size:13px;border-top:1px solid var(--line2);display:flex;gap:6px 18px;flex-wrap:wrap}
footer b{color:var(--ink2)}footer .sp{margin-left:auto}

@media (max-width:980px){.pair,.pair.w{grid-template-columns:minmax(0,1fr)}
.kpis{grid-template-columns:1fr 1fr}.kpi.hero{grid-column:span 2}.tabs .in{grid-template-columns:1fr 1fr}.stages{grid-template-columns:1fr 1fr}
.ph .sub{text-align:left}.bar .asof{margin-left:0}.gantt{--lw:230px}}
@media (max-width:700px){.lh{display:none}.row>summary{display:flex;flex-wrap:wrap}.row .cs{justify-content:flex-start}
.fold div{grid-template-columns:minmax(0,1fr);gap:0}.gantt{--lw:150px;--sw:0px;--tail:170px}.g-st{display:none}.g-lab{flex-wrap:wrap;gap:3px 6px}.cp .when{margin-left:0}.count{margin-left:0}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
"""

# Print, and the moment before print (the script adds .printing so the links are drawn on the printed layout).
GANTT_PRINT = """@.gantt{max-height:none!important;overflow:visible!important;--lw:230px;--tail:170px}
@.g-head,@.g-lab,@.g-st,@.g-fold{position:static!important}"""     # "@" = where the .printing prefix goes

PRINT_CSS = """.site,.tabs,.theme,.fbar,.key,.more{display:none!important}
.view{display:block!important;break-before:page}.view:first-child{break-before:auto}
.view::before{content:attr(aria-label);display:block;font:700 20px var(--f-num);margin-bottom:10px}
body{background:var(--panel)}main{padding:12px 0 0;max-width:none}
.band{background:none;color:var(--ink);border-bottom:2px solid var(--ink)}.band .in{padding-top:0}
.logo,.kpi b{color:var(--ink)}.kick,.kpi.hero span{color:var(--ink)}.lede,.kpi span,.kpi i,.bar .asof,.bar .by{color:var(--ink2)}
.kpi{background:none;border-color:var(--line2)}.kpi.hero{border-color:var(--ink)}
.kpi.s-off b{color:var(--red)}.kpi.s-risk b{color:var(--amber)}.kpi.s-on b{color:var(--green)}.kpi.s-unk b{color:var(--muted)}
.panel{box-shadow:none;break-inside:avoid}.panel.tl{break-inside:auto}.row[hidden],.g-row[hidden]{display:block!important}
a{color:inherit;text-decoration:none}*{animation:none!important;transition:none!important}
""" + GANTT_PRINT.replace('@', '')

CSS = (FONTS + ':root{' + LIGHT + '}\n:root[data-theme="dark"]{' + DARK + '}\n'
       + '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){' + DARK + '}}' + BASE_CSS
       + '.printing .view{display:block!important}\n'
       + GANTT_PRINT.replace('@', '.printing ') + '\n'
       + '@page{size:landscape;margin:11mm}\n'
       + '@media print{:root,:root[data-theme],:root:not([data-theme="light"]){' + LIGHT + '}\n' + PRINT_CSS + '}\n')

# Runs in <head>, before the first paint: marks the page as scripted and applies the saved theme (default: Day).
HEAD_JS = ("(function(){var r=document.documentElement,m=null;r.className='js';try{m=localStorage.getItem('aisdlc.theme');}catch(e){}"
           "if(m==='auto')r.removeAttribute('data-theme');else r.setAttribute('data-theme',m==='dark'?'dark':'light');})();")

JS = """(function(){
var root=document.documentElement,KEY='aisdlc.theme',each=function(l,f){Array.prototype.forEach.call(l,f);};
/* Theme: Auto follows the system, Day and Night are fixed. The choice is kept on this device, shared with the site. */
function setTheme(m,save){if(m!=='auto'&&m!=='dark')m='light';
if(m==='auto')root.removeAttribute('data-theme');else root.setAttribute('data-theme',m);
each(document.querySelectorAll('.theme button'),function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-t')===m));});
if(save){try{localStorage.setItem(KEY,m);}catch(e){}}}
var saved=null;try{saved=localStorage.getItem(KEY);}catch(e){}
setTheme(saved||'light',false);
document.addEventListener('click',function(e){var b=e.target.closest('.theme button');if(b)setTheme(b.getAttribute('data-t'),true);});
/* Views: each has a URL hash, one history entry per switch, and Back returns to the view and the scroll it left. */
var ids=__IDS__,nav=document.querySelector('.tabs'),main=document.querySelector('main'),
tabs=Array.prototype.slice.call(nav.querySelectorAll('[role=tab]')),backY=null,focusNext=false;
function cur(){var h=location.hash.slice(1);return ids.indexOf(h)>=0?h:ids[0];}
function show(id){tabs.forEach(function(a){var on=a.getAttribute('data-tab')===id;a.setAttribute('aria-selected',String(on));
a.tabIndex=on?0:-1;if(on&&focusNext)a.focus();});focusNext=false;
ids.forEach(function(v){document.getElementById('v-'+v).classList.toggle('on',v===id);});}
function go(id,focus){focusNext=!!focus;if(id===cur()){show(id);return;}
try{history.replaceState({y:window.pageYOffset},'');}catch(e){}
location.hash=id;show(id);}
window.addEventListener('popstate',function(e){backY=e.state&&typeof e.state.y==='number'?e.state.y:null;});
window.addEventListener('hashchange',function(){show(cur());var top=main.offsetTop-nav.offsetHeight;
if(backY!==null)window.scrollTo(0,backY);else if(window.pageYOffset>top)window.scrollTo(0,top);backY=null;});
nav.addEventListener('click',function(e){var a=e.target.closest('[role=tab]');
if(!a||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button)return;e.preventDefault();go(a.getAttribute('data-tab'));});
document.addEventListener('keydown',function(e){if(e.metaKey||e.ctrlKey||e.altKey)return;var t=e.target;
if(t&&/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))return;
var k=parseInt(e.key,10);if(k>=1&&k<=ids.length){go(ids[k-1]);return;}
if(!t||!t.getAttribute||t.getAttribute('role')!=='tab')return;
var i=ids.indexOf(cur()),n=ids.length,j=e.key==='ArrowRight'?(i+1)%n:e.key==='ArrowLeft'?(i+n-1)%n:e.key==='Home'?0:e.key==='End'?n-1:-1;
if(j>=0){e.preventDefault();go(ids[j],true);}else if(e.key===' '){e.preventDefault();go(t.getAttribute('data-tab'),true);}});
show(cur());
/* Lists: one function per list. It applies the search box, the Open / Critical switch and the row cap together, and
   the count reads "showing N of M" at rest and "filtered: N of M" when narrowed. A filter lifts the cap. */
var OWN='',APPLY=[];
function wire(box,rows,after){var bar=box.id?document.querySelector('.fbar[data-for="'+box.id+'"]'):null,cap=+box.getAttribute('data-cap')||0,
more=box.querySelector('.more'),inp=bar&&bar.querySelector('input'),count=bar&&bar.querySelector('.count'),
segs=bar?bar.querySelectorAll('.seg.f button'):[],none=box.id?document.getElementById(box.id+'-none'):null,seg='',all=false;
function apply(){var q=inp?inp.value.trim().toLowerCase():'',f=!!(q||seg||OWN),n=0,m=0;
rows.forEach(function(r){var ok=(!seg||(' '+(r.getAttribute('data-seg')||'')+' ').indexOf(' '+seg+' ')>=0)&&(!q||(r.getAttribute('data-s')||'').indexOf(q)>=0)&&(!OWN||!r.hasAttribute('data-ws')||r.getAttribute('data-ws')===OWN);
if(ok)m++;var on=ok&&(f||all||!cap||m<=cap);r.hidden=!on;if(on)n++;});
if(count){count.textContent=(f?'filtered: ':'showing ')+n+' of '+rows.length;count.classList.toggle('on',f);}
if(more){more.hidden=f||rows.length<=cap;more.textContent=all?'show first '+cap:'show all '+rows.length;more.setAttribute('aria-expanded',String(all));}
if(none)none.hidden=n>0;each(segs,function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-seg')===seg));});
if(after)after();}
if(inp)inp.addEventListener('input',apply);
each(segs,function(b){b.addEventListener('click',function(){var s=b.getAttribute('data-seg');seg=s===seg?'':s;apply();});});
if(bar&&bar.querySelector('.reset'))bar.querySelector('.reset').addEventListener('click',function(){if(inp)inp.value='';seg='';apply();});
if(more)more.addEventListener('click',function(){all=!all;apply();});
APPLY.push(apply);apply();}
each(document.querySelectorAll('.list'),function(box){wire(box,Array.prototype.filter.call(box.children,function(c){return c.classList.contains('row');}));});
/* The Gantt. Zoom sets one value (--ppd, pixels per day) and keeps the middle of the view in place. The dependency
   links are one SVG layer as large as the scrolled content: a curve from the end of each predecessor's bar to the
   start of this bar, drawn again after a zoom, a collapse, a filter or a resize. Hover or focus a row to light its
   links; click a row (or Enter) to pin it and open its fold; Esc or a second click releases it. */
var G=document.getElementById('gantt');
if(G){(function(){
var inn=G.querySelector('.g-in'),svg=G.querySelector('.g-links'),NS='http://www.w3.org/2000/svg',
rows=Array.prototype.slice.call(G.querySelectorAll('.g-row')),byId={},cp={},links=[],pinned=null,pinL=null,hov=null,zoom='fit',raf=0,lastW=0,
days=+G.getAttribute('data-days'),now=+G.getAttribute('data-now'),Z={weeks:+G.getAttribute('data-weeks'),days:+G.getAttribute('data-dd')},
zb=document.querySelectorAll('[data-zoom]');
rows.forEach(function(r){byId[r.getAttribute('data-id')]=r;});
(G.getAttribute('data-cp')||'').split(' ').forEach(function(k){if(k)cp[k]=1;});
function num(v){return parseFloat(getComputedStyle(G).getPropertyValue(v))||0;}
function view(){return G.clientWidth-num('--lw')-num('--sw');}
function shown(r){var g=r.parentNode;return !r.hidden&&!(g.nodeName==='DETAILS'&&!g.open);}
function ends(r,o){var m=r.querySelectorAll('.mk'),t=r.querySelector('.g-tr').getBoundingClientRect(),l=1e9,x=-1e9,i,b;
for(i=0;i<m.length;i++){b=m[i].getBoundingClientRect();if(b.left<l)l=b.left;if(b.right>x)x=b.right;}
return m.length?{l:l-o.left,r:x-o.left,y:t.top+t.height/2-o.top}:null;}
function el(n,a,p){var e=document.createElementNS(NS,n),k;for(k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e;}
function draw(){raf=0;if(!G.clientWidth)return;var o=inn.getBoundingClientRect(),w=inn.offsetWidth,h=inn.offsetHeight;
svg.setAttribute('width',w);svg.setAttribute('height',h);svg.setAttribute('viewBox','0 0 '+w+' '+h);
while(svg.lastChild&&svg.lastChild.nodeName!=='defs')svg.removeChild(svg.lastChild);links=[];
rows.forEach(function(r){if(!shown(r))return;var b=r.getAttribute('data-id'),e2=ends(r,o);if(!e2)return;
(r.getAttribute('data-pre')||'').split(' ').forEach(function(a,k){var p=byId[a];if(!a||!p||!shown(p))return;var e1=ends(p,o);if(!e1)return;
var x1=e1.r+1,y1=e1.y,x2=e2.l-2,y2=e2.y,dx=Math.max(30,Math.min(110,Math.abs(x2-x1)*.5))+(k%4)*8,
d='M'+x1.toFixed(1)+' '+y1.toFixed(1)+' C'+(x1+dx).toFixed(1)+' '+y1.toFixed(1)+' '+(x2-dx).toFixed(1)+' '+y2.toFixed(1)+' '+x2.toFixed(1)+' '+y2.toFixed(1),
g=el('g',{'class':'lk'+(cp[a+'>'+b]?' cp':''),'data-a':a,'data-b':b},svg);
el('path',{'class':'ln',d:d},g);el('path',{'class':'hit',d:d},g);links.push({a:a,b:b,g:g});});});
paint();}
function sched(){if(!raf)raf=requestAnimationFrame(draw);}
/* What is lit: a pinned curve first, and it stays lit while the pointer moves and the page scrolls, so its two ends
   can be followed; else the row or the curve under the pointer (or the focused row); else the pinned row. A click on
   a curve pins it (a click on it again, on another curve, or Esc changes that); a click on a row's label or bar pins
   the row and opens its fold. */
function paint(){var a=pinL||hov||(pinned?{row:pinned}:null),rel={},top=[];
links.forEach(function(L){var on=!!a&&(a.row?(L.a===a.row||L.b===a.row):(L.a===a.a&&L.b===a.b));
L.g.classList.toggle('on',on);L.g.classList.toggle('off',!!a&&!on);if(on){rel[L.a]=1;rel[L.b]=1;top.push(L.g);}});
if(a&&a.row)top.forEach(function(g){svg.appendChild(g);});
rows.forEach(function(r){var id=r.getAttribute('data-id'),c=!!a&&a.row===id;r.classList.toggle('cur',c);r.classList.toggle('rel',!!rel[id]&&!c);});
G.classList.toggle('hl',!!a);G.classList.toggle('pin',!!pinL||(!!pinned&&!hov));}
function setHov(h){if((!h&&!hov)||(h&&hov&&h.row===hov.row&&h.a===hov.a&&h.b===hov.b))return;hov=h;paint();}
G.addEventListener('mouseover',function(e){var t=e.target,l=t.closest?t.closest('.lk'):null,r=!l&&t.closest?t.closest('.g-row'):null;
setHov(l?{a:l.getAttribute('data-a'),b:l.getAttribute('data-b')}:r?{row:r.getAttribute('data-id')}:null);});
G.addEventListener('mouseleave',function(){setHov(null);});
G.addEventListener('focusin',function(e){var r=e.target.closest?e.target.closest('.g-row'):null;if(r)setHov({row:r.getAttribute('data-id')});});
G.addEventListener('focusout',function(){setHov(null);});
svg.addEventListener('click',function(e){var l=e.target.closest?e.target.closest('.lk'):null,s,i,r;
if(l){var a=l.getAttribute('data-a'),b=l.getAttribute('data-b');pinL=pinL&&pinL.a===a&&pinL.b===b?null:{a:a,b:b};paint();return;}
s=document.elementsFromPoint(e.clientX,e.clientY);
for(i=0;i<s.length;i++){r=s[i].closest?s[i].closest('.g-row'):null;if(r){r.firstElementChild.click();break;}}});
G.addEventListener('toggle',function(e){var r=e.target;if(!r.classList||!r.classList.contains('g-row')){sched();return;}
var id=r.getAttribute('data-id');r.firstElementChild.setAttribute('aria-pressed',String(r.open));
if(r.open){rows.forEach(function(x){if(x!==r&&x.open)x.open=false;});pinned=id;}else if(pinned===id)pinned=null;
paint();sched();},true);
document.addEventListener('keydown',function(e){if(e.key!=='Escape')return;if(pinL){pinL=null;paint();}if(pinned&&byId[pinned])byId[pinned].open=false;});
document.addEventListener('click',function(e){var b=e.target.closest('[data-pin]'),r=b&&byId[b.getAttribute('data-pin')];if(!r)return;
if(r.parentNode.nodeName==='DETAILS')r.parentNode.open=true;r.hidden=false;r.open=true;
r.scrollIntoView({block:'center',inline:'nearest'});r.firstElementChild.focus({preventScroll:true});});
function gates(){var free=[],max=0;each(G.querySelectorAll('.g-gate'),function(g){var b=g.querySelector('b'),w=b.offsetWidth,x=g.offsetLeft,
dx=Math.max(0,w/2+4-x),l=x+dx-w/2,i=0;while(free[i]!==undefined&&free[i]+10>l)i++;free[i]=l+w;
g.style.setProperty('--row',i);g.style.setProperty('--dx',dx+'px');if(i>max)max=i;});G.style.setProperty('--gl',max+1);}
function setZoom(z,keep){var v=view(),old=num('--ppd')||1,c=(G.scrollLeft+v/2)/old,p=z==='fit'?Math.max(5,(v-num('--tail'))/days):Z[z];
zoom=z;G.style.setProperty('--ppd',p.toFixed(3));G.classList.toggle('dd',p>=20);
each(zb,function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-zoom')===z));});
if(keep)G.scrollLeft=Math.max(0,c*p-v/2);gates();sched();}
each(zb,function(b){b.addEventListener('click',function(){setZoom(b.getAttribute('data-zoom'),true);});});
var tb=document.querySelector('[data-today]');
if(tb)tb.addEventListener('click',function(){G.scrollLeft=Math.max(0,now*num('--ppd')-view()/2);});
function fit(){if(!G.clientWidth)return;G.style.setProperty('--vw',G.clientWidth+'px');
if(G.clientWidth!==lastW){lastW=G.clientWidth;if(zoom==='fit')setZoom('fit',false);else gates();}sched();}
if(window.ResizeObserver){new ResizeObserver(fit).observe(G);new ResizeObserver(sched).observe(inn);}
else{window.addEventListener('resize',fit);window.addEventListener('hashchange',fit);}
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){gates();sched();});
wire(G,rows,sched);fit();
/* Print: the chart is shown whole, at a width that fits a landscape page, and the links are drawn for that layout. */
var keepP=null;
window.addEventListener('beforeprint',function(){keepP=G.style.getPropertyValue('--ppd');root.classList.add('printing');
G.style.setProperty('--ppd',Math.max(3,(960-num('--lw')-num('--sw')-num('--tail'))/days).toFixed(3));gates();draw();});
window.addEventListener('afterprint',function(){root.classList.remove('printing');if(keepP!==null)G.style.setProperty('--ppd',keepP);gates();sched();});
})();}
/* Owner: one workstream at a time across every list that has rows. A confirm group or a timeline lane with nothing
   left is hidden; Everyone brings all back. The pick leaves the select, so the keys 1 to 5 keep switching views. */
var OS=document.getElementById('ownf');
if(OS){var own=function(v){OWN=v;APPLY.forEach(function(f){f();});
each(document.querySelectorAll('.grp,.g-grp'),function(g){var k=0;each(g.querySelectorAll('.row,.g-row'),function(x){if(!x.hidden)k++;});g.hidden=!!OWN&&k===0;});};
OS.addEventListener('change',function(){own(OS.value);OS.blur();});
if(OS.value)own(OS.value);}
})();""".replace('__IDS__', json.dumps(VIEW_IDS))


def row(cells, fold_html='', attrs='', cls=''):
    """One row: a single line of cells that opens in place to its fold."""
    return (f'<details class="row{" " + cls if cls else ""}"{" " + attrs if attrs else ""}><summary>{cells}</summary>'
            f'{fold_html}</details>')


def rows_list(rows, kind, empty, head=None, cap=MAX_ROWS, lid=None):
    """A list of rows with an optional header line. It shows `cap` rows; a "show all N" control opens the rest
    (the script hides them; with no script every row shows)."""
    if not rows:
        return f'<p class="muted">{E(empty)}</p>'
    lh = f'<div class="lh k-{kind}">' + ''.join(f'<span class="w">{E(h)}</span>' for h in head) + '</div>' if head else ''
    more = f'<button type="button" class="more" hidden>show all {len(rows)}</button>' if len(rows) > cap else ''
    ident = f' id="{lid}"' if lid else ''
    return f'<div class="list k-{kind}"{ident} data-cap="{cap}">{lh}{"".join(rows)}{more}</div>'


def panel(title, sub, body, cls=''):
    """One panel: its title on the left; on the right a few words on how to read it (HTML)."""
    return (f'<div class="panel{" " + cls if cls else ""}"><div class="ph"><h2>{E(title)}</h2>'
            f'<span class="sub">{sub}</span></div>{body}</div>')


def note(summary, body):
    """A small fold under a panel: the long form of what the panel says in one line."""
    return f'<details class="note"><summary>{E(summary)}</summary>{body}</details>'


def status_class(s):
    return {'Off track': 's-off', 'At risk': 's-risk', 'On track': 's-on'}.get(s, 's-unk')


def who_short(who):
    """Who owes an answer, as a group heading: the text before " (", first letter upper case."""
    w = str(who or '').split(' (')[0].strip() or 'Nobody named'
    return w[0].upper() + w[1:]


def ws_of(n):
    """The workstream a row belongs to, for the Owner filter: a milestone's own workstream, a dependency's owing side."""
    return str((n.get('workstream') if n['kind'] == 'MS' else n.get('from')) or '')


def ws_for_who(ws, who):
    """The workstream that answers for a confirm line's "who", for the Owner filter: the workstream whose owner role is
    that text, or whose optional `people` list names it, or whose name holds its last word ("The panel" -> "Interview
    panel"). '' when none does: the row then shows only under Everyone."""
    w = who_short(who).lower()
    for wid, x in ws.items():
        if w == str(x.get('owner') or '').lower() or w in [str(p).lower() for p in (x.get('people') or [])]:
            return wid
    last = w.split()[-1] if w.split() else ''
    for wid, x in ws.items():
        if last and last in str(x.get('name') or '').lower().split():
            return wid
    return ''


def cut(text, limit):
    """Text cut at a word to `limit` characters; "…" marks a cut."""
    t = ' '.join(str(text or '').split())
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(' ', 1)[0].rstrip('.,;:(') + '…'


def render(plan, text, plan_rel, res, today, gates, confirms, metrics, prev, read_log, not_read, check_f, impacts,
           records_read=True, trace=None, site_docs=None):
    _ASOF['year'] = today.year
    ws, ms, deps, crs = P.index(plan)
    nodes, succs = res['nodes'], res['succs']
    st = P.program_status(res)                      # the one status; every view below shows this and nothing else
    status, why = st['status'], st['why']
    ptg = P.path_to_green(res, plan)
    att = P.attention(plan, res, today)
    blk = P.blocked(plan, res, today)
    oc = outcomes(plan, res, gates, today, records_read)
    bd = burndown_series(oc, today)
    gl = res['go_live']
    snap = snapshot(plan, text, res, status, gates, confirms, att)
    changes = diff(prev, snap)
    label = plan.get('label')
    gate_ms = {g: next((n for n in sorted(nodes.values(), key=lambda n: n['id'])
                        if n['kind'] == 'MS' and n.get('gate') == g), None) for g in P.GATES}
    gdone = {g: gate_done(g, gate_ms[g], gates, records_read) for g in P.GATES}
    gpass = sum(1 for g in P.GATES if gdone[g])
    cpath = res['critical_path']
    crit = set(res['critical'])
    cfl = nodes[gl['id']]['float'] if gl['id'] in nodes else None
    cnt = check_f.counts()
    app = str(plan.get('app') or plan.get('product') or '')
    lanes = lane_of(ws)
    plan_code = f'<code>{E(plan_rel)}</code>'
    horizon = today + dt.timedelta(days=P.ATTENTION_DAYS)
    site_docs = site_docs or set()
    nfold = lambda n, extra=(): node_fold(n, ws, nodes, succs, extra)  # noqa: E731
    state = lambda n: chip(state_of(n, today, horizon)[1], state_of(n, today, horizon)[0])  # noqa: E731

    # The KPI strip (in the band, above every view): one hero tile, the status. Each comparison line: 8 words or fewer.
    shift = gl['shift_days']
    shift_s = '' if shift is None else ('on target' if shift == 0 else days_s(shift))
    if not gl.get('in_plan'):
        go_kpi = ('Go-live', 'not in the plan', 'the plan names no go-live milestone')
    elif gl.get('done'):
        go_kpi = ('Go-live', f'done {D(gl["done"])}', f'target {D(gl["target"])}' if gl['target'] else 'no target date')
    elif not gl['target']:                           # an uncommitted date is never drawn as a date
        late = ' (overdue)' if gl.get('confirm_by') and P.as_date(gl['confirm_by']) < today else ''
        owes = (f'{E(gl["confirm_who"])} owes it by {D(gl["confirm_by"])}{late}' if gl.get('confirm_who')
                else f'owner: {E(gl["owner"])}')
        go_kpi = ('Go-live', 'no committed date', owes)
    elif gl['uncertain']:
        go_kpi = ('Go-live forecast', f'{D(gl["forecast"])} or later',
                  f'target {D(gl["target"])} · {"at least " + shift_s if shift and shift > 0 else shift_s}')
    else:
        go_kpi = ('Go-live forecast', D(gl['forecast']), f'target {D(gl["target"])} · {shift_s}')
    more = len(res['critical_branches']) + res.get('critical_branches_more', 0)
    path_sub = (f'float {days_s(cfl)}' if cfl is not None else 'float unknown') + \
        (f' · {more} more critical chain{"s" if more != 1 else ""}' if more else '')
    path_label = 'Driving chain' if res.get('float_basis') == 'earliest' else 'Critical path'
    if records_read:
        gate_sub = 'read from gate records' if gates else 'no gate records found'
    else:
        gate_sub = 'from plan dates; gate records not read'
    kpis = [('Status', E(status), E(st['short']), f'hero {status_class(status)}'),
            go_kpi + ('',),
            (path_label, f'{len(cpath)} items', path_sub, ''),
            ('Outcomes done', f'{bd["done"]} of {bd["total"]}', 'stories accepted + plan gates passed', ''),
            ('Gates passed', f'{gpass} of {len(P.GATES)}', gate_sub, ''),
            ('Plan check', f'Fix {cnt["Fix"]}', f'Check {cnt["Check"]} · plan rules', '')]

    def tile(k, v, s, cls):
        words = html.unescape(re.sub(r'<[^>]+>', '', v))
        long = ' long' if not cls and len(words) > 10 else ''    # a value in words, not one number: smaller, may wrap
        return f'<div class="kpi{" " + cls if cls else ""}{long}"><span>{E(k)}</span><b>{v}</b><i>{s}</i></div>'
    kpi_html = ''.join(tile(*k) for k in kpis)

    # ── Exec ──
    def ptg_row(nid, sentence, extra=()):
        n = nodes.get(nid)
        return row(f'{idc(nid)}<span class="t">{H(sentence)}</span>', nfold(n, extra) if n else '')
    ptg_rows = [ptg_row(p['id'], p['text']) for p in ptg]
    if shift is not None and shift > 0 and not gl.get('done'):
        later = ' or later' if gl['uncertain'] else ''
        ptg_rows.append(ptg_row(gl['id'], f'Or accept go-live on {gl["forecast"]}{later}, {P.days(shift)} late. The owner decides.'))
    if ptg_rows:
        ptg_empty = ''
    elif status == 'Unknown':
        ptg_empty = f'No path to compute: {why}.'
    elif gl.get('done'):
        ptg_empty = f'Nothing to recover: go-live was done on {dtxt(gl["done"])}.'
    else:
        ptg_empty = 'Nothing to recover: go-live meets its target.'

    def impact_chip(c):
        s = c['go_live_shift_days']
        if s is None:
            return chip('not scored', 'warn')
        if s == 0:
            return chip('no change to go-live', 'ok')
        return chip(('at least ' if c.get('floor_note') and s > 0 else '') + f'{days_s(s)} to go-live', 'warn' if s > 0 else 'ok')

    def cr_fold(c):
        moved = ', '.join(f'{m["id"]} {days_s(m["days"])}' if not m['new'] else f'{m["id"]} new' for m in c['milestones_moved'])
        return fold([('Change', H(c['title'])), ('Status', E(c['status'])),
                     ('Raised', f'{E(c["raised_by"])} · {D(c["raised"])}'),
                     ('Go-live', H(CI.shift_words(c))), ('Moves', E(moved or 'nothing moves'))])
    cr_state = {'proposed': 'proposed', 'approved': 'ok', 'applied': 'ok'}
    decisions = []
    for c in impacts:
        if c.get('status') in ('proposed', 'approved'):
            decisions.append(row(f'{idc(c["cr"])}{nm(c["title"])}<span class="cs">{impact_chip(c)}</span>', cr_fold(c)))
    for sl in P.slips(plan):
        if sl['id'] in crit:
            d = nodes[sl['id']]
            owner = (ws.get(d['from']) or {}).get('owner')
            accept = f'accept go-live {gl["forecast"]}' if gl['forecast'] else 'accept a later go-live'
            slips_c = chip('slips ' + P.days(sl['slip_days']), 'gap') + chip('critical', 'crit')
            decisions.append(row(f'{idc(sl["id"])}{nm(d["title"])}<span class="cs">{slips_c}</span>',
                                 nfold(d, [('Decision', H(f'Ask {owner} to pull it in, or {accept}.'))])))
    plan_confirms = []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        if n['kind'] == 'MS':
            raw = n.get('open') if not n['done'] else None
        else:
            raw = n.get('promise_raw') if not n.get('promise') and n['status'] != 'resolved' else None
        cp = P.confirm_parts(raw) if isinstance(raw, str) else None
        if cp:
            plan_confirms.append({'id': n['id'], 'who': cp[0], 'date': cp[1], 'text': raw, 'title': n['title']})
    plan_confirms.sort(key=lambda pc: (pc['date'] or dt.date.max, pc['id']))
    for pc in plan_confirms:
        if pc['date'] and pc['date'] <= horizon:
            over = pc['date'] < today
            decisions.append(row(f'{idc(pc["id"])}{nm(pc["title"])}<span class="cs">'
                                 + chip('answer overdue' if over else f'answer due {D(pc["date"])}', 'gap' if over else 'warn') + '</span>',
                                 nfold(nodes[pc['id']], [('Owes the answer', f'{E(pc["who"])}, by {D(pc["date"])}')])))
    stage_html = ''
    for g in P.GATES:
        rec = gates.get(g)
        pm = gate_ms[g]
        if gdone[g] and records_read:
            st_s, cls = f'passed {D(rec["date"])}', ' passed'
        elif gdone[g]:
            st_s, cls = f'done {D(gdone[g])}', ' passed'
        elif rec:
            st_s, cls = 'not passed', ''
        elif pm:
            st_s, cls = (f'planned {D(pm["pd"])}' if pm['pd'] else 'date open'), ''
        else:
            st_s, cls = 'no record', ''
        stage = P.STAGE_OF_GATE[g].split(' ', 1)[1]
        stage_html += f'<div class="stage{cls}"><b>{g}</b>{E(stage)}<span class="st">{st_s}</span></div>'
    met = metrics_line(metrics, plan.get('app') or plan.get('product'), bool(label)) if records_read else \
        'Lifecycle records not read (--no-records).'
    met = f'{met.rstrip(".")}. {trace_line(trace)}'
    nums = (metrics_short(metrics) if records_read else None)
    nums = f'{nums} · {trace_short(trace)}' if nums else None
    n_st, n_g = (sum(1 for o in oc if o['id'].startswith(p)) for p in ('ST-', 'G'))
    burn_legend = ('<div class="legend"><span><i class="sw-act"></i>actual</span><span><i class="sw-fc"></i>forecast</span>'
                   '<span><i class="sw-plan"></i>planned</span></div>')
    life = f'<div class="stages">{stage_html}</div>'
    life += note(nums, f'<p>{H(met)}</p>').replace('class="note"', 'class="note nums"') if nums else f'<p class="nums">{H(met)}</p>'
    exec_html = ('<div class="pair w"><div class="stack">'
                 + panel('Path to green', 'To meet the target',
                         rows_list(ptg_rows, 'ptg', ptg_empty, cap=3), 'lead')
                 + panel('Decisions needed', 'Changes, slips, answers due',
                         rows_list(decisions, 'dec', 'No decision is waiting.'))
                 + '</div><div class="stack">'
                 + panel('Lifecycle progress', 'Green edge = passed' if records_read else 'Green edge = done in the plan', life)
                 + panel('Burndown: outcomes left', f'{n_st} stories + {n_g} gates',
                         burn_legend + burndown_svg(bd, today))
                 + '</div></div>')

    # ── Eng lead ──
    cat = {'overdue': ('gap', 'late'), 'no promise': ('warn', 'no promise'), 'due in 14 days': ('warn', 'due soon')}
    att_rows = []
    for a in att:
        n = nodes[a['id']]
        who = P.short_name(n['owner']) if n['kind'] == 'MS' else P.ws_short(ws, n['from'])
        if a['category'] == 'overdue':
            when = E(f'{P.days(a["late_days"])} late')
        elif a['date']:
            when = f'{"needed" if n["kind"] == "DEP" else "due"} {D(a["date"])}'
        else:
            when = 'no date'
        att_rows.append(row(f'{idc(a["id"])}<span>{chip(cat[a["category"]][1], cat[a["category"]][0])}</span>{nm(n["title"], 46)}'
                            f'<span class="w">{E(who)}</span><span class="w">{when}</span>', nfold(n), f'data-ws="{E(ws_of(n))}"'))
    dep_nodes = sorted((n for n in nodes.values() if n['kind'] == 'DEP'), key=lambda n: (n['pd'] or dt.date.max, n['id']))
    dep_rows = []
    for n in dep_nodes:
        slip = (n['promise'] - n['pd']).days if n['promise'] and n['pd'] and n['promise'] > n['pd'] else 0
        owed, by = P.ws_label(ws, n['owed_to']), P.ws_label(ws, n['from'])
        seg = ' '.join(s for s, on in (('open', n['status'] != 'resolved'), ('crit', n['id'] in crit)) if on)
        search = ' '.join(str(v) for v in (n['id'], n['title'], owed, by, n['pd'] or '', dtxt(n['pd']), n['status'])).lower()
        st_chip = chip(E(n['status'])) + chip(f'+{slip} d', 'gap') if slip and n['status'] not in ('resolved', 'blocked') else state(n)
        chips = st_chip + (chip('critical', 'crit') if n['id'] in crit else '')
        dep_rows.append(row(f'{idc(n["id"])}{nm(n["title"])}<span class="w">{E(P.ws_short(ws, n["from"]))} → {E(P.ws_short(ws, n["owed_to"]))}</span>'
                            f'<span class="w">{D(n["pd"]) or "no date"}</span><span class="cs">{chips}</span>',
                            nfold(n), f'data-seg="{seg}" data-s="{E(search)}" data-ws="{E(ws_of(n))}"', lanes.get(n['from'], '')))
    agenda = []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        evs = []
        if n['kind'] == 'MS' and not n['done'] and n['pd']:
            evs.append((n['pd'], n, 'due'))
        if n['kind'] == 'DEP' and n['status'] != 'resolved':
            if n['pd']:
                evs.append((n['pd'], n, 'needed'))
            if n['promise'] and n['promise'] != n['pd']:
                evs.append((n['promise'], n, 'promised'))
        agenda += [e for e in evs if today <= e[0] <= horizon]
    agenda += [(pc['date'], nodes[pc['id']], 'answer due') for pc in plan_confirms if pc['date'] and today <= pc['date'] <= horizon]
    agenda_rows = [row(f'<span class="w"><b>{D(d)}</b></span>{idc(n["id"])}{nm(n["title"], 46)}<span class="w">{E(k)}</span>', nfold(n),
                       f'data-ws="{E(ws_of(n))}"')
                   for d, n, k in sorted(agenda, key=lambda e: (e[0], e[1]['id'], e[2]))]
    blk_rows = [row(f'{idc(b["id"])}{nm(nodes[b["id"]]["title"])}<span class="w">{H(P.short(nodes[b["by"]]["title"]))}</span>'
                    f'<span class="cs">{chip(E(b["why"]), "gap")}</span>',
                    fold([('Waits', H(b['text']))]), f'data-ws="{E(ws_of(nodes[b["id"]]))}"') for b in blk]
    if dep_nodes:
        deps_body = ('<div class="fbar" data-for="deps"><input type="search" placeholder="Filter dependencies" aria-label="Filter dependencies">'
                     '<div class="seg f" role="group" aria-label="Show"><button type="button" data-seg="open" aria-pressed="false">Open</button>'
                     '<button type="button" data-seg="crit" aria-pressed="false">Critical</button></div>'
                     '<button type="button" class="reset">Reset</button>'
                     f'<span class="count" aria-live="polite">showing {len(dep_nodes)} of {len(dep_nodes)}</span></div>'
                     + rows_list(dep_rows, 'dep', '', ('Id', 'What', 'From → to', 'Needed', 'Status'), lid='deps')
                     + '<p class="muted" id="deps-none" hidden>No dependency matches the filter.</p>')
    else:
        deps_body = '<p class="muted">No dependencies in the plan.</p>'
    eng_html = ('<div class="pair w">'
                + panel('Needs attention', 'Late first, then no promise, then due soon',
                        rows_list(att_rows, 'att', 'Nothing late, unpromised or due in 14 days.', ('Id', 'Status', 'What', 'Owner', 'When')))
                + panel(f'Next {P.ATTENTION_DAYS} days', f'{D(today)} to {D(horizon)}',
                        rows_list(agenda_rows, 'nxt', 'Nothing dated in the next 14 days.', ('Date', 'Id', 'What', 'Event')))
                + '</div>'
                + panel('Dependencies (each once)', 'Sorted by need date · left edge = who owes it', deps_body)
                + panel('Blocked', 'Milestones that wait on a late dependency',
                        rows_list(blk_rows, 'blk', 'Nothing waits on a late or slipping dependency.', ('Id', 'Milestone', 'Waits on', 'Why'))))

    # ── Owner ──
    gate_rows = []
    for g in P.GATES:
        rec = gates.get(g)
        pm = gate_ms[g]
        if pm and pm['pd']:
            plan_s = (f'{E(pm["id"])} planned {D(pm["pd"])}'
                      + (f', forecast {D(pm["fd"])}' if pm.get('fd') and pm['fd'] != pm['pd'] and not pm['done'] else '')
                      + (f', done {D(pm["done"])}' if pm['done'] else ''))
        else:
            plan_s = f'{E(pm["id"])}: {H(pm["open"])}' if pm else 'not in this plan'
        page = f'gate-{g.lower()}.html'
        link = f'<a class="lnk" href="{SITE}/site/docs/{page}">record</a>' if rec and page in site_docs else ''
        pairs = [('Plan', plan_s)]
        if not records_read:
            c = chip(f'done {D(gdone[g])}', 'ok') if gdone[g] else chip('not read', 'soon')
            pairs.append(('Record', 'gate records not read'))
        elif rec and rec['passed']:
            c = chip(f'passed {D(rec["date"])}', 'ok')
            pairs += [('Decision', H(rec['decision'])),
                      ('Last decision', D(rec['last_decided']) if rec['last_decided'] != rec['date'] else '')]
        elif rec:
            c = chip('not passed', 'warn')
            pairs += [('Why', E(rec['why_not'])), ('Decision', H(rec['decision']))]
        else:
            c = chip('no record', 'soon')
        if rec:
            pairs.append(('Record', f'<code>docs/{E(app)}/gates/{g}.md</code>'))
        gate_rows.append(row(f'{idc(g)}<span>{E(P.STAGE_OF_GATE[g].split(" ", 1)[1])}</span><span>{c}</span><span>{link}</span>', fold(pairs)))
    cr_rows = [row(f'{idc(c["cr"])}{nm(c["title"])}<span>{chip(E(c["status"]), cr_state.get(c["status"], ""))}</span>'
                   f'<span class="cs">{impact_chip(c)}</span>', cr_fold(c)) for c in impacts]
    for cid, c in crs.items():
        if c.get('status') not in ('proposed', 'approved'):
            cr_rows.append(row(f'{idc(cid)}{nm(c.get("title"))}<span>{chip(E(c.get("status")), cr_state.get(c.get("status"), ""))}</span><span></span>',
                               fold([('Change', H(c.get('title'))), ('Raised', f'{E(c.get("raised_by"))} · {D(c.get("raised"))}'),
                                     ('Decided', f'{E(c.get("decided_by"))} · {D(c.get("decided"))}' if c.get('decided_by') else '')])))
    conf_all = []                                    # (date, source order, id or file, line, who, row)
    for c in confirms:
        page = re.sub(r'^\d+-', '', c['file'])[:-3] + '.html'
        src = (f'<a class="lnk" href="{SITE}/site/docs/{page}">source</a>' if page in site_docs else '')
        q = cut(c.get('question') or c['text'], QUESTION_LIMIT)
        conf_all.append((c['date'], 0, c['file'], c['line'], c['who'],
                         row(f'<span>{chip(D(c["date"]), "gap" if c["date"] < today else "warn")}</span><span class="t">{H(q)}</span><span>{src}</span>',
                             fold([('Asked', H(c['text'])), ('Who', E(c['who'])),
                                   ('Source', f'<code>docs/{E(app)}/{E(c["file"])}:{c["line"]}</code>')]),
                             f'data-ws="{E(ws_for_who(ws, c["who"]))}"')))
    for pc in plan_confirms:
        over = bool(pc['date'] and pc['date'] < today)
        conf_all.append((pc['date'] or dt.date.max, 1, pc['id'], 0, pc['who'],
                         row(f'<span>{chip(D(pc["date"]), "gap" if over else "warn")}</span><span class="t">{H(P.short(pc["title"], QUESTION_LIMIT))}</span>'
                             f'<span>{idc(pc["id"])}</span>',
                             nfold(nodes[pc['id']], [('Who', E(pc['who'])), ('Source', f'the plan, {plan_code}')]),
                             f'data-ws="{E(ws_of(nodes[pc["id"]]))}"')))
    conf_all.sort(key=lambda c: c[:4])               # oldest date first, so overdue comes first
    groups = {}
    for c in conf_all:
        groups.setdefault(who_short(c[4]), []).append(c)
    conf_html = ''
    for i, (who, items) in enumerate(sorted(groups.items(), key=lambda g: (g[1][0][:4], g[0]))):
        over = sum(1 for c in items if c[0] < today)
        tag = chip(f'{over} overdue', 'gap') if over else chip('next ' + D(items[0][0]), 'warn')
        conf_html += (f'<details class="grp"{" open" if i == 0 else ""}><summary><span>{E(who)}</span><span class="n">{len(items)}</span>{tag}</summary>'
                      + rows_list([c[5] for c in items], 'conf', '') + '</details>')
    n_conf = len(conf_all)
    n_over = sum(1 for c in conf_all if c[0] < today)
    owner_html = ('<div class="pair"><div class="stack">'
                  + panel('Gates', 'The decision on record, gate by gate',
                          rows_list(gate_rows, 'gate', '', ('Gate', 'Stage', 'Decision', '')))
                  + panel('Change requests', 'Impact on go-live, computed',
                          rows_list(cr_rows, 'cr', 'No change requests.', ('Id', 'Change', 'Status', 'Impact')))
                  + '</div>'
                  + panel('Open confirms', f'{n_conf} open · {n_over} overdue · grouped by who owes the answer',
                          conf_html or '<p class="muted">No open confirm items found.</p>', 'confirms')
                  + '</div>')

    # ── Timeline ──
    head = 'Driving chain' if res.get('float_basis') == 'earliest' else 'Critical path'
    chain = '<span class="ar" aria-hidden="true">→</span>'.join(
        f'<button type="button" class="chip crit" data-pin="{E(k)}" title="{E(k)} {E(plain(nodes[k]["title"]))}">{H(P.short(nodes[k]["title"], 32))}</button>'
        for k in cpath) or '<span class="muted">none</span>'
    if not gl.get('in_plan'):
        when = 'no go-live milestone in the plan'
    elif gl.get('done'):
        when = f'done {D(gl["done"])}' + (f' · target {D(gl["target"])}' if gl['target'] else '')
    elif not gl['target']:
        when = 'go-live has no committed date'
    else:
        when = (f'target {D(gl["target"])} · forecast {D(gl["forecast"])}{" or later" if gl["uncertain"] else ""}'
                + (f' · <b class="{"bad" if shift > 0 else ""}">{days_s(shift) if shift else "on target"}</b>' if shift is not None else ''))
    also = ''.join('<li>' + ' → '.join(H(P.short(nodes[k]['title'], 32)) for k in b['chain'])
                   + f' · float {days_s(b["float_days"])}{", tied" if b["tied"] else ""} <span class="muted">({E(" → ".join(b["chain"]))})</span></li>'
                   for b in res['critical_branches'])
    if res.get('critical_branches_more'):
        also += f'<li>+{res["critical_branches_more"]} more</li>'
    marks = {}
    for g in P.GATES:                                # gate diamonds in the chart's header: passed date, else the planned date
        gd = P.as_date(gdone[g]) if gdone[g] else (gate_ms[g]['pd'] if gate_ms[g] else None)
        if gd:
            marks.setdefault((gd, bool(gdone[g])), []).append(g)
    gate_marks = [(k[0], v, k[1]) for k, v in sorted(marks.items())]
    n_items = len(nodes)
    tl_html = panel('Timeline', 'Derived from the plan: no bar is typed',
                    f'<div class="cp"><span class="navk">{head}</span>{chain}<span class="when">{when}</span>'
                    + (note(f'{more} more critical chain{"s" if more != 1 else ""}', f'<ul>{also}</ul>') if also else '') + '</div>'
                    '<div class="legend" style="margin-top:10px"><span><i class="sw-bar"></i>milestone</span><span><i class="sw-crit"></i>critical</span>'
                    '<span><i class="sw-done"></i>done</span><span><i class="sw-soon"></i>not started</span>'
                    '<span><i class="sw-slip"></i>forecast past its date</span><span><i class="sw-need"></i>need date</span>'
                    '<span><i class="sw-lk"></i>waits on</span><span><i class="sw-lkc"></i>critical path</span></div>'
                    '<div class="fbar" data-for="gantt"><input type="search" placeholder="Filter rows" aria-label="Filter timeline rows">'
                    '<div class="seg f" role="group" aria-label="Show"><button type="button" data-seg="open" aria-pressed="false">Open</button>'
                    '<button type="button" data-seg="crit" aria-pressed="false">Critical</button></div>'
                    '<button type="button" class="reset">Reset</button><span class="lbl">Zoom</span>'
                    '<div class="seg" role="group" aria-label="Zoom"><button type="button" data-zoom="fit" aria-pressed="true">Fit</button>'
                    '<button type="button" data-zoom="weeks" aria-pressed="false">Weeks</button>'
                    '<button type="button" data-zoom="days" aria-pressed="false">Days</button></div>'
                    '<div class="seg"><button type="button" data-today>Today</button></div>'
                    f'<span class="count" aria-live="polite">showing {n_items} of {n_items}</span></div>'
                    + gantt_html(plan, res, today, horizon, gate_marks)
                    + '<p class="read"><b>How to read it.</b> A bar runs from its last predecessor\'s date to its own date. '
                    'Hover a row to light its links; click it to pin them. Click a line to keep it lit while you scroll to its two ends. Esc releases.</p>', 'tl')

    # ── Changes and sources ──
    if changes is None:
        ch_sub = 'No earlier build to compare with'
        ch_html = '<p class="muted">First build: no previous snapshot to compare with.</p>'
    else:
        ch_sub = f'Since the build of {D(prev.get("built"))}'
        ch_rows = [row(f'{idc(c[0])}<span class="t">{H(c[1])}</span>',
                       (nfold(nodes[c[0]]) if c[0] in nodes else fold([('Detail', H(c[2]))]) if len(c) > 2 else ''))
                   for c in changes]
        ch_html = rows_list(ch_rows, 'chg', f'Nothing changed since the build of {dtxt(prev.get("built"))}.', ('What', 'Change'))
        if changes:
            ch_html += note('compared with', f'<p>The snapshot built {D(prev.get("built"))}, plan <code>{E(prev.get("plan_sha1"))}</code>.</p>')
    src_row = lambda r: row(f'<span class="t">{H(r[0])}</span><span class="w">{H(r[1])}</span>', fold([('Detail', H(r[2]))]) if r[2] else '')  # noqa: E731
    grade = {'Fix': 'gap', 'Check': 'warn'}
    def said(f):                                     # the finding without its own id in front (the id is the chip)
        m, w = f['message'], str(f['where'])
        if m.startswith(w + ' '):
            m = re.sub(r'^\(.*?\)\s+(?=[a-z])', '', m[len(w) + 1:], count=1)     # and without "(its title)" after the id
        return cut(m[:1].upper() + m[1:], 64)
    fnd = [row(f'<span>{chip(E(f["grade"] + " " + f["rule"]), grade.get(f["grade"], ""))}</span>{idc(f["where"])}'
               f'<span class="t">{H(said(f))}</span>',
               fold([('Finding', H(f['message'])), ('Suggested', H(f['suggested']))])) for f in check_f.items]
    src_html = ('<div class="pair"><div class="stack">'
                + panel('What changed since the last build', ch_sub, ch_html)
                + panel('Plan check', f'Fix {cnt["Fix"]} · Check {cnt["Check"]} · Note {cnt["Note"]} · any Fix fails the check',
                        rows_list(fnd, 'fnd', 'No findings.'))
                + '</div><div class="stack">'
                + panel('Read', 'What this build opened', rows_list([src_row(r) for r in read_log], 'src', 'Nothing read.'))
                + panel('NOT read', 'What this page does not know', rows_list([src_row(r) for r in not_read], 'src', 'Nothing was left out.'))
                + '</div></div>')

    # The page: band (with the KPI strip) → the site's pages → this board's five views → footer
    hot_att = any(a['category'] == 'overdue' for a in att)
    views = [('Exec', 'Status, decisions', exec_html, len(decisions), 'decisions needed', False),
             ('Eng lead', 'Attention, dependencies', eng_html, len(att), 'items need attention', hot_att),
             ('Owner', 'Gates, confirms, changes', owner_html, n_conf, 'open confirms', n_over > 0),
             ('Timeline', 'Gantt, critical path', tl_html, None, '', False),
             ('Changes and sources', 'Diff, read, not read', src_html, len(changes) if changes is not None else None,
              'changes since the last build', False)]
    tab_html = sect_html = ''
    for i, (vid, (name, desc, body, n, n_what, hot)) in enumerate(zip(VIEW_IDS, views), 1):
        badge = f'<span class="n{" hot" if hot else ""}" aria-label="{n} {n_what}">{n}</span>' if n is not None else ''
        tab_html += (f'<a role="tab" id="tab-{vid}" href="#{vid}" data-tab="{vid}" aria-controls="v-{vid}" '
                     f'aria-selected="{"true" if i == 1 else "false"}"><b>{i} · {E(name)}</b><small>{E(desc)}</small>{badge}</a>')
        sect_html += f'<section class="view{" on" if i == 1 else ""}" id="v-{vid}" role="tabpanel" aria-label="{E(name)}">{body}</section>'
    site_html = ''.join(f'<a href="{SITE}/{href}">{E(name)}</a>' if href else f'<a href="index.html" aria-current="page">{E(name)}</a>'
                        for href, name in SITE_PAGES)
    asof = f'As of {today.day} {today:%b} {today.year}'
    # The Owner filter: one pick narrows every list in the Eng lead, Owner and Timeline views to one workstream.
    owner_html_sel = ('<label class="ownf" title="Shows only what one workstream owes, in the Eng lead, Owner and Timeline views">'
                      '<span class="navk">Owner</span><select id="ownf"><option value="">Everyone</option>'
                      + ''.join(f'<option value="{E(wid)}">{E(str(w.get("owner") or wid))} · {E(P.short_name(w.get("name") or wid))}</option>'
                                for wid, w in ws.items()) + '</select></label>')
    lede = (f'{plan.get("product")}. Every number is computed from the plan and its records.' if records_read else
            f'{plan.get("product")}. Computed from the plan alone: gate records not read.')
    title = f'{plan.get("program") or "Program"} dashboard'
    page = f'''<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{E(title)} · AI-SDLC</title><style>{CSS}</style><script>{HEAD_JS}</script></head><body>
<header class="band"><div class="in">
<div class="bar"><a class="logo" href="{SITE}/index.html"><i></i>AI-SDLC</a><span class="rule"></span><span class="kick">AI-SDLC · Program</span>
{f'<span class="label">{E(str(label))}</span>' if label else ''}<span class="asof">{asof}</span><span class="by">{BYLINE}</span>
<div class="theme" role="group" aria-label="Theme"><button type="button" data-t="auto" aria-pressed="false">Auto</button><button type="button" data-t="light" aria-pressed="true">Day</button><button type="button" data-t="dark" aria-pressed="false">Night</button></div></div>
<h1>{E(str(plan.get("program")))}</h1><p class="lede">{E(lede)}</p>
<div class="kpis">{kpi_html}</div>
</div></header>
<nav class="site" aria-label="Site pages"><div class="in"><span class="navk">Site</span>{site_html}{owner_html_sel}<span class="hint">Keys 1 to 5 switch views</span></div></nav>
<nav class="tabs" aria-label="Dashboard views"><div class="in" role="tablist">{tab_html}</div></nav>
<main>{sect_html}
<div class="key"><span class="navk">Chips</span><span class="chip ok">done · on track</span><span class="chip warn">due soon · at risk</span><span class="chip gap">late · gap</span><span class="chip proposed">proposed</span><span class="chip soon">not started</span><span class="chip crit">critical</span><span class="muted">Click a row to open it.</span></div>
</main>
<footer><span><b>{asof}</b></span><span>Source of truth: {plan_code}</span><span>Computed by <code>run-program/tools/build_dashboard.py</code>. It reads no tickets and sends nothing.</span><span>{BYLINE}</span><span class="sp">Independent work, not affiliated with Walmart.</span></footer>
<script>{JS}</script></body></html>'''
    return page, snap


REBUILD_CMD = 'uv run --with pyyaml python3 .claude/skills/run-program/tools/build_dashboard.py program/plan.yaml'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--repo', help='root that holds docs/ and metrics/ (default: the repo root)')
    ap.add_argument('--out')
    ap.add_argument('--previous', help='snapshot JSON of the last build (default program/dashboard/snapshot.json)')
    ap.add_argument('--save-snapshot', help='where to write this build\'s snapshot (default: --previous; "none" skips)')
    ap.add_argument('--today')
    ap.add_argument('--no-records', action='store_true', help='read the plan only')
    ap.add_argument('--trace', help='optional trace summary JSON ({"covered": N, "total": M}); without it the page '
                    'says "trace: not built yet"')
    a = ap.parse_args(argv)
    repo = os.path.abspath(a.repo or P.find_repo())
    path = os.path.abspath(a.plan or os.path.join(repo, 'program', 'plan.yaml'))
    out = a.out or os.path.join(repo, 'program', 'dashboard', 'index.html')
    prev_path = a.previous or os.path.join(os.path.dirname(out), 'snapshot.json')
    save = a.save_snapshot or prev_path
    try:
        raw, text = P.load(path)
        plan = P.sanitize(raw)[0]
        today = P.resolve_today(a.today, plan)
        res = P.compute(plan, today)
    except P.CycleError as e:
        print(f'Dependency cycle: {e}. Run check_plan.py; the dashboard needs an acyclic plan.', file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f'Cannot read {path}: {e}', file=sys.stderr)
        return 2
    app = str(plan.get('app') or plan.get('product') or '')
    app_ok = bool(re.match(r'^[A-Za-z0-9][A-Za-z0-9._-]*$', app))     # one folder name under docs/, nothing else
    app_dir = os.path.join(repo, 'docs', app) if app_ok else os.path.join(repo, 'docs', '_no_app_')

    def rel(p):
        """A display path that never shows the machine's folders: relative to --repo, else to the plan's repo."""
        p = os.path.abspath(p)
        for root in (repo, P.find_repo(os.path.dirname(p))):
            if p.startswith(root.rstrip(os.sep) + os.sep):
                return os.path.relpath(p, root)
        return os.path.basename(p)
    # Each entry: (what, in a few words; the result, in a few words; the full sentence, shown when the row is opened)
    read_log, not_read = [('The plan', '', f'{rel(path)} (plan)')], []
    gates, confirms, metrics, trace = {}, [], None, None
    if a.no_records:
        not_read.append(('Lifecycle records', 'switched off', 'Lifecycle records: --no-records was given (gates, confirms, '
                         'metrics, trace). Gates and outcomes come from the plan\'s done dates only.'))
    else:
        gates = read_gates(app_dir, today)
        read_log.append(('Gate records', f'{len(gates)} found',
                         f'docs/{app}/gates/: {len(gates)} gate records ({", ".join(sorted(gates)) or "none"})'))
        for g, rec in sorted(gates.items()):
            for fd in rec['future']:
                not_read.append((f'{g}: a decision dated after today', 'not counted',
                                 f'{g}: a decision dated {fd} is after today ({today}) and is not counted (PR20).'))
        for g in P.GATES:                            # the plan and the record must tell the same story
            pm = next((n for n in sorted(res['nodes'].values(), key=lambda n: n['id'])
                       if n['kind'] == 'MS' and n.get('gate') == g), None)
            passed = bool(gates.get(g) and gates[g]['passed'])
            if pm and pm['done'] and not passed:
                not_read.append((f'{g}: done in the plan, no approval on record', 'not counted',
                                 f'{pm["id"]} is marked done in the plan ({pm["done"]}), but docs/{app}/gates/{g}.md records '
                                 f'no dated approval: {g} is NOT counted as passed.'))
            elif pm and passed and not pm['done']:
                not_read.append((f'{g}: approved on record, open in the plan', 'counted as passed',
                                 f'{g} is approved on record ({gates[g]["date"]}), but {pm["id"]} is not marked done in the '
                                 'plan: the gate counts as passed, the milestone still shows as open work.'))
        confirms = read_confirms(app_dir, today)
        files = sorted(glob.glob(os.path.join(app_dir, '*.md')))
        read_log.append(('Documents', f'{len(files)} files · {len(confirms)} confirms',
                         f'docs/{app}/*.md: {len(files)} files scanned, {len(confirms)} confirm items'))
        if not app_ok:
            not_read.append(('The app folder', 'not a folder name',
                             f'`app` is {app!r}, which is not one folder name under docs/: no records were read.'))
        elif not os.path.isdir(app_dir):
            not_read.append(('The app folder', 'not found', f'docs/{app}/ does not exist under {rel(repo) or "."}.'))
        mp = os.path.join(repo, 'metrics', 'run_metrics.json')
        metrics = read_metrics(mp, app, bool(plan.get('label')), today)
        if metrics is None:
            not_read.append(('Run metrics', 'not found', 'metrics/run_metrics.json: not found.'))
        elif metrics.get('error'):
            not_read.append(('Run metrics', 'not readable', f'metrics/run_metrics.json: {metrics["error"]}.'))
        else:
            read_log.append(('Run metrics', f'{metrics["runs"]} of {metrics["entries_in_file"]} entries',
                             f'metrics/run_metrics.json: {metrics["runs"]} of {metrics["entries_in_file"]} entries count for {app}'))
            if metrics['other_app']:
                not_read.append(('Run metrics of other apps', f'{metrics["other_app"]} entries',
                                 f'metrics/run_metrics.json: {metrics["other_app"]} entries belong to another app or carry no '
                                 f'`app` label and are not shown' + (' (a labeled plan shows only entries labeled for it).'
                                                                     if plan.get('label') else '.')))
            if metrics['future']:
                not_read.append(('Run metrics dated after today', f'{metrics["future"]} entries',
                                 f'metrics/run_metrics.json: {metrics["future"]} entries are dated after today ({today}) and are not counted.'))
        trace = read_trace(a.trace)
        if trace and not trace.get('error'):
            read_log.append(('Trace', f'{trace["covered"]} of {trace["total"]}',
                             f'{rel(a.trace)} (trace: {trace["covered"]} of {trace["total"]} {trace["unit"]})'))
        elif trace:
            not_read.append(('Trace', 'not readable', f'Trace: {rel(a.trace)} was {trace["error"]}.'))
        else:
            not_read.append(('Trace', 'not built yet',
                             'Trace: not built yet' + (f' ({rel(a.trace)} was not found)' if a.trace else ' (no --trace file was given)')
                             + '. It exists from Stage 5; until then requirement-to-code coverage is not shown.'))
    not_read += [('Tickets, boards, commits and chat', 'never read',
                  'Tickets, boards, commits and chat: never read; progress counts outcomes only.'),
                 ('Calendars and time off', 'only what the plan says',
                  'Calendars and time off: only working days and holidays written in the plan.'),
                 ('Review findings', 'not program data',
                  f'docs/{app}/reviews/ and sdlc/corrections.jsonl: review findings are not program data.'),
                 ('Other document folders', 'not scanned', 'Other docs/<app>/ subfolders (adr/, run-reports/): not scanned for confirms.'),
                 ('No workflow rebuilds this page', 'built by hand',
                  f'No workflow rebuilds this page: it shows the state as of {today}, the day it was built by hand with '
                  f'`{REBUILD_CMD}`.')]
    impacts = []
    for cid, c in P.index(plan)[3].items():
        if c.get('status') in ('proposed', 'approved'):
            try:
                r = CI.impact(plan, today, cid)
                r['raised_by'], r['raised'] = c.get('raised_by'), c.get('raised')
                impacts.append(r)
            except P.CycleError as e:
                not_read.append((f'{cid}: impact', 'not computed',
                                 f'{cid}: impact not computed (applying it gives a dependency cycle: {e}).'))
            except Exception as e:  # noqa: BLE001
                not_read.append((f'{cid}: impact', 'not computed', f'{cid}: impact not computed ({e.args[0] if e.args else e}).'))
    prev = None
    if os.path.exists(prev_path):
        try:
            prev = json.load(open(prev_path, encoding='utf-8'))
        except ValueError:
            prev = None
        if not isinstance(prev, dict):
            prev = None
            not_read.append(('Previous snapshot', 'not valid JSON',
                             f'{rel(prev_path)}: the previous snapshot is not valid JSON, so no change list is shown.'))
    if prev:
        read_log.append(('Previous snapshot', f'built {prev.get("built")}',
                         f'{rel(prev_path)} (previous snapshot, built {prev.get("built")})'))
    docs_dir = os.path.join(repo, 'site', 'docs')    # a row links to the site's page for a record only when it exists
    site_docs = {f for f in os.listdir(docs_dir) if f.endswith('.html')} if os.path.isdir(docs_dir) else set()
    page, snap = render(plan, text, rel(path), res, today, gates, confirms, metrics, prev, read_log, not_read,
                        P.check(raw, today, None if a.no_records else gates), impacts,
                        records_read=not a.no_records, trace=trace, site_docs=site_docs)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(page)
    if save != 'none':
        os.makedirs(os.path.dirname(os.path.abspath(save)), exist_ok=True)
        with open(save, 'w', encoding='utf-8') as f:
            json.dump(snap, f, indent=1, ensure_ascii=False)
    gl = snap['go_live']
    if gl['forecast']:
        go_s = f'go-live {gl["forecast"]} (target {gl["target"]})'
    else:
        go_s = 'go-live has no committed date' if res['go_live'].get('in_plan') else 'no go-live milestone in the plan'
    print(f'Wrote {rel(out)} · {snap["status"]} · {go_s}' + (f' · snapshot {rel(save)}' if save != 'none' else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
