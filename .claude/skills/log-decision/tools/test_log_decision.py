#!/usr/bin/env python3
"""Self-test for log-decision. Runs the tools on the perfect and broken fixtures (a meeting-room booking app, invented
for testing) and fails if the results drift from examples/expected.json. Also proves:
  - the index is written by the script and is deterministic (rewrite → --check passes; a stale index fails),
  - the readiness gate fails while any line is planned, and passes once every line is done with real evidence,
  - a file marked legacy on purpose is a Note; any other header-less ADR file gets findings, in both modes,
  - every tool runs under `python3 -I` (no sibling imports),
  - the regressions from the independent review of 2026-11-28 (labels start with its finding number, A2…A9):
    each broken input fails with the right rule id, each sound input passes, and nothing ends in a traceback.
Usage: python3 -I tools/test_log_decision.py   (exit 0 = all pass)"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, '..', 'examples')
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))
TODAY = '2026-11-28'
A1, A2 = 'perfect/adr/ADR-001-booking-store.md', 'perfect/adr/ADR-002-test-stack.md'
PLANNED = r'(?m)^(\| \w+Ops \| [\w-]+ \| [^|]+\| )planned \| [^|]+\|'


def tool(name, *args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, name), *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class Case:
    """A fresh copy of the perfect fixture to mutate: the reviewer's repro, reduced."""

    def __init__(self):
        self.root = tempfile.mkdtemp()
        shutil.copytree(os.path.join(EX, 'perfect'), os.path.join(self.root, 'perfect'))
        os.makedirs(os.path.join(self.root, 'sdlc'))          # marks the temp folder as the repo root
        self.err = ''

    def path(self, rel):
        return os.path.join(self.root, rel)

    def read(self, rel):
        return open(self.path(rel), encoding='utf-8').read()

    def write(self, rel, text, newline=None):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), 'w', encoding='utf-8', newline=newline) as f:
            f.write(text)

    def sub(self, rel, a, b, rx=False, count=1):
        old = self.read(rel)
        new = re.sub(a, b, old, count=count) if rx else old.replace(a, b, count)
        assert new != old, f'mutation did not apply: {a!r}'
        self.write(rel, new)
        return self

    def all_done(self):
        return self.sub(A1, PLANNED, r'\1done | perfect/evidence/ci.yml |', rx=True, count=0)

    def row(self, item, line):
        return self.sub(A1, rf'(?m)^\| \w+Ops \| {item} \|.*$', line, rx=True)

    def check(self, target='perfect/adr', reindex=True, today=TODAY):
        if reindex:
            tool('index_adr.py', self.path('perfect/adr'))
        code, out, err = tool('check_adr.py', self.path(target), '--today', today, '--json')
        self.err += err
        try:
            return code, json.loads(out)
        except ValueError:
            return code, {'status': 'NO JSON', 'findings': [], 'checked': [], 'legacy': [], 'run_first': None}

    def gate(self):
        code, out, err = tool('readiness.py', self.path('perfect/adr'), '--today', TODAY, '--gate', '--json')
        self.err += err
        try:
            return code, json.loads(out)['summary']
        except ValueError:
            return code, {}

    def done(self):
        shutil.rmtree(self.root)


def has(rep, rule, grade='Fix', text=''):
    return any(f['rule'] == rule and f['grade'] == grade and text in f['message'] + ' ' + f['where'] for f in rep['findings'])


def clean(rep):
    return rep['status'] == 'Rules pass' and not [f for f in rep['findings'] if f['grade'] == 'Fix']


def regressions(record):
    """One check per finding of the 2026-11-28 review (section A) and per extra this pass closed."""
    def run(label, fn):
        c = Case()
        try:
            ok, detail = fn(c)
            if 'Traceback' in c.err:
                ok, detail = False, detail + ' · TRACEBACK'
        except Exception as e:                       # a failed mutation or a tool that printed no JSON
            ok, detail = False, f'{type(e).__name__}: {e}'
        c.done()
        record(ok, label, detail)

    # A2 ── the gate needs the whole checklist, not just the lines that are left
    def a2(c):
        c.sub(A1, r'(?m)^\| \w+Ops \| [\w-]+ \| [^|]+\| planned \|.*\n', '', rx=True, count=0)
        code, rep = c.check()
        gcode, s = c.gate()
        return (gcode == 1 and s['gate_ok'] is False and len(s['missing']) == 9 and has(rep, 'D10', text='is missing'),
                f'4 lines left · gate exit {gcode} · {len(s["missing"])} of {s["checklist"]} missing')
    run('A2 gate: truncated checklist fails', a2)

    def a2_none(c):
        c.sub(A1, 'kind: architecture', 'kind: decision')
        gcode, s = c.gate()
        return gcode == 1 and len(s['missing']) == 13, f'no architecture ADR · gate exit {gcode} · {len(s["missing"])} missing'
    run('A2 gate: no checklist at all fails', a2_none)

    # A3 ── a token is not a reason, and evidence is a real file
    def a3_reason(c):
        got = []
        for word in ('N/A', 'None', 'no', 'skip', 'not applicable to this app'):
            k = Case().all_done().row('keep-alive', f'| CloudOps | keep-alive | {word} | n/a | — | — | — |')
            code, rep = k.check()
            gcode, s = k.gate()
            c.err += k.err
            got.append(has(rep, 'D10', text='is not a reason') and gcode == 1 and not s['gate_ok'])
            k.done()
        return all(got), f'{sum(got)} of {len(got)} non-reasons refused by D10 and by the gate'
    run('A3 n/a needs a sentence, not a token', a3_reason)

    def a3_evidence(c):
        probes = {'.': 'is a folder', 'perfect': 'is a folder', '/etc/hosts': 'outside the repo',
                  '../' * 12 + 'etc/hosts': 'outside the repo', A1: 'is this ADR itself',
                  'perfect/evidence/empty.txt': 'is an empty file', 'perfect/evidence/nope.txt': 'does not exist',
                  'https://example.com/run/1': 'is a URL',
                  # hand-verified 2026-11-29, under test since 2026-11-30: a decision record is not proof of itself
                  'perfect/adr/ADR-002-test-stack.md': 'is another decision record or the decision index',
                  'perfect/adr/README.md': 'is another decision record or the decision index'}
        got = []
        for ev, why in probes.items():
            k = Case().all_done().row('row-level-security', f'| SecOps | row-level-security | Tested by attack | done | {ev} | Dana Example | — |')
            k.write('perfect/evidence/empty.txt', '')
            code, rep = k.check()
            gcode, s = k.gate()
            c.err += k.err
            got.append(has(rep, 'D10', text=why) and gcode == 1 and not s['gate_ok'])
            k.done()
        return all(got), f'{sum(got)} of {len(got)} non-evidence paths refused by D10 and by the gate'
    run('A3 evidence is a real file in the repo', a3_evidence)

    def a3_sound(c):
        c.all_done().row('row-level-security', '| SecOps | row-level-security | Tested by attack | done | [attack test](perfect/evidence/rls_attack.sql#L3) | Dana Example | — |')
        code, rep = c.check()
        gcode, s = c.gate()
        return clean(rep) and gcode == 0 and s['gate_ok'] and s['missing'] == [], f'{rep["status"]} · gate exit {gcode}'
    run('A3 sound: linked evidence + real reason pass', a3_sound)

    # A5 ── line ends and blank lines are normalized; a header-less ADR file is not "legacy" by accident
    def a5_norm(c):
        c.write(A2, c.read(A2).replace('\n', '\r\n'), newline='')
        c.write(A1, '\ufeff\n\n' + c.read(A1))
        code, rep = c.check()
        gcode, s = c.gate()
        ok = clean(rep) and len(rep['checked']) == 2 and rep['legacy'] == ['ADR-000-pilot-one-floor.md'] and s['lines'] == 13
        c.sub(A2, 'Chosen: A.', 'Chosen: C.')
        c.write(A2, c.read(A2).replace('\r\n', '\n').replace('\n', '\r\n'), newline='')
        code2, rep2 = c.check()
        return ok and has(rep2, 'D04'), f'CRLF + BOM + blank lines: {rep["status"]}, {len(rep["checked"])} checked · broken CRLF ADR: D04 {has(rep2, "D04")}'
    run('A5 CRLF, BOM and leading blank lines', a5_norm)

    def a5_headless(c):
        c.write('perfect/adr/ADR-003-we-use-mongo.md', '# ADR-003 — Use Mongo\n\nBecause.\n')
        code, rep = c.check()
        ok = code == 1 and has(rep, 'D00', text='No `doc_type: adr` header') and 'ADR-003-we-use-mongo.md' in rep['checked'] \
            and 'ADR-003-we-use-mongo.md' not in rep['legacy'] and has(rep, 'D04') and not has(rep, 'C01')
        return ok, f'exit {code} · D00 Fix {has(rep, "D00")} · body rules run {has(rep, "D04")}'
    run('A5 header-less ADR file is a Fix', a5_headless)

    def a5_marker(c):
        c.write('perfect/adr/ADR-003-old.md', '<!-- legacy-adr: n/a -->\n# ADR-003 — Old\n\nBecause.\n')
        code, rep = c.check()
        no_reason = has(rep, 'D00', text='gives no reason')
        c.sub(A2, '---\ndoc_type', '<!-- legacy-adr: kept in its old format because the team said so -->\n---\ndoc_type')
        os.remove(c.path('perfect/adr/ADR-003-old.md'))
        code2, rep2 = c.check()
        on_header = has(rep2, 'D00', text='has the ADR header') and 'ADR-002-test-stack.md' in rep2['checked']
        return no_reason and on_header, f'marker without a reason: Fix {no_reason} · marker on a full ADR: Fix {on_header}'
    run('A5 legacy marker cannot dodge the rules', a5_marker)

    # A6 ── file mode gives findings; the index comes first and the tool says so
    def a6_file(c):
        c.write('perfect/adr/ADR-003-we-use-mongo.md', '# ADR-003 — Use Mongo\n\nBecause.\n')
        code, rep = c.check('perfect/adr/ADR-003-we-use-mongo.md')
        return code == 1 and has(rep, 'D00') and has(rep, 'C02') and rep['checked'] == ['ADR-003-we-use-mongo.md'], f'exit {code} (was 2) · D00 + body findings'
    run('A6 file mode: header-less file gets findings', a6_file)

    def a6_order(c):
        os.remove(c.path('perfect/adr/README.md'))
        code, rep = c.check(reindex=False)
        _, text, _ = tool('check_adr.py', c.path('perfect/adr'), '--today', TODAY)
        d12 = [f for f in rep['findings'] if f['rule'] == 'D12']
        said = bool(d12) and 'index_adr.py perfect/adr` first' in d12[0]['suggested'] and (rep['run_first'] or '').endswith('index_adr.py perfect/adr')
        code2, rep2 = c.check(reindex=True)
        return (code == 1 and said and 'Run first:' in text and clean(rep2) and rep2['run_first'] is None,
                f'no index: D12 names the command {said} · after index_adr.py: {rep2["status"]}')
    run('A6 order: index_adr.py first, and the check says so', a6_order)

    # A8 ── a date that is not on the calendar is a finding with its rule id, never a traceback
    def a8(c):
        c.row('secrets', '| SecOps | secrets | Keys in the secret store | planned | perfect/evidence/s.md | Dana Example | 2026-02-30 |')
        code, rep = c.check()
        gcode, s = c.gate()
        by = has(rep, 'D10', text='2026-02-30 is not a calendar date') and gcode == 1 and bool(s)
        k = Case().sub(A1, 'confirm — IT calendar admin, by 2026-12-04', 'confirm — IT calendar admin, by 2026-02-30')
        code2, rep2 = k.check()
        confirm = has(rep2, 'C04', text='"2026-02-30" is not a')
        k.sub(A2, 'approved_on: 2026-11-27', 'approved_on: 2026-02-30')
        code3, rep3 = k.check()
        approved = has(rep3, 'D11', text='not a date')
        tcode, _, terr = tool('check_adr.py', k.path('perfect/adr'), '--today', '2026-02-30')
        gcode2, _, gerr = tool('readiness.py', k.path('perfect/adr'), '--today', '2026-02-30')
        c.err += k.err + terr + gerr
        k.done()
        return (by and confirm and approved and tcode == 2 and gcode2 == 2,
                f'By → D10 {by} · confirm → C04 {confirm} · approved_on → D11 {approved} · --today → exit {tcode}')
    run('A8 impossible date is a finding', a8)

    def a8_guard(c):
        """The same input against a check_doc.py that still raises on such a date (as the 2026-11-28 one did):
        a stand-in that loads the real module and raises first. The guard in check_adr.py must turn it into C04."""
        skills = c.path('skills')
        shutil.copytree(HERE, os.path.join(skills, 'log-decision', 'tools'), ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(os.path.join(HERE, '..', 'assets'), os.path.join(skills, 'log-decision', 'assets'))
        # check_adr.py reads the PRD through _shared/prd.py (2026-11-30): the copy needs it beside the skills
        shutil.copytree(os.path.join(HERE, '..', '..', '_shared'), os.path.join(skills, '_shared'), ignore=shutil.ignore_patterns('__pycache__'))
        real = os.path.normpath(os.path.join(HERE, '..', '..', 'review-doc', 'tools', 'check_doc.py'))
        c.write('skills/review-doc/tools/check_doc.py',
                'import datetime as dt, importlib.util, re, sys\n'
                'sys.dont_write_bytecode = True\n'
                f'_s = importlib.util.spec_from_file_location("real_check_doc", {real!r})\n'
                '_m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)\n'
                'globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})\n'
                'def check_common(raw, *a, **k):\n'
                '    for d in re.findall(r"by\\s+(\\d{4}-\\d{2}-\\d{2})", raw):\n'
                '        dt.date.fromisoformat(d)\n'
                '    return _m.check_common(raw, *a, **k)\n')
        c.sub(A1, 'confirm — IT calendar admin, by 2026-12-04', 'confirm — IT calendar admin, by 2026-02-30')
        p = subprocess.run([sys.executable, '-I', os.path.join(skills, 'log-decision', 'tools', 'check_adr.py'), c.path('perfect/adr'),
                            '--today', TODAY, '--json'], capture_output=True, text=True)
        c.err += p.stderr
        rep = json.loads(p.stdout)
        c04 = [f for f in rep['findings'] if f['rule'] == 'C04']
        return (p.returncode == 1 and len(c04) == 1 and '2026-02-30' in c04[0]['message'] and '2999-12-31' not in p.stdout,
                f'shared rule raises ValueError → exit {p.returncode} · C04 Fix {len(c04)} · no traceback')
    run('A8 guard holds when the shared rule raises', a8_guard)

    # A9 ── text left from the template is a blank
    def a9(c):
        c.sub(A2, r'(?m)^owner: .*$', 'owner: <person who decides>', rx=True)
        c.sub(A2, r'(?m)^\| Job \|.*$', '| Job | <the one job this tool does here> |', rx=True)
        c.sub(A2, r'(?m)^\| Cost \|.*$', '| Cost | <price or limit, with its source> |', rx=True)
        code, rep = c.check()
        n = sum(1 for f in rep['findings'] if f['rule'] == 'C03' and 'template text left unfilled' in f['message'])
        return code == 1 and n == 3, f'{n} of 3 placeholders are C03 Fix'
    run('A9 template placeholders are blanks (C03)', a9)

    def a9_template(c):
        shutil.copy(os.path.join(HERE, '..', 'assets', 'adr_template.md'), c.path('perfect/adr/ADR-003-new-decision.md'))
        code, rep = c.check('perfect/adr/ADR-003-new-decision.md')
        n = sum(1 for f in rep['findings'] if f['rule'] == 'C03')
        return code == 1 and n >= 10, f'the unfilled template: exit {code} · {n} C03 Fix'
    run('A9 the unfilled template never passes', a9_template)

    def a9_sound(c):
        c.sub(A2, '## Context\n', '## Context\nPress <kbd>Tab</kbd> to move on, see <https://example.com/docs>, name the file `ADR-<nnn>-<slug>.md`,\n'
                                 'and keep a < b where b > c. <!-- <a note for the next editor> -->\n')
        code, rep = c.check()
        return clean(rep), f'tags, links, code spans, comparisons, comments: {rep["status"]}'
    run('A9 sound: angle brackets that are not placeholders', a9_sound)

    # Minor
    def d06(c):
        got = []
        for cost, want in (('10 minutes — flip one config flag. Maker\'s estimate.', True), ('two days — port the tests. Maker\'s estimate.', True),
                           ('half a day — rename one folder.', True), ('small', False), ('cheap, a lot less than a rewrite', False)):
            k = Case().sub(A2, r'(?m)^- Cost to reverse:.*\n.*\n', f'- Cost to reverse: {cost}\n', rx=True)
            code, rep = k.check()
            c.err += k.err
            got.append(has(rep, 'D06') != want)
            k.done()
        return all(got), f'{sum(got)} of {len(got)} sizes graded right (minutes and number words count)'
    run('Minor D06: "10 minutes" is a size', d06)

    def d12(c):
        c.write('perfect/adr/ADR-002-old.md', '<!-- legacy-adr: an older record of the test stack, kept as it was written -->\n# Old notes\n')
        code, rep = c.check()
        return has(rep, 'D12', text='ADR-002 is used by 2 files'), f'legacy file reusing ADR-002: D12 {has(rep, "D12")}'
    run('Minor D12: a legacy file cannot reuse a number', d12)

    def d07(c):
        c.sub('perfect/01-prd.md', 'status: approved', 'status: draft')
        code, rep = c.check()
        draft = has(rep, 'D07', text='not approved')
        c.sub(A2, r'(?m)^- REQ-0\d.*\n', '', rx=True, count=0)
        c.sub(A2, '## Requirements served\n', '## Requirements served\n- Lifecycle: a risk spike, run before the requirements exist.\n')
        code2, rep2 = c.check('perfect/adr/ADR-002-test-stack.md')
        return draft and not has(rep2, 'D07'), f'REQ ids on a draft PRD: D07 {draft} · Lifecycle-only ADR: D07 {has(rep2, "D07")}'
    run('Minor D07: the cited PRD must be approved', d07)

    def d07_shared(c):
        """2026-11-30 (G2 owed item 1): the PRD is read through _shared/prd.py. One it refuses (a criterion citing a
        row no table has) is a D07 Fix that names the problem; the perfect PRD is clean."""
        code0, rep0 = c.check()
        c.sub('perfect/01-prd.md', '- **AC-01.1** Given room 4A', '- **AC-01.1** Given rule ZQ-07 holds and room 4A')
        code, rep = c.check()
        hit = has(rep, 'D07', text='ZQ-07')
        return clean(rep0) and hit and code == 1, f'perfect: {rep0["status"]} · phantom row: D07 {hit} · exit {code}'
    run('D07: a PRD the shared reader refuses is a Fix', d07_shared)

    def real_prd(c):
        src = os.path.join(REPO, 'docs', 'travel', '01-prd.md')
        if not os.path.isfile(src):
            return True, 'not run: docs/travel/01-prd.md is not in this checkout'
        c.write('docs/travel/01-prd.md', open(src, encoding='utf-8').read())
        reqs = sorted(set(re.findall(r'(?m)^\| (REQ-\d{2}) \|', c.read('docs/travel/01-prd.md'))))
        last, nxt = reqs[-1], f'REQ-{int(reqs[-1][4:]) + 1:02d}'
        c.sub(A2, 'prd: perfect/01-prd.md', 'prd: docs/travel/01-prd.md')
        c.sub(A2, r'(?m)^- REQ-0\d.*\n', '', rx=True, count=0)
        c.sub(A2, '## Requirements served\n', f'## Requirements served\n- {last} — the last requirement in the table.\n')
        code, rep = c.check('perfect/adr/ADR-002-test-stack.md')
        c.sub(A2, f'- {last} —', f'- {nxt} —')
        code2, rep2 = c.check('perfect/adr/ADR-002-test-stack.md')
        return (not has(rep, 'D07') and has(rep2, 'D07', text=f'{nxt} does not exist'),
                f'the travel PRD: {len(reqs)} requirements · {last} passes D07 · {nxt} fails D07')
    run('real PRD: last REQ passes, the next fails', real_prd)

    # Beyond the review list
    def extras(c):
        k = Case().sub(A2, 'Door: two-way', 'Door: two-way or one-way, unclear'); _, r1 = k.check(); k.done()
        k = Case().sub(A2, 'approved_on: 2026-11-27', 'approved_on: 2027-06-01'); _, r2 = k.check(); k.done()
        k = Case().sub(A2, 'status: approved', 'status: superseded\nsuperseded_by: ADR-002'); _, r3 = k.check(); k.done()
        k = Case().sub(A1, '# ADR-001 — Store', '# ADR-099 — Store'); _, r4 = k.check(); k.done()
        k = Case(); shutil.copy(k.path(A2), k.path('perfect/adr/adr-004-x.md')); _, r5 = k.check(); k.done()
        got = [has(r1, 'D05', text='names both'), has(r2, 'D11', text='in the future'), has(r3, 'D11', text='this ADR itself'),
               has(r4, 'D01', text='title line says ADR-099'), has(r5, 'D01', text='adr-004-x.md')]
        return all(got), f'both doors D05 · future approval D11 · superseded by itself D11 · title-line id D01 · adr-004-x.md D01: {sum(got)} of 5'
    run('extras: D05, D11, D01 holes closed', extras)

    def superseded(c):
        new = c.read(A1).replace('id: ADR-001', 'id: ADR-003').replace('# ADR-001', '# ADR-003')
        c.write('perfect/adr/ADR-003-booking-store-v2.md', re.sub(PLANNED, r'\1done | perfect/evidence/ci.yml |', new))
        c.sub(A1, 'status: in-review', 'status: superseded\nsuperseded_by: ADR-003')
        code, rep = c.check()
        gcode, s = c.gate()
        return (clean(rep) and gcode == 0 and s['lines'] == 13 and s['superseded_lines'] == 13,
                f'old ADR superseded with 9 planned lines, new one all done: gate exit {gcode} · {s.get("lines")} counted')
    run('gate: a superseded ADR is listed, not counted', superseded)


def main():
    expected = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))
    tmp = tempfile.mkdtemp()
    for d in ('perfect', 'broken'):
        shutil.copytree(os.path.join(EX, d), os.path.join(tmp, d))
    os.makedirs(os.path.join(tmp, 'sdlc'))          # marks the temp folder as the repo root
    failures, lines = [], []

    def record(ok, label, detail, why=None):
        lines.append(f'{"PASS" if ok else "FAIL"}  {label:40} {detail}')
        if not ok:
            failures.append(f'{label}: {why or detail}')

    # 1. rule checks against expected.json
    for rel, exp in expected.items():
        if rel.startswith('_'):
            continue
        code, out, err = tool('check_adr.py', os.path.join(tmp, rel), '--today', TODAY, '--json')
        rep = json.loads(out)
        got = {g: {f['rule'] for f in rep['findings'] if f['grade'] == g} for g in ('Fix', 'Check', 'Note')}
        why = []
        if rep['status'] != exp['status']:
            why.append(f'status {rep["status"]}, expected {exp["status"]}')
        if exp['fix'] == [] and got['Fix']:
            why.append(f'perfect target got Fix findings {sorted(got["Fix"])}')
        for g, key in (('Fix', 'fix'), ('Check', 'check'), ('Note', 'note')):
            miss = set(exp.get(key, [])) - got[g]
            if miss:
                why.append(f'expected {g} rules not reported: {sorted(miss)}')
        if exp.get('check') == [] and got['Check']:
            why.append(f'unexpected Check findings {sorted(got["Check"])}')
        if len(rep['checked']) != exp['checked']:
            why.append(f'{len(rep["checked"])} ADRs checked, expected {exp["checked"]}')
        if (code == 0) != (rep['status'] == 'Rules pass'):
            why.append(f'exit {code} does not match status')
        c = rep['counts']
        record(not why, rel, f'{rep["status"]:10} Fix {c["Fix"]:>2} · Check {c["Check"]:>2} · Note {c["Note"]}', '; '.join(why))

    # 2. the index: perfect is current, broken is stale, a rewrite makes it current, and output is deterministic
    pc, _, _ = tool('index_adr.py', os.path.join(tmp, 'perfect/adr'), '--check')
    bc, _, _ = tool('index_adr.py', os.path.join(tmp, 'broken/adr'), '--check')
    tool('index_adr.py', os.path.join(tmp, 'broken/adr'))
    first = open(os.path.join(tmp, 'broken/adr/README.md'), encoding='utf-8').read()
    tool('index_adr.py', os.path.join(tmp, 'broken/adr'))
    again = open(os.path.join(tmp, 'broken/adr/README.md'), encoding='utf-8').read()
    rc, _, _ = tool('index_adr.py', os.path.join(tmp, 'broken/adr'), '--check')
    ok = pc == 0 and bc == 1 and rc == 0 and first == again
    record(ok, 'index written by script', f'perfect current {pc == 0} · broken stale {bc == 1} · rewrite current {rc == 0} · same twice {first == again}')

    # 3. readiness: counts, the gate fails while lines are planned, and passes when all are done with evidence
    exp_r = expected['_readiness']['perfect/adr']
    code, out, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--json')
    s = json.loads(out)['summary']
    gcode, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    ok = code == 0 and gcode == 1 and all(s[k] == v for k, v in exp_r.items())
    record(ok, 'readiness counts + gate (planned)', f'{s["done"]} of {s["lines"]} done · {s["planned"]} planned · {s["n/a"]} n/a · gate exit {gcode}',
           f'summary {s}, exit {code}, gate exit {gcode}')
    adr = os.path.join(tmp, 'perfect/adr/ADR-001-booking-store.md')
    txt = open(adr, encoding='utf-8').read()
    done = re.sub(r'(?m)^(\| \w+Ops \| [\w-]+ \| [^|]+\| )planned \| [^|]+\|',
                  r'\1done | perfect/evidence/ci.yml |', txt)
    open(adr, 'w', encoding='utf-8').write(done)
    gcode2, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    os.remove(os.path.join(tmp, 'perfect/evidence/ci.yml'))
    gcode3, _, _ = tool('readiness.py', os.path.join(tmp, 'perfect/adr'), '--today', TODAY, '--gate')
    record(gcode2 == 0 and gcode3 == 1, 'readiness gate (all done, then evidence gone)', f'all done exit {gcode2} · evidence deleted exit {gcode3}')
    open(adr, 'w', encoding='utf-8').write(txt)

    # 4. a file marked legacy on purpose: a Note in file mode too (it was exit 2 before 2026-11-29)
    lcode, lout, _ = tool('check_adr.py', os.path.join(tmp, 'perfect/adr/ADR-000-pilot-one-floor.md'), '--today', TODAY, '--json')
    lrep = json.loads(lout)
    record(lcode == 0 and has(lrep, 'D00', 'Note', 'Marked legacy') and lrep['legacy'] == ['ADR-000-pilot-one-floor.md'],
           'marked-legacy ADR is a Note in file mode', f'exit {lcode}')

    regressions(record)

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        print(f'{len(failures)} of {len(lines)} checks FAIL')
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
