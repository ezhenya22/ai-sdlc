#!/usr/bin/env python3
"""Tests for the shared tools: prd.py, prd_json.py, story_pack.py, ac_tests.py.

  python3 -I .claude/skills/_shared/test_shared.py      (exit 0 = all pass)

Three kinds of check: (1) a small demo PRD built in a temp folder, mutated one defect at a time, to prove every
malformed input raises PrdError with the right code and never a traceback or a smaller count; (2) the real travel PRD,
read only, for the counts the gate record approved; (3) test files written into the temp folder for the trace.
Nothing is written outside the temp folder. Demo data only.
"""
import hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REAL = os.path.join(ROOT, 'docs', 'travel', '01-prd.md')

# The counts the product owner approved, by PRD version (docs/travel/gates/G2.md). The gate record says "94 table
# rows with ids": that is 76 rows of the seven rules tables plus the 18 rows of the two question tables.
# When a new version is approved, add its line here from the gate record; until then this test fails on purpose.
# v7 (G2 addendum 3, 2026-11-29): 17 requirements, 21 stories and 99 criteria are the gate record's own words; the
# other counts are those of docs/travel/01-prd.json, regenerated and checked fresh at that addendum.
REAL_COUNTS = {5: {'requirements': 17, 'stories': 21, 'criteria': 94, 'rows': 76, 'questions': 18, 'measures': 3,
                   'tables': 7, 'row_citations': 152},
               7: {'requirements': 17, 'stories': 21, 'criteria': 99, 'rows': 79, 'questions': 20, 'measures': 3,
                   'tables': 7, 'row_citations': 160}}


def load(name):
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P, J, SP, T = load('prd'), load('prd_json'), load('story_pack'), load('ac_tests')

MINI = '''---
doc_type: prd
app: rooms
version: 3
status: approved
owner: Facilities lead (demo role)
brief: docs/rooms/00-brief.md
sources:
  - docs/rooms/00-brief.md
---

# Room booking: product requirements

**What binds the build:** Requirements, "Who may do what", Rules and limits, User stories and Non-functional
requirements. The other sections explain them. If two places disagree, the document has a defect: stop and ask.

**How to cite it:** every requirement, story, criterion, table row and open question has an id. A test's name starts
with the criterion it proves and, when that criterion points at a table, the row: `AC-01.2 RF-02 slot in the past`.

## Summary

| | |
|---|---|
| **Problem** | Two teams book the same room. |

## Goals and measures

| Id | Kind | Measure | Target |
|---|---|---|---|
| M-01 | Success metric | Share of meetings that start in a free room | 95% |

**How each is computed**

- **M-01** counts every booked slot.

**Worked examples** (each row is a test)

| Id | Measure | Given | Expected |
|---|---|---|---|
| WE-01 | M-01 | Four slots, one double-booked | 75% |

## Users and jobs

| Role | Job to be done | How often |
|---|---|---|
| Team lead | Book a room | confirm — the facilities lead, by 2026-12-04 |

**Who may do what**

Each cell is one word. **own:** only on bookings this person made. **yes:** allowed. **no:** refused.

| Id | Action | Team lead | Coordinator |
|---|---|---|---|
| PM-01 | Book a slot | yes | no |
| PM-02 | Cancel a booking | own | yes |

- **Records are permanent.** A cancelled booking stays in the history (RF-01).

## Requirements

| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | A lead can book a free room for a time slot | Must | M-01 |
| REQ-02 | A booked slot cannot be taken by someone else | Must | M-01 |

## Rules and limits

Prefixes: **RF** request fields, **NL** numbers and limits.

**Request fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| RF-01 | Room | Required | "Pick a room" |
| RF-02 | Start | Now or later | "That time has passed" |
| RF-04 | End | After the start | "End is before the start" |

**Numbers and limits**

A criterion that uses one of these numbers cites its row.

| Id | Limit | Value | Where the number comes from |
|---|---|---|---|
| NL-01 | A booking shows for everyone | Within 2 seconds | Owner's number, 2026-11-28 (Q-02) |
| NL-02 | Longest booking | confirm — the facilities lead, by 2026-12-02 | To be set (Q-01) |

## User stories

| Story | Title | Role | Requirement | Priority |
|---|---|---|---|---|
| ST-01 | Book a free room | Team lead | REQ-01 | Must |
| ST-02 | Keep my booking | Team lead | REQ-02 | Must |

### ST-01 — Book a free room

**As a** team lead, **I want** to book a free room, **so that** my meeting has a place.

Requirement: REQ-01 · Must

Depends on: Q-01

Acceptance criteria:

- **AC-01.1** **Given** every field meets its rules (RF-01 to RF-04), **When** I book, **Then** the slot shows my persona within 2 seconds (NL-01).
- **AC-01.2** **Given** a field breaks a rule (RF-01 to RF-04), **When** I book, **Then** that field shows the rule's message and nothing is booked.
- **AC-01.3** **Given** the booking is longer than the limit (NL-02), **When** I book, **Then** it is refused.

### ST-02 — Keep my booking

**As a** team lead, **I want** my booking protected, **so that** nobody takes my room.

Requirement: REQ-02 · Must

Acceptance criteria:

- **AC-02.1** **Given** I hold a slot, **When** another lead books it, **Then** they see "Booked" and the request is refused (the same refusal as AC-01.2 gives for a past slot).
- **AC-02.2** **Given** my seat's cell in "Who may do what" (PM-01, PM-02) says "no", **When** I try, **Then** the request is refused.

## Non-functional requirements

- **Accessibility:** WCAG 2.2 level AA.
    - Every action works by keyboard.
- **Privacy:** no real personal data.
- **Security:** the server decides (Q-02). A booking longer than NL-02 is refused on the server.

## Non-goals

- **Desk booking.** Not now.
- **Recurring bookings.** Deferred.

## Open questions

A story that says "Depends on: Q-nn" can change with that answer. Until the answer comes, the story is built as
written.

| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-01 | How long may one booking be (NL-02)? | The facilities lead | 2026-12-02 |
| Q-02 | Is 2 seconds right once measured? | The builder | 2026-12-04, or sooner |

## Dependencies

- **The room list:** owed by facilities, needed 2026-12-01, for ST-01.

## Terms

| Term | Meaning |
|---|---|
| Slot | One room for one stretch of time |
'''

TS_FULL = '''import { describe, it, test, expect } from 'vitest'
// test('AC-02.2 PM-02 in a comment is not a test', () => {})
const quote = /['"(]/g
describe('ST-01 book a free room', () => {
  describe('AC-01.2 a field breaks a rule', () => {
    it('RF-01 no room picked', () => { expect(1 / 2).toBe(0.5) })
    it('RF-02 slot in the past', () => { const s = `a ${'}'} b` })
    test.each([[1], [2]])('RF-04 end before start %s', (n) => {})
  })
  test('AC-01.1 RF-01 to RF-04 every field valid', () => {})
  test('AC-01.1 NL-01 shows within 2 seconds', () => {})
  test("AC-01.3 NL-02 longer than the limit", () => {})
})
test(`AC-02.1 another lead is refused`, async () => {})
'''
SQL_FULL = '''-- AC-02.2 PM-01 a coordinator cannot book
SELECT ok(false, 'AC-02.2 PM-02 a lead cannot cancel another lead''s booking');
'''


def main():
    tmp = tempfile.mkdtemp(prefix='shared-')
    lines, failures = [], []

    def check(name, ok, detail=''):
        lines.append(f'{"PASS" if ok else "FAIL"}  {name}' + (f'  {detail}' if detail else ''))
        if not ok:
            failures.append(f'{name}: {detail}')

    def write(rel, text, mode='w'):
        p = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode, **({} if 'b' in mode else {'encoding': 'utf-8'})) as f:
            f.write(text)
        return p

    def mini(name, *edits):
        text = MINI
        for old, new in edits:
            assert old in text, f'fixture edit not found: {old!r}'
            text = text.replace(old, new, 1)
        return write(f'{name}/docs/rooms/01-prd.md', text)

    def cli(tool, *args):
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, tool), *args], capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    def raises(name, code, *edits, also=None):
        """The mutated PRD raises PrdError carrying `code`; the CLI exits 2 without a traceback."""
        path = mini(name, *edits)
        try:
            P.parse_prd(path)
            check(f'prd  {name} raises PrdError [{code}]', False, 'no error raised')
            return
        except P.PrdError as e:
            codes = [p['code'] for p in e.problems]
            ok = code in codes and all(k in p for p in e.problems for k in ('code', 'line', 'where', 'message'))
            if also:
                ok = ok and also(e)
            rc, out, err = cli('prd.py', path)
            ok = ok and rc == 2 and 'Traceback' not in err and f'[{code}]' in err
            check(f'prd  {name} raises PrdError [{code}]', ok, f'{len(e.problems)} problem(s): {", ".join(codes)}')
        except Exception as e:                                # anything else is the traceback the brief forbids
            check(f'prd  {name} raises PrdError [{code}]', False, f'{type(e).__name__}: {e}')

    # ── prd.py on the demo PRD ───────────────────────────────────────────────
    good = mini('good')
    prd = P.parse_prd(good)
    c = prd['counts']
    check('prd  demo PRD counts', (c['requirements'], c['stories'], c['criteria'], c['rows'], c['questions'],
                                   c['measures']) == (2, 2, 5, 8, 2, 1), str(c))
    check('prd  header, version, status, sha256',
          prd['version'] == 3 and prd['status'] == 'approved' and prd['head']['app'] == 'rooms'
          and prd['head']['sources'] == ['docs/rooms/00-brief.md']
          and prd['sha256'] == hashlib.sha256(open(good, 'rb').read()).hexdigest())
    s1 = prd['stories']['ST-01']
    check('prd  story fields', s1['title'] == 'Book a free room' and s1['role'] == 'Team lead'
          and s1['sentence'].startswith('As a team lead, I want') and s1['requirements'] == ['REQ-01']
          and s1['priority'] == 'Must' and s1['depends_on'] == ['Q-01'], str({k: s1[k] for k in s1 if k != 'criteria'}))
    a11 = s1['criteria'][0]
    check('prd  range skips an id that was never there (RF-03)',
          a11['rows'] == ['RF-01', 'RF-02', 'RF-04', 'NL-01'], str(a11['rows']))
    check('prd  given / when / then', a11['given'].startswith('every field') and a11['when'] == 'I book'
          and a11['then'].startswith('the slot shows'))
    s2 = prd['stories']['ST-02']
    check('prd  a criterion named in another story is not that story\'s own',
          [x['id'] for x in s2['criteria']] == ['AC-02.1', 'AC-02.2'] and s2['criteria'][0]['refs'] == ['AC-01.2']
          and [x['id'] for x in s1['criteria']] == ['AC-01.1', 'AC-01.2', 'AC-01.3'])
    r = prd['rows']['RF-02']
    check('prd  row cells by column name', r['table'] == 'Request fields' and r['section'] == 'Rules and limits'
          and r['cells'] == {'Field': 'Start', 'Rule': 'Now or later',
                             'Message when the rule is broken': '"That time has passed"'}, str(r))
    check('prd  open confirm on a row', prd['rows']['NL-02']['confirm'] == {'who': 'the facilities lead',
                                                                             'by': '2026-12-02'}
          and prd['rows']['NL-01']['confirm'] is None and prd['rows']['NL-02']['cites'] == {'questions': ['Q-01']})
    q = prd['questions']
    check('prd  questions: text, owner, by', q['Q-02']['owner'] == 'The builder' and q['Q-02']['by'] == '2026-12-04'
          and q['Q-02']['by_text'] == '2026-12-04, or sooner' and q['Q-01']['cites'] == {'rows': ['NL-02']})
    check('prd  binding names resolve', prd['binding'] == ['Requirements', 'Who may do what', 'Rules and limits',
                                                           'User stories', 'Non-functional requirements'],
          str(prd['binding']))
    check('prd  sections, subsections, tables',
          prd['section_order'][:3] == ['Summary', 'Goals and measures', 'Users and jobs']
          and 'Who may do what' in prd['subsections'] and list(prd['tables']) ==
          ['Worked examples', 'Who may do what', 'Request fields', 'Numbers and limits']
          and prd['tables']['Who may do what']['columns'] == ['Id', 'Action', 'Team lead', 'Coordinator']
          and 'Records are permanent' in prd['tables']['Who may do what']['notes'])
    check('prd  measures, terms, nfr, rule about open questions',
          list(prd['measures']) == ['M-01'] and prd['terms'] == {'Slot': 'One room for one stretch of time'}
          and [n['name'] for n in prd['nfr']] == ['Accessibility', 'Privacy', 'Security']
          and prd['nfr'][2]['rows'] == ['NL-02'] and prd['nfr'][2]['questions'] == ['Q-02']
          and prd['open_question_rule'].startswith('A story that says') and prd['warnings'] == [])

    # ── prd.py: malformed input raises, lists every problem, never tracebacks ─
    raises('heading-ST-3', 'story-heading', ('### ST-02 — Keep my booking', '### ST-2 — Keep my booking'),
           also=lambda e: 'ST-2' in str(e))
    raises('heading-no-title', 'story-heading', ('### ST-02 — Keep my booking', '### ST-02'))
    raises('duplicate-requirement', 'duplicate-id', ('| REQ-02 | A booked', '| REQ-01 | A booked'))
    raises('duplicate-story', 'duplicate-id', ('### ST-02 — Keep my booking', '### ST-01 — Keep my booking'))
    raises('duplicate-criterion', 'duplicate-id', ('- **AC-01.3**', '- **AC-01.2**'))
    raises('duplicate-row', 'duplicate-id', ('| RF-04 | End', '| RF-02 | End'))
    raises('duplicate-question', 'duplicate-id', ('| Q-02 | Is 2', '| Q-01 | Is 2'))
    raises('invalid-date-question', 'invalid-date', ('| The facilities lead | 2026-12-02 |',
                                                     '| The facilities lead | 2026-02-30 |'))
    raises('invalid-date-confirm', 'invalid-date', ('by 2026-12-04 |', 'by 2026-13-01 |'))
    raises('question-without-date', 'question-date', ('| The facilities lead | 2026-12-02 |',
                                                      '| The facilities lead | soon |'))
    raises('zero-requirements', 'no-requirements',
           ('| REQ-01 | A lead can book a free room for a time slot | Must | M-01 |\n', ''),
           ('| REQ-02 | A booked slot cannot be taken by someone else | Must | M-01 |\n', ''))
    raises('zero-stories', 'no-stories', ('### ST-01 — Book a free room', '#### Book a free room'),
           ('### ST-02 — Keep my booking', '#### Keep my booking'))
    raises('no-stories-section', 'no-stories', ('## User stories', '## Stories'))
    raises('bullet-without-id', 'criterion-id', ('- **AC-01.3** **Given**', '- **Given**'))
    raises('criterion-not-a-bullet', 'criterion-id', ('- **AC-01.3** **Given**', '  - **AC-01.3** **Given**'))
    raises('criterion-under-wrong-story', 'criterion-story', ('- **AC-02.2**', '- **AC-03.2**'))
    raises('row-does-not-exist', 'unknown-id', ('longer than the limit (NL-02)', 'longer than the limit (NL-09)'))
    raises('range-end-does-not-exist', 'unknown-id', ('breaks a rule (RF-01 to RF-04)', 'breaks a rule (RF-01 to RF-07)'))
    raises('range-backwards', 'bad-range', ('breaks a rule (RF-01 to RF-04)', 'breaks a rule (RF-04 to RF-01)'))
    raises('no-such-table', 'unknown-id', ('longer than the limit (NL-02)', 'longer than the limit (ZZ-02)'))
    raises('question-does-not-exist', 'unknown-id', ('Depends on: Q-01', 'Depends on: Q-07'))
    raises('requirement-does-not-exist', 'unknown-id', ('Requirement: REQ-02 · Must', 'Requirement: REQ-09 · Must'),
           ('| ST-02 | Keep my booking | Team lead | REQ-02 | Must |', '| ST-02 | Keep my booking | Team lead | REQ-09 | Must |'))
    raises('story-names-no-requirement', 'story-requirement', ('Requirement: REQ-02 · Must\n', ''))
    raises('story-without-criteria', 'no-criteria',
           ('- **AC-02.1** **Given** I hold a slot, **When** another lead books it, **Then** they see "Booked" and the '
            'request is refused (the same refusal as AC-01.2 gives for a past slot).\n', ''),
           ('- **AC-02.2** **Given** my seat\'s cell in "Who may do what" (PM-01, PM-02) says "no", **When** I try, '
            '**Then** the request is refused.\n', ''))
    raises('malformed-row-id-cited', 'malformed-id', ('longer than the limit (NL-02)', 'longer than the limit (NL-2)'))
    raises('malformed-id-in-table', 'bad-id', ('| RF-04 | End', '| RF-4 | End'))
    raises('table-row-short', 'table-shape', ('| RF-04 | End | After the start | "End is before the start" |',
                                              '| RF-04 | End | After the start |'))
    raises('index-lists-a-story-with-no-block', 'index-mismatch',
           ('| ST-02 | Keep my booking | Team lead | REQ-02 | Must |',
            '| ST-02 | Keep my booking | Team lead | REQ-02 | Must |\n| ST-03 | Day view | Coordinator | REQ-02 | Should |'))
    raises('index-title-differs', 'index-mismatch', ('| ST-02 | Keep my booking |', '| ST-02 | Protect my booking |'))
    raises('story-outside-its-section', 'story-outside-section', ('## Non-goals', '### ST-09 — Stray story\n\n## Non-goals'))
    raises('binding-names-nothing', 'binding-name', ('Rules and limits, User stories', 'Rules and limits, Screens, User stories'))
    raises('no-header', 'header', ('---\ndoc_type: prd', '\ndoc_type: prd'))
    raises('version-not-a-number', 'header', ('version: 3', 'version: three'))
    raises('section-twice', 'duplicate-section', ('## Terms', '## Summary'))
    raises('prefix-in-two-tables', 'prefix-reused', ('| NL-02 | Longest booking', '| RF-09 | Longest booking'),
           ('longer than the limit (NL-02)', 'longer than the limit (RF-09)'), ('longer than NL-02', 'longer than RF-09'),
           ('be (NL-02)?', 'be (RF-09)?'))

    many = mini('three-defects', ('### ST-02 — Keep my booking', '### ST-2 — Keep my booking'),
                ('| The facilities lead | 2026-12-02 |', '| The facilities lead | 2026-02-30 |'),
                ('| REQ-02 | A booked', '| REQ-01 | A booked'))
    try:
        P.parse_prd(many)
        check('prd  three defects: every one is listed', False, 'no error')
    except P.PrdError as e:
        codes = {p['code'] for p in e.problems}
        check('prd  three defects: every one is listed',
              {'story-heading', 'invalid-date', 'duplicate-id'} <= codes and str(e).count('\n  - ') == len(e.problems),
              ', '.join(sorted(codes)))
    loose = P.parse_prd(many, strict=False)
    check('prd  strict=False returns the problems instead of raising',
          len(loose['problems']) >= 3 and all(p['line'] for p in loose['problems']))

    for name, data in (('empty', b''), ('not-utf8', b'\xff\xfe\x00junk'), ('only-text', b'hello\n')):
        path = write(f'{name}/01-prd.md', data, 'wb')
        try:
            P.parse_prd(path)
            ok, detail = False, 'no error'
        except P.PrdError as e:
            ok, detail = True, e.problems[0]['code']
        except Exception as e:
            ok, detail = False, f'{type(e).__name__}: {e}'
        rc, out, err = cli('prd.py', path)
        check(f'prd  {name} file raises PrdError', ok and rc == 2 and 'Traceback' not in err, detail)
    try:
        P.parse_prd(os.path.join(tmp, 'nowhere', '01-prd.md'))
        check('prd  missing file raises PrdError', False)
    except P.PrdError as e:
        check('prd  missing file raises PrdError', e.problems[0]['code'] == 'unreadable')
    try:
        P.parse_prd(tmp)
        check('prd  a folder raises PrdError', False)
    except P.PrdError as e:
        check('prd  a folder raises PrdError', e.problems[0]['code'] == 'unreadable')

    ok_comment = mini('comment', ('## Non-goals', '<!-- a sample, not a story:\n### ST-9\n| Id | x |\n|---|---|\n| RF-1 | y |\n-->\n\n'
                                                   '```\n### ST-8 — in a code fence\n```\n\n## Non-goals'))
    try:
        check('prd  headings and tables inside a comment or a code fence are not read',
              P.parse_prd(ok_comment)['counts']['stories'] == 2)
    except P.PrdError as e:
        check('prd  headings and tables inside a comment or a code fence are not read', False, str(e))
    old = write('old/01-prd.md', '''---
doc_type: prd
app: rooms
version: 1
status: draft
---
# Rooms
## Requirements
| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | A lead can book a room | Must | M-01 |
## User stories
### ST-01 — Book a room
As a team lead, I want to book a room, so that my meeting has a place.
Requirement: REQ-01
Acceptance criteria:
- **AC-01.1** Given a room is free, When I book it, Then the slot shows my persona.
- AC-01.2 Given a slot in the past, When I book it, Then it is refused.
## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Can a coordinator cancel? | The facilities lead | 2026-12-04 |
''')
    o = P.parse_prd(old)
    check('prd  the first PRD format (no index, no bold, no Q ids) still reads, with a note',
          o['counts']['criteria'] == 2 and o['stories']['ST-01']['role'] == 'team lead'
          and o['stories']['ST-01']['priority'] is None and o['stories']['ST-01']['criteria'][1]['when'] == 'I book it'
          and o['questions'] == {} and len(o['warnings']) == 2, str(o['warnings']))

    # ── the real PRD ─────────────────────────────────────────────────────────
    real = P.parse_prd(REAL)
    want = REAL_COUNTS.get(real['version'])
    got = {k: real['counts'][k] for k in (want or REAL_COUNTS[5])}
    check(f'real PRD v{real["version"]}: counts equal the gate record',
          want is not None and got == want,
          ' · '.join(f'{v} {k}' for k, v in got.items()) if want else
          f'no approved counts for v{real["version"]} in REAL_COUNTS: add them from docs/travel/gates/ ({got})')
    check('real PRD: every criterion has given, when and then; no warning',
          all(x['given'] and x['when'] and x['then'] for s in real['stories'].values() for x in s['criteria'])
          and real['warnings'] == [], str(real['warnings']))
    if real['version'] == 5:
        st4 = real['stories']['ST-04']
        check('real PRD v5: ST-04', st4['requirements'] == ['REQ-04'] and st4['depends_on'] == ['Q-10']
              and st4['role'] == 'Manager' and [x['id'] for x in st4['criteria']] == ['AC-04.1', 'AC-04.2', 'AC-04.3', 'AC-04.4']
              and st4['criteria'][0]['rows'] == ['PF-01', 'PF-02', 'PF-04', 'PF-05'] and st4['criteria'][1]['rows'] == ['PF-03'])
        st20 = real['stories']['ST-20']
        check('real PRD v5: ST-20 owns 4 criteria and only names 5 others',
              len(st20['criteria']) == 4 and st20['criteria'][2]['refs'] == ['AC-03.5', 'AC-07.4', 'AC-13.2', 'AC-19.2', 'AC-12.2']
              and len(real['stories']['ST-03']['criteria']) == 7 and len(st20['criteria'][0]['rows']) == 20)
        check('real PRD v5: binding, tables, questions',
              real['binding'] == ['Requirements', 'Who may do what', 'How each is computed',
                                  'What a change or a cancel does', 'Rules and limits', 'User stories',
                                  'Non-functional requirements', 'Terms']
              and sorted(t['prefix'] for t in real['tables'].values()) == ['CC', 'CF', 'NL', 'PF', 'PM', 'RF', 'WE']
              and real['questions']['Q-01']['by'] == '2026-12-04'
              and real['questions']['Q-11']['cites']['rows'] == ['NL-02', 'NL-03', 'NL-04', 'NL-05', 'NL-12']
              and real['rows']['NL-15']['confirm']['by'] == '2026-12-02')

    # ── prd_json.py ──────────────────────────────────────────────────────────
    out, _ = J.write(good)
    first = open(out, encoding='utf-8').read()
    J.write(good)
    data = json.loads(first)
    check('json  written next to the Markdown, same bytes twice, sorted keys, version and sha256',
          out == os.path.splitext(good)[0] + '.json' and first == open(out, encoding='utf-8').read()
          and first == json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + '\n'
          and data['version'] == 3 and data['sha256'] == prd['sha256'] and data['counts']['criteria'] == 5
          and not any('time' in k or k == 'date' for k in data))
    check('json  --check passes when fresh', cli('prd_json.py', good, '--check')[0] == 0)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(first.replace('Book a free room', 'Book any room'))
    rc, _, err = cli('prd_json.py', good, '--check')
    check('json  --check fails on a JSON edited by hand', rc == 1 and 'edited by hand' in err, err.strip()[:80])
    J.write(good)
    with open(good, 'a', encoding='utf-8') as f:
        f.write('\nA new closing line.\n')
    rc, _, err = cli('prd_json.py', good, '--check')
    check('json  --check fails when the Markdown changed', rc == 1 and 'stale' in err, err.strip()[:80])
    rc2, _, _ = cli('prd_json.py', good)
    check('json  writing again makes it fresh', rc2 == 0 and cli('prd_json.py', good, '--check')[0] == 0)
    os.remove(out)
    rc, _, err = cli('prd_json.py', good, '--check')
    check('json  --check fails when the JSON is missing', rc == 1 and 'missing' in err)
    rc, _, err = cli('prd_json.py', many, '--check')
    check('json  a malformed PRD exits 2 and writes nothing',
          rc == 2 and 'Traceback' not in err and cli('prd_json.py', many)[0] == 2
          and not os.path.exists(os.path.splitext(many)[0] + '.json'))
    rc, _, err = cli('prd_json.py', REAL, '--check')
    check('json  docs/travel/01-prd.json is fresh against the real PRD', rc == 0,
          'run: python3 -I .claude/skills/_shared/prd_json.py docs/travel/01-prd.md' if rc else '')

    # ── story_pack.py ────────────────────────────────────────────────────────
    good = mini('pack')
    packs = os.path.join(tmp, 'pack', 'out')
    rc, out, err = cli('story_pack.py', good, 'ST-01', '--out', packs)
    jp, mp = SP.pack_paths(packs, 'ST-01')
    pack = json.load(open(jp, encoding='utf-8')) if os.path.exists(jp) else {}
    md = open(mp, encoding='utf-8').read() if os.path.exists(mp) else ''
    check('pack  writes ST-01.pack.json and ST-01.pack.md', rc == 0 and bool(pack) and bool(md), err.strip()[:120])
    cr = {x['id']: x for x in pack.get('criteria', [])}
    check('pack  story, requirement with text, PRD version and sha256',
          pack['story'] == {'id': 'ST-01', 'title': 'Book a free room', 'role': 'Team lead', 'priority': 'Must',
                            'sentence': 'As a team lead, I want to book a free room, so that my meeting has a place.',
                            'depends_on': ['Q-01']}
          and pack['requirements'][0]['id'] == 'REQ-01' and pack['requirements'][0]['text'].startswith('A lead can book')
          and pack['prd']['version'] == 3 and pack['prd']['sha256'] == P.parse_prd(good)['sha256'])
    check('pack  every criterion carries the full cells of each row it cites',
          [r['id'] for r in cr['AC-01.2']['rows']] == ['RF-01', 'RF-02', 'RF-04']
          and cr['AC-01.2']['rows'][1]['cells']['Message when the rule is broken'] == '"That time has passed"'
          and cr['AC-01.3']['rows'][0]['confirm'] == {'who': 'the facilities lead', 'by': '2026-12-02'})
    check('pack  limits, questions with owner and date, the rule, the value that waits',
          [r['id'] for r in pack['limits']] == ['NL-01', 'NL-02']
          and [(x['id'], x['owner'], x['by']) for x in pack['open_questions']] ==
          [('Q-01', 'The facilities lead', '2026-12-02'), ('Q-02', 'The builder', '2026-12-04')]
          and 'the story\'s "Depends on" line' in pack['open_questions'][0]['via']
          and pack['open_question_rule'].startswith('A story that says')
          and [w['row'] for w in pack['waits_for']] == ['NL-02'], str(pack['open_questions']))
    check('pack  non-functional requirements, terms, test names, design "none yet"',
          [i['name'] for i in pack['nfr']['items']] == ['Accessibility', 'Privacy', 'Security']
          and pack['nfr']['applies_to'] == 'every story' and pack['terms'] == {'Slot': 'One room for one stretch of time'}
          and [t['starts_with'] for t in pack['test_names']['required']] ==
          ['AC-01.1 RF-01', 'AC-01.1 RF-02', 'AC-01.1 RF-04', 'AC-01.1 NL-01', 'AC-01.2 RF-01', 'AC-01.2 RF-02',
           'AC-01.2 RF-04', 'AC-01.3 NL-02']
          and pack['design']['says'] == {'wireframe': 'none yet', 'adrs': 'none yet'} and pack['design']['adrs'] == []
          and pack['dependencies'][0]['names_this_story'] is True)
    check('pack  the Markdown says the same', all(x in md for x in (
        '# ST-01 — Book a free room', 'sha256 `' + pack['prd']['sha256'], '### AC-01.2', '| RF-02 | Start |',
        'Wireframe: none yet', 'none yet', '`AC-01.2 RF-02 <what it checks>`', 'Q-01', 'The facilities lead')))
    p2 = SP.build_pack(P.parse_prd(good), 'ST-02', good)
    check('pack  a criterion named from another story comes with its text; notes come with the table',
          p2['referenced']['AC-01.2']['story'] == 'ST-01' and 'nothing is booked' in p2['referenced']['AC-01.2']['text']
          and 'Records are permanent' in p2['tables']['Who may do what']['notes']
          and [r['id'] for r in p2['other_rows']] == ['RF-01'])
    check('pack  --check passes when fresh', cli('story_pack.py', good, 'ST-01', '--out', packs, '--check')[0] == 0)
    with open(mp, 'a', encoding='utf-8') as f:
        f.write('\nan extra line\n')
    rc, _, err = cli('story_pack.py', good, 'ST-01', '--out', packs, '--check')
    check('pack  --check fails on a Markdown edited by hand', rc == 1 and 'edited by hand' in err)
    cli('story_pack.py', good, 'ST-01', '--out', packs)
    write('pack/docs/rooms/wireframes/ST-01-book-a-free-room.html', '<html data-story="ST-01"></html>')
    write('pack/docs/rooms/adr/ADR-001-live-updates.md', '---\ndoc_type: adr\nstatus: approved\n---\n# ADR-001 — Live updates\n\n'
                                                           '## Requirements served\n- REQ-01\n')
    write('pack/docs/rooms/adr/ADR-002-other.md', '# ADR-002 — Other\n\n## Requirements served\n- REQ-02\n')
    rc, _, err = cli('story_pack.py', good, 'ST-01', '--out', packs, '--check')
    cli('story_pack.py', good, 'ST-01', '--out', packs)
    d = json.load(open(jp, encoding='utf-8'))['design']
    check('pack  finds the wireframe and the ADR that cites the requirement; the old pack is then stale',
          rc == 1 and 'design' in err and d['wireframe'].endswith('wireframes/ST-01-book-a-free-room.html')
          and [(a['id'], a['status'], a['cites']) for a in d['adrs']] == [('ADR-001', 'approved', ['REQ-01'])], str(d))
    text = open(good, encoding='utf-8').read()
    with open(good, 'w', encoding='utf-8') as f:
        f.write(text.replace('"That time has passed"', '"That time is gone"'))
    rc, _, err = cli('story_pack.py', good, 'ST-01', '--out', packs, '--check')
    check('pack  --check fails when the PRD changed a row the story cites', rc == 1 and 'criteria' in err and 'the PRD changed' in err,
          err.strip()[:160])
    cli('story_pack.py', good, 'ST-02', '--out', packs)
    with open(good, 'a', encoding='utf-8') as f:
        f.write('\nA closing line that no story uses.\n')
    rc, _, err = cli('story_pack.py', good, 'ST-02', '--out', packs, '--check')
    check('pack  --check fails on any PRD change, and says when the story is untouched',
          rc == 1 and 'nothing this story uses changed' in err, err.strip()[:160])
    rc, _, err = cli('story_pack.py', good, 'ST-02', '--out', os.path.join(tmp, 'pack', 'empty'), '--check')
    check('pack  --check fails when the pack is missing', rc == 1 and 'missing' in err)
    rc, _, err = cli('story_pack.py', good, 'ST-09', '--out', packs)
    check('pack  an unknown story exits 2', rc == 2 and 'ST-09 is not a story' in err and 'Traceback' not in err)
    rc, _, err = cli('story_pack.py', many, 'ST-01', '--out', packs)
    check('pack  a malformed PRD exits 2', rc == 2 and 'Traceback' not in err)

    all_packs = {sid: SP.build_pack(real, sid, REAL) for sid in real['stories']}
    need = sum(len(pk['test_names']['required']) for pk in all_packs.values())
    no_rows = sum(1 for s in real['stories'].values() for x in s['criteria'] if not x['rows'])
    check('pack  real PRD: a pack for every story; test names = criteria without rows + cited rows',
          len(all_packs) == real['counts']['stories'] and need == no_rows + real['counts']['row_citations'],
          f'{len(all_packs)} packs · {need} test names')
    if real['version'] == 5:
        p4 = all_packs['ST-04']
        check('pack  real ST-04: 4 criteria, 5 rows with cells, Q-10 with owner and date, NL-13 through Q-10',
              len(p4['criteria']) == 4 and p4['criteria'][0]['rows'][0]['cells']['Source'] == 'Guidelines, section "Air Travel"'
              and [(x['id'], x['by']) for x in p4['open_questions']] == [('Q-10', '2026-12-04')]
              and p4['open_questions'][0]['owner'].startswith('The panel')
              and [(r['id'], r['via']) for r in p4['limits']] == [('NL-13', ['Q-10'])]
              and len(p4['nfr']['items']) == 6 and [w['row'] for w in p4['nfr']['waits_for']] == ['NL-16']
              and len(p4['test_names']['required']) == 7 and len(p4['terms']) == 9
              and p4['prd']['version'] == 5 and p4['prd']['sha256'] == real['sha256'])
        check('pack  real ST-09 / ST-13 / ST-20 / ST-21: worked examples, table notes, named criteria, waiting value',
              len(all_packs['ST-09']['worked_examples']) == 11 and 'A business day' in all_packs['ST-09']['measure_rules']
              and 'If the manager declines a change' in all_packs['ST-13']['tables']['What a change or a cancel does']['notes']
              and all_packs['ST-20']['referenced']['AC-03.5']['story'] == 'ST-03'
              and 'own:' in all_packs['ST-20']['tables']['Who may do what']['notes']
              and [w['row'] for w in all_packs['ST-21']['waits_for']] == ['NL-15'])
    check('pack  same PRD in, same bytes out',
          all(SP.render_json(pk) == SP.render_json(SP.build_pack(real, sid, REAL)) and
              SP.render_md(pk) == SP.render_md(SP.build_pack(real, sid, REAL)) for sid, pk in all_packs.items()))

    # ── ac_tests.py: names ───────────────────────────────────────────────────
    pn = T.parse_name
    check('trace  a name: criterion id, then row ids',
          pn('AC-01.2 RF-05 end date before start') == {'ac': 'AC-01.2', 'rows': ['RF-05'], 'ranges': [], 'malformed': False}
          and pn('AC-12.1 NL-02, NL-03 both counts rise')['rows'] == ['NL-02', 'NL-03']
          and pn('AC-01.1 RF-01 to RF-12 every field valid')['ranges'] == [['RF-01', 'RF-12']]
          and pn('AC-04.3 approval keeps the flags')['rows'] == []
          and pn('AC-04.3 mentions PF-01 later')['rows'] == []
          and pn('shows AC-04.4 in the middle')['ac'] is None
          and pn('AC-4.1 one digit')['malformed'] and pn('AC-04.1.2 x')['malformed'] and pn('AC-10.10 x')['ac'] == 'AC-10.10')

    # ── ac_tests.py: readers ─────────────────────────────────────────────────
    tests = os.path.join(tmp, 'trace', 'tests')
    write('trace/tests/app/booking.test.ts', TS_FULL)
    write('trace/tests/sql/rls.sql', SQL_FULL)
    write('trace/tests/node_modules/pkg/x.test.ts', "test('AC-09.9 inside node_modules is not read', () => {})")
    found = T.scan(tests)
    shape = found.get('AC-01.2', [{}])[0]
    check('trace  scan(): {AC id: [{file, line, name, rows}]}',
          list(found) == ['AC-01.1', 'AC-01.2', 'AC-01.3', 'AC-02.1', 'AC-02.2']
          and all(k in shape for k in ('file', 'line', 'name', 'rows')) and shape['line'] == 6
          and shape['name'] == 'ST-01 book a free room > AC-01.2 a field breaks a rule > RF-01 no room picked', str(shape))
    check('trace  describe gives the criterion, the test gives the row; test.each, a comment and node_modules',
          [t['rows'] for t in found['AC-01.2']] == [['RF-01'], ['RF-02'], ['RF-04']]
          and found['AC-01.1'][0]['ranges'] == [['RF-01', 'RF-04']] and len(found['AC-02.2']) == 2
          and found['AC-02.2'][1]['name'].endswith("another lead's booking") and 'AC-09.9' not in found)
    write('trace/odd/a.spec.ts', '''import { test } from '@playwright/test'
test.describe('AC-01.2 on a phone', () => {
  test.beforeEach(async ({ page }) => { await page.goto('/') })
  test('RF-01 no room', async ({ page }) => { test.skip(isMobile, 'desktop only'); await test.step('open', async () => {}) })
  test('RF-02 skips itself', async () => { test.skip() })
  test.fixme('RF-04 not done', async () => {})
})
test.describe.skip('AC-01.3 a skipped block', () => { test('NL-02 inside', () => {}) })
test.only('AC-02.1 left in', () => {})
it.todo('AC-01.1 later')
test(`AC-02.2 ${row.id} built at run time`, () => {})
test(nameFromAVariable, () => {})
xit('AC-01.1 NL-01 x-prefixed', () => {})
''')
    odd = T.scan_files(os.path.join(tmp, 'trace', 'odd'))
    by = {t['title']: t for t in odd['tests']}
    check('trace  skip, fixme, todo, xit, a skipped block, test.skip() in the body, .only, a condition, a built name',
          bool(by['RF-02 skips itself']['skipped']) and bool(by['RF-04 not done']['skipped'])
          and bool(by['NL-02 inside']['skipped']) and by['NL-02 inside']['ac'] == 'AC-01.3'
          and bool(by['AC-01.1 later']['skipped']) and bool(by['AC-01.1 NL-01 x-prefixed']['skipped'])
          and by['RF-01 no room']['conditional'] and not by['RF-01 no room']['skipped']
          and [o['name'] for o in odd['only']] == ['AC-02.1 left in'] and by['AC-02.2']['dynamic']
          and len(odd['unreadable']) == 1 and len(odd['tests']) == 8, str(sorted(by)))
    write('trace/pw/cond.spec.ts', '''import { test } from '@playwright/test'
test('AC-01.1 NL-01 fails on one browser', async ({ browserName }) => {
  test.fail(browserName === 'webkit', 'known bug')
})
test('AC-01.2 RF-01 skips on one browser', async ({ browserName }) => {
  test.skip(browserName === 'webkit', 'flaky')
})
test('AC-01.3 NL-02 always expected to fail', async () => { test.fail() })
''')
    pw = {t['title']: t for t in T.scan_files(os.path.join(tmp, 'trace', 'pw'))['tests']}
    c, k, a = pw['AC-01.1 NL-01 fails on one browser'], pw['AC-01.2 RF-01 skips on one browser'], pw['AC-01.3 NL-02 always expected to fail']
    check('R3b Check3 trace  test.fail(cond, …) in a body: inverted and conditional, still counted; test.skip(cond, …) is not '
          'inverted; a bare test.fail() is inverted and not counted',
          c.get('inverted') and c['conditional'] and not c['skipped'] and not k.get('inverted') and k['conditional']
          and a.get('inverted') and bool(a['skipped']), str(sorted(pw)))
    write('trace/py/test_rooms.py', '''import pytest
def test_a():
    """AC-01.1 NL-01 shows within 2 seconds"""
@pytest.mark.skip
def test_b():
    """AC-01.3 NL-02 too long"""
class TestRules:
    """AC-01.2 a field breaks a rule"""
    def test_c(self):
        """RF-02 slot in the past"""
def test_no_docstring(): pass
''')
    write('trace/py/helper.py', 'def test_not_a_test_file():\n    """AC-01.1 not read"""\n')
    py = T.scan_files(os.path.join(tmp, 'trace', 'py'))
    check('trace  Python docstrings and SQL comments and strings',
          [(t['ac'], t['rows'], bool(t['skipped'])) for t in py['tests']] ==
          [('AC-01.1', ['NL-01'], False), ('AC-01.3', ['NL-02'], True), ('AC-01.2', ['RF-02'], False), (None, [], False)]
          and [t['line'] for t in found['AC-02.2']] == [1, 2])
    check('trace  one table holds the patterns', [l['name'] for l in T.LANGUAGES] == ['typescript', 'sql', 'python']
          and all(callable(getattr(T, l['reader'])) for l in T.LANGUAGES))

    # ── ac_tests.py: coverage and the CLI ────────────────────────────────────
    tprd = mini('trace')
    rc, out, err = cli('ac_tests.py', '--prd', tprd, '--tests', tests)
    check('trace  every criterion and every row has a test: N of N, exit 0',
          rc == 0 and 'Criteria with a test: 5 of 5' in out and 'Rows cited by a test: 10 of 10' in out
          and out.strip().split('\n')[-1].startswith('Trace: criteria with a test 5 of 5 · rows cited by a test 10 of 10 · Fix 0'),
          (out + err).strip()[-200:])
    rc, out, _ = cli('ac_tests.py', '--prd', tprd, '--tests', tests, '--json')
    res = json.loads(out) if rc == 0 else {}
    check('trace  --json', res.get('ok') is True and res['criteria'] == {'covered': 5, 'total': 5, 'missing': []}
          and res['rows']['total'] == 10 and res['by_criterion']['AC-01.2']['rows'] == {'RF-01': 1, 'RF-02': 1, 'RF-04': 1}
          and res['prd']['version'] == 3 and len(res['several_rows_in_one_test']) == 1)

    def variant(name, old, new):
        d = os.path.join(tmp, 'trace', name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(os.path.join(tests, 'app'), os.path.join(d, 'app'))
        shutil.copytree(os.path.join(tests, 'sql'), os.path.join(d, 'sql'))
        p = os.path.join(d, 'app', 'booking.test.ts')
        text = open(p, encoding='utf-8').read()
        assert old in text, old
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text.replace(old, new, 1))
        rc, out, err = cli('ac_tests.py', '--prd', tprd, '--tests', d, '--json')
        return rc, (json.loads(out) if out.strip().startswith('{') else {}), err

    rc, res, _ = variant('row-missing', "it('RF-02 slot in the past'", "it('slot in the past'")
    check('trace  a row with no test: exit 1 and the row is named',
          rc == 1 and res['rows']['missing'] == [{'criterion': 'AC-01.2', 'row': 'RF-02'}] and res['criteria']['covered'] == 5)
    rc, res, _ = variant('criterion-missing', 'test(`AC-02.1 another', 'test(`another')
    check('trace  a criterion with no test: exit 1', rc == 1 and res['criteria']['missing'] == ['AC-02.1'])
    rc, res, _ = variant('skipped', "it('RF-02 slot in the past'", "it.skip('RF-02 slot in the past'")
    check('trace  a skipped test is not counted', rc == 1 and len(res['skipped']) == 1
          and res['rows']['missing'] == [{'criterion': 'AC-01.2', 'row': 'RF-02'}])
    rc, res, _ = variant('unknown-criterion', 'test(`AC-02.1 another', 'test(`AC-02.1 another lead`, () => {})\ntest(`AC-07.1 no such')
    check('trace  a test that cites a criterion that does not exist is a Fix: exit 1',
          rc == 1 and [f['id'] for f in res['fix']] == ['AC-07.1'] and res['criteria']['covered'] == 5)
    rc, res, _ = variant('unknown-row', "test('AC-01.1 NL-01 shows", "test('AC-01.1 NL-01 NL-77 shows")
    check('trace  a test that cites a row that does not exist is a Fix: exit 1',
          rc == 1 and [f['id'] for f in res['fix']] == ['NL-77'] and res['rows']['covered'] == 10)
    rc, res, _ = variant('only', "test('AC-01.1 NL-01 shows", "test.only('AC-01.1 NL-01 shows")
    check('trace  a .only left in: exit 1', rc == 1 and len(res['only']) == 1 and res['criteria']['covered'] == 5)
    rc, res, _ = variant('uncited-row', 'test(`AC-02.1 another', 'test(`AC-02.1 PM-01 another')
    check('trace  a row the criterion does not cite is a Check, not counted, exit 0',
          rc == 0 and [u['id'] for u in res['uncited_rows']] == ['PM-01'] and res['rows']['total'] == 10)
    rc, res, _ = variant('malformed', 'test(`AC-02.1 another', 'test(`AC-02.1 another lead`, () => {})\ntest(`AC-2.1 one digit')
    check('trace  a malformed criterion id in a name is a Fix: exit 1', rc == 1 and len(res['fix']) == 1)

    rc, out, _ = cli('ac_tests.py', '--prd', tprd, '--stories', 'ST-02', '--tests', tests)
    check('trace  --stories limits the scope', rc == 0 and 'Criteria with a test: 2 of 2' in out
          and 'Rows cited by a test: 2 of 2' in out and 'for other stories: 6' in out, out.strip()[-160:])
    tpacks = os.path.join(tmp, 'trace', 'packs')
    cli('story_pack.py', tprd, 'ST-01', '--out', tpacks)
    rc, out, _ = cli('ac_tests.py', '--prd', tprd, '--pack', os.path.join(tpacks, 'ST-01.pack.json'), '--tests', tests)
    check('trace  --pack limits the scope to the pack\'s story', rc == 0 and 'Criteria with a test: 3 of 3' in out
          and 'Rows cited by a test: 8 of 8' in out)
    with open(tprd, 'a', encoding='utf-8') as f:
        f.write('\nA closing line.\n')
    rc, _, err = cli('ac_tests.py', '--prd', tprd, '--pack', os.path.join(tpacks, 'ST-01.pack.json'), '--tests', tests)
    check('trace  a stale pack exits 2', rc == 2 and 'stale' in err)
    rc, _, err = cli('ac_tests.py', '--prd', tprd, '--tests', os.path.join(tmp, 'trace', 'nowhere'))
    check('trace  a tests path that does not exist exits 2', rc == 2 and 'not found' in err)
    rc, _, err = cli('ac_tests.py', '--prd', tprd, '--stories', 'ST-09', '--tests', tests)
    check('trace  an unknown story exits 2', rc == 2 and 'ST-09' in err)
    rc, _, err = cli('ac_tests.py', '--prd', many, '--tests', tests)
    check('trace  a malformed PRD exits 2', rc == 2 and 'Traceback' not in err and '[story-heading]' in err)
    write('trace/badpy/test_broken.py', 'def test_x(:\n')
    rc, _, err = cli('ac_tests.py', '--prd', tprd, '--tests', os.path.join(tmp, 'trace', 'badpy'))
    check('trace  a test file that can\'t be read exits 2', rc == 2 and 'Traceback' not in err and 'can\'t be read' in err)

    # the contract between the pack and the trace, on the real PRD: one test per name a pack asks for → N of N
    body = ''.join(f"test('{r['starts_with']} demo', () => {{}})\n"
                   for pk in all_packs.values() for r in pk['test_names']['required'])
    write('trace/real/all.test.ts', body)
    res = T.coverage(real, T.scan_files(os.path.join(tmp, 'trace', 'real')))
    c, r = real['counts']['criteria'], real['counts']['row_citations']
    check('trace  real PRD: one test per name the packs ask for gives N of N',
          res['ok'] and res['criteria'] == {'covered': c, 'total': c, 'missing': []} and res['rows']['covered'] == r
          and res['rows']['total'] == r, T.status_line(res))
    res = T.coverage(real, T.scan_files(os.path.join(tmp, 'trace', 'odd')))
    check('trace  real PRD with almost no tests: not ok', not res['ok'] and res['criteria']['covered'] < c)

    # ── hand-verified fix of 2026-11-29, under test since 2026-11-30: a placeholder row is read, never dropped ──
    # Only the line right after the header is the separator; "| - | - | - | - |" further down is a row (bad-id), so
    # a table cannot hide a row behind dashes.
    bad_path = mini('placeholder', ('| Q-01 | How long may one booking be', '| - | - | - | - |\n| Q-01 | How long may one booking be'))
    try:
        P.parse_prd(bad_path)
        check('placeholder row "| - | - |" in a table body is read as a row (refused), never dropped', False, 'parsed clean')
    except P.PrdError as e:
        check('placeholder row "| - | - |" in a table body is read as a row (refused), never dropped',
              any(p['code'] == 'bad-id' and p['where'] == '-' for p in e.problems), str(e.problems))
    check('a blank header "| | |" is a header, not a separator (RX_SEP needs a dash)',
          not P.RX_SEP.match('| | | |') and P.RX_SEP.match('|---|:--|') and P.RX_SEP.match('| - | - |'))
    # check_read() and problem_kind() (2026-11-30): the checkers' way into the reader
    prd_ok, probs = P.check_read(bad_path)
    check('check_read: what can be read, plus every problem; kinds for the checkers',
          prd_ok is not None and probs and 'problems' not in prd_ok
          and P.problem_kind({'code': 'story-heading', 'where': 'x'}) == 'story'
          and P.problem_kind({'code': 'duplicate-id', 'where': 'AC-01.1'}) == 'criterion'
          and P.problem_kind({'code': 'unknown-id', 'where': 'AC-01.1'}) == 'other'
          and P.check_read(os.path.join(tmp, 'nope.md'))[0] is None)
    req_head = mini('reqhead', ('| Id | Requirement | Priority | Traces to |', '| REQ | Requirement | Priority | Traces to |'))
    check('a Requirements table whose id column is headed "REQ" is read (slice-mvp reading, kept 2026-11-30)',
          P.parse_prd(req_head)['counts']['requirements'] == P.parse_prd(mini('reqhead0'))['counts']['requirements'])

    # ── test reports (test_report.py): the evidence that tests pass ─────────
    R, S = load('test_report'), load('secret_scan')
    vit = {'testResults': [{'name': 'app/tests/flags.test.ts', 'assertionResults': [
        {'title': 'AC-04.1 PF-01 to PF-05 each flag shows its quote', 'ancestorTitles': [], 'status': 'passed'},
        {'title': 'no flag when only PF-03 fires', 'ancestorTitles': ['AC-04.2 PF-03'], 'status': 'passed'},
        {'title': 'AC-04.3 history keeps the flags', 'ancestorTitles': ['ST-04'], 'status': 'failed'},
        {'title': 'AC-04.4 a rule with no source fails the build', 'ancestorTitles': [], 'status': 'pending'}]}]}
    vp = write('reports/vitest.json', json.dumps(vit))
    rs = R.load(vp)
    check('report  vitest: four results, statuses normalized',
          [r['status'] for r in rs] == ['passed', 'passed', 'failed', 'skipped'] and rs[0]['format'] == 'vitest')
    check('report  vitest: a describe block that opens with an AC id gives the criterion and its row',
          rs[1]['ac'] == 'AC-04.2' and rs[1]['rows'] == ['PF-03'], str(rs[1]))
    bc = R.by_criterion(real, rs, ['ST-04'])
    check('report  by criterion: passed, failed, skipped only; not ok',
          bc['criteria'] == {'AC-04.1': 'passed', 'AC-04.2': 'passed', 'AC-04.3': 'failed', 'AC-04.4': 'skipped only'}
          and not bc['ok'], str(bc['criteria']))
    check('report  a row range in a passing name passes each row it spans',
          all(bc['rows'][f'AC-04.1 {r}'] == 'passed' for r in ('PF-01', 'PF-02', 'PF-04', 'PF-05'))
          and bc['rows']['AC-04.2 PF-03'] == 'passed', str(bc['rows']))
    vit2 = {'testResults': [{'name': 'f.test.ts', 'assertionResults': [
        {'title': 'AC-04.1 PF-01 business class', 'ancestorTitles': [], 'status': 'passed'}]}]}
    bc2 = R.by_criterion(real, R.load(write('reports/v2.json', json.dumps(vit2))), ['ST-04'])
    check('report  a criterion whose rows are not all tested: the missing rows read "no result"',
          bc2['criteria']['AC-04.1'] == 'passed' and bc2['rows']['AC-04.1 PF-02'] == 'no result'
          and bc2['criteria']['AC-04.3'] == 'no result' and not bc2['ok'])
    pw = {'config': {}, 'suites': [{'title': 'flags.spec.ts', 'file': 'flags.spec.ts', 'specs': [], 'suites': [
        {'title': 'AC-04.1 PF-01', 'file': 'flags.spec.ts', 'suites': [], 'specs': [
            {'title': 'shows the quote', 'file': 'flags.spec.ts', 'tests': [
                {'projectName': 'phone-360', 'status': 'flaky'}, {'projectName': 'laptop', 'status': 'unexpected'}]}]}]}]}
    rs = R.load(write('reports/pw.json', json.dumps(pw)))
    check('report  playwright: one result per project, the file suite is not a describe, flaky passes, unexpected fails',
          [(r['ac'], r['rows'], r['project'], r['status']) for r in rs]
          == [('AC-04.1', ['PF-01'], 'phone-360', 'passed'), ('AC-04.1', ['PF-01'], 'laptop', 'failed')], str(rs))
    ju = ('<testsuites><testsuite name="db"><testcase classname="db" name="AC-03.4 first decision stands"/>'
          '<testcase name="AC-03.5 refused"><failure message="x"/></testcase>'
          '<testcase name="AC-03.6 later"><skipped/></testcase></testsuite></testsuites>')
    rs = R.load(write('reports/db.xml', ju))
    check('report  junit: passed, failed, skipped', [r['status'] for r in rs] == ['passed', 'failed', 'skipped'])
    rc, _, err = cli('test_report.py', write('reports/odd.json', '{"results": []}'))
    check('report  an unknown format exits 2 and says so', rc == 2 and 'unknown report format' in err)
    rc, out, _ = cli('test_report.py', vp, "--prd", REAL, '--stories', 'ST-04')
    check('report  CLI with --prd: exit 1 and the failing criterion named', rc == 1 and 'failed' in out and 'AC-04.3' in out)
    rc, _, _ = cli('test_report.py', write('reports/ok.json', json.dumps(vit2)))
    check('report  CLI without --prd: no failed result exits 0', rc == 0)

    broke = {'success': False, 'numFailedTestSuites': 1, 'testResults': [
        {'name': 'app/tests/a.test.ts', 'status': 'failed', 'message': 'SyntaxError: Unexpected token', 'assertionResults': []},
        {'name': 'app/tests/b.test.ts', 'status': 'passed', 'assertionResults': [
            {'title': 'AC-04.1 PF-01 ok', 'ancestorTitles': [], 'status': 'passed'}]}]}
    rs = R.load(write('reports/broke.json', json.dumps(broke)))
    check('report  vitest: a test file that failed to load is a failed run error (review F8)',
          R.summary(rs)['counts']['failed'] == 1 and R.summary(rs)['run_errors'] and 'SyntaxError' in R.summary(rs)['run_errors'][0])
    only_flag = {'success': False, 'testResults': []}
    check('report  vitest: success false with nothing listed is still a failure',
          R.summary(R.load(write('reports/flag.json', json.dumps(only_flag))))['counts']['failed'] == 1)
    pw_err = {'config': {}, 'suites': [], 'errors': [{'message': 'Error: config failed to load'}], 'stats': {'unexpected': 0}}
    check('report  playwright: a top-level error is a failed run error',
          R.summary(R.load(write('reports/pwe.json', json.dumps(pw_err))))['counts']['failed'] == 1)
    ju_err = '<testsuite name="db" errors="1" failures="0"><testcase name="AC-03.4 ok"/></testsuite>'
    check('report  junit: a suite that counts an error it does not list is a failed run error',
          R.summary(R.load(write('reports/je.xml', ju_err)))['counts']['failed'] == 1)
    check('report  flaky results pass and are listed', R.summary(R.load(write('reports/pw2.json', json.dumps(pw))))['flaky'] == ['AC-04.1 PF-01 > shows the quote [phone-360]'],
          str(R.summary(R.load(os.path.join(tmp, 'reports/pw2.json')))['flaky']))

    bad_shapes = [('vitest', {'testResults': 'x'}), ('vitest', {'testResults': [None]}),
                  ('vitest', {'testResults': [{'assertionResults': [{'title': None, 'status': 'passed'}]}]}),
                  ('playwright', {'config': {'projects': 'x'}, 'suites': 5}),
                  ('vitest', {'testResults': [{'name': 'a', 'assertionResults': {}}]})]
    bad = []
    for i, (fmt, d) in enumerate(bad_shapes):
        try:
            R.load(write(f'reports/shape{i}.json', json.dumps(d)))
            bad.append(f'{fmt} {i}: no error')
        except R.ReportError:
            pass
        except Exception as e:
            bad.append(f'{fmt} {i}: crashed with {type(e).__name__}')
    check('report  a wrongly shaped report is a ReportError, never a crash (release-gate review C4)', not bad, str(bad))

    # ── secret patterns (secret_scan.py) ─────────────────────────────────────
    import base64 as _b64
    def jwt(role):
        enc = lambda d: _b64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
        return enc({'alg': 'HS256', 'typ': 'JWT'}) + '.' + enc({'iss': 'supabase', 'role': role}) + '.' + 'sig' * 8
    key = 'sk-' + 'ant-' + 'api03-' + 'Q' * 40
    hits = S.scan_text(f'const k = "{key}"\nconst anon = "{jwt("anon")}"\nconst svc = "{jwt("service_role")}"\n', 'a.ts')
    check('secrets  a model key and a service-role JWT are hits; the anon JWT is not',
          [(h['pattern'], h['line']) for h in hits] == [('anthropic-api-key', 1), ('supabase-service-role-jwt', 3)], str(hits))
    check('secrets  a hit never carries the secret', all(key not in json.dumps(h) and len(h['preview']) <= 5 for h in hits))
    diff = f'--- a/x.ts\n+++ b/x.ts\n@@ -1,2 +1,3 @@\n keep\n-const old = "{key}"\n+const k = process.env.KEY\n+const bad = "{key}"\n'
    hits = S.scan_diff(diff)
    check('secrets  a diff: only added lines, with the new line number', [(h['file'], h['line']) for h in hits] == [('x.ts', 3)], str(hits))
    diff2 = f'--- a/n.md\n+++ b/n.md\n@@ -1,1 +1,2 @@\n keep\n+++ {key}\n'
    hits = S.scan_diff(diff2)
    check('secrets  an added line that starts with "++ " is scanned, not read as a header (review N2)',
          [(h['file'], h['line']) for h in hits] == [('n.md', 2)], str(hits))
    write('sec/.env', f'ANTHROPIC_API_KEY={key}\n')
    write('sec/app/main.ts', 'export const SERVICE_ROLE_KEY = process.env.SERVICE_ROLE_KEY\n')
    rc, out, _ = cli('secret_scan.py', os.path.join(tmp, 'sec'))
    check('secrets  a folder walk skips .env and an env lookup: exit 0', rc == 0, out)
    rc, out, _ = cli('secret_scan.py', os.path.join(tmp, 'sec', '.env'))
    check('secrets  a .env named directly is scanned: exit 1, value not printed', rc == 1 and key not in out, out)

    # ── housekeeping ─────────────────────────────────────────────────────────
    check('no __pycache__ left in _shared', not os.path.exists(os.path.join(HERE, '__pycache__')))

    print('\n'.join(lines))
    shutil.rmtree(tmp)
    if failures:
        print('\n'.join('  ✗ ' + f for f in failures))
        sys.exit(1)
    print(f'all checks pass ({len(lines)} of {len(lines)})')


if __name__ == '__main__':
    main()
