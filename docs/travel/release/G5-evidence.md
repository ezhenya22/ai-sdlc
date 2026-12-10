# G5 evidence · travel · 2026-12-10

**Evidence incomplete: 123 gaps** · release criteria met 4 of 7 · gap 2 · waived 0 · gap findings 123

The owner decides go or no-go at G5. This record lists the evidence; it decides nothing.

| | |
|---|---|
| Slice | `docs/travel/03-mvp-slice.md` v2 (`status: approved`) |
| PRD | `docs/travel/01-prd.md` v7 |
| Stories | 12 counted (ST-11, ST-10, ST-18, ST-01, ST-04, ST-02, ST-03, ST-06, ST-07, ST-20, ST-05, ST-09) · none dropped |
| Counted as builders | Eugene Tarasov; agents and sessions: 2819c9b5-5806-45c9-8e45-1a78a5f6680b, 8050cb81-9dab-45da-a7df-c69ceaaa98af, build-story, d7b85ece-db78-468f-89c2-7b5e0171528b (roles: Build lead) |

## Release criteria, one by one
Each row quotes the slice word for word. Verdicts: met · met (checked parts) · gap · waived · not used · owner decides.
"Met (checked parts)" means every part a script can check has its evidence, and the last column lists the parts no
script checks: a person reads those at the gate. X1 is not a release criterion of the slice and is not counted in "met".

| Id | Release criterion (the slice's words) | Verdict | Gaps | Not checked by any script |
|---|---|---|---|---|
| RC-1 | “UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.” | gap | 123 | that the end-to-end pass ran on one phone and one laptop (the record's note is not verified) |
| RC-2 | “The trace reads 12 of 12 stories (fewer only after a change request drops one), and every acceptance criterion of each in-story has a passing test.” | met | 0 | — |
| RC-3 | “The M-01 unit test computes M-01 from the seeded history and equals its known value (G1 condition C1).” | met (checked parts) | 0 | that the M-01 test asserts the known value from the seed: only that a test naming M-01 passed; "G1 condition C1" |
| RC-4 | “Every infra-readiness line in ADR-009 except preview-deploys (n/a) reads done with its evidence file: hosting, region, cost-caps, keep-alive, ci, tests, release-freeze, row-level-security, secrets, abuse-caps, threat-model, dependency-scan (12 of 12); `npm audit` reports 0 high findings.” | met | 0 | — |
| RC-5 | “Playwright passes at 360 CSS pixels and at laptop size, and the automated accessibility scan (axe) reports 0 violations on every screen (PRD, non-functional requirements).” | met (checked parts) | 0 | that every screen was scanned: only the pages in the reports are read |
| RC-6 | “If no UAT helper is named by 2026-12-01, the product owner runs every UAT step and the end-to-end pass, and hand-checks the seed values (DEP-12). Because he also holds the Build lead role (WS-02), the waiver of the non-builder rule is recorded in the G5 record with this reason and shown on the program board, and the fresh-context review-code records stand as the independent check (owner's decision at G4, 2026-11-29).” | gap | 123 | that the seed values were hand-checked; that it is shown on the program board; whether no UAT helper was named by 2026-12-01 (the owner states it in the G5 record); that the end-to-end pass ran on one phone and one laptop (the record's note is not verified); "Because he also holds the Build lead role"; "the fresh-context review-code records stand as the independent check" |
| RC-7 | “Go / no-go at G5: Eugene Tarasov (product owner).” | owner decides | 0 | — |
| X1 | “Not in the slice, checked for G5: the rollout document exists and its review-doc record of that document and version reads Ready.” | met | 0 | — |

## Findings
Gaps first, then what the waiver covers, then checks (worth a look; they do not count as gaps).

- **gap** · G05 · RC-1, RC-6 · UAT step 1 (AC-11.1): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 2 (AC-11.2): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 3 (AC-11.3): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 4 (AC-11.4): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 5 (AC-11.5): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 6 (AC-11.6): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 7 (AC-10.1): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 8 (AC-10.2): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 9 (AC-10.3): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 10 (AC-10.4): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 11 (AC-10.5): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 12 (AC-10.6): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 13 (AC-10.7): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 14 (AC-01.1): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 15 (AC-01.2): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 16 (AC-01.3): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 17 (AC-04.1): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 18 (AC-04.2): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 19 (AC-04.3): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 20 (AC-04.4): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 21 (AC-02.1): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 22 (AC-02.2): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 23 (AC-02.3): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 24 (AC-02.4): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 25 (AC-02.5): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 26 (AC-03.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 27 (AC-03.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 28 (AC-03.3): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 29 (AC-03.4): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 30 (AC-03.5): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 31 (AC-03.6): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G05 · RC-1, RC-6 · UAT step 32 (AC-03.7): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 33 (AC-09.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 34 (AC-09.2): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 35 (AC-09.3): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 36 (AC-09.4): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 37 (AC-09.5): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 38 (AC-09.6): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 39 (AC-06.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 40 (AC-06.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 41 (AC-06.3): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 42 (AC-06.4): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 43 (AC-06.5): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 44 (AC-07.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 45 (AC-07.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 46 (AC-07.3): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 47 (AC-07.4): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 48 (AC-07.5): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 49 (AC-20.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 50 (AC-20.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 51 (AC-20.3): The result is "blank", not "pass".
- **gap** · G05 · RC-1, RC-6 · UAT step 52 (AC-20.4): Run by "Eugene Tarasov (product owner, under the G4 waiver)", who built the app; the waiver is not in force: the G5 record has no "Waiver of the non-builder rule" section.
- **gap** · G03 · RC-1, RC-6 · UAT step 53 (AC-05.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 54 (AC-05.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 55 (AC-18.1): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 56 (AC-18.2): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 57 (AC-18.3): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 58 (AC-18.4): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 59 (AC-18.5): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 60 (AC-18.6): The result is "blank", not "pass".
- **gap** · G03 · RC-1, RC-6 · UAT step 61 (AC-18.7): The result is "blank", not "pass".
- **gap** · G04 · RC-1, RC-6 · AC-11.1: No passing UAT step for AC-11.1 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-11.2: No passing UAT step for AC-11.2 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-11.3: No passing UAT step for AC-11.3 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-11.4: No passing UAT step for AC-11.4 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-11.5: No passing UAT step for AC-11.5 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-11.6: No passing UAT step for AC-11.6 (ST-11).
- **gap** · G04 · RC-1, RC-6 · AC-10.1: No passing UAT step for AC-10.1 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.2: No passing UAT step for AC-10.2 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.3: No passing UAT step for AC-10.3 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.4: No passing UAT step for AC-10.4 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.5: No passing UAT step for AC-10.5 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.6: No passing UAT step for AC-10.6 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-10.7: No passing UAT step for AC-10.7 (ST-10).
- **gap** · G04 · RC-1, RC-6 · AC-18.1: No passing UAT step for AC-18.1 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.2: No passing UAT step for AC-18.2 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.3: No passing UAT step for AC-18.3 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.4: No passing UAT step for AC-18.4 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.5: No passing UAT step for AC-18.5 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.6: No passing UAT step for AC-18.6 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-18.7: No passing UAT step for AC-18.7 (ST-18).
- **gap** · G04 · RC-1, RC-6 · AC-01.1: No passing UAT step for AC-01.1 (ST-01).
- **gap** · G04 · RC-1, RC-6 · AC-01.2: No passing UAT step for AC-01.2 (ST-01).
- **gap** · G04 · RC-1, RC-6 · AC-01.3: No passing UAT step for AC-01.3 (ST-01).
- **gap** · G04 · RC-1, RC-6 · AC-04.1: No passing UAT step for AC-04.1 (ST-04).
- **gap** · G04 · RC-1, RC-6 · AC-04.2: No passing UAT step for AC-04.2 (ST-04).
- **gap** · G04 · RC-1, RC-6 · AC-04.3: No passing UAT step for AC-04.3 (ST-04).
- **gap** · G04 · RC-1, RC-6 · AC-04.4: No passing UAT step for AC-04.4 (ST-04).
- **gap** · G04 · RC-1, RC-6 · AC-02.1: No passing UAT step for AC-02.1 (ST-02).
- **gap** · G04 · RC-1, RC-6 · AC-02.2: No passing UAT step for AC-02.2 (ST-02).
- **gap** · G04 · RC-1, RC-6 · AC-02.3: No passing UAT step for AC-02.3 (ST-02).
- **gap** · G04 · RC-1, RC-6 · AC-02.4: No passing UAT step for AC-02.4 (ST-02).
- **gap** · G04 · RC-1, RC-6 · AC-02.5: No passing UAT step for AC-02.5 (ST-02).
- **gap** · G04 · RC-1, RC-6 · AC-03.1: No passing UAT step for AC-03.1 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.2: No passing UAT step for AC-03.2 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.3: No passing UAT step for AC-03.3 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.4: No passing UAT step for AC-03.4 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.5: No passing UAT step for AC-03.5 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.6: No passing UAT step for AC-03.6 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-03.7: No passing UAT step for AC-03.7 (ST-03).
- **gap** · G04 · RC-1, RC-6 · AC-06.1: No passing UAT step for AC-06.1 (ST-06).
- **gap** · G04 · RC-1, RC-6 · AC-06.2: No passing UAT step for AC-06.2 (ST-06).
- **gap** · G04 · RC-1, RC-6 · AC-06.3: No passing UAT step for AC-06.3 (ST-06).
- **gap** · G04 · RC-1, RC-6 · AC-06.4: No passing UAT step for AC-06.4 (ST-06).
- **gap** · G04 · RC-1, RC-6 · AC-06.5: No passing UAT step for AC-06.5 (ST-06).
- **gap** · G04 · RC-1, RC-6 · AC-07.1: No passing UAT step for AC-07.1 (ST-07).
- **gap** · G04 · RC-1, RC-6 · AC-07.2: No passing UAT step for AC-07.2 (ST-07).
- **gap** · G04 · RC-1, RC-6 · AC-07.3: No passing UAT step for AC-07.3 (ST-07).
- **gap** · G04 · RC-1, RC-6 · AC-07.4: No passing UAT step for AC-07.4 (ST-07).
- **gap** · G04 · RC-1, RC-6 · AC-07.5: No passing UAT step for AC-07.5 (ST-07).
- **gap** · G04 · RC-1, RC-6 · AC-20.1: No passing UAT step for AC-20.1 (ST-20).
- **gap** · G04 · RC-1, RC-6 · AC-20.2: No passing UAT step for AC-20.2 (ST-20).
- **gap** · G04 · RC-1, RC-6 · AC-20.3: No passing UAT step for AC-20.3 (ST-20).
- **gap** · G04 · RC-1, RC-6 · AC-20.4: No passing UAT step for AC-20.4 (ST-20).
- **gap** · G04 · RC-1, RC-6 · AC-05.1: No passing UAT step for AC-05.1 (ST-05).
- **gap** · G04 · RC-1, RC-6 · AC-05.2: No passing UAT step for AC-05.2 (ST-05).
- **gap** · G04 · RC-1, RC-6 · AC-09.1: No passing UAT step for AC-09.1 (ST-09).
- **gap** · G04 · RC-1, RC-6 · AC-09.2: No passing UAT step for AC-09.2 (ST-09).
- **gap** · G04 · RC-1, RC-6 · AC-09.3: No passing UAT step for AC-09.3 (ST-09).
- **gap** · G04 · RC-1, RC-6 · AC-09.4: No passing UAT step for AC-09.4 (ST-09).
- **gap** · G04 · RC-1, RC-6 · AC-09.5: No passing UAT step for AC-09.5 (ST-09).
- **gap** · G04 · RC-1, RC-6 · AC-09.6: No passing UAT step for AC-09.6 (ST-09).
- **gap** · G06 · RC-1, RC-6 · end-to-end pass, row 1: The date "blank" is not a past calendar date, so the run can't be placed in order. Fix the date; the run is never treated as an earlier one.

## Evidence read
- Evidence folder: `docs/travel/release/evidence` · test reports: 2 (438 results)
- Readiness: 12 of 13 done · 0 planned · 1 n/a
- axe: 0 violations on 118 page(s)
- npm audit: 0 high · 0 critical
- Trace by test name: criteria 61 of 61 · rows 114 of 114
- M-01 test: “ST-02 Know whether I wait or can book (server) > AC-02.4 a seeded trip's submission time is its own seeded submit time, not the moment the room opened (the M-01 clock)”

## What this script did NOT check
- Whether a UAT step was really walked as written: the record says so; a person at the gate reads it.
- Whether the runner named in "Run by" is who they say: names are matched, not verified.
- Whether each review-code record still matches the code being released: its head is not compared with the release head.
- Whether UAT ran on the code being released: UAT dates are compared only with review-code dates (reviewed_on), not with commits.
- Whether the test reports come from the commit being released: their dates and commit are not read.

---
Written by `.claude/skills/release-gate/tools/gate_evidence.py`. Do not edit by hand: run it again.
The owner decides go or no-go at G5.
