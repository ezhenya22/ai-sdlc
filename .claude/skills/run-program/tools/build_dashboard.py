#!/usr/bin/env python3
"""Builds the program dashboard: ONE static, self-contained HTML page with five tabs.

  build_dashboard.py [program/plan.yaml] [--repo .] [--out program/dashboard/index.html]
                     [--previous program/dashboard/snapshot.json] [--save-snapshot PATH|none]
                     [--today YYYY-MM-DD] [--no-records] [--trace PATH]

Tabs: 1 Exec (on track? path to green, decisions needed, lifecycle progress, burndown) · 2 Eng lead (needs
attention, every dependency once as "owed to <team>, needed <date>", next 14 days, blocked) · 3 Owner (gates,
open confirms, change requests with computed impact) · 4 Timeline (derived Gantt, critical items highlighted) ·
5 Changes and sources (diff against the last snapshot, what was read and what was NOT read, plan check).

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
import critical_path as CPATH  # noqa: E402

def E(value, quote=True):
    """html.escape for any plan value: a malformed field (None, a date, a list) is shown as text and reported by
    check_plan.py as a finding; it never crashes the page."""
    return html.escape('' if value is None else str(value), quote)
MAX_ROWS = 10      # rows per list before "+N more" (one screen per view)


# ── lifecycle records ────────────────────────────────────────────────────────
def read_gates(app_dir, today=None):
    """Gate records as of today. The parser and the rule for "passed" live in program_lib (parse_gate, gate_state)."""
    return P.read_gates(app_dir, today)


def read_confirms(app_dir, today):
    out = []
    for f in sorted(glob.glob(os.path.join(app_dir, '*.md'))):
        for i, line in enumerate(open(f, encoding='utf-8').read().splitlines(), 1):
            for m in P.CONFIRM_RX.finditer(line):
                d = P.as_date(m.group('date'))
                if not d:
                    continue
                ctx = re.sub(r'[*_`|]+', ' ', line).strip()
                ctx = re.sub(r'\s+', ' ', ctx)
                out.append({'file': os.path.basename(f), 'line': i, 'who': m.group('who').strip(), 'date': d,
                            'overdue': d < today, 'text': ctx[:150] + ('…' if len(ctx) > 150 else '')})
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
    if not prev:
        return None
    out = []
    if prev.get('status') != cur['status']:
        out.append(f'Status {prev.get("status")} → {cur["status"]}.')
    pg, cg = prev.get('go_live', {}), cur['go_live']
    if pg.get('forecast') != cg['forecast']:
        d = (P.as_date(cg['forecast']) - P.as_date(pg['forecast'])).days if pg.get('forecast') and cg['forecast'] else None
        out.append(f'Go-live forecast {pg.get("forecast") or "no committed date"} → {cg["forecast"] or "no committed date"}'
                   + (f' ({d:+d} d).' if d is not None else '.'))
    if pg.get('target') != cg['target']:
        out.append(f'Go-live target {pg.get("target") or "no committed date"} → {cg["target"] or "no committed date"}.')
    if prev.get('critical_path') != cur['critical_path']:
        out.append(f'Critical path now {" → ".join(cur["critical_path"])}.')
    for k, v in cur['milestones'].items():
        p = prev.get('milestones', {}).get(k)
        if p is None:
            out.append(f'{k} added.')
        elif p.get('done') != v['done'] and v['done']:
            out.append(f'{k} done on {v["done"]}.')
        elif p.get('forecast') != v['forecast'] and v['forecast'] and p.get('forecast'):
            d = (P.as_date(v['forecast']) - P.as_date(p['forecast'])).days
            out.append(f'{k} forecast {p["forecast"]} → {v["forecast"]} ({d:+d} d).')
    for k, v in cur['dependencies'].items():
        p = prev.get('dependencies', {}).get(k)
        if p is None:
            out.append(f'{k} added.')
            continue
        if p.get('status') != v['status']:
            out.append(f'{k} {p.get("status")} → {v["status"]}.')
        if p.get('promise') != v['promise']:
            out.append(f'{k} promise {p.get("promise") or "none"} → {v["promise"] or "none"}.')
        if p.get('slip', 0) != v['slip']:
            out.append(f'{k} slip {p.get("slip", 0)} → {v["slip"]} d.')
    for k, v in cur['change_requests'].items():
        p = prev.get('change_requests', {}).get(k)
        if p != v:
            out.append(f'{k} raised ({v}).' if p is None else f'{k} {p} → {v}.')
    for g, v in cur['gates'].items():
        if v and not prev.get('gates', {}).get(g):
            out.append(f'{g} passed on {v}.')
    pa, ca = set(prev.get('attention', [])), set(cur['attention'])
    for a in sorted(ca - pa):
        out.append(f'Needs attention: {a.replace(":", " (")}).')
    for a in sorted(pa - ca):
        out.append(f'No longer needs attention: {a.replace(":", " (")}).')
    if prev.get('confirms_open') != cur['confirms_open']:
        out.append(f'Open confirms in docs {prev.get("confirms_open")} → {cur["confirms_open"]}.')
    return out


# ── SVG ──────────────────────────────────────────────────────────────────────
LANES = 6          # lane tokens --lane1 … --lane6: a workstream keeps one color everywhere on the page


def lane_of(ws):
    """Workstream id → lane class (ln1 … ln6), in plan order."""
    return {wid: f'ln{i % LANES + 1}' for i, wid in enumerate(ws)}


def gantt_svg(plan, res, today):
    ws, ms, deps, _ = P.index(plan)
    nodes, crit = res['nodes'], set(res['critical'])
    lanes = lane_of(ws)
    rows = []
    for wid, w in ws.items():
        rows.append(('ws', wid, w, wid))
        mine = sorted((n for n in nodes.values() if n['kind'] == 'MS' and n['workstream'] == wid),
                      key=lambda n: (n['pd'] or n.get('fd') or dt.date.max, n['id']))
        rows += [('MS', n['id'], n, wid) for n in mine]
        owed = sorted((n for n in nodes.values() if n['kind'] == 'DEP' and n['from'] == wid),
                      key=lambda n: (n['pd'] or dt.date.max, n['id']))
        rows += [('DEP', n['id'], n, wid) for n in owed]
    dates = [today] + [d for n in nodes.values() for d in (n['pd'], n.get('fd'), n.get('start_pd'), n.get('promise'),
                                                         n.get('done'), n.get('resolved')) if d]
    d0, d1 = min(dates) - dt.timedelta(days=3), max(dates) + dt.timedelta(days=4)
    span = max(1, (d1 - d0).days)
    # 1150 units wide: the chart's width inside its panel on a 1240px page, so 12 units of text are 12px there
    LW, W, RH, TOP = 336, 1150, 24, 46
    H = TOP + RH * len(rows) + 10
    PW = W - LW - 12
    x = lambda d: LW + PW * (d - d0).days / span  # noqa: E731
    dia = lambda cx, cy, r=6: f'M{cx:.1f},{cy - r:.1f} l{r},{r} l-{r},{r} l-{r},-{r} z'  # noqa: E731

    def mark(xr, xl, cy, text, cls=''):
        """A direct label right of its mark; left of the mark when it would run past the right edge."""
        cls += on_crit
        wide = 7 * len(text) + 8
        if xr + wide > W - 2 and xl - wide > LW:
            return f'<text class="mark{cls}" text-anchor="end" x="{xl - 7:.1f}" y="{cy + 4:.1f}">{E(text)}</text>'
        return f'<text class="mark{cls}" x="{xr + 7:.1f}" y="{cy + 4:.1f}">{E(text)}</text>'

    out = [f'<svg class="gantt" viewBox="0 0 {W} {H}" role="img" aria-label="Timeline derived from the plan" '
           f'xmlns="http://www.w3.org/2000/svg">',
           '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
           '<line class="hatch-ln" x1="1.5" y1="0" x2="1.5" y2="6"/></pattern>'
           f'<clipPath id="lab"><rect x="0" y="0" width="{LW - 10}" height="{H}"/></clipPath></defs>']
    if PW / span >= 4:                               # weekends tinted, while a day is wide enough to see
        d = d0
        while d < d1:
            if d.weekday() >= 5:
                out.append(f'<rect class="wk" x="{x(d):.1f}" y="{TOP - 6}" width="{PW / span:.1f}" height="{H - TOP + 2}"/>')
            d += dt.timedelta(days=1)
    for i, (kind, rid, n, wid) in enumerate(rows):   # row bands under the grid and every mark
        y = TOP + i * RH
        if kind == 'ws':
            out.append(f'<rect class="wsrow" x="0" y="{y}" width="{W}" height="{RH}"/>')
        elif rid in crit:
            out.append(f'<rect class="critrow" x="0" y="{y}" width="{W}" height="{RH}"/>')
        out.append(f'<rect class="lane {lanes[wid]}" x="0" y="{y}" width="{6 if kind == "ws" else 3}" height="{RH}"/>')
    step = 7 if span <= 120 else 14 if span <= 240 else 28
    d = d0 + dt.timedelta(days=(7 - d0.weekday()) % 7)
    while d <= d1:
        out.append(f'<line class="grid" x1="{x(d):.1f}" y1="{TOP - 6}" x2="{x(d):.1f}" y2="{H - 4}"/>'
                   f'<text class="tick" x="{x(d) + 3:.1f}" y="{TOP - 11}">{d:%b} {d.day}</text>')
        d += dt.timedelta(days=step)
    tx, tag = x(today), f'today {today}'
    tw = 7 * len(tag) + 12
    tag_x = tx - tw if tx + tw > W - 2 else tx
    out.append(f'<line class="today" x1="{tx:.1f}" y1="4" x2="{tx:.1f}" y2="{H - 4}"/>'
               f'<rect class="today-tag" x="{tag_x:.1f}" y="3" width="{tw}" height="18" rx="4"/>'
               f'<text class="today-t" x="{tag_x + 6:.1f}" y="16">{tag}</text>')
    k, on_crit = 0, ''
    for i, (kind, rid, n, wid) in enumerate(rows):
        y = TOP + i * RH
        cy = y + RH / 2
        on_crit = ' oncrit' if kind != 'ws' and rid in crit else ''    # the label's halo takes the row's color
        if kind == 'ws':
            out.append(f'<text class="wslabel" x="14" y="{cy + 4:.1f}">{E(rid)} {E(str(n.get("name") or ""))} · {E(str(n.get("owner")))} · '
                       f'{E(str(n.get("time_zone")))}</text>')
            continue
        k += 1
        title = n['title'] if len(n['title']) <= 40 else n['title'][:39] + '…'
        cls = ' crit' if rid in crit else ''
        tag = ' · critical (zero or negative float)' if rid in crit else ''
        out.append(f'<text class="rowlabel{cls}" clip-path="url(#lab)" x="12" y="{cy + 4:.1f}"><tspan class="num">T{k}</tspan> '
                   f'{E(rid)} {E(title)}</text>')
        if kind == 'MS':
            if not n['pd'] and not n['done']:
                fx = x(n['fd']) if n.get('fd') else LW + 4
                anchor = 'end' if fx > LW + (W - LW) * 0.55 else 'start'
                fx = min(fx, W - 6) if anchor == 'end' else fx + 4
                out.append(f'<text class="opentxt" text-anchor="{anchor}" x="{fx:.1f}" y="{cy + 4:.1f}">no committed date · {E(str(n["open"]))}'
                           f'<title>{E(rid)}: no committed date; never drawn as one. {E(str(n["open"]))}</title></text>')
                continue
            if not n['pd']:                          # done without ever having a committed date: only the done mark
                b = x(n['done'])
                out.append(f'<path class="done{cls}" d="{dia(b, cy)}"><title>{E(rid)} {E(n["title"])} · '
                           f'done {n["done"]} (it never had a committed date)</title></path>'
                           + mark(b + 6, b - 6, cy, f'✓ done {n["done"]}'))
                continue
            a, b = x(n['start_pd'] or n['pd']), x(n['pd'])
            tip = (f'{rid} {n["title"]} · owner {n["owner"]} · planned {n["start_pd"]} → {n["pd"]} · forecast {n.get("fd")}'
                   + (f' · float {n["float"]} d' if n['float'] is not None else '') + tag
                   + (f' · done {n["done"]}' if n['done'] else ''))
            ahead = not n['done'] and (n['start_pd'] or n['pd']) > today    # its window opens after today: hatched
            state = f'done{cls}' if n['done'] else 'critbar' if rid in crit else 'bar soon' if ahead else 'bar'
            fill = ' fill="url(#hatch)"' if state == 'bar soon' else ''
            if b - a < 3:
                out.append(f'<path class="{state}"{fill} d="{dia(b, cy)}"><title>{E(tip)}</title></path>')
                a, right = b - 6, b + 6
            else:
                out.append(f'<rect class="{state}"{fill} x="{a:.1f}" y="{y + 5}" width="{b - a:.1f}" height="{RH - 10}" rx="4">'
                           f'<title>{E(tip)}</title></rect>')
                right = b
            if n['done']:
                out.append(mark(right, a, cy, f'✓ done {n["done"]}'))
            elif n.get('fd') and n['fd'] > n['pd']:
                s = (n['fd'] - n['pd']).days
                out.append(f'<rect class="slip" x="{b:.1f}" y="{y + 5}" width="{x(n["fd"]) - b:.1f}" height="{RH - 10}" rx="3">'
                           f'<title>{E(rid)} forecast {n["fd"]}, {s} days after its date {n["pd"]}</title></rect>'
                           + mark(x(n['fd']), a, cy, f'+{s} d', ' bad'))
            else:
                out.append(mark(right, a, cy, f'due {n["pd"]}'))
        else:
            need, pr = n['pd'], n['promise']
            if not need:
                continue
            nx = x(need)
            tip = (f'{rid} {n["title"]} · owed to {P.ws_label(ws, n["owed_to"])}, needed {need} · '
                   f'promise {pr or (n.get("promise_raw") or "none")} · {n["status"]}'
                   + (f' · float {n["float"]} d' if n['float'] is not None else '') + tag)
            if n['status'] == 'resolved':
                rx = x(n['resolved'] or need)
                if abs(rx - nx) >= 3:
                    out.append(f'<line class="deprule" x1="{min(nx, rx):.1f}" y1="{cy:.1f}" x2="{max(nx, rx):.1f}" y2="{cy:.1f}"/>'
                               f'<circle class="dep-res" cx="{rx:.1f}" cy="{cy:.1f}" r="4"/>')
                out.append(f'<path class="dep-need res{cls}" d="{dia(nx, cy, 5)}"><title>{E(tip)}</title></path>'
                           + mark(max(nx, rx) + 5, min(nx, rx) - 5, cy, f'✓ resolved {n["resolved"] or ""}'.rstrip()))
                continue
            if pr and pr > need:
                out.append(f'<line class="sliprule" x1="{nx:.1f}" y1="{cy:.1f}" x2="{x(pr):.1f}" y2="{cy:.1f}"/>')
            elif pr:
                out.append(f'<line class="deprule" x1="{min(nx, x(pr)):.1f}" y1="{cy:.1f}" x2="{max(nx, x(pr)):.1f}" y2="{cy:.1f}"/>')
            out.append(f'<path class="dep-need{cls}" d="{dia(nx, cy)}"><title>{E(tip)}</title></path>')
            if pr:
                out.append(f'<circle class="dep-promise" cx="{x(pr):.1f}" cy="{cy:.1f}" r="3"><title>{E(tip)}</title></circle>')
            lo, hi = (min(nx, x(pr)), max(nx, x(pr))) if pr else (nx, nx)
            if pr and pr > need:
                out.append(mark(hi + 4, lo - 6, cy, f'slip {(pr - need).days} d', ' bad'))
            elif pr:
                out.append(mark(hi + 6, lo - 6, cy, f'needed {need}'))
            else:
                out.append(mark(hi + 6, lo - 6, cy, 'no promise', ' bad'))
    out.append('</svg>')
    return '\n'.join(out)


def burndown_svg(series, today):
    # 500 units wide: the chart's width in its panel on a 1240px page, so 12 units of text are 12px there
    W, H, L, B, T, R = 500, 236, 34, 28, 26, 96
    pts = [d for s in ('planned', 'forecast', 'actual') for d, _ in series[s]]
    if not pts or not series['total']:
        return '<p class="muted">No outcomes in the plan yet (no stories on milestones, no gates).</p>'
    d0, d1 = min(pts), max(pts)
    span = max(1, (d1 - d0).days)
    tot = series['total']
    x = lambda d: L + (W - L - R) * (d - d0).days / span  # noqa: E731
    y = lambda v: T + (H - T - B) * (1 - v / tot)  # noqa: E731

    def step(points):
        if not points:
            return ''
        p = [f'M{x(points[0][0]):.1f},{y(tot):.1f}', f'V{y(points[0][1]):.1f}']
        for (da, va), (db, vb) in zip(points, points[1:]):
            p.append(f'H{x(db):.1f}V{y(vb):.1f}')
        return ' '.join(p)
    out = [f'<svg class="burn" viewBox="0 0 {W} {H}" role="img" aria-label="Outcomes remaining: planned, forecast, actual" xmlns="http://www.w3.org/2000/svg">']
    for v in sorted({0, tot // 2, tot}):
        out.append(f'<line class="grid" x1="{L}" y1="{y(v):.1f}" x2="{W - R}" y2="{y(v):.1f}"/>'
                   f'<text class="tick" x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    out.append(f'<text class="tick" x="{L}" y="{H - 8}">{d0}</text><text class="tick" x="{W - R}" y="{H - 8}" text-anchor="end">{d1}</text>')
    out.append(f'<line class="today" x1="{x(today):.1f}" y1="{T}" x2="{x(today):.1f}" y2="{H - B}"/>')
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
            out.append(f'<text class="dl" x="{ax:.1f}" y="{T - 8}" text-anchor="{anchor}">actual {lv} left · today {today}</text>')
        else:                                        # planned and forecast end at the right: labels in the right gutter
            gutter.append([y(lv) + 4, f'{name} {lv}'])
        for d, v in s:
            out.append(f'<circle class="hit" cx="{x(d):.1f}" cy="{y(v):.1f}" r="6"><title>{name}: {v} of {tot} outcomes left on {d}</title></circle>')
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
# every rule and every tag below names a token. Lane, selected-control and on-band status tokens are added for this page.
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
--sel-bg:#001e60;--sel-ink:#ffffff;--crit-row:#fff1c9;"""

DARK = """color-scheme:dark;
--band:#000b2b;--band-line:#2f58b8;--band-tile:#001e60;--band-muted:#9db5e0;
--ground:#00123f;--panel:#001e60;--panel2:#082b74;--line:#1c3f8e;--line2:#2f58b8;--th-bg:#0e3690;--chip-bg:#0e3690;
--ink:#ffffff;--ink2:#d3e2fa;--muted:#9db5e0;--faint:#6f8ac0;--link:#8cc4ff;
--red:#ff8a7c;--red-bg:#3a1a2a;--red-border:#6a2a3a;--green:#3fd0a4;--green-bg:#06304a;--green-border:#1d5f6a;
--amber:#f3a65a;--amber-bg:#33264a;--amber-border:#7a5a3a;
--sh-panel:0 1px 0 rgba(0,0,0,.35),0 8px 22px rgba(0,0,0,.3);
--c1:#4dbdf5;--c2:#ffffff;--c3:#5b93ff;--c4:#ffc220;--track:#0e3690;
--lane1:#4dbdf5;--lane2:#5b93ff;--lane3:#ffffff;--lane4:#a9ddf7;--lane5:#6f8ac0;--lane6:#c9dbf7;
--sel-bg:#ffc220;--sel-ink:#001e60;--crit-row:#4a3f12;"""

BASE_CSS = """
:root{--f-sans:"DM Sans",system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;
--f-num:"Plex Cond","DM Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--f-mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;--r:12px}
*{box-sizing:border-box}html,body{margin:0}
body{background:var(--ground);color:var(--ink);font:14px/1.45 var(--f-sans);text-wrap:pretty;-webkit-font-smoothing:antialiased}
a{color:var(--link);text-underline-offset:3px}h1,h2{margin:0;line-height:1.2;text-wrap:balance}p{margin:0}
code{font:.9em var(--f-mono);background:var(--chip-bg);padding:1px 4px;border-radius:5px;white-space:nowrap}
[hidden]{display:none!important}.muted{color:var(--muted)}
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
.tabs{position:sticky;top:0;z-index:20;background:var(--ground);border-bottom:1px solid var(--line)}
.tabs .in{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) minmax(0,1.3fr);gap:8px;padding-top:9px;padding-bottom:9px}
.tabs a{position:relative;display:block;text-decoration:none;color:var(--ink);border:1.5px solid var(--line);border-radius:11px;padding:7px 12px 8px;background:var(--panel);min-width:0;transition:border-color .12s ease-out}
.tabs a b{display:block;font-size:15px;line-height:1.2;padding-right:38px}
.tabs a small{display:block;font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tabs a .n{position:absolute;top:7px;right:10px;font:700 12.5px/1.5 var(--f-num);font-variant-numeric:tabular-nums;background:var(--chip-bg);border:1px solid var(--line2);border-radius:999px;padding:0 8px}
.tabs a .n.hot{background:var(--red-bg);border-color:var(--red-border);color:var(--red)}
.site a:hover,.tabs a:hover{border-color:var(--c1)}
.tabs a[aria-selected="true"]{border-color:var(--spark);border-bottom-width:4px;padding-bottom:5.5px;background:var(--panel2)}
.site a:focus-visible,.tabs a:focus-visible,.seg button:focus-visible,.fbar .reset:focus-visible{outline:3px solid var(--c1);outline-offset:2px}

/* views and panels: the title on the left, how to read it and where it comes from on the right */
main{max-width:1520px;margin:0 auto;padding:16px 24px 26px}
.js .view{display:none}.js .view.on{display:block}
.view>*+*{margin-top:14px}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:start}.pair.w{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)}
.grid3{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr) minmax(0,1fr);gap:14px;align-items:start}
.eng{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.5fr);gap:14px;align-items:start}
.eng .a{grid-column:1;grid-row:1}.eng .deps{grid-column:2;grid-row:1/span 2}.eng .next{grid-column:1;grid-row:2}
.stack{display:grid;gap:14px;min-width:0}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;box-shadow:var(--sh-panel);min-width:0}
.panel.lead{border-left:4px solid var(--spark)}
.ph{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:4px 14px;margin-bottom:10px}
.ph h2{font-size:16px;font-weight:700;white-space:nowrap}.ph .sub{flex:1 1 190px;min-width:0;font-size:12.5px;line-height:1.35;color:var(--muted);text-align:right}
.src{font-size:12.5px;color:var(--muted);margin-top:10px}
.read{background:var(--green-bg);border:1px solid var(--green-border);border-left:4px solid var(--green);border-radius:8px;padding:8px 13px;font-size:13.5px;margin-bottom:10px}
.read b{color:var(--green)}
.callout{border-left:5px solid var(--spark);background:var(--panel2);border-radius:0 9px 9px 0;padding:9px 14px;margin-bottom:10px}

/* numbered lists: every item carries a number a reader can point at */
ol.n{list-style:none;padding:0;margin:0}
ol.n li{display:flex;gap:9px;align-items:baseline;padding:6px 0;border-bottom:1px solid var(--line)}ol.n li:last-child{border-bottom:0;padding-bottom:0}
ol.n li>span:last-child{min-width:0;overflow-wrap:anywhere}
.num{flex:none;display:inline-block;min-width:31px;text-align:center;font:700 12px/1.55 var(--f-num);font-variant-numeric:tabular-nums;background:var(--th-bg);color:var(--ink);border-radius:5px;padding:0 5px}
ol.n b,td b{font-family:var(--f-num);font-variant-numeric:tabular-nums}

/* chips: a color always means the same thing */
.chip{display:inline-block;border-radius:999px;padding:0 9px;font:700 12px/1.6 var(--f-num);font-variant-numeric:tabular-nums;background:var(--chip-bg);color:var(--ink);border:1px solid var(--line2);white-space:nowrap}
.chip.ok{background:var(--green-bg);border-color:var(--green-border);color:var(--green)}
.chip.gap,.chip.c-overdue{background:var(--red-bg);border-color:var(--red-border);color:var(--red)}
.chip.warn,.chip.c-due,.chip.c-nopromise{background:var(--amber-bg);border-color:var(--amber-border);color:var(--amber)}
.chip.proposed{background:transparent;border:1px dashed var(--line2);color:var(--muted)}
.chip.soon{background:repeating-linear-gradient(135deg,var(--chip-bg) 0 4px,var(--panel) 4px 8px);color:var(--ink2)}
.chip.crit{background:var(--spark);border-color:var(--spark);color:var(--band-on)}
.key{display:flex;gap:6px 8px;flex-wrap:wrap;align-items:center;margin-top:16px}

/* tables: dense, a sticky head inside its own scroll box, numbers right-aligned in the numeral face */
.tw{border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow-x:auto}
.tw.scroll{max-height:660px;overflow:auto}.tw.scroll th{position:sticky;top:0;z-index:2}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;vertical-align:top;padding:6px 10px;border-bottom:1px solid var(--line);font-size:13.5px;line-height:1.35}
th{background:var(--th-bg);font:700 11.5px/1.4 var(--f-num);letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);white-space:nowrap}
tbody tr:last-child td{border-bottom:0}
td.r,th.r{text-align:right}td.r,td.d{font-family:var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
td.bad{color:var(--red);font-weight:700}td .muted{font-size:12.5px}
.ln1{--lane:var(--lane1)}.ln2{--lane:var(--lane2)}.ln3{--lane:var(--lane3)}.ln4{--lane:var(--lane4)}.ln5{--lane:var(--lane5)}.ln6{--lane:var(--lane6)}
td.lane{border-left:4px solid var(--lane)}
.fbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
.fbar input{font:inherit;padding:5px 12px;border:1px solid var(--line2);border-radius:999px;background:var(--panel);color:var(--ink);width:220px}
.seg{display:inline-flex;border:1px solid var(--line2);border-radius:999px;overflow:hidden}
.seg button,.fbar .reset{all:unset;cursor:pointer;padding:4px 12px;font:600 13px var(--f-num);color:var(--ink2)}
.seg button[aria-pressed="true"]{background:var(--sel-bg);color:var(--sel-ink)}
.fbar .reset{color:var(--link);padding:4px 2px}
.count{font:600 13px var(--f-num);font-variant-numeric:tabular-nums;color:var(--muted);margin-left:auto}.count.on{color:var(--amber);font-weight:700}
html:not(.js) .fbar input,html:not(.js) .seg,html:not(.js) .fbar .reset{display:none}

/* the gate strip: green top edge = passed, hatched = not passed yet */
.stages{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.stage{position:relative;border:1px solid var(--line);border-radius:9px;padding:11px 8px 8px;background:var(--panel2);font-size:12.5px;line-height:1.35;min-width:0;overflow:hidden;overflow-wrap:break-word}
.stage::before{content:"";position:absolute;left:0;right:0;top:0;height:5px;background:repeating-linear-gradient(135deg,var(--muted) 0 3px,var(--panel2) 3px 6px)}
.stage.passed::before{background:var(--green)}.stage b{display:block;font:700 18px/1.2 var(--f-num)}
.stage .st{display:block;margin-top:3px;font:600 12.5px/1.35 var(--f-num);font-variant-numeric:tabular-nums}.stage.passed .st{color:var(--green)}

/* charts: hand-built SVG, colors from the tokens, a direct label on every mark */
svg{display:block;width:100%;height:auto}
svg text{font-family:var(--f-num);font-size:12px;font-variant-numeric:tabular-nums;fill:var(--ink2)}
.grid{stroke:var(--line);stroke-width:1}.wk{fill:var(--panel2)}.tick{fill:var(--muted)}
.today{stroke:var(--ink);stroke-width:1.5}.today-tag{fill:var(--ink)}svg .today-t{fill:var(--panel);font-weight:700}
.wsrow{fill:var(--th-bg)}svg .wslabel{font-weight:700;font-size:12.5px;fill:var(--ink)}
rect.lane{fill:var(--lane)}.critrow{fill:var(--crit-row)}
svg .rowlabel{font-size:12.5px}.rowlabel .num{fill:var(--muted);font-weight:700}svg .rowlabel.crit{font-weight:700;fill:var(--ink)}
.bar{fill:var(--c1)}.bar.soon{fill:url(#hatch);stroke:var(--c1);stroke-width:1}.hatch-ln{stroke:var(--c1);stroke-width:2.4}
.critbar{fill:var(--spark);stroke:var(--ink);stroke-width:1.5}
.done{fill:var(--line2)}.done.crit{stroke:var(--spark);stroke-width:2}
.slip{fill:none;stroke:var(--red);stroke-width:1.5;stroke-dasharray:3 2}.sliprule{stroke:var(--red);stroke-width:2}
.deprule{stroke:var(--muted);stroke-width:1.5}
.dep-need{fill:var(--panel);stroke:var(--ink);stroke-width:1.5}.dep-need.crit{fill:var(--spark)}
.dep-need.res{fill:var(--line2);stroke:var(--line2)}.dep-need.res.crit{stroke:var(--spark);stroke-width:2}
.dep-promise{fill:var(--ink)}.dep-res{fill:var(--line2)}
svg .mark{paint-order:stroke;stroke:var(--panel);stroke-width:4px;stroke-linejoin:round}svg .mark.oncrit{stroke:var(--crit-row)}
svg .mark.bad{fill:var(--red);font-weight:700}svg .opentxt{font-style:italic;fill:var(--amber)}
.burn{max-width:560px}.l-plan,.l-fc,.l-act{fill:none;stroke-width:2}
.l-plan{stroke:var(--muted);stroke-dasharray:2 4}.l-fc{stroke:var(--ink);stroke-dasharray:7 4}.l-act{stroke:var(--c1);stroke-width:3}
.hit{fill:transparent}.end{fill:var(--c1)}svg .dl{fill:var(--ink);font-weight:700}
.legend{display:flex;gap:5px 16px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin-bottom:8px}
.legend i{display:inline-block;width:20px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.sw-bar{background:var(--c1)}.sw-crit{background:var(--spark);border:1.5px solid var(--ink)}.sw-done{background:var(--line2)}
.sw-soon{background:repeating-linear-gradient(135deg,var(--c1) 0 2px,var(--panel) 2px 5px);border:1px solid var(--c1)}
.sw-slip{border:1.5px dashed var(--red)}
.legend i.sw-act{height:0;border-top:3px solid var(--c1);border-radius:0;vertical-align:4px}
.legend i.sw-fc{height:0;border-top:2px dashed var(--ink);border-radius:0;vertical-align:4px}
.legend i.sw-plan{height:0;border-top:2px dotted var(--muted);border-radius:0;vertical-align:4px}
.legend i.lane{width:4px;height:13px;border-radius:1px;background:var(--lane);vertical-align:-2px}
.legend.lanes{margin:10px 0 0}

footer{max-width:1520px;margin:0 auto;padding:14px 24px 40px;color:var(--muted);font-size:13px;border-top:1px solid var(--line2);display:flex;gap:6px 18px;flex-wrap:wrap}
footer b{color:var(--ink2)}footer .sp{margin-left:auto}

@media (max-width:980px){.pair,.pair.w,.grid3,.eng{grid-template-columns:minmax(0,1fr)}.eng .a,.eng .deps,.eng .next{grid-column:1;grid-row:auto}
.kpis{grid-template-columns:1fr 1fr}.kpi.hero{grid-column:span 2}.tabs .in{grid-template-columns:1fr 1fr}.stages{grid-template-columns:1fr 1fr}
.ph .sub{text-align:left}.bar .asof{margin-left:0}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
"""

PRINT_CSS = """.site,.tabs,.theme,.fbar,.key{display:none!important}
.view{display:block!important;break-before:page}.view:first-child{break-before:auto}
.view::before{content:attr(aria-label);display:block;font:700 20px var(--f-num);margin-bottom:10px}
body{background:var(--panel)}main{padding:12px 0 0;max-width:none}
.band{background:none;color:var(--ink);border-bottom:2px solid var(--ink)}.band .in{padding-top:0}
.logo,.kpi b{color:var(--ink)}.kick,.kpi.hero span{color:var(--ink)}.lede,.kpi span,.kpi i,.bar .asof,.bar .by{color:var(--ink2)}
.kpi{background:none;border-color:var(--line2)}.kpi.hero{border-color:var(--ink)}
.kpi.s-off b{color:var(--red)}.kpi.s-risk b{color:var(--amber)}.kpi.s-on b{color:var(--green)}.kpi.s-unk b{color:var(--muted)}
.panel{box-shadow:none;break-inside:avoid}.tw.scroll{max-height:none;overflow:visible}.tw.scroll th{position:static}
a{color:inherit;text-decoration:none}*{animation:none!important;transition:none!important}"""

CSS = (FONTS + ':root{' + LIGHT + '}\n:root[data-theme="dark"]{' + DARK + '}\n'
       + '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){' + DARK + '}}' + BASE_CSS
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
/* One filter function per table: the count reads "showing N of M" at rest and "filtered: N of M" when narrowed. */
each(document.querySelectorAll('.fbar[data-for]'),function(bar){var t=document.getElementById(bar.getAttribute('data-for'));if(!t)return;
var rows=Array.prototype.slice.call(t.tBodies[0].rows),box=bar.querySelector('input'),count=bar.querySelector('.count'),
segs=bar.querySelectorAll('.seg button'),none=document.getElementById(bar.getAttribute('data-for')+'-none'),seg='';
function apply(){var q=box.value.trim().toLowerCase(),n=0;
rows.forEach(function(r){var ok=(!seg||(' '+r.getAttribute('data-seg')+' ').indexOf(' '+seg+' ')>=0)&&(!q||r.getAttribute('data-s').indexOf(q)>=0);r.hidden=!ok;if(ok)n++;});
var f=!!(seg||q);count.textContent=(f?'filtered: ':'showing ')+n+' of '+rows.length;count.classList.toggle('on',f);if(none)none.hidden=n>0;
each(segs,function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-seg')===seg));});}
box.addEventListener('input',apply);
each(segs,function(b){b.addEventListener('click',function(){var s=b.getAttribute('data-seg');seg=s===seg?'':s;apply();});});
bar.querySelector('.reset').addEventListener('click',function(){box.value='';seg='';apply();});
apply();});
})();""".replace('__IDS__', json.dumps(VIEW_IDS))


def ol(items, prefix, empty, cap=MAX_ROWS, cls='n'):
    if not items:
        return f'<p class="muted">{E(empty)}</p>'
    shown, extra = items[:cap], len(items) - cap
    li = ''.join(f'<li><span class="num">{prefix}{i}</span><span>{t}</span></li>' for i, t in enumerate(shown, 1))
    more = f'<li class="muted">+{extra} more not shown (cap {cap} per list); the plan and its tools have all of them</li>' if extra > 0 else ''
    return f'<ol class="{cls}">{li}{more}</ol>'


def panel(title, sub, body, cls=''):
    """One panel: its title on the left; on the right one line on how to read it and where it comes from (HTML)."""
    return (f'<div class="panel{" " + cls if cls else ""}"><div class="ph"><h2>{E(title)}</h2>'
            f'<span class="sub">{sub}</span></div>{body}</div>')


def status_class(s):
    return {'Off track': 's-off', 'At risk': 's-risk', 'On track': 's-on'}.get(s, 's-unk')


def render(plan, text, plan_rel, res, today, gates, confirms, metrics, prev, read_log, not_read, check_f, impacts,
           records_read=True, trace=None):
    ws, ms, deps, crs = P.index(plan)
    nodes = res['nodes']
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

    # The KPI strip (in the band, above every view): one hero tile, the status
    shift = gl['shift_days']
    shift_s = '—' if shift is None else ('on target' if shift == 0 else f'{shift:+d} d')
    if not gl.get('in_plan'):
        go_kpi = ('Go-live', 'not in the plan', 'the plan names no go-live milestone (PR01)')
    elif gl.get('done'):
        go_kpi = ('Go-live', f'done {E(gl["done"])}', f'target {E(gl["target"] or "none")}')
    elif not gl['target']:                           # an uncommitted date is never drawn as a date
        late = ' (overdue)' if gl.get('confirm_by') and P.as_date(gl['confirm_by']) < today else ''
        owes = (f'{gl["confirm_who"]} owes the date by {gl["confirm_by"]}{late}' if gl.get('confirm_who')
                else f'owner: {gl["owner"]}')
        go_kpi = ('Go-live', 'no committed date', E(owes))
    elif gl['uncertain']:
        go_kpi = ('Go-live forecast', f'{E(gl["forecast"])} or later',
                  f'target {E(gl["target"])} · {E("at least " + shift_s if shift and shift > 0 else shift_s)} · a floor: open dates on the way')
    else:
        go_kpi = ('Go-live forecast', E(gl['forecast']), f'target {E(gl["target"])} · {E(shift_s)}, computed from the plan')
    more = len(res['critical_branches']) + res.get('critical_branches_more', 0)
    path_sub = (f'float {cfl} d'.replace('-', '−') if cfl is not None else 'float unknown') + \
        (f' · {more} more critical chain{"s" if more != 1 else ""}' if more else '')
    path_label = 'Driving chain' if res.get('float_basis') == 'earliest' else 'Critical path'
    if records_read:
        gate_sub = 'read from gate records' if gates else 'no gate records found'
    else:
        gate_sub = 'from the plan\'s done dates; gate records not read'
    kpis = [('Status', E(status), E(why), f'hero {status_class(status)}'),
            go_kpi + ('',),
            (path_label, f'{len(cpath)} items', path_sub, ''),
            ('Outcomes done', f'{bd["done"]} of {bd["total"]}', 'stories accepted + plan gates passed', ''),
            ('Gates passed', f'{gpass} of {len(P.GATES)}', gate_sub, ''),
            ('Plan check', f'Fix {cnt["Fix"]}', f'Check {cnt["Check"]} · PR rules, check_plan.py', '')]

    def tile(k, v, s, cls):
        long = ' long' if not cls and len(html.unescape(v)) > 10 else ''    # a value in words, not one number: smaller, may wrap
        return f'<div class="kpi{" " + cls if cls else ""}{long}"><span>{E(k)}</span><b>{v}</b><i>{s}</i></div>'
    kpi_html = ''.join(tile(*k) for k in kpis)

    # Exec
    ptg_items = [E(p['text']) for p in ptg]
    if shift is not None and shift > 0 and not gl.get('done'):
        later = ' or later' if gl['uncertain'] else ''
        ptg_items.append(E(f'Or accept go-live on {gl["forecast"]}{later} ({shift:+d} d): a product-owner decision.'))
    if ptg_items:
        ptg_empty = ''
    elif status == 'Unknown':
        ptg_empty = f'No path to compute: {why}.'
    elif gl.get('done'):
        ptg_empty = f'Nothing to recover: go-live was done on {gl["done"]}.'
    else:
        ptg_empty = 'Nothing to recover: go-live meets its target.'
    decisions = []
    for c in impacts:
        if c.get('status') in ('proposed', 'approved'):
            s = c['go_live_shift_days']
            moves = ', '.join(m['id'] for m in c['milestones_moved'] if not m['new']) or 'none'
            if s is None:
                decisions.append(E(f'{c["cr"]} {c["title"]} ({c["status"]}): {CI.shift_words(c)} Milestones that move: {moves}.'))
            else:
                floor = f' ({c["floor_note"]})' if c.get('floor_note') else ''
                decisions.append(E(f'{c["cr"]} {c["title"]} ({c["status"]}): go-live {"at least " if floor and s > 0 else ""}{s:+d} d '
                                   f'if applied{floor}; milestones that move: {moves}.'))
    for sl in P.slips(plan):
        if sl['id'] in crit:
            d = nodes[sl['id']]
            owner = (ws.get(d['from']) or {}).get('owner')
            accept = f'accept go-live {gl["forecast"]}' if gl['forecast'] else 'accept a later go-live'
            decisions.append(E(f'{sl["id"]} slips {sl["slip_days"]} d and is critical (float {d["float"]} d): ask {owner} '
                               f'to pull it in, or {accept}.').replace('float -', 'float −'))
    horizon = today + dt.timedelta(days=P.ATTENTION_DAYS)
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
            decisions.append(E(f'{pc["id"]} {pc["title"]}: {pc["who"]} owes an answer by {pc["date"]}'
                               + (' (overdue).' if pc['date'] < today else '.')))
    stage_html = ''
    for g in P.GATES:
        rec = gates.get(g)
        pm = gate_ms[g]
        if gdone[g] and records_read:
            st_s, cls = f'passed {rec["date"]}', ' passed'
        elif gdone[g]:
            st_s, cls = f'done {gdone[g]} in the plan; record not read', ' passed'
        elif rec:
            st_s, cls = f'not passed: {rec["why_not"]}', ''
        elif pm:
            st_s, cls = (f'planned {pm["pd"]}' if pm['pd'] else 'planned, date open'), ''
        else:
            st_s, cls = 'no record', ''
        stage_html += (f'<div class="stage{cls}"><b>{g}</b><span class="muted">{E(P.STAGE_OF_GATE[g])}</span>'
                       f'<span class="st">{"✓ " if cls else ""}{E(st_s)}</span></div>')
    met = metrics_line(metrics, plan.get('app') or plan.get('product'), bool(label)) if records_read else \
        'Lifecycle records not read (--no-records).'
    met = f'{met.rstrip(".")}. {trace_line(trace)}'
    n_st, n_g = (sum(1 for o in oc if o['id'].startswith(p)) for p in ('ST-', 'G'))
    gate_src = (f'Green edge = passed, hatched = not passed yet. From <code>docs/{E(app)}/gates/</code>.' if records_read
                else 'Green edge = done in the plan, hatched = not yet. Gate records not read.')
    burn_legend = ('<div class="legend"><span><i class="sw-act"></i>actual</span><span><i class="sw-fc"></i>forecast</span>'
                   '<span><i class="sw-plan"></i>planned</span></div>')
    exec_html = ('<div class="pair w"><div class="stack">'
                 + panel('Path to green', f'What has to move for go-live to meet its target. Computed from {plan_code}.',
                         ol(ptg_items, 'E', ptg_empty), 'lead')
                 + panel('Decisions needed', f'Open change requests, critical slips and answers owed within {P.ATTENTION_DAYS} days.',
                         ol(decisions, 'D', 'No decision is waiting.'))
                 + '</div><div class="stack">'
                 + panel('Lifecycle progress', gate_src, f'<div class="stages">{stage_html}</div><p class="src">{E(met)}</p>')
                 + panel('Burndown: outcomes left',
                         f'{bd["total"]} outcomes = {n_st} stories + {n_g} gates. A step down = a milestone accepted or a gate passed.',
                         burn_legend + burndown_svg(bd, today))
                 + '</div></div>')

    # Eng lead
    chip = {'overdue': 'c-overdue', 'no promise': 'c-nopromise', 'due in 14 days': 'c-due'}
    att_items = [f'<span class="chip {chip[a["category"]]}">{E(a["category"])}</span> <b>{E(a["id"])}</b> {E(a["text"])}' for a in att]
    dep_nodes = sorted((n for n in nodes.values() if n['kind'] == 'DEP'), key=lambda n: (n['pd'] or dt.date.max, n['id']))
    dep_chip = {'resolved': ' ok', 'blocked': ' gap'}
    dep_rows = ''
    for i, n in enumerate(dep_nodes, 1):
        slip = (n['promise'] - n['pd']).days if n['promise'] and n['pd'] and n['promise'] > n['pd'] else 0
        prom = str(n['promise']) if n['promise'] else (n.get('promise_raw') or 'none')
        crit_s = (f' <span class="chip crit">critical · float {n["float"]} d</span>'.replace('float -', 'float −')
                  if n['id'] in crit else '')
        what = n['title'] if len(n['title']) <= 54 else n['title'][:53] + '…'
        if not n['promise'] and n.get('promise_raw'):
            cp = P.confirm_parts(n['promise_raw'])
            prom = f'open, by {cp[1]}' if cp else 'none'
        owed, by = P.ws_label(ws, n['owed_to']), P.ws_label(ws, n['from'])
        seg = ' '.join(s for s, on in (('open', n['status'] != 'resolved'), ('crit', n['id'] in crit)) if on)
        search = ' '.join(str(v) for v in (n['id'], n['title'], owed, by, n['pd'] or '', prom, n['status'])).lower()
        dep_rows += (f'<tr data-seg="{seg}" data-s="{E(search)}"><td class="lane {lanes.get(n["from"], "")}"><span class="num">L{i}</span></td>'
                     f'<td><b>{E(n["id"])}</b> <span title="{E(n["title"])}">{E(what)}</span><br>'
                     f'<span class="muted">owed to {E(owed)}, needed {E(str(n["pd"] or "no date"))} · by {E(by)}</span>{crit_s}</td>'
                     f'<td class="d">{E(prom)}</td><td class="r{" bad" if slip else ""}">{slip} d</td>'
                     f'<td><span class="chip{dep_chip.get(n["status"], "")}">{E(n["status"])}</span></td></tr>')
    agenda = []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        evs = []
        if n['kind'] == 'MS' and not n['done'] and n['pd']:
            evs.append((n['pd'], f'{n["id"]} due: {n["title"]} ({n["owner"]})'))
        if n['kind'] == 'DEP' and n['status'] != 'resolved':
            if n['pd']:
                evs.append((n['pd'], f'{n["id"]} needed by {P.ws_label(ws, n["owed_to"])}: {n["title"]}'))
            if n['promise'] and n['promise'] != n['pd']:
                evs.append((n['promise'], f'{n["id"]} promised by {P.ws_label(ws, n["from"])}: {n["title"]}'))
        agenda += [(d, t) for d, t in evs if today <= d <= horizon]
    agenda += [(pc['date'], f'{pc["id"]} answer due from {pc["who"]}') for pc in plan_confirms if pc['date'] and today <= pc['date'] <= horizon]
    agenda_items = [f'<b>{d}</b> {E(t)}' for d, t in sorted(agenda)]
    blk_items = [E(b['text']) for b in blk]
    owing = [w for w in ws if any(n['from'] == w for n in dep_nodes)]
    lane_key = ('<div class="legend lanes"><span>Left edge = the workstream that owes it:</span>'
                + ''.join(f'<span><i class="lane {lanes[w]}"></i>{E(P.ws_label(ws, w))}</span>' for w in owing) + '</div>') if owing else ''
    if dep_nodes:
        deps_body = (f'<div class="fbar" data-for="deps"><input type="search" placeholder="Filter dependencies" aria-label="Filter dependencies">'
                     '<div class="seg" role="group" aria-label="Show"><button type="button" data-seg="open" aria-pressed="false">Open</button>'
                     '<button type="button" data-seg="crit" aria-pressed="false">Critical</button></div>'
                     '<button type="button" class="reset">Reset</button>'
                     f'<span class="count" aria-live="polite">showing {len(dep_nodes)} of {len(dep_nodes)}</span></div>'
                     '<div class="tw scroll"><table id="deps"><thead><tr><th>#</th><th>What · owed to · needed · by</th><th>Promise</th>'
                     f'<th class="r">Slip</th><th>Status</th></tr></thead><tbody>{dep_rows}</tbody></table></div>'
                     f'<p class="muted src" id="deps-none" hidden>No dependency matches the filter.</p>{lane_key}')
    else:
        deps_body = '<p class="muted">No dependencies in the plan.</p>'
    eng_html = ('<div class="eng"><div class="stack a">'
                + panel('Needs attention', 'Each item once: overdue, then no promise, then due in 14 days.',
                        ol(att_items, 'A', 'Nothing overdue, unpromised or due in 14 days.'))
                + panel('Blocked', 'Milestones that wait on a late or slipping dependency.',
                        ol(blk_items, 'B', 'Nothing is blocked by a late or slipping dependency.'))
                + '</div>'
                + panel('Dependencies (each once)', f'Sorted by need date. Slip = promise minus need, in days. From {plan_code}.',
                        deps_body, 'deps')
                + panel(f'Next {P.ATTENTION_DAYS} days', f'{today} to {horizon}: due dates, need dates, promises.',
                        ol(agenda_items, 'N', 'Nothing dated in the next 14 days.', cap=14), 'next')
                + '</div>')

    # Owner
    gate_rows = ''
    for g in P.GATES:
        rec = gates.get(g)
        pm = gate_ms[g]
        plan_s = (f'{pm["id"]} planned {pm["pd"]}' + (f', forecast {pm["fd"]}' if pm.get('fd') and pm['fd'] != pm['pd'] and not pm['done'] else '')
                  + (f', done {pm["done"]}' if pm['done'] else '')
                  if pm and pm['pd'] else (f'{pm["id"]}: {pm["open"]}' if pm else 'not in this plan'))
        if not records_read:
            rec_h = '<span class="muted">gate records not read</span>'
        elif rec and rec['passed']:
            again = f' · last decision {rec["last_decided"]}' if rec['last_decided'] != rec['date'] else ''
            rec_h = f'<span class="chip ok">passed {E(rec["date"])}</span>{E(again)} · {E(rec["decision"][:60])}'
        elif rec:
            rec_h = (f'<span class="chip">not passed ({E(rec["why_not"])})</span>'
                     + (f' · {E(rec["decision"][:60])}' if rec['decision'] else ''))
        else:
            rec_h = '<span class="chip soon">no gate record</span>'
        gate_rows += f'<tr><td><b>{g}</b></td><td>{E(P.STAGE_OF_GATE[g])}</td><td>{rec_h}</td><td>{E(plan_s)}</td></tr>'
    conf_all = [(c['date'], 0, c['file'], c['line'],
                 f'<span class="chip {"c-overdue" if c["date"] < today else "c-due"}">{c["date"]}</span> '
                 f'<b>{E(c["who"])}</b> · <code>{E(c["file"])}:{c["line"]}</code> {E(c["text"])}') for c in confirms]
    conf_all += [(pc['date'] or dt.date.max, 1, pc['id'], 0,
                  f'<span class="chip {"c-overdue" if pc["date"] and pc["date"] < today else "c-due"}">{pc["date"]}</span> '
                  f'<b>{E(pc["who"])}</b> · <code>plan {E(pc["id"])}</code> {E(pc["title"])}') for pc in plan_confirms]
    conf_items = [c[4] for c in sorted(conf_all, key=lambda c: c[:4])]     # one list, oldest date first
    cr_chip = {'proposed': ' proposed', 'approved': ' ok', 'applied': ' ok'}
    cr_items = []
    for c in impacts:
        s = c['go_live_shift_days']
        moved = ', '.join(f'{m["id"]} {m["days"]:+d} d' if not m['new'] else f'{m["id"]} new' for m in c['milestones_moved']) or 'nothing moves'
        cr_items.append(f'<b>{E(c["cr"])}</b> {E(c["title"])} <span class="chip{cr_chip.get(c["status"], "")}">{E(str(c["status"]))}</span><br>'
                        f'<span class="muted">raised by {E(str(c["raised_by"]))} on {E(str(c["raised"]))} · computed: go-live '
                        f'{E((("at least " if c.get("floor_note") and s > 0 else "") + f"{s:+d} d") if s is not None else CI.shift_words(c))}'
                        f' · {E(moved)}</span>')
    for cid, c in crs.items():
        if c.get('status') not in ('proposed', 'approved'):
            cr_items.append(f'<b>{E(cid)}</b> {E(str(c.get("title")))} <span class="chip{cr_chip.get(c.get("status"), "")}">{E(str(c.get("status")))}</span>'
                            f' <span class="muted">decided by {E(str(c.get("decided_by")))} on {E(str(c.get("decided")))}</span>')
    owner_html = ('<div class="pair"><div class="stack">'
                  + panel('Gates', 'Record = the decision on file. Plan = the gate\'s milestone.',
                          '<div class="tw"><table><thead><tr><th>Gate</th><th>Stage</th><th>Record</th><th>Plan</th></tr></thead>'
                          f'<tbody>{gate_rows}</tbody></table></div>')
                  + panel('Change requests', 'Go-live shift and milestones that move, computed by <code>change_impact.py</code>.',
                          ol(cr_items, 'R', 'No change requests.'))
                  + '</div>'
                  + panel(f'Open confirms ({len(conf_items)})',
                          f'Oldest date first. Every <code>confirm — who, by when</code> in <code>docs/{E(app)}/*.md</code> and the plan.',
                          ol(conf_items, 'O', 'No open confirm items found.'))
                  + '</div>')

    # Timeline
    path_s = ' → '.join(cpath) or 'none'
    also = '; '.join(' → '.join(b['chain']) + f' (float {b["float_days"]} d{", tied" if b["tied"] else ""})'
                     for b in res['critical_branches'])
    if res.get('critical_branches_more'):
        also += f'; +{res["critical_branches_more"]} more'
    also_s = f' <b>Also critical</b> (zero or negative float): {E(also)}.'.replace('float -', 'float −') if also else ''
    head = 'Driving chain' if res.get('float_basis') == 'earliest' else 'Critical path'
    tl_html = panel('Timeline', f'Derived from {plan_code}: no bar is typed. Durations are calendar days.',
                    f'<p class="callout"><b>{head}</b> (computed): {E(path_s)} · {E(CPATH.go_live_line(gl))}.{also_s}</p>'
                    '<p class="read"><b>How to read it.</b> A bar runs from its last predecessor\'s date to its own date. '
                    'A gold row is critical: zero or negative float. A diamond is a need date, a dot is a promise.</p>'
                    '<div class="legend"><span><i class="sw-bar"></i>milestone</span><span><i class="sw-crit"></i>critical</span>'
                    '<span><i class="sw-done"></i>done</span><span><i class="sw-soon"></i>starts after today</span>'
                    '<span><i class="sw-slip"></i>forecast past its date</span></div>'
                    + gantt_svg(plan, res, today))

    # Changes and sources
    if changes is None:
        ch_sub = 'No earlier snapshot to compare with.'
        ch_html = '<p class="muted">First build: no previous snapshot to compare with.</p>'
    else:
        ch_sub = f'Compared with the snapshot built {E(str(prev.get("built")))} (plan <code>{E(str(prev.get("plan_sha1")))}</code>).'
        ch_html = ol([E(c) for c in changes], 'C', f'Nothing changed since the build of {prev.get("built")}.', cap=24)
    fnd = [f'<span class="chip {"c-overdue" if f["grade"] == "Fix" else "c-nopromise" if f["grade"] == "Check" else ""}">{f["grade"]} {f["rule"]}</span> '
           f'<b>{E(f["where"])}</b> {E(f["message"])}' for f in check_f.items]
    src_html = ('<div class="grid3">'
                + panel('What changed since the last build', ch_sub, ch_html)
                + '<div class="stack">'
                + panel('Read', 'What this build opened.', ol([E(r) for r in read_log], 'S', 'Nothing read.'))
                + panel('NOT read', 'What this page does not know, and why.', ol([E(r) for r in not_read], 'X', '—', cap=14))
                + '</div>'
                + panel('Plan check', 'PR rules, run by <code>check_plan.py</code>. Any Fix fails the check.', ol(fnd, 'P', 'No findings.'))
                + '</div>')

    # The page: band (with the KPI strip) → the site's pages → this board's five views → footer
    hot_att = any(a['category'] == 'overdue' for a in att)
    hot_conf = any(c[0] < today for c in conf_all)
    views = [('Exec', 'Status, decisions', exec_html, len(decisions), 'decisions needed', False),
             ('Eng lead', 'Attention, dependencies', eng_html, len(att), 'items need attention', hot_att),
             ('Owner', 'Gates, confirms, changes', owner_html, len(conf_items), 'open confirms', hot_conf),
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
    lede = (f'{plan.get("product")}. Status, critical path and slip are computed from the plan and the lifecycle\'s own records.'
            if records_read else
            f'{plan.get("product")}. Status, critical path and slip are computed from the plan alone: lifecycle records were not read.')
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
<nav class="site" aria-label="Site pages"><div class="in"><span class="navk">Site</span>{site_html}<span class="hint">Keys 1 to 5 switch views</span></div></nav>
<nav class="tabs" aria-label="Dashboard views"><div class="in" role="tablist">{tab_html}</div></nav>
<main>{sect_html}
<div class="key"><span class="navk">Chips</span><span class="chip ok">on track · done</span><span class="chip warn">at risk · due soon</span><span class="chip gap">overdue · gap</span><span class="chip proposed">proposed</span><span class="chip soon">not started</span></div>
</main>
<footer><span><b>{asof}</b></span><span>Source of truth: {plan_code}</span><span>Every number is computed by <code>run-program/tools/build_dashboard.py</code> from the plan and the records on tab 5. It reads no tickets and sends nothing.</span><span>{BYLINE}</span><span class="sp">Independent work, not affiliated with Walmart.</span></footer>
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
    read_log, not_read = [f'{rel(path)} (plan)'], []
    gates, confirms, metrics, trace = {}, [], None, None
    if a.no_records:
        not_read.append('Lifecycle records: --no-records was given (gates, confirms, metrics, trace). Gates and '
                        'outcomes come from the plan\'s done dates only.')
    else:
        gates = read_gates(app_dir, today)
        read_log.append(f'docs/{app}/gates/: {len(gates)} gate records ({", ".join(sorted(gates)) or "none"})')
        for g, rec in sorted(gates.items()):
            for fd in rec['future']:
                not_read.append(f'{g}: a decision dated {fd} is after today ({today}) and is not counted (PR20).')
        for g in P.GATES:                            # the plan and the record must tell the same story
            pm = next((n for n in sorted(res['nodes'].values(), key=lambda n: n['id'])
                       if n['kind'] == 'MS' and n.get('gate') == g), None)
            passed = bool(gates.get(g) and gates[g]['passed'])
            if pm and pm['done'] and not passed:
                not_read.append(f'{pm["id"]} is marked done in the plan ({pm["done"]}), but docs/{app}/gates/{g}.md records '
                                f'no dated approval: {g} is NOT counted as passed.')
            elif pm and passed and not pm['done']:
                not_read.append(f'{g} is approved on record ({gates[g]["date"]}), but {pm["id"]} is not marked done in the '
                                'plan: the gate counts as passed, the milestone still shows as open work.')
        confirms = read_confirms(app_dir, today)
        files = sorted(glob.glob(os.path.join(app_dir, '*.md')))
        read_log.append(f'docs/{app}/*.md: {len(files)} files scanned, {len(confirms)} confirm items')
        if not app_ok:
            not_read.append(f'`app` is {app!r}, which is not one folder name under docs/: no records were read.')
        elif not os.path.isdir(app_dir):
            not_read.append(f'docs/{app}/ does not exist under {rel(repo) or "."}.')
        mp = os.path.join(repo, 'metrics', 'run_metrics.json')
        metrics = read_metrics(mp, app, bool(plan.get('label')), today)
        if metrics is None:
            not_read.append('metrics/run_metrics.json: not found.')
        elif metrics.get('error'):
            not_read.append(f'metrics/run_metrics.json: {metrics["error"]}.')
        else:
            read_log.append(f'metrics/run_metrics.json: {metrics["runs"]} of {metrics["entries_in_file"]} entries count for {app}')
            if metrics['other_app']:
                not_read.append(f'metrics/run_metrics.json: {metrics["other_app"]} entries belong to another app or carry no '
                                f'`app` label and are not shown' + (' (a labeled plan shows only entries labeled for it).'
                                                                    if plan.get('label') else '.'))
            if metrics['future']:
                not_read.append(f'metrics/run_metrics.json: {metrics["future"]} entries are dated after today ({today}) and are not counted.')
        trace = read_trace(a.trace)
        if trace and not trace.get('error'):
            read_log.append(f'{rel(a.trace)} (trace: {trace["covered"]} of {trace["total"]} {trace["unit"]})')
        elif trace:
            not_read.append(f'Trace: {rel(a.trace)} was {trace["error"]}.')
        else:
            not_read.append('Trace: not built yet' + (f' ({rel(a.trace)} was not found)' if a.trace else ' (no --trace file was given)')
                            + '. It exists from Stage 5; until then requirement-to-code coverage is not shown.')
    not_read += ['Tickets, boards, commits and chat: never read; progress counts outcomes only.',
                 'Calendars and time off: only working days and holidays written in the plan.',
                 f'docs/{app}/reviews/ and sdlc/corrections.jsonl: review findings are not program data.',
                 'Other docs/<app>/ subfolders (adr/, run-reports/): not scanned for confirms.',
                 f'No workflow rebuilds this page: it shows the state as of {today}, the day it was built by hand with '
                 f'`{REBUILD_CMD}`.']
    impacts = []
    for cid, c in P.index(plan)[3].items():
        if c.get('status') in ('proposed', 'approved'):
            try:
                r = CI.impact(plan, today, cid)
                r['raised_by'], r['raised'] = c.get('raised_by'), c.get('raised')
                impacts.append(r)
            except P.CycleError as e:
                not_read.append(f'{cid}: impact not computed (applying it gives a dependency cycle: {e}).')
            except Exception as e:  # noqa: BLE001
                not_read.append(f'{cid}: impact not computed ({e.args[0] if e.args else e}).')
    prev = None
    if os.path.exists(prev_path):
        try:
            prev = json.load(open(prev_path, encoding='utf-8'))
        except ValueError:
            prev = None
        if not isinstance(prev, dict):
            prev = None
            not_read.append(f'{rel(prev_path)}: the previous snapshot is not valid JSON, so no change list is shown.')
    if prev:
        read_log.append(f'{rel(prev_path)} (previous snapshot, built {prev.get("built")})')
    page, snap = render(plan, text, rel(path), res, today, gates, confirms, metrics, prev, read_log, not_read,
                        P.check(raw, today, None if a.no_records else gates), impacts,
                        records_read=not a.no_records, trace=trace)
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
