#!/usr/bin/env python3
"""Self-test for run-program on its fixtures (examples/). Exit 0 = all pass.

  cd .claude/skills/run-program && uv run --with pyyaml python3 -I tools/test_run_program.py

Covers: check_plan (perfect, broken = each PR rule once, seed, judgment merge), critical_path, change_impact,
needs-attention, nudges (caps, changes only, time zones, day off) and the refusing sender, build_dashboard
(tabs, footer, sources, snapshot diff, determinism, the committed seed render), check_rollout (perfect, broken =
each RO rule once) and plan-program's slice_to_plan. Every test works in a temp folder; nothing is sent anywhere.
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
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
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
    expected = [f'PR{i:02d}' for i in range(1, 20)]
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
    json.dump([{'id': c, 'verdict': 'pass'} for c in crit], open(jf, 'w'))
    assert quiet(CP.main, [PERFECT, '--judgments', jf, '--quiet'])[0] == 0      # Ready
    assert quiet(CP.main, [SEED, '--judgments', jf, '--quiet'])[0] == 1         # PR09 Fix blocks Ready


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
    assert '2027-02-19' in res['Product owner']['path']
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
              'DEP-05 → MS-05 → MS-06 → MS-07 → MS-09 → MS-10', 'no committed date · confirm — Product owner, by 2027-03-15',
              'owed to Integrations team, needed 2027-02-24', 'Go-live forecast 2027-04-12 → 2027-04-14 (+2 d).',
              'stories accepted + plan gates passed'):
        assert s in h, f'missing: {s}'
    assert 'Everyday Sans' not in h and not re.search(r'(src|href)="https?:', h), 'page must be self-contained'
    deps_table = h[h.index('Dependencies (each once)'):h.index('Next 14 days')]
    assert deps_table.count('<b>DEP-05</b>') == 1                   # each dependency once
    assert re.search(r'<b>1 of 8</b>', h) and re.search(r'<b>4 of 5</b>', h)


@test
def dashboard_snapshot_diff_and_determinism():
    tmp = tempfile.mkdtemp()
    a, b, snap = (os.path.join(tmp, f) for f in ('a.html', 'b.html', 'snap.json'))
    assert build(PERFECT, a, '--previous', snap) == 0
    assert 'First build' in open(a).read() and os.path.exists(snap)
    assert build(PERFECT, b, '--previous', snap) == 0
    hb = open(b).read()
    assert 'Nothing changed since the build of 2026-06-01' in hb
    assert build(PERFECT, a, '--previous', snap) == 0 and open(a).read() == hb   # same inputs, same page
    assert 'G4' in hb and 'passed 2026-05-29' in hb and 'Whether recurring bookings are in MVP 1' in hb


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
    assert '--no-records was given' in h and 'no gate records read' in h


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
