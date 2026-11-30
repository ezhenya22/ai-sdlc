# release-gate rules (G00–G22)

Every rule is computed by `tools/gate_evidence.py`. None is judged by a model. Each finding is tied to the release
criterion (`RC-n`, in the slice's order) whose check raised it; `X1` is the rollout check G5 needs but the slice does
not list; `—` marks a finding about the inputs themselves (the slice's status, a build record).

Grades:
- **gap**: the evidence is missing or says no. Any gap makes the status "Evidence incomplete: N gaps".
- **waived**: the slice's waiver applies and the owner recorded it in the G5 record. It is shown, never hidden, and
  it is not a gap.
- **check**: worth a look at the gate. It is not a gap.

| Rule | Grade | Fires when | Why |
|---|---|---|---|
| G00 | gap | A check met an input shape it did not expect (the error is named), or a check read no evidence and raised no finding ("ran on nothing") | A surprise, or an empty check, is never a pass |
| G01 | gap | `docs/<app>/uat/uat-record.md` does not exist or is not UTF-8 text, or its header's `app`, `slice` or `slice_version` differs from the slice's | UAT that was not recorded, or was recorded against another slice, did not happen for this one |
| G02 | gap / check | A step the slice plans has no row, the row cites another AC, or a step is recorded twice (gap); a row the slice does not plan and no added story owns (check) | One row per planned step, so nobody picks the better of two runs |
| G03 | gap | A step's result is anything but `pass` (fail, blocked, blank) | A failed step is a failed criterion |
| G04 | gap | An acceptance criterion of a counted story has no passing UAT step | One step per criterion of every story in the release |
| G05 | gap / waived / check | "Run by" names no person (blank, TBD, -, n/a, someone, initials, a role only such as "UAT helper (did not build it)" copied from the plan, or Title Case role or team words such as "UAT Helper", "QA Team", "Test Lead", or a role the slice names), names an AI agent, or names a builder; or no person-builder is known at all ("the non-builder rule can't be checked"). A check when a non-builder ran some steps and a builder ran others under the waiver: the waiver's condition ("no UAT helper named") may not hold | A builder testing their own work is the maker grading itself. See "Builders" and "The waiver" below |
| G06 | gap / waived / check | A run whose date is missing, malformed or after `--today` is a gap and is never placed in the order. The other runs are ordered by date (row order breaks ties). The **final** run is judged strictly: its stories differ from the slice's "End-to-end pass:" line or its order, it did not pass, it has no past date, or a builder ran it without the waiver (gap). Every earlier run, whatever its result or runner, is one check that lists it | The one pass that walks the whole path, in order; history stays in the record |
| G07 | gap / check | A step's date is not a calendar date, or is after `--today` (gap). A UAT date older than the newest review-code record's `reviewed_on` (check) | A step recorded for tomorrow was not run; a step run before the last review may have tested older code |
| G08 | gap | A counted story has no `reviews/code/ST-nn.review.json`; the record is not valid JSON, not `review-code/1`, of another story, has no whole-number Fix count, does not read `Ready` with Fix 0, or counts Fix 0 while listing a finding graded Fix | Each story merges only after a fresh-context review with 0 Fix |
| G09 | gap / check | The evidence folder resolves outside the repo (it is not read); no test report in the evidence folder; or a criterion or cited row of a counted story is failed, skipped only, expected-to-fail only or has no result in the reports (gap). Results of tests marked expected-to-fail (`test.fails`, `it.failing`, Playwright `test.fail()`: the source scan's `inverted`, or Playwright `expectedStatus: "failed"`) are not counted by G09, G10, G12 or G21, and are listed (check) | A test that exists is not a test that passes |
| G10 | gap | A measure the criterion names (`M-nn`) has no passing **unit** test (vitest or JUnit) whose name cites it | G1 condition C1: the measure is computed and tested from the seed |
| G11 | gap | `log-decision/tools/readiness.py --gate` reports a line not passing or a checklist item missing, a line is n/a that the criterion does not exempt ("except X (n/a)"), or it does not exit 0 with `gate_ok` true (it has 60 seconds; past that, exit 2) | Infra readiness is verified line by line, by the tool that owns the rule |
| G12 | gap | No Playwright report; no project whose `metadata.viewportWidth` is the phone width (360 unless the criterion names "NNN CSS pixels") or at least 1024; or a result of those projects did not pass | Both sizes, every test |
| G13 | gap | No axe report; a report that is not JSON or not an accepted shape (`violations` must be a list of objects); a report file that scanned no page; any violation | 0 violations means 0 |
| G14 | gap | No `npm-audit.json`; no whole-number `high` and `critical` under `metadata.vulnerabilities`; any high or critical; or counts of 0 while a package (npm 7+) or advisory (npm 6) entry in the same report is high or critical | The slice's dependency bar |
| G15 | gap | No `05-rollout.md`; its review-doc record is missing, unreadable, of another document or `doc_type`, of another version, or not `Ready` | Stage 6 writes the rollout; review-doc checks it; this reads that verdict for this version |
| G16 | gap | A release criterion names no kind this script checks | An unchecked criterion is never a pass. The owner checks it by hand and records it in G5 |
| G17 | gap / check | No story is counted at all (gap). The criterion states "N of N stories / requirements / acceptance criteria" and the count differs: a check when a decided change request explains it (the slice listed N, a drop or an addition changed it, and the criterion was not amended); a gap otherwise | A count nobody can explain is missing scope |
| G18 | gap | No test source folder, or the name trace (`_shared/ac_tests.py`) over `app/`, `supabase/`, `tests/` is not N of N for the counted stories | The trace reads requirement → story → criterion → test name |
| G19 | check | A result passed only on a retry (flaky) | It passed, and it may not next time |
| G20 | gap | The slice's header does not read `status: approved` | G5 checks against the scope the owner locked at G4 |
| G21 | gap | A build record can't be read, a deferral it names can't be read, a deferred criterion does not pass in the reports, or it closes with a story not counted in this release | build-story may defer a criterion to a later story the slice names (AC-04.3 closes with ST-03); at G5 every deferral is closed |
| G22 | check | A go / no-go item says more than "Go / no-go at G5: <name>"; the rest is listed as not checked |  It must not read as plain "owner decides" |

## How a release criterion is matched to a check

The slice's "Release criteria" are list items: `-`, `*`, `+`, `1.` or `1)`. Any other non-blank line continues the
item above it, indented or not. Text with no list item at all is exit 2.

| Kind | Matches | Runs |
|---|---|---|
| uat | `UAT` | G01–G07 |
| trace | `trace` | G08, G09, G17, G18, G19, G21 |
| measure | `M-nn` | G10 |
| readiness | `readiness` | G11 |
| audit | `npm audit` | G14 |
| ui | `Playwright`, `axe` | G12 (when Playwright is named), G13 (when axe is named) |
| waiver | `waive…` and `non-builder` in one item | nothing itself; it lets the person it names run UAT (below) |
| decider | starts with `Go / no-go` and names no other kind | nothing: verdict "owner decides" |

Every kind an item names runs **on that item's own text**, so an item that also mentions the waiver or "go / no-go"
is still checked, and a later item is never "met" on another item's check. A finding that several items raise
(the same rule, place and message) is kept once and lists every item that raised it.

Verdicts: **met** · **met (checked parts)** (every part a script checks has its evidence; the parts no script
checks are listed with the criterion) · **gap** · **waived** · **not used** (a waiver item nobody used) · **owner
decides**. Only the slice's items are counted; X1 is reported apart.

Parts no script checks, listed per criterion: each kind declares the words it checks (`PHRASES` in the tool, e.g.
"UAT passes", "the trace reads N of N stories", "npm audit reports 0 high"). Those words, and parentheses that hold
nothing but citations (ids, gate names, dates, "PRD", "n/a", "axe", "per", "see", "owner's decision at Gn"), are taken
out of the item; a parenthesis that holds anything else is listed whole as one unchecked clause; every clause left (split on `,` `;` `:` and "and")
is listed as "not checked by any script" and the item reads "met (checked parts)". Five known phrases are also
listed with what is not checked about them (`UNCHECKED`): "on every screen", "computes M-nn from the seeded history
and equals its known value", "hand-checks the seed values", "shown on the program board", "If no UAT helper is named
by DATE"; and the devices of the end-to-end line ("on one phone and one laptop").

## Builders
- **People:** the person the slice's `**Roles.**` paragraph says holds the build role, and every `--builder` name.
  Roles are the names written before "(WS-nn)"; a person takes them by "X holds the first two", "X (title) holds the
  Build lead role", "the first two are held by X", "the build lead is X" or "X is the build lead".
- **A "Run by" cell must name a person**: two or more capitalized words outside parentheses ("Sam Lee"), not made
  only of role or team words ("UAT Helper", "QA Team", "Facilities Coordinator", "Test Lead": `ROLE_WORDS` in the
  tool) and not equal to a role the slice's Roles paragraph or UAT plan names. A person whose surname is a role word
  ("Sam Lead") is still a person. It **points at** a known person by full name, by first plus last name, or when
  their first and last words both appear in order inside one run of capitalized words ("Dana Maria Example" → Dana
  Example), outside parentheses (one shared word such as "Dana" never matches); at the person the Roles paragraph gives a role it names ("Facilities lead" → Dana Example); and, for
  "product owner", "the owner", "owner", or a cell that starts with "me" / "I", at the slice header's `owner`.
  A runner who points at a builder is a builder.
- **Agents and sessions:** each build record's `author` `{agent, session}` (`build-story/1`). Build records name no
  person.
- **Roles:** the owner role of the workstream whose name says "build" in `program/plan.yaml` (default "Build lead").
- Role words and names win over "did not build it": "Build lead (did not build it)" is a builder. An AI build agent
  ("Claude", "build agent", check_slice's `BUILDER_RX`) is always a builder.

## The waiver
A builder's step is **waived** only when all of these hold; otherwise it is a gap that says which one failed:
1. The slice has a waiver item (it names the waiver and the non-builder rule).
2. That item names who may run UAT under it: a person, or "the product owner", read as the slice header's `owner`.
   The runner is that person. Another builder stays a gap.
3. The runner is not an AI build agent.
4. `docs/<app>/gates/G5.md` has exactly one section headed "Waiver of the non-builder rule" with a sentence that
   gives the waiver ("is accepted", "I accept", "applies", "granted"), no sentence that refuses or negates it, and a
   reason after "because" or "Reason:" of at least 4 words with no TBD and no `<placeholder>`. Negation (no, not,
   never, nobody, no one, refuse…, declin…, deny / denies / denied, reject…, withdraw…, without) is read only in the
   clause before "because" / "Reason:", so a reason may say "no helper was named". Questions and ~~struck-through~~
   text count for nothing.

## Stories counted
"Stories in" of the slice, minus each story a decided change drops, plus each story a decided change adds.
Decided: a row of the slice's Change control whose Decision starts with Accepted, Approved or Applied and says no
"rejected", "pending", "proposed", "no"; or a CR in `program/plan.yaml` with status `approved` or `applied`
(`plan_schema.md`: proposed · approved · applied · rejected · withdrawn). A drop reads one clause ("drop ST-02, add
ST-03" drops only ST-02; "drop nothing" drops nothing). An addition comes from "add ST-nn" or the `stories` of a
new milestone in the CR's changes. A dropped story's UAT steps are not required; an added story needs its review,
its UAT rows (the record may add rows the slice does not plan, for an added story) and its trace like any other.

## What it cannot check
Documented limits. Each one fails safe (a gap or a check, never a false "met") or is listed in the record.
- **Middle initials and name particles** ("Dana M. Example", "Dana van Example"): a one-letter word or a lower-case
  particle breaks the run of capitalized words, so the cell reads "no person named" (a G05 gap). Write the runner's
  first and last name without the initial.
- **A hyphenated or changed surname** ("Dana Example-Smith") is a different word from "Example", so it does not
  point at the builder Dana Example. Names are matched, not verified (the record's "Not checked" list says so).
- **The readiness item's colon clause**: in "every infra-readiness line … reads done with its evidence file: hosting,
  region, …", the list after the colon is consumed with the checked phrase. readiness.py checks every line of the
  architecture ADRs; it does not compare that list with the ADR's lines.
- **Vitest `test.fails`** is not marked in the vitest report. It is dropped by name, using the source scan
  (`ac_tests`, `inverted`); a report whose test names differ from the source's names (another runner, renamed tests)
  is not matched.
