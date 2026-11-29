#!/usr/bin/env python3
"""Builds the program dashboard: ONE static, self-contained HTML page with five tabs.

  build_dashboard.py [program/plan.yaml] [--repo .] [--out program/dashboard/index.html]
                     [--previous program/dashboard/snapshot.json] [--save-snapshot PATH|none]
                     [--today YYYY-MM-DD] [--no-records]

Tabs: 1 Exec (on track? path to green, decisions needed, lifecycle progress, burndown) · 2 Eng lead (needs
attention, every dependency once as "owed to <team>, needed <date>", next 14 days, blocked) · 3 Owner (gates,
open confirms, change requests with computed impact) · 4 Timeline (derived Gantt, critical path highlighted) ·
5 Changes and sources (diff against the last snapshot, what was read and what was NOT read, plan check).

Every number on the page is computed here from the plan and the lifecycle's own records:
docs/<app>/gates/G*.md, `confirm — who, by when` lines in docs/<app>/*.md and metrics/run_metrics.json.
The burndown counts outcomes (stories on accepted milestones, gates passed), never ticket updates.
Nothing is sent; the page is written to disk and nobody is notified.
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

E = html.escape
MAX_ROWS = 10      # rows per list before "+N more" (one screen per view)


# ── lifecycle records ────────────────────────────────────────────────────────
def read_gates(app_dir):
    out = {}
    for g in P.GATES:
        f = os.path.join(app_dir, 'gates', f'{g}.md')
        if not os.path.exists(f):
            continue
        t = open(f, encoding='utf-8').read()
        d = re.search(r'^\|\s*Date\s*\|\s*(\d{4}-\d{2}-\d{2})', t, re.M)
        dec = re.search(r'^\|\s*Decision\s*\|\s*(.+?)\s*\|\s*$', t, re.M)
        decision = re.sub(r'[*_`]', '', dec.group(1)).strip() if dec else ''
        passed = bool(re.search(r'\bapproved\b', decision, re.I)) and not re.search(r'\b(not approved|rejected|declined)\b', decision, re.I)
        out[g] = {'file': f, 'date': d.group(1) if d else None, 'decision': decision, 'passed': passed}
    return out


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


def read_metrics(path):
    if not os.path.exists(path):
        return None
    data = json.load(open(path, encoding='utf-8'))
    rows = data if isinstance(data, list) else data.get('runs', [])
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0  # noqa: E731
    both = [r for r in rows if isinstance(r.get('fix_first'), int) and isinstance(r.get('fix_final'), int)]
    return {'runs': len(rows), 'minutes': sum(num(r.get('minutes')) for r in rows),
            'defects': sum(num(r.get('defects_caught', r.get('defects_found'))) for r in rows),
            'fix_first': sum(r['fix_first'] for r in both), 'fix_final': sum(r['fix_final'] for r in both),
            'with_fix': len(both), 'stages': sorted({str(r.get('stage')) for r in rows if r.get('stage')})}


# ── computed views ───────────────────────────────────────────────────────────
def outcomes(plan, res, gates, today):
    """Burndown series over outcomes: stories on milestones (accepted when the milestone is done) and plan gates."""
    nodes, items = res['nodes'], []
    seen = set()
    for n in sorted((n for n in nodes.values() if n['kind'] == 'MS'), key=lambda n: n['id']):
        for s in n['stories']:
            if s not in seen:
                seen.add(s)
                items.append({'id': s, 'planned': n['pd'], 'forecast': n.get('fd') if not n.get('open') else None,
                              'done': n['done']})
        g = n.get('gate')
        if g and g not in seen:
            seen.add(g)
            rec = gates.get(g) or {}
            done = P.as_date(rec.get('date')) if rec.get('passed') else n['done']
            items.append({'id': g, 'planned': n['pd'], 'forecast': n.get('fd') if not n.get('open') else None, 'done': done})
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
            'milestones': {k: {'forecast': P.iso(v.get('fd')) if not v.get('open') else None, 'done': P.iso(v['done']),
                               'open': bool(v.get('open'))} for k, v in sorted(nodes.items()) if v['kind'] == 'MS'},
            'dependencies': {k: {'status': v['status'], 'promise': P.iso(v['promise']),
                                 'slip': (v['promise'] - v['pd']).days if v['promise'] and v['pd'] and v['promise'] > v['pd'] else 0}
                             for k, v in sorted(nodes.items()) if v['kind'] == 'DEP'},
            'change_requests': {c['id']: c.get('status') for c in plan.get('change_requests') or [] if isinstance(c, dict)},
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
        out.append(f'Go-live forecast {pg.get("forecast")} → {cg["forecast"]}' + (f' ({d:+d} d).' if d is not None else '.'))
    if pg.get('target') != cg['target']:
        out.append(f'Go-live target {pg.get("target")} → {cg["target"]}.')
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
def gantt_svg(plan, res, today):
    ws, ms, deps, _ = P.index(plan)
    nodes, crit = res['nodes'], set(res['critical_path'])
    rows = []
    for wid, w in ws.items():
        rows.append(('ws', wid, w))
        mine = sorted((n for n in nodes.values() if n['kind'] == 'MS' and n['workstream'] == wid),
                      key=lambda n: (n['pd'] or n.get('fd') or dt.date.max, n['id']))
        rows += [('MS', n['id'], n) for n in mine]
        owed = sorted((n for n in nodes.values() if n['kind'] == 'DEP' and n['from'] == wid),
                      key=lambda n: (n['pd'] or dt.date.max, n['id']))
        rows += [('DEP', n['id'], n) for n in owed]
    dates = [today] + [d for n in nodes.values() for d in (n['pd'], n.get('fd'), n.get('start_pd'), n.get('promise')) if d]
    d0, d1 = min(dates) - dt.timedelta(days=3), max(dates) + dt.timedelta(days=4)
    span = max(1, (d1 - d0).days)
    LW, W, RH, TOP = 340, 1220, 19, 30
    H = TOP + RH * len(rows) + 8
    x = lambda d: LW + (W - LW - 10) * (d - d0).days / span  # noqa: E731
    out = [f'<svg class="gantt" viewBox="0 0 {W} {H}" role="img" aria-label="Timeline derived from the plan" '
           f'xmlns="http://www.w3.org/2000/svg">']
    step = 7 if span <= 120 else 14 if span <= 240 else 28
    d = d0 + dt.timedelta(days=(7 - d0.weekday()) % 7)
    while d <= d1:
        out.append(f'<line class="grid" x1="{x(d):.1f}" y1="{TOP - 6}" x2="{x(d):.1f}" y2="{H - 4}"/>'
                   f'<text class="tick" x="{x(d) + 2:.1f}" y="{TOP - 10}">{d:%b} {d.day}</text>')
        d += dt.timedelta(days=step)
    tx = x(today)
    out.append(f'<line class="today" x1="{tx:.1f}" y1="{TOP - 20}" x2="{tx:.1f}" y2="{H - 4}"/>'
               f'<text class="tick today-t" x="{tx + 3:.1f}" y="{TOP - 20}">today {today}</text>')
    k = 0
    for i, (kind, rid, n) in enumerate(rows):
        y = TOP + i * RH
        cy = y + RH / 2
        if kind == 'ws':
            out.append(f'<rect class="wsrow" x="0" y="{y}" width="{W}" height="{RH}"/>'
                       f'<text class="wslabel" x="6" y="{cy + 4:.1f}">{E(rid)} {E(n.get("name", ""))} · {E(str(n.get("owner")))} · '
                       f'{E(str(n.get("time_zone")))}</text>')
            continue
        k += 1
        title = n['title'] if len(n['title']) <= 40 else n['title'][:39] + '…'
        cls = ' crit' if rid in crit else ''
        out.append(f'<text class="rowlabel{cls}" x="6" y="{cy + 4:.1f}"><tspan class="num">T{k}</tspan> '
                   f'{E(rid)} {E(title)}</text>')
        if kind == 'MS':
            if n.get('open'):
                fx = x(n['fd']) if n.get('fd') else LW + 4
                anchor = 'end' if fx > LW + (W - LW) * 0.55 else 'start'
                fx = min(fx, W - 6) if anchor == 'end' else fx + 4
                out.append(f'<text class="opentxt" text-anchor="{anchor}" x="{fx:.1f}" y="{cy + 4:.1f}">no committed date · {E(n["open"])}'
                           f'<title>{E(rid)}: no committed date; never drawn as one. {E(n["open"])}</title></text>')
                continue
            a, b = x(n['start_pd'] or n['pd']), x(n['pd'])
            tip = (f'{rid} {n["title"]} · owner {n["owner"]} · planned {n["start_pd"]} → {n["pd"]} · forecast {n.get("fd")}'
                   + (f' · float {n["float"]} d' if n['float'] is not None else '') + (' · critical path' if rid in crit else '')
                   + (f' · done {n["done"]}' if n['done'] else ''))
            state = 'done' if n['done'] else ('critbar' if rid in crit else 'bar')
            if b - a < 3:
                out.append(f'<path class="{state}" d="M{b:.1f},{cy - 6:.1f} l6,6 l-6,6 l-6,-6 z"><title>{E(tip)}</title></path>')
            else:
                out.append(f'<rect class="{state}" x="{a:.1f}" y="{y + 4}" width="{b - a:.1f}" height="{RH - 8}" rx="3">'
                           f'<title>{E(tip)}</title></rect>')
            if n['done']:
                out.append(f'<text class="mark" x="{b + 8:.1f}" y="{cy + 4:.1f}">✓ done {n["done"]}</text>')
            elif n.get('fd') and n['fd'] > n['pd']:
                s = (n['fd'] - n['pd']).days
                out.append(f'<rect class="slip" x="{b:.1f}" y="{y + 4}" width="{x(n["fd"]) - b:.1f}" height="{RH - 8}" rx="2">'
                           f'<title>{E(rid)} forecast {n["fd"]}, {s} days after its date {n["pd"]}</title></rect>'
                           f'<text class="mark bad" x="{x(n["fd"]) + 4:.1f}" y="{cy + 4:.1f}">+{s} d</text>')
        else:
            need, pr = n['pd'], n['promise']
            if not need:
                continue
            nx = x(need)
            tip = (f'{rid} {n["title"]} · owed to {P.ws_label(ws, n["owed_to"])}, needed {need} · '
                   f'promise {pr or (n.get("promise_raw") or "none")} · {n["status"]}' + (' · critical path' if rid in crit else ''))
            if n['status'] == 'resolved':
                rx = x(n['resolved'] or need)
                out.append(f'<path class="dep-need" d="M{nx:.1f},{cy - 5:.1f} l5,5 l-5,5 l-5,-5 z"><title>{E(tip)}</title></path>'
                           f'<text class="mark good" x="{rx - 4:.1f}" y="{cy + 4:.1f}">✓</text>'
                           f'<text class="mark" x="{nx + 9:.1f}" y="{cy + 4:.1f}">resolved {n["resolved"] or ""}</text>')
                continue
            if pr and pr > need:
                out.append(f'<line class="sliprule" x1="{nx:.1f}" y1="{cy:.1f}" x2="{x(pr):.1f}" y2="{cy:.1f}"/>'
                           f'<text class="mark bad" x="{x(pr) + 7:.1f}" y="{cy + 4:.1f}">slip {(pr - need).days} d</text>')
            elif pr:
                out.append(f'<line class="deprule" x1="{min(nx, x(pr)):.1f}" y1="{cy:.1f}" x2="{max(nx, x(pr)):.1f}" y2="{cy:.1f}"/>')
            depcls = 'dep-need crit' if rid in crit else 'dep-need'
            out.append(f'<path class="{depcls}" d="M{nx:.1f},{cy - 6:.1f} l6,6 l-6,6 l-6,-6 z"><title>{E(tip)}</title></path>')
            if pr:
                out.append(f'<circle class="dep-promise" cx="{x(pr):.1f}" cy="{cy:.1f}" r="4"><title>{E(tip)}</title></circle>')
            else:
                out.append(f'<text class="mark bad" x="{nx + 9:.1f}" y="{cy + 4:.1f}">no promise</text>')
    out.append('</svg>')
    return '\n'.join(out)


def burndown_svg(series, today):
    W, H, L, B, T, R = 560, 210, 34, 26, 12, 86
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
    for name, cls in (('planned', 'l-plan'), ('forecast', 'l-fc'), ('actual', 'l-act')):
        s = series[name]
        if not s:
            continue
        out.append(f'<path class="{cls}" d="{step(s)}"/>')
        lx, lv = s[-1]
        out.append(f'<text class="dl" x="{x(lx) + 5:.1f}" y="{y(lv) + (-4 if name == "forecast" else 10 if name == "planned" else 4):.1f}">{name} {lv}</text>')
        for d, v in s:
            out.append(f'<circle class="hit" cx="{x(d):.1f}" cy="{y(v):.1f}" r="6"><title>{name}: {v} of {tot} outcomes left on {d}</title></circle>')
    out.append('</svg>')
    return '\n'.join(out)


# ── page ─────────────────────────────────────────────────────────────────────
CSS = """
:root{--wm-blue:#0053e2;--wm-navy:#001e60;--wm-yellow:#ffc220;
--bg:#f5f7fb;--panel:#fff;--ink:#0e1630;--muted:#4c5873;--line:#d8dfeb;--chip:#eef2fa;
--accent:var(--wm-blue);--accent2:var(--wm-navy);--hi:var(--wm-yellow);--hi-ink:var(--wm-navy);
--good:#1c7a3a;--warn:#955700;--bad:#b3261e;--bar:var(--wm-blue);--done:#a3afc6;--crit:var(--wm-yellow);--crit-stroke:var(--wm-navy)}
@media (prefers-color-scheme:dark){:root{--bg:#0a1024;--panel:#111a33;--ink:#e8edf9;--muted:#a6b2cb;--line:#27324f;--chip:#1a2547;
--accent:#78a8ff;--accent2:#ffc220;--hi-ink:#0a1024;--good:#62c98e;--warn:#f2b552;--bad:#ff8a80;--bar:#4f8cff;--done:#4f5c7a;--crit-stroke:#ffc220}}
*{box-sizing:border-box}html,body{margin:0}
body{background:var(--bg);color:var(--ink);font:13px/1.4 "DM Sans",system-ui,-apple-system,"Segoe UI",sans-serif}
*,*::before,*::after{animation:none!important;transition:none!important}
header{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;padding:10px 20px;background:var(--panel);border-bottom:3px solid var(--wm-blue)}
header h1{font-size:17px;margin:0}header .sub{color:var(--muted)}
.label{background:var(--hi);color:var(--wm-navy);font-weight:700;padding:2px 8px;border-radius:4px;font-size:12px}
.pill{font-weight:700;padding:3px 10px;border-radius:999px;border:2px solid currentColor}
.s-off{color:var(--bad)}.s-risk{color:var(--warn)}.s-on{color:var(--good)}.s-unk{color:var(--muted)}
.tabs{display:flex;gap:4px;padding:8px 20px 0;flex-wrap:wrap}
.tabs label{padding:6px 12px;border:1px solid var(--line);border-bottom:none;border-radius:6px 6px 0 0;background:var(--chip);cursor:pointer;font-weight:600}
input[name=tab]{position:absolute;opacity:0;pointer-events:none}
.view{display:none;padding:14px 20px;background:var(--panel);border-top:1px solid var(--line);min-height:560px}
#t1:checked~main #v1,#t2:checked~main #v2,#t3:checked~main #v3,#t4:checked~main #v4,#t5:checked~main #v5{display:block}
#t1:checked~.tabs label[for=t1],#t2:checked~.tabs label[for=t2],#t3:checked~.tabs label[for=t3],#t4:checked~.tabs label[for=t4],#t5:checked~.tabs label[for=t5]{background:var(--panel);color:var(--accent);border-color:var(--accent)}
input[name=tab]:focus-visible+label{outline:2px solid var(--accent)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px 22px}.eng{display:grid;grid-template-columns:0.95fr 1.65fr 0.8fr;gap:14px 18px}
.tight li{padding:2px 0;font-size:12px}.deps td{font-size:12px;padding:2px 5px;line-height:1.3}.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px 22px}
h2{font-size:14px;margin:0 0 6px;color:var(--accent2)}h3{font-size:13px;margin:10px 0 4px}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:14px}
.kpi{border:1px solid var(--line);border-radius:8px;padding:8px 10px;background:var(--bg)}
.kpi>b{display:block;font-size:20px;line-height:1.2}.kpi>span{color:var(--muted);font-size:12px}
ol.n{list-style:none;padding:0;margin:0}ol.n li{display:flex;gap:8px;padding:4px 0;border-bottom:1px solid var(--line)}
.num{display:inline-block;min-width:28px;text-align:center;font-weight:700;font-size:11px;background:var(--wm-navy);color:#fff;border-radius:4px;padding:1px 4px;height:18px}
@media (prefers-color-scheme:dark){.num{background:var(--hi);color:var(--wm-navy)}}
.chip{font-size:11px;font-weight:700;padding:1px 6px;border-radius:4px;background:var(--chip);white-space:nowrap}
.c-overdue{color:var(--bad)}.c-nopromise{color:var(--warn)}.c-due{color:var(--accent)}
.muted{color:var(--muted)}.bad{color:var(--bad);fill:var(--bad)}.good{color:var(--good);fill:var(--good)}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600}
.stages{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 8px}.stage{flex:1;min-width:92px;border:1px solid var(--line);border-radius:6px;padding:6px;background:var(--bg)}
.stage.passed{border-color:var(--good)}.stage b{display:block}
svg text{fill:var(--ink);font:11px "DM Sans",system-ui,sans-serif}
.gantt{width:100%;height:auto}.grid{stroke:var(--line);stroke-width:1}.tick{fill:var(--muted)!important;font-size:10px!important}
.today{stroke:var(--accent);stroke-width:1.5;stroke-dasharray:4 3}.today-t{fill:var(--accent)!important}
.wsrow{fill:var(--chip)}.wslabel{font-weight:700;fill:var(--accent2)!important}
.rowlabel .num{fill:var(--muted)}.rowlabel.crit{font-weight:700}
.bar{fill:var(--bar)}.critbar{fill:var(--crit);stroke:var(--crit-stroke);stroke-width:1.5}.done{fill:var(--done)}
.slip{fill:none;stroke:var(--bad);stroke-width:1.5;stroke-dasharray:3 2}.sliprule{stroke:var(--bad);stroke-width:2}
.deprule{stroke:var(--muted);stroke-width:1.5}.dep-need{fill:var(--panel);stroke:var(--ink);stroke-width:1.5}
.dep-need.crit{fill:var(--crit);stroke:var(--crit-stroke)}.dep-promise{fill:var(--ink)}
.mark{font-size:10px!important}.opentxt{font-style:italic;fill:var(--warn)!important}
.burn{width:100%;max-width:560px;height:auto}.l-plan,.l-fc,.l-act{fill:none;stroke-width:2}
.l-plan{stroke:var(--muted);stroke-dasharray:2 3}.l-fc{stroke:var(--accent2);stroke-dasharray:6 3}.l-act{stroke:var(--accent)}
.hit{fill:transparent}.dl{font-size:10px!important}
.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin:6px 0}
.sw{display:inline-block;width:18px;height:10px;border-radius:2px;vertical-align:middle;margin-right:4px}
footer{padding:10px 20px;color:var(--muted);font-size:12px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
code{font-size:12px}
@media (max-width:900px){.eng,.grid2,.grid3{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,1fr)}}
@media print{.view{display:block!important;page-break-after:always}.tabs{display:none}}
"""

JS = """document.addEventListener('keydown',function(e){if(e.target&&/INPUT|TEXTAREA/.test(e.target.tagName)&&e.target.type!=='radio')return;
var k=parseInt(e.key,10);if(k>=1&&k<=5){var r=document.getElementById('t'+k);if(r){r.checked=true;}}});"""


def ol(items, prefix, empty, cap=MAX_ROWS, cls='n'):
    if not items:
        return f'<p class="muted">{E(empty)}</p>'
    shown, extra = items[:cap], len(items) - cap
    li = ''.join(f'<li><span class="num">{prefix}{i}</span><span>{t}</span></li>' for i, t in enumerate(shown, 1))
    more = f'<li class="muted">+{extra} more not shown (cap {cap} per list); the plan and its tools have all of them</li>' if extra > 0 else ''
    return f'<ol class="{cls}">{li}{more}</ol>'


def status_class(s):
    return {'Off track': 's-off', 'At risk': 's-risk', 'On track': 's-on'}.get(s, 's-unk')


def render(plan, text, plan_rel, res, today, gates, confirms, metrics, prev, read_log, not_read, check_f, impacts):
    ws, ms, deps, crs = P.index(plan)
    nodes = res['nodes']
    status, why = P.go_live_status(res)
    ptg = P.path_to_green(res, plan)
    att = P.attention(plan, res, today)
    blk = P.blocked(plan, res, today)
    oc = outcomes(plan, res, gates, today)
    bd = burndown_series(oc, today)
    gl = res['go_live']
    snap = snapshot(plan, text, res, status, gates, confirms, att)
    changes = diff(prev, snap)
    label = plan.get('label')
    gpass = sum(1 for g in gates.values() if g['passed'])
    cpath = res['critical_path']
    cfl = nodes[gl['id']]['float'] if gl['id'] in nodes else None
    cnt = check_f.counts()

    # Exec
    shift = gl['shift_days']
    shift_s = '—' if shift is None else ('on target' if shift == 0 else f'{shift:+d} d')
    kpis = [('Status', f'<span class="{status_class(status)}">{E(status)}</span>', E(why)),
            ('Go-live forecast', E(gl['forecast'] or 'open'), f'target {E(gl["target"] or "open")} · {E(shift_s)}'),
            ('Critical path', f'{len(cpath)} items', (f'float {cfl} d'.replace('-', '−') if cfl is not None else 'float unknown')),
            ('Outcomes done', f'{bd["done"]} of {bd["total"]}', 'stories accepted + plan gates passed'),
            ('Gates passed', f'{gpass} of {len(P.GATES)}', 'read from gate records' if gates else 'no gate records read'),
            ('Plan check', f'Fix {cnt["Fix"]} · Check {cnt["Check"]}', 'PR rules, check_plan.py')]
    kpi_html = ''.join(f'<div class="kpi"><span>{E(k)}</span><b>{v}</b><span>{s}</span></div>' for k, v, s in kpis)
    ptg_items = [E(p['text']) for p in ptg]
    if shift is not None and shift > 0:
        ptg_items.append(E(f'Or accept go-live on {gl["forecast"]} ({shift:+d} d): a product-owner decision.'))
    decisions = []
    for c in impacts:
        if c.get('status') in ('proposed', 'approved'):
            s = c['go_live_shift_days']
            moves = ', '.join(m['id'] for m in c['milestones_moved'] if not m['new']) or 'none'
            decisions.append(E(f'{c["cr"]} {c["title"]} ({c["status"]}): go-live {s:+d} d if applied; milestones that move: {moves}.'
                               if s is not None else f'{c["cr"]} {c["title"]}: impact unknown (open dates on the path).'))
    for sl in P.slips(plan):
        if sl['id'] in cpath:
            d = nodes[sl['id']]
            owner = (ws.get(d['from']) or {}).get('owner')
            decisions.append(E(f'{sl["id"]} slips {sl["slip_days"]} d and sits on the critical path: ask {owner} to pull it in, '
                               f'or accept go-live {gl["forecast"]}.'))
    horizon = today + dt.timedelta(days=P.ATTENTION_DAYS)
    plan_confirms = []
    for n in sorted(nodes.values(), key=lambda n: n['id']):
        raw = n.get('open') if n['kind'] == 'MS' else (n.get('promise_raw') if not n.get('promise') and n['status'] != 'resolved' else None)
        cp = P.confirm_parts(raw) if isinstance(raw, str) else None
        if cp:
            plan_confirms.append({'id': n['id'], 'who': cp[0], 'date': cp[1], 'text': raw, 'title': n['title']})
    for pc in plan_confirms:
        if pc['date'] and pc['date'] <= horizon:
            decisions.append(E(f'{pc["id"]} {pc["title"]}: {pc["who"]} owes an answer by {pc["date"]}'
                               + (' (overdue).' if pc['date'] < today else '.')))
    stage_html = ''
    for g in P.GATES:
        rec = gates.get(g)
        pm = next((n for n in nodes.values() if n['kind'] == 'MS' and n.get('gate') == g), None)
        if rec and rec['passed']:
            st, cls = f'passed {rec["date"]}', ' passed'
        elif rec:
            st, cls = 'recorded, not approved', ''
        elif pm:
            st, cls = (f'planned {pm["pd"]}' if pm['pd'] else 'planned, date open'), ''
        else:
            st, cls = 'no record', ''
        stage_html += f'<div class="stage{cls}"><b>{g}</b><span class="muted">{E(P.STAGE_OF_GATE[g])}</span><br>{E(st)}</div>'
    met = (f'{metrics["runs"]} recorded runs · {metrics["minutes"]} minutes · {metrics["defects"]} defects caught by checkers · '
           f'Fix on first drafts {metrics["fix_first"]} → after review {metrics["fix_final"]} ({metrics["with_fix"]} runs with both)'
           if metrics else 'metrics/run_metrics.json not read.')
    exec_html = f'''<div class="kpis">{kpi_html}</div>
<div class="grid2"><div><h2>Path to green</h2>{ol(ptg_items, "E", "Nothing to recover: go-live meets its target.")}
<h2 style="margin-top:12px">Decisions needed</h2>{ol(decisions, "D", "No decision is waiting.")}</div>
<div><h2>Lifecycle progress</h2><div class="stages">{stage_html}</div><p class="muted">{E(met)}</p>
<h2>Burndown: outcomes left</h2>
<div class="legend"><span><i class="sw" style="background:var(--accent)"></i>actual</span><span><i class="sw" style="background:var(--accent2)"></i>forecast</span><span><i class="sw" style="background:var(--muted)"></i>planned</span><span>{bd["total"]} outcomes = {sum(1 for o in oc if o["id"].startswith("ST-"))} stories + {sum(1 for o in oc if o["id"].startswith("G"))} gates</span></div>
{burndown_svg(bd, today)}</div></div>'''

    # Eng lead
    chip = {'overdue': 'c-overdue', 'no promise': 'c-nopromise', 'due in 14 days': 'c-due'}
    att_items = [f'<span class="chip {chip[a["category"]]}">{E(a["category"])}</span> <b>{E(a["id"])}</b> {E(a["text"])}' for a in att]
    dep_rows = ''
    for i, n in enumerate(sorted((n for n in nodes.values() if n['kind'] == 'DEP'), key=lambda n: (n['pd'] or dt.date.max, n['id'])), 1):
        slip = (n['promise'] - n['pd']).days if n['promise'] and n['pd'] and n['promise'] > n['pd'] else 0
        prom = str(n['promise']) if n['promise'] else (n.get('promise_raw') or 'none')
        crit = ' · <b>critical</b>' if n['id'] in cpath else ''
        what = n['title'] if len(n['title']) <= 44 else n['title'][:43] + '…'
        if not n['promise'] and n.get('promise_raw'):
            cp = P.confirm_parts(n['promise_raw'])
            prom = f'open, by {cp[1]}' if cp else 'none'
        dep_rows += (f'<tr><td><span class="num">L{i}</span></td><td><b>{E(n["id"])}</b> <span title="{E(n["title"])}">{E(what)}</span><br>'
                     f'<span class="muted">owed to {E(P.ws_label(ws, n["owed_to"]))}, needed {E(str(n["pd"]))} · by {E(P.ws_label(ws, n["from"]))}{crit}</span></td>'
                     f'<td>{E(prom)}</td><td class="{"bad" if slip else ""}">{slip} d</td><td>{E(n["status"])}</td></tr>')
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
    eng_html = f'''<div class="eng"><div><h2>Needs attention (each item once)</h2>{ol(att_items, "A", "Nothing overdue, unpromised or due in 14 days.", cls="n tight")}
<h2 style="margin-top:12px">Blocked</h2>{ol(blk_items, "B", "Nothing is blocked by a late or slipping dependency.", cls="n tight")}</div>
<div><h2>Dependencies (each once)</h2><table class="deps"><tr><th></th><th>What · owed to · needed · by</th><th>Promise</th><th>Slip</th><th>Status</th></tr>{dep_rows}</table></div>
<div><h2>Next {P.ATTENTION_DAYS} days</h2><p class="muted">{today} to {horizon}</p>{ol(agenda_items, "N", "Nothing dated in the next 14 days.", cap=14, cls="n tight")}</div></div>'''

    # Owner
    gate_rows = ''
    for g in P.GATES:
        rec = gates.get(g)
        pm = next((n for n in nodes.values() if n['kind'] == 'MS' and n.get('gate') == g), None)
        plan_s = (f'{pm["id"]} planned {pm["pd"]}' + (f', forecast {pm["fd"]}' if pm.get('fd') and pm['fd'] != pm['pd'] else '')
                  if pm and pm['pd'] else (f'{pm["id"]}: {pm["open"]}' if pm else 'not in this plan'))
        rec_s = (f'{"passed" if rec["passed"] else "not approved"} {rec["date"] or ""} · {rec["decision"][:60]}' if rec else 'no gate record')
        gate_rows += f'<tr><td><b>{g}</b></td><td>{E(P.STAGE_OF_GATE[g])}</td><td>{E(rec_s)}</td><td>{E(plan_s)}</td></tr>'
    conf_items = [f'<span class="chip {"c-overdue" if c["date"] < today else "c-due"}">{c["date"]}</span> '
                  f'<b>{E(c["who"])}</b> · <code>{E(c["file"])}:{c["line"]}</code> {E(c["text"])}'
                  for c in sorted(confirms, key=lambda c: (c['date'], c['file'], c['line']))]
    conf_items += [f'<span class="chip {"c-overdue" if pc["date"] < today else "c-due"}">{pc["date"]}</span> '
                   f'<b>{E(pc["who"])}</b> · <code>plan {E(pc["id"])}</code> {E(pc["title"])}' for pc in plan_confirms]
    cr_items = []
    for c in impacts:
        s = c['go_live_shift_days']
        moved = ', '.join(f'{m["id"]} {m["days"]:+d} d' if not m['new'] else f'{m["id"]} new' for m in c['milestones_moved']) or 'nothing moves'
        cr_items.append(f'<b>{E(c["cr"])}</b> {E(c["title"])} <span class="chip">{E(str(c["status"]))}</span><br>'
                        f'<span class="muted">raised by {E(str(c["raised_by"]))} on {E(str(c["raised"]))} · computed: go-live '
                        f'{E(f"{s:+d} d" if s is not None else "unknown")} · {E(moved)}</span>')
    for cid, c in crs.items():
        if c.get('status') not in ('proposed', 'approved'):
            cr_items.append(f'<b>{E(cid)}</b> {E(str(c.get("title")))} <span class="chip">{E(str(c.get("status")))}</span>'
                            f' <span class="muted">decided by {E(str(c.get("decided_by")))} on {E(str(c.get("decided")))}</span>')
    owner_html = f'''<div class="grid2"><div><h2>Gates</h2><table><tr><th>Gate</th><th>Stage</th><th>Record</th><th>Plan</th></tr>{gate_rows}</table>
<h2 style="margin-top:12px">Change requests (impact computed by change_impact.py)</h2>{ol(cr_items, "R", "No change requests.")}</div>
<div><h2>Open confirms ({len(conf_items)})</h2>{ol(conf_items, "O", "No open confirm items found.")}</div></div>'''

    # Timeline
    crit_s = ' → '.join(cpath)
    tl_html = f'''<div class="legend"><span><i class="sw" style="background:var(--bar)"></i>milestone: left edge = last predecessor's date, right edge = its date</span>
<span><i class="sw" style="background:var(--crit);outline:1.5px solid var(--crit-stroke)"></i>critical path</span><span><i class="sw" style="background:var(--done)"></i>done</span>
<span><i class="sw" style="border:1.5px dashed var(--bad)"></i>forecast past its date</span><span>◇ need date · ● promise · red = slip</span></div>
{gantt_svg(plan, res, today)}
<p><b>Critical path</b> (computed): {E(crit_s)} · go-live target {E(str(gl["target"]))}, forecast {E(str(gl["forecast"]))}. Durations are calendar days.</p>'''

    # Changes and sources
    if changes is None:
        ch_html = f'<p class="muted">First build: no previous snapshot to compare with.</p>'
    else:
        ch_html = ol([E(c) for c in changes], 'C', f'Nothing changed since the build of {prev.get("built")}.', cap=24, cls='n tight')
        ch_html = f'<p class="muted">Compared with the snapshot built {E(str(prev.get("built")))} (plan {E(str(prev.get("plan_sha1")))}).</p>' + ch_html
    fnd = [f'<span class="chip {"c-overdue" if f["grade"] == "Fix" else "c-nopromise" if f["grade"] == "Check" else ""}">{f["grade"]} {f["rule"]}</span> '
           f'<b>{E(f["where"])}</b> {E(f["message"])}' for f in check_f.items]
    src_html = f'''<div class="grid3"><div><h2>What changed since the last build</h2>{ch_html}</div>
<div><h2>Read</h2>{ol([E(r) for r in read_log], "S", "Nothing read.")}<h2 style="margin-top:12px">NOT read</h2>{ol([E(r) for r in not_read], "X", "—")}</div>
<div><h2>Plan check (PR rules)</h2>{ol(fnd, "P", "No findings.")}</div></div>'''

    tabs = [('Exec', exec_html), ('Eng lead', eng_html), ('Owner', owner_html), ('Timeline', tl_html), ('Changes and sources', src_html)]
    radios = ''.join(f'<input type="radio" name="tab" id="t{i}"{" checked" if i == 1 else ""}>' for i in range(1, 6))
    labels = ''.join(f'<label for="t{i}">{i} · {E(n)}</label>' for i, (n, _) in enumerate(tabs, 1))
    views = ''.join(f'<section class="view" id="v{i}" aria-label="{E(n)}">{h}</section>' for i, (n, h) in enumerate(tabs, 1))
    title = f'{plan.get("program") or "Program"} dashboard'
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{E(title)}</title><style>{CSS}</style></head><body>
<header><h1>{E(str(plan.get("program")))}</h1><span class="sub">{E(str(plan.get("product")))} · as of {today}</span>
{f'<span class="label">{E(label)}</span>' if label else ''}<span class="pill {status_class(status)}">{E(status)}</span>
<span class="sub">keys 1–5 switch views · no animation</span></header>
{radios}<nav class="tabs">{labels}</nav><main>{views}</main>
<footer><span>Independent work, not affiliated with Walmart.</span><span>Every number on this page is computed by run-program/tools/build_dashboard.py from {E(plan_rel)} and the records under tab 5. It reads no tickets and sends nothing.</span></footer>
<script>{JS}</script></body></html>'''
    return page, snap


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--repo', help='root that holds docs/ and metrics/ (default: the repo root)')
    ap.add_argument('--out')
    ap.add_argument('--previous', help='snapshot JSON of the last build (default program/dashboard/snapshot.json)')
    ap.add_argument('--save-snapshot', help='where to write this build\'s snapshot (default: --previous; "none" skips)')
    ap.add_argument('--today')
    ap.add_argument('--no-records', action='store_true', help='read the plan only')
    a = ap.parse_args(argv)
    repo = os.path.abspath(a.repo or P.find_repo())
    path = os.path.abspath(a.plan or os.path.join(repo, 'program', 'plan.yaml'))
    out = a.out or os.path.join(repo, 'program', 'dashboard', 'index.html')
    prev_path = a.previous or os.path.join(os.path.dirname(out), 'snapshot.json')
    save = a.save_snapshot or prev_path
    try:
        plan, text = P.load(path)
        today = P.resolve_today(a.today, plan)
        res = P.compute(plan, today)
    except P.CycleError as e:
        print(f'Dependency cycle: {e}. Run check_plan.py; the dashboard needs an acyclic plan.', file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f'Cannot read {path}: {e}', file=sys.stderr)
        return 2
    app = str(plan.get('app') or plan.get('product') or '')
    app_dir = os.path.join(repo, 'docs', app)
    def rel(p):
        """A display path that never shows the machine's folders: relative to --repo, else to the plan's repo."""
        p = os.path.abspath(p)
        for root in (repo, P.find_repo(os.path.dirname(p))):
            if p.startswith(root.rstrip(os.sep) + os.sep):
                return os.path.relpath(p, root)
        return os.path.basename(p)
    read_log, not_read = [f'{rel(path)} (plan)'], []
    gates, confirms, metrics = {}, [], None
    if a.no_records:
        not_read.append('Lifecycle records: --no-records was given (gates, confirms, metrics).')
    else:
        gates = read_gates(app_dir)
        read_log.append(f'docs/{app}/gates/: {len(gates)} gate records ({", ".join(sorted(gates)) or "none"})')
        confirms = read_confirms(app_dir, today)
        files = sorted(glob.glob(os.path.join(app_dir, '*.md')))
        read_log.append(f'docs/{app}/*.md: {len(files)} files scanned, {len(confirms)} confirm items')
        if not os.path.isdir(app_dir):
            not_read.append(f'docs/{app}/ does not exist under {rel(repo) or "."}.')
        mp = os.path.join(repo, 'metrics', 'run_metrics.json')
        metrics = read_metrics(mp)
        if metrics:
            read_log.append(f'metrics/run_metrics.json: {metrics["runs"]} entries')
        else:
            not_read.append('metrics/run_metrics.json: not found.')
    not_read += ['Trace matrix: run-program has no trace input yet, so requirement-to-code coverage is not shown.',
                 'Tickets, boards, commits and chat: never read; progress counts outcomes only.',
                 'Calendars and time off: only working days and holidays written in the plan.',
                 f'docs/{app}/reviews/ and sdlc/corrections.jsonl: review findings are not program data.',
                 'Other docs/<app>/ subfolders (adr/, run-reports/): not scanned for confirms.']
    impacts = []
    for cid, c in P.index(plan)[3].items():
        if c.get('status') in ('proposed', 'approved'):
            try:
                r = CI.impact(plan, today, cid)
                r['raised_by'], r['raised'] = c.get('raised_by'), c.get('raised')
                impacts.append(r)
            except Exception as e:  # noqa: BLE001
                not_read.append(f'{cid}: impact not computed ({e}).')
    prev = json.load(open(prev_path, encoding='utf-8')) if os.path.exists(prev_path) else None
    if prev:
        read_log.append(f'{rel(prev_path)} (previous snapshot, built {prev.get("built")})')
    page, snap = render(plan, text, rel(path), res, today, gates, confirms, metrics, prev, read_log, not_read,
                        P.check(plan, today), impacts)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(page)
    if save != 'none':
        os.makedirs(os.path.dirname(os.path.abspath(save)), exist_ok=True)
        with open(save, 'w', encoding='utf-8') as f:
            json.dump(snap, f, indent=1, ensure_ascii=False)
    print(f'Wrote {rel(out)} · {snap["status"]} · go-live {snap["go_live"]["forecast"]} (target {snap["go_live"]["target"]})'
          + (f' · snapshot {rel(save)}' if save != 'none' else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
