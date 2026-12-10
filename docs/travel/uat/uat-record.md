---
doc_type: uat-record
app: travel
slice: docs/travel/03-mvp-slice.md
slice_version: 2
---

# UAT record · travel MVP 1

One row per step of the slice's "UAT plan", same step number, same AC. Filled while testing, not afterwards, on the
LIVE app at eugenetarasov.com/ai-sdlc/app/ after the deploy (MS-17).

- **Result** is `pass` or `fail`. A step that could not be run is `fail`, with the reason in the note. A blank result means no current pass is
  recorded: the step has not been run yet, or it waits for a rerun (step 14).
- **Run by**: Eugene Tarasov, the product owner, under the waiver in the slice's release criteria (he also holds the
  Build lead role, WS-02); the waiver and its reason go in `docs/travel/gates/G5.md`,
  written on 2026-12-10, when the owner decided gate G5.
- **Date** is the day the step was run (YYYY-MM-DD).
- **Evidence or note**: what he saw, or the test name read in the CI report when the step says so. The agent records
  only what he reports. "Report-only step" in a note means the step is not run by hand: its result is read in the
  automated test report.

## Steps
| Step | AC | Result | Run by | Date | Evidence or note |
|---|---|---|---|---|---|
| 1 | AC-11.1 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 2 | AC-11.2 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 3 | AC-11.3 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 4 | AC-11.4 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Report-only step: AC-11.4 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 5 | AC-11.5 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 6 | AC-11.6 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Report-only step: AC-11.6 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 7 | AC-10.1 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 8 | AC-10.2 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 9 | AC-10.3 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 10 | AC-10.4 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 11 | AC-10.5 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 12 | AC-10.6 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Report-only step: AC-10.6 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 13 | AC-10.7 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Report-only step: AC-10.7 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 14 | AC-01.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | To be rerun. First run 2026-12-03 reported fail: "trip A shows start and end dates twice in My trips". Cause read from the live data: the Destination field held "Toronto · 2027-01-11 to 2027-01-13" (typed in with the dates); trip B held "Toronto". Not an app defect; the owner reruns the step |
| 15 | AC-01.2 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 16 | AC-01.3 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | Run by hand on the live app; reported pass, no note |
| 17 | AC-04.1 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-03 | The four flags appeared (owner, 2026-12-05). His note, word for word: "these tips should show for traveler during booking so that the know what is allowed and what is not allowed..basically know the rules. It is also not clear what is cost saving..therefore make sure to add info below fields that require explanation" → change request CR-02 (program/plan.yaml) |
| 18 | AC-04.2 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-04 | Run by hand on the live app; reported pass, no note |
| 19 | AC-04.3 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-04 | Run by hand on the live app; reported pass, no note |
| 20 | AC-04.4 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-04 | Report-only step: AC-04.4 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 21 | AC-02.1 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-04 | Run by hand on the live app; reported pass, no note |
| 22 | AC-02.2 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-04 | Report-only step: AC-02.2 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 23 | AC-02.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 24 | AC-02.4 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 25 | AC-02.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 26 | AC-03.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 27 | AC-03.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 28 | AC-03.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 29 | AC-03.4 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 30 | AC-03.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 31 | AC-03.6 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-03.6 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 32 | AC-03.7 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-03.7 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 33 | AC-09.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 34 | AC-09.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 35 | AC-09.3 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-09.3 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 36 | AC-09.4 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 37 | AC-09.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 38 | AC-09.6 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-09.6 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 39 | AC-06.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 40 | AC-06.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 41 | AC-06.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 42 | AC-06.4 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-06.4 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 43 | AC-06.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 44 | AC-07.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 45 | AC-07.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 46 | AC-07.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 47 | AC-07.4 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 48 | AC-07.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 49 | AC-20.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 50 | AC-20.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 51 | AC-20.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 52 | AC-20.4 | pass | Eugene Tarasov (product owner, under the G4 waiver) | 2026-12-05 | Report-only step: AC-20.4 passes in the release test report of 2026-12-02 (docs/travel/release/evidence), read on the checklist; no by-hand part |
| 53 | AC-05.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 54 | AC-05.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 55 | AC-18.1 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 56 | AC-18.2 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 57 | AC-18.3 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 58 | AC-18.4 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 59 | AC-18.5 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 60 | AC-18.6 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |
| 61 | AC-18.7 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | Not run by hand as of 2026-12-05 (the owner said so) |

## End-to-end pass
The stories in the order the slice's "End-to-end pass:" line gives, on the devices it names.

| Stories | Result | Run by | Date | Evidence or note |
|---|---|---|---|---|
| ST-11, ST-10, ST-01, ST-04, ST-02, ST-03, ST-06, ST-07, ST-09 |  | Eugene Tarasov (product owner, under the G4 waiver) |  | One phone and one laptop. Not run as of 2026-12-05 (the owner said so) |
