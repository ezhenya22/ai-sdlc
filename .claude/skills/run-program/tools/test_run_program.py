#!/usr/bin/env python3
"""Self-test for run-program on its fixtures (examples/). Exit 0 = all pass.

  cd .claude/skills/run-program && uv run --with pyyaml python3 -I tools/test_run_program.py

Covers: check_plan (perfect, broken = each PR rule once, seed, judgment merge), critical_path, change_impact,
needs-attention, nudges (caps, changes only, time zones, day off) and the refusing sender, build_dashboard
(tabs, footer, sources, snapshot diff, determinism, the committed seed render), check_rollout (perfect, broken =
each RO rule once) and plan-program's slice_to_plan. Every test works in a temp folder; nothing is sent anywhere.
The tests named review_* are the regression tests for the independent review of 2026-11-28 (findings C1–C10).
"""
import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # importing the tools must not leave __pycache__ in the skill folder (2026-11-30)
sys.path.insert(0, HERE)
import program_lib as P  # noqa: E402
import build_dashboard as B  # noqa: E402
import change_impact as CI  # noqa: E402
import check_plan as CP  # noqa: E402
import check_rollout as CR  # noqa: E402
import critical_path as CPATH  # noqa: E402
import nudges as N  # noqa: E402

EX = os.path.join(HERE, '..', 'examples')
PERFECT, BROKEN, SEED = (os.path.join(EX, p) for p in ('perfect/plan.yaml', 'broken/plan.yaml', 'wave2-seed.yaml'))
RECORDS = os.path.join(EX, 'records')
SLICE_TOOL = os.path.join(HERE, '..', '..', 'plan-program', 'tools', 'slice_to_plan.py')
D = dt.date.fromisoformat
TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


def load(p):
    return P.load(p)[0]


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = fn(*a, **k)
    return code, buf.getvalue()


# ── check_plan ───────────────────────────────────────────────────────────────
@test
def check_perfect_is_clean():
    plan = load(PERFECT)
    c = P.check(plan, P.resolve_today(None, plan)).counts()
    assert c['Fix'] == 0 and c['Check'] == 0, c
    assert quiet(CP.main, [PERFECT, '--quiet'])[0] == 0


@test
def check_broken_fires_each_rule_once():
    plan = load(BROKEN)
    F = P.check(plan, P.resolve_today(None, plan))
    rules = [f['rule'] for f in F.items]
    expected = [f'PR{i:02d}' for i in range(1, 23)]
    assert sorted(rules) == expected, f'got {sorted(rules)}'
    assert quiet(CP.main, [BROKEN, '--quiet'])[0] == 1


@test
def check_seed_has_one_slip():
    plan = load(SEED)
    F = P.check(plan, P.resolve_today(None, plan))
    fixes = [f for f in F.items if f['grade'] == 'Fix']
    assert [(f['rule'], f['where']) for f in fixes] == [('PR09', 'DEP-05')], fixes
    assert P.slips(plan) == [{'id': 'DEP-05', 'need': '2027-02-24', 'promise': '2027-03-02', 'slip_days': 6}]


@test
def check_judgment_merge_verifies_quotes():
    text = open(SEED, encoding='utf-8').read()
    crit = [c for c, _ in CP.criteria()]
    assert crit == [f'J{i}' for i in range(1, 11)], crit
    js = [{'id': 'J4', 'verdict': 'check', 'quote': 'what: Approved comms copy for each org',
           'finding': 'Real quote.', 'suggested': 'x'},
          {'id': 'J5', 'verdict': 'fix', 'quote': 'this sentence is not in the plan', 'finding': 'f', 'suggested': 's'},
          {'id': 'J99', 'verdict': 'pass'}]
    kept, rejected, missing = CP.merge(js, [text])
    assert [k['id'] for k in kept] == ['J4']
    assert {r['id'] for r in rejected} == {'J5', 'J99'}
    assert 'J5' in missing and 'J1' in missing and 'J4' not in missing
    tmp = tempfile.mkdtemp()
    jf = os.path.join(tmp, 'j.json')
    # every pass carries a quote (review-doc's rule, 2026-11-30): one line found in both plans serves the test
    ptext = open(PERFECT, encoding='utf-8').read()
    both = next(l.strip() for l in ptext.splitlines()
                if len(l.strip()) >= 12 and len(l.split()) >= 2 and l.strip() in text)
    json.dump([{'id': c, 'verdict': 'pass', 'quote': both} for c in crit], open(jf, 'w'))
    assert quiet(CP.main, [PERFECT, '--judgments', jf, '--quiet'])[0] == 0      # Ready
    assert quiet(CP.main, [SEED, '--judgments', jf, '--quiet'])[0] == 1         # PR09 Fix blocks Ready
    json.dump([{'id': c, 'verdict': 'pass'} for c in crit], open(jf, 'w'))
    assert quiet(CP.main, [PERFECT, '--judgments', jf, '--quiet'])[0] == 1      # a pass with no quote is rejected


@test
def review_2026_11_30_one_quote_rule_with_review_doc():
    """check_plan's merge and review-doc's merge read a quote the same way: every verdict quotes, case, line breaks
    and curly quotes aside, at least 12 characters and 2 words. The same judgment file passes both or neither."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('_cd_for_test', os.path.join(HERE, '..', '..', 'review-doc', 'tools', 'check_doc.py'))
    cd = importlib.util.module_from_spec(spec); spec.loader.exec_module(cd)
    assert (CP.MIN_QUOTE_CHARS, CP.MIN_QUOTE_WORDS) == (cd.MIN_QUOTE_CHARS, cd.MIN_QUOTE_WORDS)
    for sample in ('Owner:  UAT\n lead', 'It\u2019s \u201cdone\u201d', '  MIXED Case  '):
        assert CP.norm(sample) == cd.norm(sample), sample
    text = open(SEED, encoding='utf-8').read()
    line = next(l.strip() for l in text.splitlines() if len(l.strip()) >= 20 and len(l.split()) >= 3)
    shouted = line.upper().replace(' ', '\n  ')
    kept, rejected, _ = CP.merge([{'id': 'J1', 'verdict': 'pass', 'quote': shouted},
                                  {'id': 'J2', 'verdict': 'pass'},
                                  {'id': 'J3', 'verdict': 'pass', 'quote': 'twelve chars'[:11] + 'x'}], [text])
    why = {r['id']: r['reason'] for r in rejected}
    assert [k['id'] for k in kept] == ['J1'], (kept, why)
    assert 'every verdict needs a quote' in why['J2'] and ('too short' in why['J3'] or 'not found' in why['J3']), why


# ── critical path, change impact, attention ──────────────────────────────────
@test
def critical_path_seed():
    plan = load(SEED)
    res = P.compute(plan, D('2027-02-15'))
    assert res['critical_path'] == ['DEP-05', 'MS-05', 'MS-06', 'MS-07', 'MS-09', 'MS-10'], res['critical_path']
    gl = res['go_live']
    assert (gl['target'], gl['forecast'], gl['shift_days']) == ('2027-04-12', '2027-04-14', 2), gl
    assert all(res['nodes'][n]['float'] == -2 for n in res['critical_path'])
    assert res['nodes']['MS-03']['float'] > 0                       # off the path, has float
    assert res['nodes']['MS-11']['open'] and res['nodes']['MS-11']['uncertain']
    assert P.go_live_status(res)[0] == 'Off track'
    ptg = P.path_to_green(res, plan)
    assert ptg[0]['id'] == 'DEP-05' and ptg[0]['days'] == 2 and '2027-02-28' in ptg[0]['text'], ptg
    code, out = quiet(CPATH.main, [SEED, '--json', '-'])
    assert code == 1 and json.loads(out)['critical_path'][0]['id'] == 'DEP-05'


@test
def critical_path_perfect_and_cycle():
    plan = load(PERFECT)
    res = P.compute(plan, D('2026-06-01'))
    assert P.go_live_status(res)[0] == 'On track' and res['go_live']['shift_days'] == 0
    assert res['critical_path'][-1] == 'MS-06'
    try:
        P.compute(load(BROKEN), D('2026-06-01'))
        raise AssertionError('a cycle must stop the schedule')
    except P.CycleError as e:
        assert set(e.cycle) == {'MS-10', 'MS-11'}
    assert quiet(CPATH.main, [BROKEN])[0] == 2


@test
def change_impact_seed_and_perfect():
    r = CI.impact(load(SEED), D('2027-02-15'), 'CR-01')
    assert r['go_live_shift_days'] == 2, r
    moved = {m['id']: m['days'] for m in r['milestones_moved']}
    assert moved == {'MS-07': 2, 'MS-09': 2, 'MS-10': 2, 'MS-12': None}, moved
    assert 'MS-11' not in moved                                     # open dates never "move"
    p = CI.impact(load(PERFECT), D('2026-06-01'), 'CR-01')
    assert p['go_live_shift_days'] == 0 and [(m['id'], m['days']) for m in p['milestones_moved']] == [('MS-03', 3)]
    assert quiet(CI.main, ['CR-09', SEED])[0] == 2


@test
def attention_each_item_once():
    plan = load(SEED)
    today = D('2027-02-15')
    att = P.attention(plan, P.compute(plan, today), today)
    ids = [a['id'] for a in att]
    assert len(ids) == len(set(ids)), ids
    cat = {a['id']: a['category'] for a in att}
    assert cat['DEP-04'] == 'overdue' and cat['DEP-07'] == 'no promise' and cat['DEP-05'] == 'due in 14 days', cat
    assert 'DEP-01' not in cat                                       # resolved
    blk = P.blocked(plan, P.compute(plan, today), today)
    assert {(b['id'], b['by']) for b in blk} == {('MS-02', 'DEP-04'), ('MS-05', 'DEP-05')}, blk


# ── nudges ───────────────────────────────────────────────────────────────────
def digests(out):
    return sorted(os.path.relpath(p, out) for p in
                  [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(out, 'outbox')) for f in fs])


@test
def nudges_one_digest_changes_only_and_daily_cap():
    plan, out = load(SEED), tempfile.mkdtemp()
    now = dt.datetime(2027, 2, 15, 16, tzinfo=dt.timezone.utc)
    r1 = N.draft(plan, 'seed', out, now=now, fixed_day=D('2027-02-15'))
    drafted = {r['role'] for r in r1 if 'path' in r}
    assert drafted == {'Approvals team engineering lead', 'Requests team engineering lead'}, r1
    text = open(os.path.join(out, 'outbox', '2027-02-15', 'requests-team-engineering-lead.md')).read()
    assert 'DEP-01 resolved' in text and 'Draft, not sent' in text
    r2 = N.draft(plan, 'seed', out, now=now, fixed_day=D('2027-02-15'))
    assert all('path' not in r for r in r2) and any('cap: 1 per day' in r.get('skipped', '') for r in r2)
    r3 = N.draft(plan, 'seed', out, now=now, fixed_day=D('2027-02-16'))
    assert all(r['role'] != 'Approvals team engineering lead' or 'nothing changed' in r.get('skipped', '') for r in r3), r3
    assert len(digests(out)) == 2


@test
def nudges_time_zones_and_day_off():
    plan, out = load(SEED), tempfile.mkdtemp()
    # 2027-02-19 20:00 UTC: Friday in Chicago and LA, already Saturday 01:30 in Kolkata
    now = dt.datetime(2027, 2, 19, 20, tzinfo=dt.timezone.utc)
    res = {r['role']: r for r in N.draft(plan, 'seed', out, now=now)}
    assert 'not a working day in Asia/Kolkata' in res['UAT lead']['skipped'], res['UAT lead']
    assert 'path' in res['Product owner']                           # DEP-07 confirm due 2027-02-19
    # 14:00 in Chicago is after the 08:30 start, so the digest is for Monday's window (review, minor)
    assert '2027-02-22' in res['Product owner']['path'] and res['Product owner']['drafted_on'] == '2027-02-19'
    w = {'time_zone': 'Asia/Kolkata', 'working_hours': '10:00-18:30'}
    local, utc = N.send_window(D('2027-02-20'), w)                  # Saturday → Monday 10:00 IST
    assert (local.date(), utc.strftime('%H:%M')) == (D('2027-02-22'), '04:30'), (local, utc)


@test
def nudges_cap_eight_items():
    plan = load(PERFECT)
    plan['milestones'] += [{'id': f'MS-{20 + i}', 'title': f'Extra {i}', 'workstream': 'WS-02',
                            'owner': 'App engineering lead', 'date': D('2026-06-02'), 'after': ['MS-01']}
                           for i in range(10)]
    out = tempfile.mkdtemp()
    r = [x for x in N.draft(plan, 'p', out, fixed_day=D('2026-06-01')) if x['role'] == 'App engineering lead'][0]
    assert r['items'] == N.MAX_ITEMS == 8 and r['more'] == 2, r
    assert '+2 more on the dashboard' in open(r['path']).read()


@test
def sender_refuses_and_never_sends():
    out = tempfile.mkdtemp()
    d = os.path.join(out, 'x.md')
    open(d, 'w').write('draft')
    code, txt = quiet(lambda: N.send(d, False, out))
    assert code is False and 'REFUSED' in txt and "owner's go" in txt
    code, txt = quiet(lambda: N.send(d, True, out))
    assert code is False and 'kill switch' in txt
    open(os.path.join(out, 'SEND_ENABLED'), 'w').close()
    code, txt = quiet(lambda: N.send(d, True, out))
    assert code is False and 'WOULD SEND' in txt and 'not implemented' in txt
    src = open(os.path.join(HERE, 'nudges.py')).read()
    for mod in ('smtplib', 'urllib', 'requests', 'socket', 'http.client', 'subprocess'):
        assert not re.search(rf'^\s*(import|from)\s+{re.escape(mod)}', src, re.M), f'nudges.py imports {mod}'


# ── dashboard ────────────────────────────────────────────────────────────────
def build(plan, out, *extra):
    return quiet(B.main, [plan, '--repo', RECORDS, '--out', out, *extra])[0]


@test
def dashboard_seed_content():
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, 'index.html')
    assert build(SEED, out, '--previous', os.path.join(EX, 'wave2-previous-snapshot.json'), '--save-snapshot', 'none') == 0
    h = open(out, encoding='utf-8').read()
    for s in ('1 · Exec', '2 · Eng lead', '3 · Owner', '4 · Timeline', '5 · Changes and sources',
              'Independent work, not affiliated with Walmart.', 'DEMO DATA — roles, not people', 'NOT read',
              'Path to green', 'Decisions needed', 'Needs attention', 'Open confirms', 'Change requests',
              'prefers-color-scheme:dark', '"DM Sans",system-ui', '#0053e2', '#001e60', '#ffc220',
              'stories accepted + plan gates passed'):
        assert s in h, f'missing: {s}'
    # 2026-12-05: the critical path is a row of short-name chips (ids in data-pin); dates read "15 Mar"; a dependency
    # row reads "what · from → to · needed · status"
    assert re.findall(r'data-pin="([^"]+)"', h) == ['DEP-05', 'MS-05', 'MS-06', 'MS-07', 'MS-09', 'MS-10']
    t = seen(h)
    for s in ('no committed date · Product owner', 'confirm — Product owner, by 15 Mar',
              'CloudOps → Integrations team 24 Feb', 'Go-live forecast 12 Apr → 14 Apr (+2 d)'):
        assert s in t, f'missing: {s}'
    assert not re.search(r'\d{4}-\d{2}-\d{2}', t), 'an ISO date is left in visible text'
    assert 'Everyday Sans' not in h and not re.search(r'(src|href)="https?:', h), 'page must be self-contained'
    deps_table = h[h.index('Dependencies (each once)'):h.index('</section>', h.index('Dependencies (each once)'))]
    assert deps_table.count('<span class="chip id">DEP-05</span>') == 1    # each dependency once
    assert re.search(r'<b>1 of 8</b>', h) and re.search(r'<b>4 of 5</b>', h)


@test
def dashboard_2026_12_11_owner_filter():
    """2026-12-11 (owner: "add them"): one Owner select lists Everyone plus every workstream (owner role · name); every
    row in the Eng lead, Owner and Timeline lists carries the workstream it belongs to (a milestone's own, a
    dependency's owing side, a confirm's answering one or '' when no workstream answers for it), and the script filters
    on it together with the search box and the Open / Critical switch."""
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, 'index.html')
    assert build(SEED, out, '--previous', os.path.join(EX, 'wave2-previous-snapshot.json'), '--save-snapshot', 'none') == 0
    h = open(out, encoding='utf-8').read()
    plan = load(SEED)
    opts = re.findall(r'<option value="([^"]*)">([^<]*)</option>', h[h.index('id="ownf"'):h.index('</select>')])
    assert opts[0] == ('', 'Everyone') and [v for v, _ in opts[1:]] == [w['id'] for w in plan['workstreams']], opts
    known = {w['id'] for w in plan['workstreams']} | {''}
    for view in ('v-eng', 'v-owner', 'v-timeline'):
        part = h[h.index(f'id="{view}"'):]
        part = part[:part.index('</section>')]
        if view == 'v-owner':                          # gates and change requests belong to no workstream: they stay
            part = part[part.index('Open confirms'):]
        tags = re.findall(r'<details class="(?:row|g-row)[^"]*"[^>]*>', part)
        assert tags and all('data-ws="' in t for t in tags), f'{view}: a row without data-ws'
        assert {re.search(r'data-ws="([^"]*)"', t).group(1) for t in tags} <= known, view
    js = h[h.rindex('<script>'):]
    assert "(!OWN||!r.hasAttribute('data-ws')||r.getAttribute('data-ws')===OWN)" in js and 'APPLY.push(apply)' in js
    ws = {'WS-01': {'owner': 'Product owner', 'name': 'Product', 'people': ['Pat Doe']}, 'WS-05': {'owner': 'Panel lead', 'name': 'Interview panel'}}
    assert [B.ws_for_who(ws, w) for w in ('Pat Doe', 'Panel lead (by 2026-12-04)', 'The panel', 'Enablement lead')] == ['WS-01', 'WS-05', 'WS-05', '']


@test
def dashboard_snapshot_diff_and_determinism():
    tmp = tempfile.mkdtemp()
    a, b, snap = (os.path.join(tmp, f) for f in ('a.html', 'b.html', 'snap.json'))
    assert build(PERFECT, a, '--previous', snap) == 0
    assert 'First build' in open(a).read() and os.path.exists(snap)
    assert build(PERFECT, b, '--previous', snap) == 0
    hb = open(b).read()
    assert 'Nothing changed since the build of 1 Jun' in hb
    assert build(PERFECT, a, '--previous', snap) == 0 and open(a).read() == hb   # same inputs, same page
    assert 'G4' in hb and 'passed 29 May' in seen(hb) and 'Whether recurring bookings are in MVP 1' in hb


@test
def dashboard_committed_seed_render_is_current():
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, 'w.html')
    assert build(SEED, out, '--previous', os.path.join(EX, 'wave2-previous-snapshot.json'), '--save-snapshot', 'none') == 0
    fresh = open(out, encoding='utf-8').read()
    committed = open(os.path.join(EX, 'wave2-dashboard.html'), encoding='utf-8').read()
    assert fresh == committed, 'examples/wave2-dashboard.html is stale: rerender it (see HOWTO.md)'


@test
def dashboard_without_records_says_so():
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, 'n.html')
    assert quiet(B.main, [SEED, '--no-records', '--out', out, '--save-snapshot', 'none'])[0] == 0
    h = open(out).read()
    assert '--no-records was given' in h and 'gate records not read' in h


# ── rollout + slice ──────────────────────────────────────────────────────────
@test
def rollout_perfect_and_broken():
    good = open(os.path.join(RECORDS, 'docs', 'travel-wave2', '05-rollout.md'), encoding='utf-8').read()
    c = CR.check(good, D('2027-02-15')).counts()
    assert c['Fix'] == 0 and c['Check'] == 0, c
    bad = open(os.path.join(EX, 'broken', '05-rollout.md'), encoding='utf-8').read()
    rules = sorted(f['rule'] for f in CR.check(bad, D('2026-06-01')).items)
    assert rules == [f'RO{i:02d}' for i in range(1, 9)], rules
    tpl = open(os.path.join(HERE, '..', '..', 'plan-program', 'assets', 'rollout_template.md'), encoding='utf-8').read()
    assert {f['rule'] for f in CR.check(tpl, D('2026-06-01')).items} >= {'RO01', 'RO03'}   # the empty template is not done


@test
def slice_to_plan_skeleton_is_flagged_until_filled():
    p = subprocess.run([sys.executable, SLICE_TOOL, os.path.join(RECORDS, 'docs', 'travel-wave2', '03-mvp-slice.md'),
                        '--start', '2', '--after', 'MS-01'], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    sk = P.yaml.safe_load(p.stdout)['milestones']
    assert [m['id'] for m in sk] == [f'MS-{i:02d}' for i in range(2, 8)]
    by = {m['stories'][0]: m for m in sk}
    assert by['ST-22']['after'] == ['MS-02'] and by['ST-21']['after'] == ['MS-01'] and by['ST-26']['after'] == ['MS-03']
    plan = load(PERFECT)
    plan['milestones'] = [plan['milestones'][0]] + sk
    plan['go_live'] = 'MS-07'
    rules = {f['rule'] for f in P.check(plan, D('2026-06-01')).items if f['grade'] == 'Fix'}
    assert {'PR03', 'PR06', 'PR07'} <= rules, rules                  # owners, dates, unmapped workstream


# ── regression tests for the review of 2026-11-28 (section C) ────────────────
WS3 = """
schema: plan-program/1
program: T
product: T
app: t
workstreams:
  - {id: WS-01, name: Product, owner: Product owner, time_zone: America/Chicago, working_hours: "09:00-17:00"}
  - {id: WS-02, name: Eng, owner: Engineering lead, time_zone: America/Los_Angeles, working_hours: "09:00-17:00"}
  - {id: WS-03, name: Ops, owner: Cloud operations lead, time_zone: Asia/Kolkata, working_hours: "10:00-18:30"}
"""


def mini(body):
    """A three-workstream plan with the given milestones, dependencies and change requests."""
    return P.yaml.safe_load(WS3 + textwrap.dedent(body))


def rules(plan, today, gates=None, grade=None):
    return sorted((f['rule'], f['where']) for f in P.check(plan, D(today), gates).items if not grade or f['grade'] == grade)


def write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


def page(plan_path, *extra, repo=RECORDS):
    out = os.path.join(tempfile.mkdtemp(), 'p.html')
    code = quiet(B.main, [plan_path, '--repo', repo, '--out', out, '--save-snapshot', 'none', *extra])[0]
    assert code == 0, f'build_dashboard exited {code}'
    return open(out, encoding='utf-8').read()


def seen(h):
    """The page as a reader sees it: tags removed, entities decoded, white space collapsed. Dates read "3 Dec"
    (the ISO date lives in <time datetime>), and a row is an id chip followed by a few words (2026-12-05)."""
    import html as _html
    h = re.sub(r'</?time[^>]*>', '', re.sub(r'<(style|script)[^>]*>.*?</\1>', ' ', h, flags=re.S))
    return re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', h)))


def kpi(h, label):
    """The big value of one KPI tile on the Exec tab, tags removed."""
    m = re.search(r'<div class="kpi[^"]*"><span>' + re.escape(label) + r'</span><b>(.*?)</b><i>(.*?)</i></div>', h)
    assert m, f'no KPI {label!r}'
    return re.sub(r'<[^>]+>', '', m.group(1)), re.sub(r'<[^>]+>', '', m.group(2))


SEED_PREVIOUS = os.path.join(EX, 'wave2-seed-previous.yaml')
PREV_SNAPSHOT = os.path.join(EX, 'wave2-previous-snapshot.json')


@test
def review_c1_previous_snapshot_is_honest_and_reproducible():
    # the committed snapshot is exactly what the tool writes from the one-week-earlier plan, as of 2027-02-08
    tmp = tempfile.mkdtemp()
    snap = os.path.join(tmp, 's.json')
    assert quiet(B.main, [SEED_PREVIOUS, '--repo', RECORDS, '--out', os.path.join(tmp, 'p.html'),
                          '--previous', os.path.join(tmp, 'none.json'), '--save-snapshot', snap])[0] == 0
    fresh, committed = json.load(open(snap)), json.load(open(PREV_SNAPSHOT))
    assert fresh == committed, 'examples/wave2-previous-snapshot.json is stale: rebuild it (see HOWTO.md)'
    built = D(committed['built'])
    assert built == D('2027-02-08')
    dates = [m['done'] for m in committed['milestones'].values()] + list(committed['gates'].values())
    assert all(d is None or D(d) <= built for d in dates), f'the snapshot holds an event after its build date: {dates}'
    assert committed['milestones']['MS-01']['done'] is None and not committed['gates'].get('G4')
    h = page(SEED, '--previous', PREV_SNAPSHOT)
    for line in ('MS-01 done 12 Feb', 'G4 passed 12 Feb', 'DEP-01 promised → resolved', 'CR-01 raised, proposed'):
        assert line in seen(h), f'the change list omits: {line}'


@test
def review_c1_done_or_gate_date_after_today_is_a_fix():
    plan = load(SEED)
    assert ('PR20', 'MS-01') in rules(plan, '2027-02-08', grade='Fix')          # done 2027-02-12, checked on 02-08
    assert ('PR20', 'DEP-01') in rules(plan, '2027-02-08', grade='Fix')         # resolved 2027-02-12
    assert not [r for r in rules(plan, '2027-02-15') if r[0] == 'PR20']
    gates = P.read_gates(os.path.join(RECORDS, 'docs', 'travel-wave2'), D('2027-02-08'))
    assert gates['G4']['passed'] is False and gates['G4']['future'] == ['2027-02-12'] and gates['G3']['passed']
    assert ('PR20', 'G4') in rules(load(SEED_PREVIOUS), '2027-02-08', gates, 'Fix')
    assert quiet(CP.main, [SEED_PREVIOUS, '--repo', RECORDS, '--quiet'])[0] == 1    # the CLI reads the gate records
    assert quiet(CP.main, [SEED_PREVIOUS, '--no-records', '--quiet'])[0] == 0
    # the schedule does not believe a future done date either
    res = P.compute(plan, D('2027-02-08'))
    assert res['nodes']['MS-01']['done'] is None and res['nodes']['DEP-01']['status'] == 'promised'


@test
def review_c2_metrics_count_checkers_only_and_each_draft_once():
    tmp = tempfile.mkdtemp()
    # the shape of the real metrics/run_metrics.json: a spike with defects_found, makers without defects_caught,
    # several reviews of one draft, gate entries with defects_caught 0
    rows = [{'date': '2026-11-23', 'stage': '0 risk spike', 'skill': None, 'defects_found': 3},
            {'date': '2026-11-23', 'stage': '1 Frame', 'skill': 'frame-problem', 'minutes': 80, 'fix_first': 1, 'fix_final': 0},
            {'date': '2026-11-23', 'stage': '1 Frame', 'skill': 'review-doc', 'minutes': 3, 'fix_first': 0, 'fix_final': 0, 'defects_caught': 6},
            {'date': '2026-11-23', 'stage': '1 Frame', 'skill': 'review-doc', 'minutes': 4, 'fix_first': 0, 'fix_final': 0, 'defects_caught': 8},
            {'date': '2026-11-23', 'stage': '1 Frame', 'skill': 'gate-G1', 'minutes': 12, 'defects_caught': 0},
            {'date': '2026-11-29', 'stage': '2 Define', 'skill': 'write-prd', 'minutes': 106, 'fix_first': 1, 'fix_final': 0, 'defects_caught': 4},
            {'date': '2026-11-29', 'stage': '2 Define', 'skill': 'review-doc', 'minutes': 12, 'fix_first': 1, 'fix_final': 1, 'defects_caught': 21},
            {'date': '2026-11-29', 'stage': '4 Plan MVP 1', 'skill': 'run-program', 'minutes': 3, 'fix_first': 2, 'fix_final': 1, 'defects_caught': 2},
            {'date': '2026-11-29', 'stage': '4 Plan MVP 1', 'skill': 'run-program', 'minutes': 3, 'fix_first': 1, 'fix_final': 0, 'defects_caught': 1},
            {'date': '2026-12-25', 'stage': '5 Build', 'skill': 'review-code', 'minutes': 9, 'defects_caught': 50}]
    mp = write(tmp, 'run_metrics.json', json.dumps(rows))
    m = B.read_metrics(mp, 'travel', labeled=False, today=D('2026-11-29'))
    assert m['defects'] == 6 + 8 + 21 + 2 + 1 == 38, m      # checker rows only: no spike (3), no maker (4), no future (50)
    assert m['checker_runs'] == 5 and m['future'] == 1 and m['runs'] == 9
    assert (m['fix_first'], m['fix_final'], m['drafts']) == (1 + 1 + 2, 0 + 0 + 0, 3), m    # 2 maker drafts + the plan
    assert m['minutes'] == 80 + 3 + 4 + 12 + 106 + 12 + 3 + 3
    # the fixture file: the rooms rows give 10 defects (not 12) and 6 Fix on first drafts (not 10)
    fx = os.path.join(RECORDS, 'metrics', 'run_metrics.json')
    r = B.read_metrics(fx, 'rooms', labeled=True, today=D('2026-06-01'))
    assert (r['runs'], r['defects'], r['fix_first'], r['drafts']) == (5, 10, 6, 3), r
    # a labeled seed shows only rows labeled for it; unlabeled rows never leak into a labeled page
    assert B.read_metrics(mp, 'travel-wave2', labeled=True, today=D('2027-02-15'))['runs'] == 0
    h = page(SEED, '--previous', PREV_SNAPSHOT)
    assert '5 recorded runs · 108 minutes · 10 defects caught by checkers (3 checker runs) · Fix on first drafts 4 → after review 0 (3 drafts)' in h
    assert '122 minutes' not in h and '12 defects' not in h                    # the rooms fixture's numbers
    repo = tempfile.mkdtemp()
    shutil.copytree(os.path.join(RECORDS, 'docs'), os.path.join(repo, 'docs'))
    write(repo, 'metrics/run_metrics.json', json.dumps([r for r in json.load(open(fx)) if r['app'] == 'rooms']))
    h2 = page(SEED, repo=repo)
    assert 'No metrics entries are labeled for travel-wave2: no metrics line is shown.' in h2 and 'recorded runs' not in h2


@test
def review_c3_new_work_starts_no_earlier_than_today():
    plan = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: G4 locked, workstream: WS-01, owner: Product owner, date: 2027-01-04, done: 2027-01-04}
          - {id: MS-02, title: Stories accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01, after: [MS-01]}
          - {id: MS-03, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-10, after: [MS-02]}
        change_requests:
          - id: CR-01
            title: New scope, 30 days of work
            raised_by: Product owner
            raised: 2027-02-15
            status: proposed
            changes:
              - new_milestone: {id: MS-04, title: New scope accepted, workstream: WS-02, owner: Engineering lead, days: 30, after: [MS-01]}
                before: [MS-03]
        """)
    r = CI.impact(plan, D('2027-02-15'), 'CR-01')
    moved = {m['id']: m for m in r['milestones_moved']}
    assert moved['MS-04']['after'] == '2027-03-17', moved            # today + 30, not the done predecessor + 30
    assert r['go_live_shift_days'] == 16 and r['go_live_after'] == '2027-03-26', r
    assert 'no change' not in CI.shift_words(r)
    # days added to a milestone that is already late land after today
    late = mini("""
        go_live: MS-02
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01}
          - {id: MS-02, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-01]}
        change_requests:
          - {id: CR-01, title: Five more days, raised_by: Product owner, raised: 2027-03-08, status: proposed,
             changes: [{milestone: MS-01, add_days: 5}]}
        """)
    r = CI.impact(late, D('2027-03-10'), 'CR-01')
    assert r['go_live_shift_days'] == 5 and {m['id']: m['days'] for m in r['milestones_moved']} == {'MS-01': 5, 'MS-02': 5}, r


@test
def review_c3_days_on_an_open_milestone_move_every_dated_successor():
    plan = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: G4 locked, workstream: WS-01, owner: Product owner, date: 2027-01-04, done: 2027-01-04}
          - {id: MS-02, title: Stories accepted, workstream: WS-02, owner: Engineering lead, after: [MS-01],
             open: "confirm — Engineering lead, by 2027-02-20"}
          - {id: MS-03, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-10, after: [MS-02]}
        change_requests:
          - {id: CR-01, title: Thirty more days, raised_by: Product owner, raised: 2027-02-15, status: proposed,
             changes: [{milestone: MS-02, add_days: 30}]}
        """)
    r = CI.impact(plan, D('2027-02-15'), 'CR-01')
    assert r['go_live_shift_days'] == 30 and [(m['id'], m['days']) for m in r['milestones_moved']] == [('MS-03', 30)], r
    words = CI.shift_words(r)
    assert words.startswith('at least 30 days later') and 'MS-02' in words, words     # a floor, and it says why
    # an open go-live: not scored, the reason is said, never "no change"
    plan['milestones'][2].pop('date')
    plan['milestones'][2]['open'] = 'confirm — Product owner, by 2027-02-20'
    r = CI.impact(plan, D('2027-02-15'), 'CR-01')
    assert r['go_live_shift_days'] is None and r['scored'] is False and r['earliest_go_live_shift_days'] == 30, r
    words = CI.shift_words(r)
    assert 'no committed date: impact cannot be computed' in words and 'no change' not in words, words
    code, out = quiet(CI.main, ['CR-01', write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True)),
                                '--today', '2027-02-15'])
    assert code == 0 and 'not scored' in out and 'no change' not in out, out
    # hand-verified 2026-11-29, under test since 2026-11-30: a CR whose changes are null, empty or name nothing that
    # applies is "not scored", never "no change"
    plan['milestones'][2].pop('open')
    plan['milestones'][2]['date'] = '2027-03-10'
    for none in (None, []):
        plan['change_requests'][0]['changes'] = none
        r = CI.impact(plan, D('2027-02-15'), 'CR-01')
        words = CI.shift_words(r)
        assert r['scored'] is False and r['go_live_shift_days'] is None and 'names no change that can be applied' in words \
            and 'no change' not in words.replace('names no change', ''), (none, r, words)
    # work added to a milestone that is done is refused, not silently dropped
    plan['change_requests'][0]['changes'] = [{'milestone': 'MS-01', 'add_days': 3}]
    assert ('PR18', 'CR-01') in rules(plan, '2027-02-15', grade='Fix')
    try:
        CI.impact(plan, D('2027-02-15'), 'CR-01')
        raise AssertionError('days on a done milestone must be refused')
    except ValueError as e:
        assert 'done' in str(e)


@test
def review_c4_an_overdue_milestone_before_an_open_one_pushes_go_live():
    plan = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01}
          - {id: MS-02, title: UAT pass, workstream: WS-02, owner: Engineering lead, after: [MS-01],
             open: "confirm — Engineering lead, by 2027-04-10"}
          - {id: MS-03, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-02]}
        """)
    res = P.compute(plan, D('2027-03-19'))                           # MS-01 is 18 days overdue and still open
    gl = res['go_live']
    assert (gl['forecast'], gl['shift_days'], gl['uncertain']) == ('2027-04-07', 18, True), gl
    assert [res['nodes'][k]['float'] for k in ('MS-01', 'MS-02', 'MS-03')] == [-18, -18, -18]
    st = P.program_status(res)
    assert st['status'] == 'Off track' and 'at least 18 days' in st['why'], st
    code, out = quiet(CPATH.main, [write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True)), '--today', '2027-03-19'])
    assert code == 1 and '2027-04-07 or later' in out and 'forecast open' in out, out   # MS-02 is never given a date
    # nothing late: the same plan on 2027-02-01, and with MS-01 done on time, is on its date (At risk: an open date)
    assert P.compute(plan, D('2027-02-01'))['go_live']['shift_days'] == 0
    plan['milestones'][0]['done'] = D('2027-03-01')
    res = P.compute(plan, D('2027-03-10'))
    assert res['go_live']['shift_days'] == 0 and P.program_status(res)['status'] == 'At risk', res['go_live']
    # the open milestone itself done late still holds go-live back
    plan['milestones'][1]['done'] = D('2027-03-25')
    assert P.compute(plan, D('2027-03-26'))['go_live']['forecast'] >= '2027-03-26'


@test
def review_c4_an_uncommitted_go_live_is_a_question_not_a_date():
    plan = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01}
          - {id: MS-03, title: Live, workstream: WS-01, owner: Product owner, after: [MS-01],
             open: "confirm — Product owner, by 2027-02-10"}
        """)
    res = P.compute(plan, D('2027-03-09'))
    gl = res['go_live']
    assert gl['forecast'] is None and gl['shift_days'] is None and gl['confirm_who'] == 'Product owner', gl
    assert gl['confirm_by'] == '2027-02-10' and gl['owner'] == 'Product owner'
    assert P.program_status(res)['status'] == 'Unknown'
    path = write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
    code, out = quiet(CPATH.main, [path, '--today', '2027-03-09'])
    head = out.splitlines()[0]
    assert code == 1 and 'no committed date' in head and 'owner: Product owner' in head, head
    assert not re.search(r'forecast \d{4}-\d{2}-\d{2}', head), head
    h = page(path, '--today', '2027-03-09', '--no-records')
    assert kpi(h, 'Go-live') == ('no committed date', 'Product owner owes it by 10 Feb (overdue)'), kpi(h, 'Go-live')
    assert 'Go-live forecast' not in h
    # the plan template's first state: every milestone open, nothing dated
    first = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: G4 locked, workstream: WS-01, owner: Product owner, open: "confirm — Product owner, by 2026-12-01", gate: G4}
          - {id: MS-02, title: Stories accepted, workstream: WS-02, owner: Engineering lead, after: [MS-01], open: "confirm — Engineering lead, by 2026-12-02"}
          - {id: MS-03, title: Go-live, workstream: WS-01, owner: Product owner, after: [MS-02], open: "confirm — Product owner, by 2026-12-03"}
        """)
    res = P.compute(first, D('2026-11-29'))
    assert res['go_live']['forecast'] is None and P.program_status(res)['status'] == 'Unknown'
    att = {a['id']: a['category'] for a in P.attention(first, res, D('2026-11-29'))}
    assert att == {'MS-01': 'due in 14 days', 'MS-02': 'due in 14 days', 'MS-03': 'due in 14 days'}, att
    assert [p['id'] for p in P.path_to_green(res, first)] == ['MS-01', 'MS-02', 'MS-03']
    assert rules(first, '2026-11-29', grade='Fix') == []


GATE_REAL_SHAPE = """# Gate G2
| | |
|---|---|
| Date | 2026-11-28 (the owner's words) · record written 2026-11-29 |
| Decided by | Product owner |
| Decision | **Approved as written. The 7 Checks are carried as condition C4.** |

## Addendum, 2026-11-29
| | |
|---|---|
| Date | 2026-11-29 |
| Decision | **Approved. Condition C4 is closed.** |
"""


@test
def review_c5_a_gate_is_passed_only_by_a_dated_approval():
    def state(decision, date='2027-02-03', today='2027-06-01'):
        row = f'| Date | {date} |\n' if date else ''
        return P.gate_state(P.parse_gate(f'# Gate\n| | |\n|---|---|\n{row}| Decision | {decision} |\n'), D(today))
    for words in ('Sent back; cannot be approved until Fix is 0', 'Pending: to be approved after UAT', 'Not approved',
                  'No-go', 'Go / no-go pending', 'Approval pending', 'Rejected'):
        assert state(words)['passed'] is False, words
    for words in ('**Approved**', 'Approved, with conditions carried into the PRD', 'Approved as it stands; no v7', 'Go', 'Passed'):
        assert state(words)['passed'] is True, words
    assert state('**Approved**', date=None)['passed'] is False        # an approval with no date is not a passed gate
    assert state('**Approved**', date=None)['why_not'] == 'approval has no date'
    st = P.gate_state(P.parse_gate(GATE_REAL_SHAPE), D('2026-11-29'))
    assert st['passed'] and st['date'] == '2026-11-28' and st['last_decided'] == '2026-11-29' and st['decisions'] == 2, st
    reopened = GATE_REAL_SHAPE + '\n| Date | 2026-12-01 |\n| Decision | Sent back: Fix 2 |\n'
    assert P.gate_state(P.parse_gate(reopened), D('2026-12-02'))['passed'] is False
    # the page: two approved records, one sent back, one pending with no date
    repo = tempfile.mkdtemp()
    for g, d in (('G1', '2027-01-11'), ('G2', '2027-01-22')):
        write(repo, f'docs/travel-wave2/gates/{g}.md', f'| Date | {d} |\n| Decision | **Approved** |\n')
    write(repo, 'docs/travel-wave2/gates/G3.md', '| Date | 2027-02-03 |\n| Decision | Sent back; cannot be approved until Fix is 0 |\n')
    write(repo, 'docs/travel-wave2/gates/G5.md', '| Decided by | Product owner |\n| Decision | Pending: to be approved after UAT |\n')
    h = page(SEED, repo=repo)
    assert kpi(h, 'Gates passed')[0] == '2 of 5', kpi(h, 'Gates passed')
    assert 'passed None' not in h and '>not passed</span>' in h and 'Why decision is not an approval' in seen(h)   # the chip; the reason in the row's fold
    assert 'MS-01 is marked done in the plan (12 Feb), but docs/travel-wave2/gates/G4.md records no dated approval' in seen(h)
    assert kpi(h, 'Outcomes done')[0] == '0 of 8'                     # G4 is not an outcome until its record says so
    # the real records, when this folder sits in the repo (read-only)
    real = os.path.join(P.find_repo(HERE), 'docs', 'travel', 'gates')
    if os.path.exists(os.path.join(real, 'G1.md')) and os.path.exists(os.path.join(real, 'G2.md')):
        g = P.read_gates(os.path.dirname(real), D('2026-11-29'))
        assert g['G1']['passed'] and g['G1']['date'] == '2026-11-23', g['G1']
        # G2: approved 2026-11-28, then three addenda (v5, v6, v7: 2026-11-29); the first approval's date stands
        assert g['G2']['passed'] and g['G2']['date'] == '2026-11-28' and g['G2']['decisions'] == 4 \
            and g['G2']['last_decided'] == '2026-11-29', g['G2']


@test
def review_c6_path_to_green_lists_only_work_that_can_still_move():
    plan = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: Design accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01, done: 2027-03-08}
          - {id: MS-02, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-10, after: [MS-01]}
          - {id: MS-03, title: Live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-02]}
        """)
    res = P.compute(plan, D('2027-03-09'))
    ptg = P.path_to_green(res, plan)
    done = [p for p in ptg if p['id'] == 'MS-01']
    assert done and done[0]['movable'] is False and done[0]['days'] == 0 and 'must finish' not in done[0]['text'], ptg
    assert 'finished 2027-03-08' in done[0]['text'] and 'spent' in done[0]['text']
    asks = [p for p in ptg if 'must finish by' in p['text']]
    assert [p['id'] for p in asks] == ['MS-02'] and asks[0]['days'] == 7 and 'by 2027-03-10' in asks[0]['text'], asks
    for p in ptg:                                                    # nobody is asked to finish before today
        for d in re.findall(r'must (?:finish|land) by (\d{4}-\d{2}-\d{2})', p['text']):
            assert D(d) >= D('2027-03-09'), p
    # when the days cannot be won back any more, it says so instead of naming a past date
    res = P.compute(plan, D('2027-03-27'))
    texts = ' '.join(p['text'] for p in P.path_to_green(res, plan))
    assert 'cannot be won back' in texts and not re.search(r'by 2027-03-(0\d|1\d|2[0-6])', texts), texts
    # no go-live: Unknown, and the page does not claim there is nothing to recover
    del plan['go_live']
    path = write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
    h = page(path, '--today', '2027-03-09', '--no-records')
    assert 'No path to compute: the plan names no go-live milestone.' in h and 'Nothing to recover' not in h
    assert kpi(h, 'Status')[0] == 'Unknown'


@test
def review_c7_critical_means_zero_or_negative_float_and_ties_are_shown():
    plan = mini("""
        go_live: MS-02
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01}
          - {id: MS-02, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-01]}
        dependencies:
          - {id: DEP-01, from: WS-03, owed_to: WS-02, what: Hosting, need: 2027-02-20, promise: 2027-02-10, status: promised, blocks: [MS-01]}
        """)
    res = P.compute(plan, D('2027-02-01'))
    assert res['nodes']['DEP-01']['float'] == 10 and 'DEP-01' not in res['critical'] and 'DEP-01' not in res['critical_path']
    assert res['critical_path'] == ['MS-01', 'MS-02']
    path = write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
    h = page(path, '--today', '2027-02-01', '--no-records')
    row = h[h.index('>DEP-01<', h.index('id="deps"')):]
    assert 'critical' not in row[:row.index('</details>')]
    # two chains tied at zero float: both are critical, the second is shown as a tied chain
    tie = mini("""
        go_live: MS-03
        milestones:
          - {id: MS-01, title: Left accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-10}
          - {id: MS-02, title: Right accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-10}
          - {id: MS-03, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-01, MS-02]}
        """)
    res = P.compute(tie, D('2027-02-01'))
    assert set(res['critical']) == {'MS-01', 'MS-02', 'MS-03'} and res['critical_path'] == ['MS-01', 'MS-03'], res['critical_path']
    assert res['critical_branches'] == [{'chain': ['MS-02', 'MS-03'], 'joins': 'MS-03', 'float_days': 0, 'tied': True}]
    code, out = quiet(CPATH.main, [write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(tie, allow_unicode=True)), '--today', '2027-02-01'])
    assert code == 0 and 'Tied chain (float 0 d, joins the path at MS-03)' in out and 'Right accepted' in out, out
    # the seed: the verified path is unchanged; DEP-09 (float 0) is also critical and is listed, not tied
    seed = P.compute(load(SEED), D('2027-02-15'))
    assert seed['critical_branches'] == [{'chain': ['DEP-09', 'MS-09'], 'joins': 'MS-09', 'float_days': 0, 'tied': False}]
    assert all(seed['nodes'][k]['float'] <= 0 for k in seed['critical'])
    assert all(n['float'] is None or n['float'] > 0 for k, n in seed['nodes'].items() if k not in seed['critical'])


@test
def review_c8_one_status_never_on_track_beside_an_overdue_item():
    plan = mini("""
        go_live: MS-02
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01}
          - {id: MS-02, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-01]}
        dependencies:
          - {id: DEP-01, from: WS-03, owed_to: WS-02, what: Hosting, need: 2027-02-20, promise: 2027-01-25, status: promised, blocks: [MS-01]}
        """)
    today = D('2027-02-01')                                          # the promise of 01-25 is broken, the need is not yet due
    res = P.compute(plan, today)
    att = P.attention(plan, res, today)
    assert [(a['id'], a['category']) for a in att] == [('DEP-01', 'overdue')], att
    st = P.program_status(res)
    assert st['status'] == 'At risk' and 'DEP-01 (promised 2027-01-25)' in st['why'], st
    assert P.go_live_status(res) == (st['status'], st['why'])        # the short form is the same function
    assert [b['by'] for b in P.blocked(plan, res, today)] == ['DEP-01']
    path = write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
    assert json.loads(quiet(CPATH.main, [path, '--today', '2027-02-01', '--json', '-'])[1])['status'] == 'At risk'
    assert kpi(page(path, '--today', '2027-02-01', '--no-records'), 'Status')[0] == 'At risk'
    # the invariant, over many dates and three plans: an overdue item in the list means the status is not On track
    for p in (plan, load(SEED), load(PERFECT)):
        start = D('2026-05-20') if p is not plan and p.get('app') == 'rooms' else D('2027-01-20')
        for k in range(0, 100, 3):
            day = start + dt.timedelta(days=k)
            r = P.compute(p, day)
            over = [a for a in P.attention(p, r, day) if a['category'] == 'overdue']
            assert not (over and P.program_status(r)['status'] == 'On track'), (day, over)


@test
def review_c9_one_role_with_and_in_its_name_is_one_owner():
    plan = load(PERFECT)
    for item in plan['workstreams'] + plan['milestones']:
        if item['owner'] == 'App engineering lead':
            item['owner'] = 'Research and development lead'
    c = P.check(plan, D('2026-06-01')).counts()
    assert c['Fix'] == 0 and c['Check'] == 0, [f for f in P.check(plan, D('2026-06-01')).items]
    for one in ('Research and development lead', 'Security & compliance officer', 'QA / UAT lead', 'Trust and safety team'):
        assert P.owner_count(one) == 1, one
    for two in ('App engineering lead / QA lead', 'Product owner and QA lead', 'Platform team + Security team', 'Product owner; UAT lead'):
        assert P.owner_count(two) == 2, two
    plan['milestones'][1]['owner'] = ['App engineering lead', 'QA lead']
    assert ('PR04', 'MS-02') in rules(plan, '2026-06-01', grade='Fix')


@test
def review_c9_broken_plans_no_longer_pass():
    def broken(mutate):
        plan = load(PERFECT)
        mutate(plan)
        return rules(plan, '2026-06-01')
    assert ('PR20', 'MS-02') in broken(lambda p: p['milestones'][1].update(done=D('2026-12-31')))
    assert ('PR06', 'DEP-02') in broken(lambda p: p['dependencies'][1].update(promise='confirm — , by 2026-06-10', status='open'))
    assert ('PR06', 'DEP-03') in broken(lambda p: p['dependencies'][2].update(promise='confirm — TBD, by 2026-06-10', status='open'))
    assert ('PR06', 'MS-03') in broken(lambda p: (p['milestones'][2].pop('date'), p['milestones'][2].update(open='confirm — ???, by 2026-06-10')))
    assert ('PR01', 'plan') in broken(lambda p: p.pop('schema'))
    assert ('PR01', 'MS-02') in broken(lambda p: p['milestones'][1].pop('title'))
    assert ('PR01', 'WS-02') in broken(lambda p: p['workstreams'][1].update(name=None))
    orphan = {'id': 'MS-07', 'title': 'Lobby screen', 'workstream': 'WS-01', 'owner': 'Product owner', 'date': D('2026-06-20'), 'after': ['MS-01']}
    assert ('PR21', 'MS-07') in broken(lambda p: p['milestones'].append(orphan))
    after_go_live = dict(orphan, after=['MS-06'], date=D('2026-07-20'))
    assert not [r for r in broken(lambda p: p['milestones'].append(after_go_live)) if r[0] == 'PR21']
    # a change request whose new id is taken, and one that would create a cycle
    def cr(p, nid, after, before):
        p['change_requests'][0]['changes'] = [{'new_milestone': {'id': nid, 'title': 'x', 'workstream': 'WS-02',
                                                                 'owner': 'App engineering lead', 'days': 2, 'after': after}, 'before': before}]
    assert ('PR02', 'CR-01') in broken(lambda p: cr(p, 'DEP-01', ['MS-05'], ['MS-02']))
    assert ('PR02', 'CR-01') in broken(lambda p: cr(p, 'MS-03', ['MS-01'], ['MS-04']))
    assert ('PR08', 'CR-01') in broken(lambda p: cr(p, 'MS-07', ['MS-05'], ['MS-02']))
    assert not [r for r in broken(lambda p: cr(p, 'MS-07', ['MS-02'], ['MS-05'])) if r[1] == 'CR-01']
    for nid, after, before, word in (('DEP-01', ['MS-05'], ['MS-02'], 'already used'), ('MS-07', ['MS-05'], ['MS-02'], 'cycle')):
        plan = load(PERFECT)
        cr(plan, nid, after, before)
        path = write(tempfile.mkdtemp(), 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(io.StringIO()):
            code = CI.main(['CR-01', path])
        assert code == 2 and word in buf.getvalue(), (code, buf.getvalue())      # refused with the reason, not a traceback
        assert 'CR-01: impact not computed' in page(path)                       # and the page says so


@test
def review_c9_malformed_input_is_a_finding_never_a_traceback():
    def run_all(plan):
        tmp = tempfile.mkdtemp()
        path = write(tmp, 'p.yaml', P.yaml.safe_dump(plan, allow_unicode=True))
        codes = [quiet(CP.main, [path, '--today', '2027-01-01', '--no-records'])[0],
                 quiet(CPATH.main, [path, '--today', '2027-01-01'])[0],
                 quiet(B.main, [path, '--today', '2027-01-01', '--no-records', '--out', os.path.join(tmp, 'p.html'), '--save-snapshot', 'none'])[0],
                 quiet(N.main, [path, '--today', '2027-01-01', '--out', os.path.join(tmp, 'n')])[0],
                 quiet(CI.main, ['CR-01', path, '--today', '2027-01-01'])[0]]
        assert all(c in (0, 1, 2) for c in codes), codes
        return codes
    base = """
        go_live: MS-02
        milestones:
          - {id: MS-01, title: Build accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-01, stories: [ST-01]}
          - {id: MS-02, title: Go-live, workstream: WS-01, owner: Product owner, date: 2027-03-20, after: [MS-01]}
        dependencies:
          - {id: DEP-01, from: WS-03, owed_to: WS-02, what: Hosting, need: 2027-02-20, promise: 2027-02-10, status: promised, blocks: [MS-01]}
        change_requests:
          - {id: CR-01, title: More, raised_by: Product owner, raised: 2026-12-30, status: proposed, changes: [{milestone: MS-01, add_days: 2}]}
        """
    assert run_all(mini(base))[0] == 0
    crash = mini(base)
    crash['milestones'][0]['workstream'] = ['WS-02']                 # the reviewer's first crash
    assert ('PR22', 'MS-01') in rules(crash, '2027-01-01', grade='Fix')
    assert run_all(crash)[0] == 1
    crash2 = mini(base)                                              # the reviewer's second crash
    crash2['workstreams'][0].update(time_zone='CST', working_hours='9-5')
    crash2['milestones'][0]['title'] = None
    assert {('PR01', 'MS-01'), ('PR05', 'WS-01')} <= set(rules(crash2, '2027-01-01'))
    run_all(crash2)
    bad_values = [None, [], {}, ['x', ['y']], {'a': 1}, [{'a': 1}], 5, 2.5, True, '', 'x', D('2027-01-05'), [None], ['MS-01', 'MS-01']]
    spots = [('', k) for k in ('schema', 'program', 'product', 'app', 'label', 'go_live', 'as_of', 'workstreams', 'milestones',
                               'dependencies', 'change_requests')]
    spots += [('workstreams', k) for k in ('id', 'name', 'owner', 'time_zone', 'working_hours', 'working_days', 'holidays')]
    spots += [('milestones', k) for k in ('id', 'title', 'workstream', 'owner', 'date', 'open', 'done', 'gate', 'after', 'stories')]
    spots += [('dependencies', k) for k in ('id', 'from', 'owed_to', 'what', 'need', 'promise', 'status', 'resolved', 'blocks')]
    spots += [('change_requests', k) for k in ('id', 'title', 'raised_by', 'raised', 'status', 'changes', 'decided')]
    n = 0
    for section, key in spots:
        for v in bad_values:
            plan = mini(base)
            if section:
                plan[section][0][key] = v
            else:
                plan[key] = v
            P.check(plan, D('2027-01-01'))                           # must not raise
            try:
                res = P.compute(plan, D('2027-01-01'))
                P.program_status(res), P.path_to_green(res, plan), P.attention(plan, res, D('2027-01-01')), P.blocked(plan, res, D('2027-01-01'))
            except P.CycleError:
                pass
            n += 1
            if n % 9 == 0:                                           # a sample goes through every CLI end to end
                run_all(plan)
    for ch in (None, 'milestone', ['milestone'], {'milestone': ['MS-01'], 'add_days': 1}, {'new_milestone': 'MS-09'},
               {'new_milestone': {'id': ['MS-09'], 'days': '2'}}, {'dependency': {'x': 1}}, {'new_milestone': {'id': 'MS-09', 'days': 2}, 'before': {'a': 1}},
               {'milestone': 'MS-01', 'add_days': True}):
        plan = mini(base)
        plan['change_requests'][0]['changes'] = [ch]
        assert [r for r in rules(plan, '2027-01-01', grade='Fix') if r[1] == 'CR-01'], ch
        run_all(plan)
    list_valued = mini(base)
    list_valued['milestones'][0]['stories'] = {'first': 'ST-01'}
    assert ('PR22', 'MS-01') in rules(list_valued, '2027-01-01')
    # a malformed --today is an error in every tool, never the system date
    seed_args = [SEED, '--today', '2027-13-45']
    assert quiet(CP.main, seed_args)[0] == 2 and quiet(CPATH.main, seed_args)[0] == 2
    assert quiet(B.main, seed_args + ['--out', os.path.join(tempfile.mkdtemp(), 'x.html'), '--save-snapshot', 'none'])[0] == 2
    assert quiet(CI.main, ['CR-01'] + seed_args)[0] == 2
    assert ('PR22', 'as_of') in rules(dict(mini(base), as_of='next week'), '2027-01-01')


@test
def review_c10_trace_is_optional_and_never_silently_missing():
    h = page(SEED)
    assert 'Trace: not built yet.' in h and 'Trace: not built yet (no --trace file was given)' in h
    assert 'No workflow rebuilds this page' in h and 'build_dashboard.py program/plan.yaml' in h
    tmp = tempfile.mkdtemp()
    t = write(tmp, 'trace.json', json.dumps({'covered': 12, 'total': 14, 'unit': 'acceptance criteria', 'built': '2027-02-14'}))
    h = page(SEED, '--trace', t)
    assert 'Trace: 12 of 14 acceptance criteria (built 14 Feb).' in seen(h) and 'not built yet' not in h
    h = page(SEED, '--trace', write(tmp, 'bad.json', '{"rows": []}'))
    assert 'it is not a JSON object with whole numbers' in h
    assert 'Trace: not built yet' in page(SEED, '--trace', os.path.join(tmp, 'missing.json'))
    for doc in ('SKILL.md', 'HOWTO.md'):
        text = open(os.path.join(HERE, '..', doc), encoding='utf-8').read()
        assert 'No workflow' in text or 'no workflow' in text, f'{doc} must say that no workflow rebuilds the page yet'


@test
def review_minor_nudge_after_the_morning_goes_to_the_next_working_morning():
    plan = load(SEED)
    out = tempfile.mkdtemp()
    # 2027-02-19 00:00 UTC: Thursday 18:00 in Chicago, after that day's window
    res = {r['role']: r for r in N.draft(plan, 'seed', out, now=dt.datetime(2027, 2, 19, 0, tzinfo=dt.timezone.utc))}
    po = res['Product owner']
    assert po['drafted_on'] == '2027-02-18' and po['send_day'] == '2027-02-19' and '2027-02-19' in po['path'], po
    text = open(po['path'], encoding='utf-8').read()
    assert 'Drafted 2027-02-18. Send window: 08:30 America/Chicago on 2027-02-19' in text, text
    # the same window is never drafted twice: a run on Friday 07:00 Chicago (before 08:30) is capped
    again = {r['role']: r for r in N.draft(plan, 'seed', out, now=dt.datetime(2027, 2, 19, 13, tzinfo=dt.timezone.utc))}
    assert 'cap: 1 per day' in again['Product owner']['skipped'], again['Product owner']
    # before the start of the working day the window is that same morning
    w = {'time_zone': 'America/Chicago', 'working_hours': '08:30-17:00'}
    assert N.send_day(w, dt.datetime(2027, 2, 19, 13, tzinfo=dt.timezone.utc), None) == (D('2027-02-19'), D('2027-02-19'))
    assert N.send_day(w, dt.datetime(2027, 2, 19, 23, tzinfo=dt.timezone.utc), None) == (D('2027-02-19'), D('2027-02-22'))   # Friday → Monday
    assert N.send_day(w, dt.datetime(2027, 2, 20, 16, tzinfo=dt.timezone.utc), None) == (D('2027-02-20'), None)              # Saturday
    # --send looks only at today's folder
    os.makedirs(os.path.join(out, 'outbox', '2027-01-04'))
    open(os.path.join(out, 'outbox', '2027-01-04', 'old.md'), 'w').write('old draft')
    code, txt = quiet(N.main, [SEED, '--out', out, '--send', '--today', '2027-02-19'])
    assert code == 0 and 'product-owner.md' in txt and 'old.md' not in txt and 'REFUSED' in txt, txt
    code, txt = quiet(N.main, [SEED, '--out', out, '--send', '--today', '2027-03-01'])
    assert 'No drafts to send for 2027-03-01' in txt, txt
    # a malformed --today or --now is an error, and nothing is drafted
    fresh = tempfile.mkdtemp()
    assert quiet(N.main, [SEED, '--out', fresh, '--today', '2027-13-45'])[0] == 2
    assert quiet(N.main, [SEED, '--out', fresh, '--now', 'tomorrow'])[0] == 2
    assert not os.path.exists(os.path.join(fresh, 'outbox'))


@test
def review_minor_owner_confirms_are_sorted_by_date():
    h = page(SEED)
    # 2026-12-05: the confirms are grouped by who owes the answer; inside each group the oldest date comes first
    block = h[h.index('<h2>Open confirms</h2>'):h.index('</section>', h.index('<h2>Open confirms</h2>'))]
    groups = [re.findall(r'<span class="chip (?:gap|warn)"><time datetime="(\d{4}-\d{2}-\d{2})">', g)
              for g in block.split('<details class="grp"')[1:]]
    dates = [d for g in groups for d in g]
    assert len(groups) >= 2 and all(g and g == sorted(g) for g in groups), groups
    assert len(dates) == 5 and min(dates) == groups[0][0] == '2027-02-19', groups


@test
def review_minor_no_records_shows_gates_and_outcomes_from_one_source():
    h = page(SEED, '--no-records')
    assert kpi(h, 'Outcomes done')[0] == '1 of 8'
    assert kpi(h, 'Gates passed') == ('1 of 5', 'from plan dates; gate records not read'), kpi(h, 'Gates passed')
    assert 'G4 Plan MVP 1 done 12 Feb' in seen(h) and 'Record gate records not read' in seen(h)
    h = page(SEED)                                                   # with records: both come from the gate records
    assert kpi(h, 'Outcomes done')[0] == '1 of 8' and kpi(h, 'Gates passed') == ('4 of 5', 'read from gate records')


@test
def review_minor_a_judgment_quote_has_a_minimum_length():
    text = open(SEED, encoding='utf-8').read()
    assert CP.MIN_QUOTE_CHARS == 12
    assert f'at least {CP.MIN_QUOTE_CHARS} characters' in open(CP.RULES_MD, encoding='utf-8').read()
    js = [{'id': 'J1', 'verdict': 'fix', 'quote': 'a', 'finding': 'x', 'suggested': 'y'},
          {'id': 'J2', 'verdict': 'check', 'quote': 'owner: UAT', 'finding': 'x', 'suggested': 'y'},        # 10 characters
          {'id': 'J3', 'verdict': 'check', 'quote': 'owner: UAT lead', 'finding': 'x', 'suggested': 'y'},   # 15, real
          {'id': 'J3', 'verdict': 'pass'}]
    kept, rejected, missing = CP.merge(js, [text])
    assert [k['id'] for k in kept] == ['J3'] and len(kept) == 1
    why = {r['id']: r['reason'] for r in rejected}
    assert 'too short' in why['J1'] and 'too short' in why['J2'] and 'answered twice' in why['J3'], why
    assert CP.merge({'id': 'J1'}, [text])[1] and CP.merge([None, 5, 'x'], [text])[1]      # wrong shapes are rejected, not raised


@test
def review_minor_burndown_labels_do_not_overlap():
    h = page(SEED)
    svg = h[h.index('<svg class="burn"'):h.index('</svg>', h.index('<svg class="burn"'))]
    labels = re.findall(r'<text class="dl" x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]+)</text>', svg)
    names = [t.split()[0] for _, _, t in labels]
    assert sorted(names) == ['actual', 'forecast', 'planned'], labels
    actual = [l for l in labels if l[2].startswith('actual')][0]
    assert actual[2] == 'actual 7 left · today 15 Feb' and float(actual[1]) < 22       # above the plot, on the today line
    ys = sorted(float(y) for _, y, t in labels if not t.startswith('actual'))
    assert ys[1] - ys[0] >= 12, ys                                                          # one text line apart


@test
def review_2026_11_30_pr23_work_milestone_with_zero_days():
    """PR23 (Check): a dated, unfinished, non-gate milestone with no stories that go-live waits on and that gets 0
    planned days (here UAT, dated the day its dependency is needed). Not for a story milestone (stories share days
    at agent pace), a gate, a done milestone or go-live itself."""
    plan = mini("""
        go_live: MS-06
        milestones:
          - {id: MS-01, title: G4 locked, workstream: WS-01, owner: Product owner, date: 2027-03-01, done: 2027-03-01, gate: G4}
          - {id: MS-02, title: ST-01 accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-02, after: [MS-01], stories: [ST-01]}
          - {id: MS-03, title: ST-02 accepted, workstream: WS-02, owner: Engineering lead, date: 2027-03-02, after: [MS-02], stories: [ST-02]}
          - {id: MS-04, title: UAT pass, workstream: WS-01, owner: Product owner, date: 2027-03-03, after: [MS-03]}
          - {id: MS-05, title: G5 go / no-go, workstream: WS-01, owner: Product owner, date: 2027-03-03, after: [MS-04], gate: G5}
          - {id: MS-06, title: Live, workstream: WS-03, owner: Cloud operations lead, date: 2027-03-03, after: [MS-05]}
        dependencies:
          - {id: DEP-01, from: WS-03, owed_to: WS-01, what: Caps test run, need: 2027-03-03, promise: 2027-03-02, status: promised, blocks: [MS-04]}
        """)
    got = [w for r, w in rules(plan, '2027-02-20', grade='Check') if r == 'PR23']
    assert got == ['MS-04'], got                       # UAT: 0 days after DEP-01's need; MS-03 (stories), MS-05 (gate), MS-06 (go-live) are not flagged
    msg = [f['message'] for f in P.check(plan, D('2027-02-20')).items if f['rule'] == 'PR23'][0]
    assert 'DEP-01' in msg and '0 planned days' in msg, msg
    plan['dependencies'][0]['need'] = '2027-03-02'     # UAT now has a day of its own
    assert not [w for r, w in rules(plan, '2027-02-20') if r == 'PR23']


@test
def housekeeping_no_pycache_left():
    """2026-11-30: importing the tools leaves no __pycache__ in run-program/tools (sys.dont_write_bytecode above)."""
    assert not os.path.isdir(os.path.join(HERE, '__pycache__')), 'run-program/tools/__pycache__ exists'


def main():
    passed = 0
    for fn in TESTS:
        try:
            fn()
            passed += 1
            print(f'PASS  {fn.__name__}')
        except Exception:  # noqa: BLE001
            print(f'FAIL  {fn.__name__}')
            traceback.print_exc(limit=3)
    print(f'{passed} of {len(TESTS)} passed' + ('' if passed == len(TESTS) else ' — FAIL'))
    return 0 if passed == len(TESTS) else 1


if __name__ == '__main__':
    sys.exit(main())
