#!/usr/bin/env python3
"""Self-test for release-gate. Runs gate_evidence.py on temp copies of examples/perfect and examples/broken, on
variants built from perfect (one per review finding: list shapes, kinds, the waiver, builders, Playwright widths,
change requests, record identity, axe and npm audit shapes, malformed inputs, unchecked clauses, additions, slice
status, end-to-end runs, one run per kind, deferrals), and read-only on the real repo when this folder sits in it.
Checks examples/expected.json, the record, determinism, and that the script's own words never say go, ship,
approved or recommend.

  python3 -I .claude/skills/release-gate/tools/test_release_gate.py

Standard library only. Leaves nothing behind (temp folders removed, no __pycache__ written).
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SKILLS = os.path.dirname(SKILL)
TOOL = os.path.join(HERE, 'gate_evidence.py')
EX = os.path.join(SKILL, 'examples')
EXPECTED = json.load(open(os.path.join(EX, 'expected.json'), encoding='utf-8'))
TODAY = '2026-12-03'
OWNER_LINE = 'The owner decides go or no-go at G5.'
FORBIDDEN = re.compile(r'\b(?:go|ship(?:s|ped|ping)?|approved?|approves|recommend\w*|ready to (?:release|launch))\b', re.I)
CACHES = [os.path.join(d, '__pycache__') for d in (HERE, os.path.join(SKILLS, '_shared'),
                                                    os.path.join(SKILLS, 'slice-mvp', 'tools'),
                                                    os.path.join(SKILLS, 'log-decision', 'tools'))]
BEFORE = {c: os.path.exists(c) and sorted(os.listdir(c)) for c in CACHES}   # another session may leave one; flag only ours

SLICE, UAT, PLAN = 'docs/rooms/03-mvp-slice.md', 'docs/rooms/uat/uat-record.md', 'program/plan.yaml'
EV, G5 = 'docs/rooms/release/evidence', 'docs/rooms/gates/G5.md'
SAM = 'Sam Lee (facilities coordinator, did not build it)'
GOOD_WAIVER = ('# Gate G5 · rooms\n\n## Waiver of the non-builder rule\nNo UAT helper was named by 2026-12-01, so Dana '
               'Example ran every UAT step and the end-to-end pass. The waiver of the non-builder rule is accepted because '
               'the fresh-context review-code records stand as the independent check.\n\n## Conditions carried forward\n- none\n')
lines, failures = [], []


def check(name, ok, detail=''):
    lines.append(f'{"PASS" if ok else "FAIL"}  {name}' + (f'  {detail}' if detail and not ok else ''))
    if not ok:
        failures.append(f'{name}: {str(detail)[:600]}')


class Repo:
    def __init__(self, tmp, name, base='perfect'):
        self.path = os.path.join(tmp, name)
        shutil.copytree(os.path.join(EX, base), self.path)

    def p(self, rel):
        return os.path.join(self.path, rel)

    def edit(self, rel, old, new, count=1):
        s = open(self.p(rel), encoding='utf-8').read()
        assert old in s, f'fixture edit not found in {rel}: {old!r}'
        open(self.p(rel), 'w', encoding='utf-8').write(s.replace(old, new, count if count else -1))
        return self

    def write(self, rel, text, binary=False):
        os.makedirs(os.path.dirname(self.p(rel)), exist_ok=True)
        with open(self.p(rel), 'wb' if binary else 'w', **({} if binary else {'encoding': 'utf-8'})) as f:
            f.write(text)
        return self

    def rm(self, rel):
        os.remove(self.p(rel))
        return self

    def run(self, *extra):
        rec = self.p('docs/rooms/release/G5-evidence.json')
        if os.path.exists(rec):
            os.remove(rec)
        p = subprocess.run([sys.executable, '-I', TOOL, '--app', 'rooms', '--repo', self.path, '--today', TODAY, *extra],
                           capture_output=True, text=True)
        d = json.load(open(rec, encoding='utf-8')) if os.path.exists(rec) else None
        return p.returncode, p.stdout, p.stderr, d


def fired(d, grade):
    return {f['rule'] for f in d['findings'] if f['grade'] == grade} if d else set()


def verdict(d, cid):
    return next((c['verdict'] for c in d['criteria'] + d['extra'] if c['id'] == cid), None) if d else None


def own_words(text):
    t = text.replace(OWNER_LINE, ' ')
    t = re.sub(r'“[^”]*”', ' ', t)
    t = re.sub(r'"(?:[^"\\]|\\.)*"', ' ', t)
    return re.sub(r'`[^`]*`', ' ', t)


def own_json_words(d):
    bits = [d['status'], *[c['verdict'] for c in d['criteria']], *d['not_checked'],
            *[f['message'] + ' ' + f['grade'] for f in d['findings']]]
    return own_words(' \n'.join(bits))


def main():
    tmp = tempfile.mkdtemp(prefix='release-gate-')
    outputs = []
    n = [0]

    def V(base='perfect'):
        n[0] += 1
        return Repo(tmp, f'v{n[0]}', base)

    def as_dana(r, runner='Dana Example (product owner)'):
        return r.edit(UAT, SAM, runner, count=0)

    try:
        # ── perfect ──────────────────────────────────────────────────────────────────────────────────────────
        e = EXPECTED['perfect']
        r = Repo(tmp, 'perfect')
        rc, out, err, d = r.run()
        md = open(r.p('docs/rooms/release/G5-evidence.md'), encoding='utf-8').read() if d else ''
        outputs += [('perfect stdout', out), ('perfect md', md)]
        check('perfect  exit 0, "Evidence complete", no finding', rc == 0 and d and d['status'] == e['status'] and d['findings'] == [],
              f'rc={rc} {err} {d and d["findings"]}')
        check('perfect  verdicts as expected (met, met (checked parts), not used, owner decides)',
              d and {c['id']: c['verdict'] for c in d['criteria']} == e['verdicts'], d and [(c['id'], c['verdict']) for c in d['criteria']])
        check('perfect  X1 (rollout) is reported apart and not counted in "met" (N2)',
              d and verdict(d, 'X1') == 'met' and d['counts']['met'] + d['counts']['met (checked parts)'] == e['met_counted']
              and all(c['id'] != 'X1' for c in d['criteria']), d and d['counts'])
        check('perfect  each criterion lists the clauses no script checks (C4)',
              d and any('M-01 test asserts the known value' in u for c in d['criteria'] for u in c['unchecked'])
              and any('every screen' in u for c in d['criteria'] for u in c['unchecked'])
              and any('one phone and one laptop' in u for c in d['criteria'] for u in c['unchecked']))
        check('perfect  builders: the Roles holder is a person; build records give agent and sessions, not people (F5)',
              d and d['builders']['people'] == ['Dana Example']
              and d['builders']['agents'] == ['build-story', 'demo-session-0001', 'demo-session-0002'], d and d['builders'])
        check('perfect  Playwright widths read from metadata.viewportWidth of the real reporter shape (F6)',
              d and d['evidence']['playwright']['projects'] == {'phone-360': 360, 'laptop': 1280})
        check('perfect  the record says review staleness is not checked (C1)',
              d and any('release head' in x for x in d['not_checked']))
        check('perfect  owner line closes stdout and the record; no unfilled template field; slice quoted word for word',
              out.strip().endswith(OWNER_LINE) and OWNER_LINE in md and '{{' not in md
              and all(f'“{c["text"]}”' in md for c in d['criteria']))
        first = open(r.p('docs/rooms/release/G5-evidence.json'), encoding='utf-8').read()
        r.run()
        check('perfect  deterministic: a second run writes the same bytes',
              first == open(r.p('docs/rooms/release/G5-evidence.json'), encoding='utf-8').read())

        # ── broken ───────────────────────────────────────────────────────────────────────────────────────────
        e = EXPECTED['broken']
        r = Repo(tmp, 'broken', 'broken')
        rc, out, err, d = r.run()
        md = open(r.p('docs/rooms/release/G5-evidence.md'), encoding='utf-8').read() if d else ''
        outputs += [('broken stdout', out), ('broken md', md)]
        check('broken  exit 1, "Evidence incomplete: N gaps" with N = gap findings',
              rc == 1 and d and d['status'] == f'Evidence incomplete: {d["counts"]["gap_findings"]} gaps', f'rc={rc} {err}')
        for rule in e['gaps']:
            check(f'broken  {rule} fires as a gap', rule in fired(d, 'gap'), sorted(fired(d, 'gap')))
        for rule in e['checks']:
            check(f'broken  {rule} fires as a check', rule in fired(d, 'check'), sorted(fired(d, 'check')))
        G = load_tool()
        res = G.run('rooms', r.path, None, G.a_date(TODAY))
        txt = G.summary_text(res, limit=5)
        more = len([f for f in res['findings'] if f['grade'] != 'check']) - 5
        check('N1  "… N more" counts the gap and waived findings not shown', f'… {more} more gap or waived finding(s)' in txt, txt[-400:])

        # ── F1: list shapes ──────────────────────────────────────────────────────────────────────────────────
        def numbered(r, mark):
            s = open(r.p(SLICE), encoding='utf-8').read()
            head, rest = s.split('## Release criteria\n', 1)
            body, tail = rest.split('\n## UAT plan', 1)
            i = [0]

            def sub(m):
                i[0] += 1
                return f'{i[0]}{mark} ' if mark in '.)' else f'{mark} '
            body = re.sub(r'(?m)^- ', sub, body)
            r.write(SLICE, head + '## Release criteria\n' + body + '\n## UAT plan' + tail)
            return r
        for mark in ('.', ')', '+'):
            r = numbered(V(), mark).edit(EV + '/npm-audit.json', '"high": 0', '"high": 2')
            rc, _, err, d = r.run()
            check(f'F1  items written "1{mark}" / "{mark}" are read: 7 criteria, npm audit high is a gap',
                  rc == 1 and d and d['counts']['criteria'] == 7 and 'G14' in fired(d, 'gap'), f'rc={rc} {err} {d and d["counts"]}')
        r = V().edit(SLICE, '`npm audit`\n  reports 0 high findings.', '`npm audit`\nreports 0 high findings.') \
               .edit(EV + '/npm-audit.json', '"high": 0', '"high": 3')
        rc, _, _, d = r.run()
        check('F1  a lazily wrapped line continues its item (no indentation)', rc == 1 and 'G14' in fired(d, 'gap'))
        r = V().edit(SLICE, 'reads done with its evidence file; `npm audit`\n  reports', 'reads done with its evidence file;\n`npm audit` reports') \
               .edit(EV + '/npm-audit.json', '"high": 0', '"high": 3')
        rc, _, _, d = r.run()
        check('F1  a continuation line that starts with `npm audit` still belongs to its item', rc == 1 and 'G14' in fired(d, 'gap'))
        s = open(V().p(SLICE), encoding='utf-8').read()
        r = V()
        r.write(SLICE, re.sub(r'(?s)## Release criteria\n.*?\n## UAT plan', '## Release criteria\nUAT passes and the trace reads N of N.\n\n## UAT plan', s))
        rc, _, err, d = r.run()
        check('F1  a section with text but no list item exits 2', rc == 2 and d is None and 'no list item' in err, err)

        # ── F2: a bullet that mentions the waiver or go / no-go still runs every kind it names ───────────────────
        r = V().edit(SLICE, 'run by a non-builder, plus', 'run by a non-builder (or under the waiver below), plus').rm(UAT)
        rc, _, _, d = r.run()
        check('F2  a UAT item that mentions the waiver still runs UAT (G01)', rc == 1 and 'G01' in fired(d, 'gap'))
        r = V().edit(SLICE, '- The trace reads 2 of 2 stories, and every acceptance criterion of each in-story has a passing test.\n',
                     '- Go / no-go waits until the trace reads 2 of 2 stories.\n') \
               .edit('docs/rooms/reviews/code/ST-02.review.json', '"fix": 0', '"fix": 1')
        rc, _, _, d = r.run()
        check('F2  an item that starts "Go / no-go" but names the trace runs the trace (G08)',
              rc == 1 and 'G08' in fired(d, 'gap') and verdict(d, 'RC-2') == 'gap', d and [(c['id'], c['kinds']) for c in d['criteria']])

        # ── F3 / F4: the waiver ──────────────────────────────────────────────────────────────────────────────
        r = as_dana(V()).write(G5, GOOD_WAIVER)
        rc, out, _, d = r.run()
        outputs.append(('waiver stdout', out))
        e = EXPECTED['waiver']
        check('F3  a valid waiver: exit 0, G05 and G06 waived, UAT and waiver items read waived',
              rc == 0 and d and set(e['waived']) <= fired(d, 'waived')
              and all(verdict(d, k) == v for k, v in e['verdicts'].items()), d and (d['findings'], [(c['id'], c['verdict']) for c in d['criteria']]))
        check('F3  the record names the waived steps and quotes the reason', d and d['waiver']['steps'] == ['1', '2', '3'] and 'because' in d['waiver']['detail'])
        bad_records = {
            'no reason': '# G5\n\n## Waiver of the non-builder rule\nThe waiver of the non-builder rule is accepted.\n',
            'negated': '# G5\n\n## Waiver of the non-builder rule\nThe owner refused to waive the non-builder rule, because a helper exists. No waiver.\n',
            'Reason: TBD': '# G5\n\n## Waiver of the non-builder rule\nThe waiver is accepted. Reason: TBD\n',
            'template sentence': '# G5\n\n## Waiver of the non-builder rule (only if it applies)\nLeave this section out when every step was run by a non-builder; otherwise give the reason.\n',
            'one-word reason': '# G5\n\n## Waiver of the non-builder rule\nThe waiver of the non-builder rule is accepted because reasons.\n',
            'no section heading': '# G5\n\nNo UAT helper was named by 2026-12-01. The waiver of the non-builder rule is accepted because the reviews stand as the independent check.\n',
            'the unfilled template': open(os.path.join(SKILL, 'assets', 'g5_record_template.md'), encoding='utf-8').read(),
        }
        for label, text in bad_records.items():
            rc, _, _, d = as_dana(V()).write(G5, text).run()
            check(f'F3  a G5 record with {label}: no waiver, G05 is a gap', rc == 1 and 'G05' in fired(d, 'gap') and not fired(d, 'waived'),
                  d and d['waiver'])
        def g5(body):
            return '# G5\n\n## Waiver of the non-builder rule\n' + body + '\n'
        good_texts = {
            'a reason that says "no helper was named"': g5('The waiver of the non-builder rule is accepted because no UAT helper was named by 2026-12-01.'),
            '"I accept … Reason: nobody outside the build was free"': g5('I accept the waiver of the non-builder rule. Reason: nobody outside the build was free this week.'),
            '"Waiver accepted: … because nobody else was available"': g5('Waiver accepted: Dana Example ran all UAT steps because nobody else was available before the date.'),
            '"granted because the team could not spare a helper"': g5('The waiver is granted because the facilities team could not spare a helper.'),
            'the reason in its own paragraph': g5('The waiver of the non-builder rule is accepted.\n\nReason: the only facilities helper left the company in November.'),
        }
        for label, text in good_texts.items():
            rc, _, _, d = as_dana(V()).write(G5, text).run()
            check(f'F2  a valid waiver with {label}: waived, complete', rc == 0 and 'G05' in fired(d, 'waived'), d and d['waiver']['detail'])
        bad_texts = {
            'the owner rejecting it before a quoted acceptance': g5('Dana rejects the waiver of the non-builder rule. The waiver request said it is accepted because the helper was ill all week.'),
            '"accepted by nobody"': g5('The waiver of the non-builder rule is accepted by nobody, because Sam Lee was available all week.'),
            'only a question': g5('Waiver requested; is it accepted? Reason: the helper was ill all week.'),
            'struck-through text': g5('~~The waiver of the non-builder rule is accepted because the helper was ill all week.~~'),
            'two waiver sections': g5('The waiver of the non-builder rule is accepted.') + '\n## Waiver of the non-builder rule\nReason: the only facilities helper left the company in November.\n',
            '"declines"': g5('The owner declines the waiver of the non-builder rule because a helper exists.'),
            '"denies"': g5('Dana denies the waiver, although it was accepted by the team because time was short.'),
        }
        for label, text in bad_texts.items():
            rc, _, _, d = as_dana(V()).write(G5, text).run()
            check(f'F2  {label}: no waiver, G05 gap', rc == 1 and 'G05' in fired(d, 'gap') and not fired(d, 'waived'), d and d['waiver']['detail'])
        for cell in ('Product owner', 'Facilities lead', 'me (the owner)', 'Build lead', 'the owner', 'I'):
            rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | ' + cell).run()
            check(f'F3  a runner named only by "{cell}" resolves to the builder: G05 gap', rc == 1 and 'G05' in fired(d, 'gap'), d and sorted(fired(d, 'gap')))
        rc, _, _, d = as_dana(V(), 'Product owner').write(G5, GOOD_WAIVER).run()
        check('F4  "Product owner" alone, even under a valid waiver: no person named, G05 gap',
              rc == 1 and any(f['rule'] == 'G05' and 'no person named' in f['message'] for f in d['findings']))
        for text in ('The build lead is Dana Example; the UAT helper is a person who did not build the app.',
                     'Dana Example is the build lead; the UAT helper is a person who did not build the app.'):
            r = V().edit(SLICE, 'In MVP 1, Dana Example holds the first\ntwo; the UAT helper is a person who did not build the app.', text)
            rc, _, _, d = r.run()
            check(f'N2  "{text[:32]}…" names the builder', d and d['builders']['people'] == ['Dana Example'], d and d['builders'])
        rc, _, _, d = as_dana(V()).write(G5, GOOD_WAIVER).edit(
            SLICE, '- If no UAT helper is named by 2026-12-01, the product owner runs every UAT step, and the waiver of the non-builder\n'
                   '  rule is recorded in the G5 record with the reason.\n', '').run()
        check('F4  no waiver item in the slice: the G5 waiver is not honored (G05 gap)', rc == 1 and 'G05' in fired(d, 'gap'), d and d['waiver'])
        rc, _, _, d = as_dana(V(), 'Claude (build agent)').write(G5, GOOD_WAIVER).run()
        check('F4  an AI build agent stays a gap under a valid waiver', rc == 1 and 'G05' in fired(d, 'gap') and not fired(d, 'waived'))
        rc, _, _, d = as_dana(V(), 'Alex Builder (developer)').write(G5, GOOD_WAIVER).run('--builder', 'Alex Builder')
        check('F4  the waiver covers only the person its item names (the product owner), not another builder',
              rc == 1 and 'G05' in fired(d, 'gap') and d['waiver']['people'] == ['Dana Example'], d and d['waiver'])

        # ── F5 / C9: builders ────────────────────────────────────────────────────────────────────────────────
        rc, _, _, d = as_dana(V().edit(SLICE, 'Dana Example holds the first', 'Dana Example (facilities lead) holds the first'),
                              'Dana Example (facilities lead)').run()
        check('F5  "Dana Example (facilities lead) holds" names a builder', rc == 1 and 'G05' in fired(d, 'gap') and d['builders']['people'] == ['Dana Example'])
        rc, _, _, d = as_dana(V().edit(SLICE, 'In MVP 1, Dana Example holds the first\ntwo;', 'In MVP 1, the first two are held by Dana Example;'),
                              'Dana Example (facilities lead)').run()
        check('F5  "held by Dana Example" names a builder', rc == 1 and 'G05' in fired(d, 'gap') and d['builders']['people'] == ['Dana Example'])
        rc, _, _, d = V().edit(SLICE, 'In MVP 1, Dana Example holds the first\ntwo;', 'In MVP 1, the roles are shared;').run()
        check('F5  no person-builder named: "the non-builder rule can\'t be checked" is a gap that points at --builder',
              rc == 1 and any(f['rule'] == 'G05' and 'no builder is named' in f['message'] and '--builder' in f['message'] for f in d['findings']))
        rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | session demo-session-0001').run()
        check('F5  a build session id in "Run by" is a builder', rc == 1 and 'G05' in fired(d, 'gap'))
        for cell, why in (('Build lead (did not build it)', 'role words win over "did not build it"'),
                          ('Dana Example (did not build it)', 'the name wins over "did not build it"')):
            rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | ' + cell).run()
            check(f'C9  {why}', rc == 1 and 'G05' in fired(d, 'gap'), d and sorted(fired(d, 'gap')))
        # R4 half-edit: under the R3 C1 rule one shared word never matches a builder, so these two are gaps only
        # because they name no person (a first name alone; a title plus a surname), not because a token matched
        for cell, why in (('Dana (facilities)', 'a builder\'s first name alone'), ('Ms. Example', 'a title plus a builder\'s surname')):
            rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | ' + cell).run()
            g05 = [f['message'] for f in d['findings'] if f['rule'] == 'G05'] if d else []
            check(f'C9  {why} is "no person named" (G05 gap), not a token match with the builder',
                  rc == 1 and g05 and all('no person named' in m for m in g05), g05)

        # ── F6: Playwright widths ───────────────────────────────────────────────────────────────────────────
        pw = json.load(open(os.path.join(EX, 'perfect', EV, 'playwright.json'), encoding='utf-8'))
        for p_ in pw['config']['projects']:
            p_['metadata'] = {}
            p_['use'] = {'viewport': {'width': 360 if p_['name'] == 'phone-360' else 1280}}
        rc, _, _, d = V().write(EV + '/playwright.json', json.dumps(pw)).run()
        check('F6  a project with no metadata.viewportWidth has no known width (use.viewport is not in real reports): G12',
              rc == 1 and 'G12' in fired(d, 'gap') and d['evidence']['playwright']['no_width'] == ['phone-360', 'laptop'])
        pw = json.load(open(os.path.join(EX, 'perfect', EV, 'playwright.json'), encoding='utf-8'))
        pw['suites'][0]['suites'][0]['specs'][0]['tests'][1]['status'] = 'unexpected'
        rc, _, _, d = V().write(EV + '/playwright.json', json.dumps(pw)).run()
        check('F6  a failed laptop result is a G12 gap', rc == 1 and 'G12' in fired(d, 'gap'))

        # ── F7 / C5: change requests ────────────────────────────────────────────────────────────────────────
        def cr(r, title, status, extra=''):
            return r.edit(PLAN, 'change_requests: []', f'change_requests:\n  - id: CR-01\n    title: "{title}"\n    status: {status}\n{extra}')

        def without_st02(r):
            return r.edit(UAT, '| 3 | AC-02.1 | pass | ' + SAM + ' | 2026-12-02 | Second lead refused |\n', '') \
                    .edit(UAT, '| ST-01, ST-02 |', '| ST-01 |').rm('docs/rooms/reviews/code/ST-02.review.json')
        for status, drops in (('approved', True), ('applied', True), ('accepted', False), ('done', False), ('rejected', False),
                              ('withdrawn', False), ('proposed', False)):
            rc, _, _, d = without_st02(cr(V(), 'Drop ST-02 from MVP 1', status)).run()
            ok = (d['stories']['counted'] == ['ST-01']) if drops else (d['stories']['counted'] == ['ST-01', 'ST-02'] and rc == 1)
            check(f'F7  a CR with status {status} {"drops" if drops else "drops nothing"}', ok, d and d['stories'])
        rc, _, _, d = without_st02(V().edit(SLICE, '| — | None yet | — | — |', '| CR-01 | Drop ST-02 | none | Approved? No: rejected by the owner |')).run()
        check('F7  a slice row "Approved? No: rejected" drops nothing', d['stories']['counted'] == ['ST-01', 'ST-02'])
        rc, _, _, d = cr(V(), 'Keep ST-02, drop nothing; add ST-03', 'applied').run()
        check('C5  "drop nothing; add ST-03": nothing dropped, ST-03 added and needs its review and UAT',
              d['stories']['counted'] == ['ST-01', 'ST-02', 'ST-03'] and not d['stories']['dropped']
              and any(f['rule'] == 'G08' and 'ST-03' in f['message'] for f in d['findings'])
              and any(f['rule'] == 'G04' and 'AC-03.1' in f['message'] for f in d['findings']), d and d['stories'])
        rc, _, _, d = without_st02(cr(V(), 'Swap: drop ST-02, add ST-03 to MVP 1', 'approved')).run()
        check('C5  "drop ST-02, add ST-03": the drop stops at its clause', d['stories']['counted'] == ['ST-01', 'ST-03']
              and d['stories']['dropped'] == [{'story': 'ST-02', 'by': 'CR-01'}])
        rc, _, _, d = cr(V(), 'Build the day view in MVP 1', 'approved',
                         '    changes:\n      - new_milestone:\n          id: MS-05\n          stories: [ST-03]\n').run()
        check('C5  a new milestone\'s stories are added', d['stories']['added'] == [{'story': 'ST-03', 'by': 'CR-01'}])
        rc, _, _, d = without_st02(cr(V(), 'Drop ST-02 from MVP 1', 'approved')).run()
        check('C6  "2 of 2 stories" left after an approved drop is a check (G17), not a gap', 'G17' in fired(d, 'check') and 'G17' not in fired(d, 'gap'))

        # ── C6: slice status and an unexplained count ───────────────────────────────────────────────────────
        rc, _, _, d = V().edit(SLICE, 'status: approved', 'status: draft') \
                         .edit(SLICE, '| ST-02 | No silent overwrite | REQ-02 | Must | Overwrites cause the collisions M-01 counts |\n', '').run()
        check('C6  a draft slice is a gap (G20); "2 of 2" with 1 story and no drop is a gap (G17)',
              rc == 1 and {'G20', 'G17'} <= fired(d, 'gap'), d and sorted(fired(d, 'gap')))

        # ── C1: record identity ─────────────────────────────────────────────────────────────────────────────
        rc, _, _, d = V().edit('docs/rooms/reviews/code/ST-02.review.json', '"story": "ST-02"', '"story": "ST-01"').run()
        check('C1  a review-code record of another story is a gap', rc == 1 and any(f['rule'] == 'G08' and 'reviews "ST-01"' in f['message'] for f in d['findings']))
        rc, _, _, d = V().edit('docs/rooms/05-rollout.md', 'version: 1', 'version: 2').run()
        check('C1  a rollout review of an older version is a gap (G15)', rc == 1 and 'G15' in fired(d, 'gap') and verdict(d, 'X1') == 'gap')
        rc, _, _, d = V().edit('docs/rooms/reviews/05-rollout.review.json', '"docs/rooms/05-rollout.md"', '"docs/rooms/03-mvp-slice.md"').run()
        check('C1  a review of another document does not stand for the rollout', rc == 1 and 'G15' in fired(d, 'gap'))

        # ── C2: axe and npm audit shapes ────────────────────────────────────────────────────────────────────
        axe_bad = {'violations as an object': '{"url":"/app/","violations":{"color-contrast":{"nodes":[1,2]}}}',
                   'an empty list (no page)': '[]', 'results as an object': '{"results": {"violations": [{"id":"x","nodes":[{}]}]}}',
                   'violations as a number': '{"url":"/","violations":3}', 'not JSON': '{oops', 'violations as a string': '{"url":"/","violations":""}',
                   'violations as an empty object': '{"url":"/","violations":{}}',
                   'results and top-level violations': '{"results":[], "violations":[{"id":"label","nodes":[{}]}]}'}
        for label, text in axe_bad.items():
            rc, _, err, d = V().write(EV + '/axe.json', text).run()
            check(f'C2  axe report with {label}: G13 gap, no crash', rc == 1 and 'G13' in fired(d, 'gap'), f'rc={rc} {err[-200:]}')
        rc, _, _, d = V().write(EV + '/axe-2.json', '{"results":[]}').run()
        check('C2  a second axe file that scanned no page is its own G13', rc == 1 and any(f['rule'] == 'G13' and 'axe-2.json' in f['where'] for f in d['findings']))
        audit_bad = {'critical only': '{"metadata":{"vulnerabilities":{"high":0,"critical":2}}}',
                     'npm 6 advisory high, empty counts': '{"advisories":{"1":{"severity":"high"}},"metadata":{"vulnerabilities":{}}}',
                     'npm 7 package high, empty counts': '{"auditReportVersion":2,"vulnerabilities":{"lodash":{"severity":"high"}},"metadata":{"vulnerabilities":{}}}',
                     'an error object': '{"error":{"code":"ENOLOCK","summary":"no lockfile"}}',
                     'high as a string': '{"metadata":{"vulnerabilities":{"high":"1","critical":0}}}',
                     'high null': '{"metadata":{"vulnerabilities":{"high":null}}}', 'counts as a list': '{"metadata":{"vulnerabilities":[]}}',
                     'counts 0 but a package high': '{"vulnerabilities":{"old":{"severity":"critical"}},"metadata":{"vulnerabilities":{"high":0,"critical":0}}}',
                     'not JSON': 'npm ERR! code ENOAUDIT'}
        for label, text in audit_bad.items():
            rc, _, err, d = V().write(EV + '/npm-audit.json', text).run()
            check(f'C2  npm audit with {label}: G14 gap, no crash', rc == 1 and 'G14' in fired(d, 'gap'), f'rc={rc} {err[-200:]}')

        # ── C3: malformed inputs never crash ────────────────────────────────────────────────────────────────
        for label, rel_, text, rule in (('a review record that is a list', 'docs/rooms/reviews/code/ST-01.review.json', '[]', 'G08'),
                                        ('a review record with counts as a list', 'docs/rooms/reviews/code/ST-01.review.json',
                                         '{"schema":"review-code/1","story":"ST-01","status":"Ready","counts":[0]}', 'G08'),
                                        ('a build record that is not JSON', 'docs/rooms/build/ST-01.build.json', '{nope', 'G21'),
                                        ('a rollout review that is a string', 'docs/rooms/reviews/05-rollout.review.json', '"Ready"', 'G15')):
            rc, _, err, d = V().write(rel_, text).run()
            check(f'C3  {label}: {rule} gap, no crash', rc == 1 and rule in fired(d, 'gap') and 'Traceback' not in err, err[-300:])
        rc, _, err, d = as_dana(V()).write(G5, b'## Waiver of the non-builder rule\nbad \xff byte\n', binary=True).run()
        check('C3  a G5 record that is not UTF-8: no waiver, G05 gap, no crash', rc == 1 and 'G05' in fired(d, 'gap') and 'UTF-8' in d['waiver']['detail'], err[-300:])
        rc, _, err, d = V().write(UAT, b'## Steps\n| Step |\n|---|\n| 1 \xff |\n', binary=True).run()
        check('C3  a UAT record that is not UTF-8: G01 gap, no crash', rc == 1 and 'G01' in fired(d, 'gap'), err[-300:])
        rc, _, err, d = V().write(EV + '/vitest.json', b'\xff\xfe', binary=True).run()
        check('C3  a test report that is not UTF-8 exits 2 with a reason', rc == 2 and 'Traceback' not in err and d is None, err[-300:])
        for label, rel_, text in (('a Playwright report that is not JSON', EV + '/playwright.json', '[1,2'),
                                  ('a Playwright report with no config', EV + '/playwright.json', '{"suites": {}}'),
                                  ('a vitest report whose results are numbers', EV + '/vitest.json', '{"testResults": [{"assertionResults": [1]}]}'),
                                  ('a vitest report whose files are strings', EV + '/vitest.json', '{"testResults": ["x"]}')):
            rc, _, err, d = V().write(rel_, text).run()
            check(f'C4  {label} exits 2 with a reason, no traceback', rc == 2 and d is None and 'Traceback' not in err, err[-300:])
        rc, _, err, d = V().write(EV + '/vitest-extra.json', '{"results": []}').run()
        check('C3  an unknown report format exits 2 and writes no record', rc == 2 and d is None and 'unknown report format' in err, err)
        rc, _, err, d = V().rm('docs/rooms/01-prd.md').run()
        check('C3  a missing PRD exits 2', rc == 2 and d is None and 'PRD' in err)
        p = subprocess.run([sys.executable, '-I', TOOL, '--app', 'rooms', '--repo', os.path.join(tmp, 'nowhere'), '--today', TODAY],
                           capture_output=True, text=True)
        check('C3  a missing slice exits 2', p.returncode == 2 and 'slice' in p.stderr and 'Traceback' not in p.stderr)
        p = subprocess.run([sys.executable, '-I', TOOL, '--app', 'rooms', '--repo', V().path, '--today', '2026-02-30'], capture_output=True, text=True)
        check('C3  --today that is not a calendar date is refused', p.returncode == 2)

        # ── C4: the M-01 test must be a unit test ───────────────────────────────────────────────────────────
        vit = json.load(open(os.path.join(EX, 'perfect', EV, 'vitest.json'), encoding='utf-8'))
        vit['testResults'][0]['assertionResults'] = [a for a in vit['testResults'][0]['assertionResults'] if 'M-01' not in a['title']]
        pw = json.load(open(os.path.join(EX, 'perfect', EV, 'playwright.json'), encoding='utf-8'))
        pw['suites'][0]['suites'][0]['specs'][0]['title'] = 'M-01 shows on the org report'
        rc, _, _, d = V().write(EV + '/vitest.json', json.dumps(vit)).write(EV + '/playwright.json', json.dumps(pw)).run()
        check('C4  a Playwright test that names M-01 is not the unit test: G10', rc == 1 and 'G10' in fired(d, 'gap'))

        # ── C7 / C2 / C3 (round 2): end-to-end runs ordered by date; only the final run is judged ─────────────────
        E2E = '| ST-01, ST-02 | pass | ' + SAM + ' | 2026-12-02 | One phone, one laptop |\n'

        def e2e(*rows):
            return V().edit(UAT, E2E, ''.join(f'| {st} | {res} | {who} | {day} | {note} |\n' for st, res, who, day, note in rows))
        SAM2 = 'Sam Lee (did not build it)'
        for label, rows, rc_want, gap in (
                ('a later failed run is the final run: gap', [('ST-01, ST-02', 'pass', SAM2, '2026-12-01', 'ok'), ('ST-01, ST-02', 'fail', SAM2, '2026-12-02', 'laptop broke')], 1, True),
                ('an earlier failed run, then a pass: complete, with a check', [('ST-01, ST-02', 'fail', SAM2, '2026-12-01', 'broke'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok')], 0, False),
                ('an earlier blocked run, then a pass: complete, with a check', [('ST-01, ST-02', 'blocked', SAM2, '2026-12-01', 'env down'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok')], 0, False),
                ('an earlier rehearsal by a builder, then a pass: complete, with a check', [('ST-01, ST-02', 'pass', 'Dana Example', '2026-12-01', 'rehearsal'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok')], 0, False),
                ('same date, the later row fails: gap', [('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok'), ('ST-01', 'fail', SAM2, '2026-12-02', 'regression after hotfix')], 1, True),
                ('a run dated after today: gap, never sorted earlier', [('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-09', 'future')], 1, None),
                ('a run with a malformed date: gap', [('ST-01, ST-02', 'pass', SAM2, '2026-12-01', 'ok'), ('ST-01, ST-02', 'fail', SAM2, '2026-12-2', 'booking lost')], 1, None),
                ('a run with no date: gap', [('ST-01, ST-02', 'pass', SAM2, '2026-12-01', 'ok'), ('ST-01, ST-02', 'fail', SAM2, '', 'booking lost')], 1, None),
                ('rows out of date order: the latest date is final (C2)', [('ST-01, ST-02', 'fail', SAM2, '2026-12-02', 'booking refused wrongly'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-01', 'ok')], 1, True),
                ('a final run by a builder: gap', [('ST-01, ST-02', 'pass', SAM2, '2026-12-01', 'ok'), ('ST-01, ST-02', 'pass', 'Dana Example', '2026-12-02', 'rerun')], 1, True)):
            rc, _, _, d = e2e(*rows).run()
            if gap is None:      # a bad date: a gap on that row, and it is not listed as an earlier run
                check(f'F3  {label}', rc == rc_want and any(f['rule'] == 'G06' and f['grade'] == 'gap' and 'never treated as an earlier'
                                                           in f['message'] for f in d['findings']) and 'G06' not in fired(d, 'check'),
                      d and [(f['rule'], f['grade'], f['message'][:80]) for f in d['findings']])
                continue
            check(f'C7  {label}', rc == rc_want and ('G06' in fired(d, 'gap')) == gap and 'G06' in fired(d, 'check'),
                  d and [(f['rule'], f['grade'], f['message'][:80]) for f in d['findings']])
        rc, _, _, d = e2e(('ST-01, ST-02', 'fail', SAM2, '2026-12-01', 'crashed at booking'), ('ST-01, ST-02', 'pass', SAM2, '2026-12-02', 'ok')).run()
        check('C7  the check names the earlier run with its date, result, runner and note', any(
            f['rule'] == 'G06' and f['grade'] == 'check' and '2026-12-01, fail, run by Sam Lee' in f['message'] and 'crashed at booking' in f['message']
            for f in d['findings']))

        # ── F1 (round 2): each item is checked on its own text; a shared finding is kept once and lists each item ──
        rc, _, _, d = V().edit(SLICE, '- Go / no-go at G5', '- UAT is recorded in the UAT record.\n- Go / no-go at G5') \
                         .edit(UAT, '| 3 | AC-02.1 | pass | ' + SAM + ' | 2026-12-02 | Second lead refused |\n', '').run()
        g02 = [f for f in d['findings'] if f['rule'] == 'G02']
        check('F1  two UAT items (and the waiver item, which names UAT): one G02 finding listing all three; each reads gap',
              len(g02) == 1 and g02[0]['criteria'] == ['RC-1', 'RC-6', 'RC-7'] and verdict(d, 'RC-1') == verdict(d, 'RC-7') == 'gap', g02)
        r = V().edit(SLICE, '- Playwright passes at 360 CSS pixels and at laptop size, and the automated accessibility scan (axe) reports 0\n'
                            '  violations on every screen.\n',
                     '- The automated accessibility scan (axe) reports 0 violations on every screen.\n'
                     '- Playwright passes at 360 CSS pixels and at laptop size.\n- The M-02 unit test passes.\n').rm(EV + '/playwright.json')
        rc, _, _, d = r.run()
        check('F1  separate axe, Playwright and M-02 items each run on their own text: G12 and G10 gaps, the axe item met',
              rc == 1 and {'G12', 'G10'} <= fired(d, 'gap') and verdict(d, 'RC-6') == 'gap' and verdict(d, 'RC-7') == 'gap'
              and verdict(d, 'RC-5') == 'met (checked parts)', d and [(c['id'], c['verdict']) for c in d['criteria']])
        rc, _, _, d = V().edit(SLICE, '- Go / no-go at G5: Dana Example (facilities lead).',
                               '- Go / no-go at G5: Dana Example (facilities lead), once `npm audit` reports 0 critical.') \
                         .edit(EV + '/npm-audit.json', '"critical": 0', '"critical": 1').run()
        check('F1  a go / no-go item that names npm audit is checked on its own text', rc == 1 and verdict(d, 'RC-7') == 'gap')

        # ── deferrals ───────────────────────────────────────────────────────────────────────────────────────
        rc, _, _, d = V().edit('docs/rooms/build/ST-02.build.json', '"closes_with": "ST-02"', '"closes_with": "ST-03"').run()
        check('deferral  closing with a story not in this release is a gap (G21)', rc == 1 and 'G21' in fired(d, 'gap'))
        vit = json.load(open(os.path.join(EX, 'perfect', EV, 'vitest.json'), encoding='utf-8'))
        vit['testResults'][0]['assertionResults'][1]['status'] = 'skipped'
        rc, _, _, d = V().write(EV + '/vitest.json', json.dumps(vit)).run()
        check('deferral  a deferred AC that does not pass at G5 is a gap (G21)', rc == 1 and 'G21' in fired(d, 'gap'))

        # ── no UAT record, no evidence folder ───────────────────────────────────────────────────────────────
        rc, _, _, d = V().rm(UAT).run()
        check('no-uat  G01 is a gap', rc == 1 and set(EXPECTED['no-uat']['gaps']) <= fired(d, 'gap'))
        r = V()
        shutil.rmtree(r.p(EV))
        rc, out, _, d = r.run()
        outputs.append(('noev stdout', out))
        check('no evidence  G09, G10, G12, G13, G14 gaps', rc == 1 and {'G09', 'G10', 'G12', 'G13', 'G14'} <= fired(d, 'gap'))

        # ── round 3 ──────────────────────────────────────────────────────────────────────────────────────────
        rc, _, _, d = V().edit(SLICE, '- Playwright passes at 360 CSS pixels and at laptop size, and the automated accessibility scan (axe) reports 0\n'
                               '  violations on every screen.\n', '- playwright passes at 360 CSS pixels and at laptop size.\n'
                               '- The automated accessibility scan (axe) reports 0 violations on every screen.\n').rm(EV + '/playwright.json').run()
        check('R3 F1  a lowercase "playwright" item is checked: no report, G12 gap', rc == 1 and 'G12' in fired(d, 'gap') and verdict(d, 'RC-5') == 'gap')
        G = load_tool()
        saved = G.CHECKS['audit']
        G.CHECKS['audit'] = lambda ctx, text, O: None
        try:
            res = G.run('rooms', V().path, None, G.a_date(TODAY))
        finally:
            G.CHECKS['audit'] = saved
        check('R3 F1  a kind that read no evidence and raised no finding is a G00 gap ("ran on nothing")',
              any(f['rule'] == 'G00' and 'ran on nothing' in f['message'] for f in res['findings']), res['findings'])
        rc, _, _, d = V().edit(SLICE, '- Go / no-go at G5', '- The on-call runbook is published and the support lead signs off the UAT results.\n- Go / no-go at G5').run()
        c7 = d['criteria'][6]
        check('R3 F2  clauses no kind checks are listed, and the item reads "met (checked parts)"',
              rc == 0 and c7['verdict'] == 'met (checked parts)' and any('on-call runbook is published' in u for u in c7['unchecked'])
              and any('support lead signs off' in u for u in c7['unchecked']), c7)
        check('R3 F2  perfect items whose every clause is checked read "met" (no leftovers)',
              verdict(Repo(tmp, 'p3').run()[3], 'RC-2') == 'met')
        for cell in ('TBD', '-', 'n/a', 'someone', 'DE', 'UAT helper (did not build it)', 'facilities coordinator',
                     'UAT Helper', 'QA Team (did not build it)', 'Facilities Coordinator', 'Test Lead'):
            rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | ' + cell).run()
            check(f'R3 F4  "Run by" = "{cell}": no person named, G05 gap', rc == 1 and any(
                f['rule'] == 'G05' and ('no person named' in f['message'] or 'Nobody is named' in f['message']) for f in d['findings']),
                d and [f['message'][:70] for f in d['findings']])
        for cell, why in (('Dana Lee (facilities coordinator, did not build it)', 'a different person who shares a first name'),
                          ('Sam Lee (example tester, did not build it)', 'a builder\'s surname inside parentheses')):
            rc, _, _, d = V().edit(UAT, SAM, cell, count=0).run()
            check(f'R3 C1  {why} is not a builder: complete', rc == 0, d and d['findings'])
        rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | Dana Example (did not build it)').run('--builder', 'Dana Maria Example')
        check('R3 C1  first plus last name matches a three-part builder name', rc == 1 and 'G05' in fired(d, 'gap'))
        rc, _, _, d = V().edit(UAT, 'app: room-booking', 'app: something-else').edit(UAT, 'slice_version: 1', 'slice_version: 7').run()
        check('R3 C2  a UAT record whose header names another app or slice version: G01 gap',
              rc == 1 and any(f['rule'] == 'G01' and 'not tied to this slice' in f['message'] for f in d['findings']))
        rc, _, _, d = V().edit(UAT, '2026-12-02', '2026-11-20', count=0).run()
        check('R3 C3  UAT older than the newest review-code record: a G07 check', rc == 0 and 'G07' in fired(d, 'check'), d and d['findings'])
        fake = os.path.join(tmp, 'fake_readiness.py')
        open(fake, 'w').write('import json, sys\nprint(json.dumps({"summary": {"lines": 13, "done": 13, "planned": 0, "n/a": 0, '
                              '"overdue": 0, "gate_ok": True, "missing": []}, "lines": []}))\nsys.exit(1)\n')
        saved = G.READINESS
        G.READINESS = fake
        try:
            res = G.run('rooms', V().path, None, G.a_date(TODAY))
            check('R3 C4  readiness exit 1 with gate_ok true is still a G11 gap', any(f['rule'] == 'G11' for f in res['findings']))
            open(fake, 'w').write('import time\ntime.sleep(5)\n')
            G.READINESS_TIMEOUT = 1
            try:
                G.run('rooms', V().path, None, G.a_date(TODAY))
                check('R3 C4  a readiness run past the timeout is "can\'t read" (exit 2)', False, 'no CantRead')
            except G.CantRead as e:
                check('R3 C4  a readiness run past the timeout is "can\'t read" (exit 2)', 'did not finish' in str(e))
        finally:
            G.READINESS, G.READINESS_TIMEOUT = saved, 60
        rc, _, _, d = V().edit(SLICE, '| — | None yet | — | — |', '| CC-1 | Drop ST-01 and ST-02 | none | Accepted by Dana Example |').run()
        check('R3 C5  zero counted stories is a gap', rc == 1 and any(f['rule'] == 'G17' and 'No story is counted' in f['message'] for f in d['findings']))
        rc, _, _, d = V().edit(SLICE, '- Go / no-go at G5: Dana Example (facilities lead).',
                               '- Go / no-go at G5 only after the pilot team confirms the support runbook: Dana Example (facilities lead).').run()
        check('R3 C6  a go / no-go item with a condition: the condition is listed and raised as a G22 check',
              'G22' in fired(d, 'check') and any('support runbook' in u for u in d['criteria'][6]['unchecked']), d and d['criteria'][6])
        r = V()
        s_ = open(r.p(SLICE), encoding='utf-8').read()
        r.write(SLICE, '\ufeff' + s_)
        u_ = open(r.p(UAT), encoding='utf-8').read()
        r.write(UAT, '\ufeff' + u_.replace('\n', '\r\n'))
        rc, _, err, d = r.run()
        check('R3 C7  a byte-order mark and CRLF line ends read like plain UTF-8', rc == 0, (err, d and d['findings']))
        rc, _, _, d = V().write('docs/rooms/reviews/code/ST-01.review.json', json.dumps({
            'schema': 'review-code/1', 'story': 'ST-01', 'status': 'Ready', 'counts': {'fix': 0, 'check': 1, 'note': 0},
            'findings': [{'id': 'F1', 'grade': 'Fix', 'message': 'SQL injection'}]})).run()
        check('R3 N2  a record that counts Fix 0 but lists a Fix finding is a G08 gap',
              rc == 1 and any(f['rule'] == 'G08' and 'counts do not match' in f['message'] for f in d['findings']))
        r = V()
        outside = os.path.join(tmp, 'outside-ev')
        shutil.move(r.p(EV), outside)
        os.symlink(outside, r.p(EV))
        rc, _, _, d = r.run()
        check('R3 N2  an evidence folder that resolves outside the repo is not read: G09 gap',
              rc == 1 and any(f['rule'] == 'G09' and 'outside the repo' in f['message'] for f in d['findings']))
        import time as _t
        t0 = _t.time()
        long = V()
        long.edit(SLICE, 'In MVP 1, Dana Example holds the first', 'In MVP 1, ' + ' '.join(['Dana Example'] * 4000) + ' holds the first')
        long.run()
        check('R3 N1  a very long Roles paragraph is capped: the run takes seconds, not minutes', _t.time() - t0 < 15, f'{_t.time() - t0:.1f}s')

        # ── round 4 ──────────────────────────────────────────────────────────────────────────────────────────
        def g05_no_person(d):
            return any(f['rule'] == 'G05' and 'no person named' in f['message'] for f in d['findings']) if d else False
        for cell in ('UAT Helper', 'QA Team (did not build it)', 'Facilities Coordinator', 'Test Lead', 'The Pilot Team'):
            rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | ' + cell).run()
            check(f'R4 Fix1  "Run by" = "{cell}" (role or team words only): no person named, G05 gap', rc == 1 and g05_no_person(d))
        rc, _, _, d = V().edit(SLICE, 'UAT helper (WS-03)', 'Acceptance Steward (WS-03)').edit(
            UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | Acceptance Steward').run()
        check('R4 Fix1  "Run by" equal to a role the Roles paragraph names ("Acceptance Steward"): G05 gap', rc == 1 and g05_no_person(d))
        rc, _, _, d = V().edit(UAT, SAM, 'Sam Lead (facilities coordinator, did not build it)', count=0).run()
        check('R4 Fix1  a person whose surname is a role word ("Sam Lead") is still a person: complete', rc == 0, d and d['findings'])
        rc, _, _, d = V().edit(SLICE, 'has a passing test.', 'has a passing test (legal signs off the privacy notice by 2026-12-01).').run()
        c2 = d['criteria'][1]
        check('R4 Fix2  a parenthesis with a date and a clause is listed, not dropped: RC-2 "met (checked parts)"',
              c2['verdict'] == 'met (checked parts)' and any('legal signs off the privacy notice' in u for u in c2['unchecked']), c2)
        rc, _, _, d = V().edit(SLICE, 'has a passing test.', 'has a passing test (see ADR-001, PRD, 2026-11-29; owner\'s decision at G4).').run()
        check('R4 Fix2  a parenthesis of citations only is dropped: RC-2 still "met"', d['criteria'][1]['verdict'] == 'met', d['criteria'][1])
        src = open(os.path.join(EX, 'perfect', 'app', 'tests', 'rooms.test.ts'), encoding='utf-8').read()
        rc, _, _, d = V().write('app/tests/rooms.test.ts', src.replace("test('M-01", "test.fails('M-01")).run()
        check('R4 Fix3  an M-01 test marked test.fails ("passed" in vitest) is not counted: G10 gap, G09 check names it',
              rc == 1 and 'G10' in fired(d, 'gap') and 'G09' in fired(d, 'check'), d and d['findings'])
        r = V().write('app/tests/rooms.test.ts', src + "test.fails('AC-02.1 a held slot is still double-booked (known bug)', () => { expect(0).toBe(1) })\n")
        vt = json.load(open(r.p(EV + '/vitest.json'), encoding='utf-8'))
        for a in vt['testResults'][0]['assertionResults']:
            if a['title'].startswith('AC-02.1'):
                a['status'] = 'skipped'
        vt['testResults'][0]['assertionResults'].append({'ancestorTitles': [], 'fullName': 'x', 'status': 'passed', 'failureMessages': [],
                                                         'title': 'AC-02.1 a held slot is still double-booked (known bug)'})
        rc, _, _, d = r.write(EV + '/vitest.json', json.dumps(vt)).run()
        check('R4 Fix3  AC-02.1: the real test skipped and a test.fails twin "passed": G09 gap',
              rc == 1 and any(f['rule'] == 'G09' and 'AC-02.1' in f['where'] for f in d['findings'] if f['grade'] == 'gap'), d and d['findings'])
        pw = json.load(open(os.path.join(EX, 'perfect', EV, 'playwright.json'), encoding='utf-8'))
        pw['suites'][0]['suites'][0]['specs'][0]['tests'][0]['expectedStatus'] = 'failed'
        rc, _, _, d = V().write(EV + '/playwright.json', json.dumps(pw)).run()
        check('R4 Fix3  a Playwright result with expectedStatus "failed" is not a pass: G12 gap and a G09 check',
              rc == 1 and 'G12' in fired(d, 'gap') and 'G09' in fired(d, 'check'), d and d['findings'])
        rc, _, _, d = V().write('app/tests/rooms.test.ts', src.replace(
            "test('M-01 computed from the seeded history equals its known value', () => {",
            "test('M-01 computed from the seeded history equals its known value', ({ browserName }) => {\n"
            "  test.fail(browserName === 'webkit', 'known bug')")).run()
        check('R3b Check3  an M-01 test with a conditional test.fail(cond, …) in its body is not counted: G10 gap, G09 check names it',
              rc == 1 and 'G10' in fired(d, 'gap') and 'G09' in fired(d, 'check'), d and d['findings'])
        R_ = load_shared('test_report')
        pwf = os.path.join(tmp, 'pw-inverted.json')
        open(pwf, 'w', encoding='utf-8').write(json.dumps(pw))
        res = R_.load(pwf)
        inv = [x for x in res if x['status'] == 'inverted']
        check('R4 Fix3  test_report reads expectedStatus "failed" as "inverted", counts it apart, and its verdict is not passed',
              len(inv) == 1 and R_.summary(res)['counts']['inverted'] == 1 and R_.verdict(inv) == 'expected-to-fail only', inv)
        rc, _, _, d = V().edit(UAT, '| 2 | AC-01.2 | pass | ' + SAM, '| 2 | AC-01.2 | pass | Dana Maria Example').run()
        check('R4 Check1  "Dana Maria Example" names the Roles holder Dana Example: a builder, G05 gap', rc == 1 and 'G05' in fired(d, 'gap'),
              d and d['findings'])
        rc, _, _, d = V().edit(UAT, SAM, 'Dana Lee Smith (facilities coordinator, did not build it)', count=0).run()
        check('R4 Check1  a run that holds the first name but not the last ("Dana Lee Smith") is not the builder: complete', rc == 0,
              d and d['findings'])
        rc, _, _, d = as_dana(V()).edit(UAT, '| 1 | AC-01.1 | pass | Dana Example (product owner)', '| 1 | AC-01.1 | pass | ' + SAM) \
            .edit(UAT, '| 3 | AC-02.1 | pass | Dana Example (product owner)', '| 3 | AC-02.1 | pass | ' + SAM).write(G5, GOOD_WAIVER).run()
        chk = [f['message'] for f in d['findings'] if f['rule'] == 'G05' and f['grade'] == 'check'] if d else []
        check('R4 Check2  a helper ran steps 1 and 3 while step 2 ran under the waiver: a G05 check that the condition may not hold',
              rc == 0 and 'G05' in fired(d, 'waived') and chk and '1, 3' in chk[0] and 'may not hold' in chk[0], d and d['findings'])
        r = V()
        raw = open(r.p(EV + '/vitest.json'), encoding='utf-8').read()
        rc, _, err, d = r.write(EV + '/vitest.json', '\ufeff' + raw).run()
        check('R4 Note3  a test report with a byte-order mark reads like plain UTF-8: complete', rc == 0, (err, d and d['findings']))
        tool_src = open(TOOL, encoding='utf-8').read()
        skill_md = open(os.path.join(SKILL, 'SKILL.md'), encoding='utf-8').read()
        check('R4 Half  the tool and SKILL.md cite rules G00–G22, and the KINDS comment no longer says "runs once"',
              'G01-G21' not in tool_src and 'G00–G22' in tool_src and 'G00–G21' not in skill_md and 'G00–G22' in skill_md
              and 'Each kind runs once' not in tool_src)

        # ── the script's own words never decide ────────────────────────────────────────────────────────────
        bad = [(label, m.group(0)) for label, text in outputs for m in [FORBIDDEN.search(own_words(text))] if m]
        check('words  no go / ship / approved / recommend in the script\'s own words', not bad, bad)
        for label in ('perfect', 'broken'):
            d = json.load(open(os.path.join(tmp, label, 'docs', 'rooms', 'release', 'G5-evidence.json'), encoding='utf-8'))
            m = FORBIDDEN.search(own_json_words(d))
            check(f'words  {label} JSON never decides', not m, m and m.group(0))
        tpl = open(os.path.join(SKILL, 'assets', 'g5_evidence_template.md'), encoding='utf-8').read()
        check('words  the evidence template\'s own text never decides', not FORBIDDEN.search(own_words(tpl)))

        # ── the real repo, read-only ───────────────────────────────────────────────────────────────────────
        real = os.path.abspath(os.path.join(SKILLS, '..', '..'))
        if os.path.isfile(os.path.join(real, 'docs', 'travel', '03-mvp-slice.md')):
            p = subprocess.run([sys.executable, '-I', TOOL, '--app', 'travel', '--repo', real, '--no-write', '--json'],
                               capture_output=True, text=True)
            ok = p.returncode in (0, 1) and 'Traceback' not in p.stderr
            d = json.loads(p.stdout) if ok else None
            check('real  docs/travel reads without a crash and states its gaps', ok and d['status'].startswith('Evidence')
                  and (p.returncode == 0) == (d['counts']['gap_findings'] == 0), p.stderr[-300:])
            check('real  12 stories in; the Roles holder is a builder', d and len(d['stories']['listed_in']) == 12
                  and d['builders']['people'] == ['Eugene Tarasov'], d and d['builders'])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    after = {c: os.path.exists(c) and sorted(os.listdir(c)) for c in CACHES}
    new = [c for c in CACHES if after[c] and after[c] != BEFORE[c]]
    check('no __pycache__ written by this run in the tools this skill loads', not new, new)
    print('\n'.join(lines))
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        print(f'{len(lines) - len(failures)} of {len(lines)} passed — FAIL')
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


def load_shared(name):
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(SKILLS, '_shared', name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


def load_tool():
    key = '_release_gate_tool'
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, TOOL)
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


if __name__ == '__main__':
    main()
