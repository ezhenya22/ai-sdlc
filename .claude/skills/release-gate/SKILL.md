---
name: release-gate
description: The checker for gate G5 (go / no-go) at Stage 6 Release. Reads the MVP slice's own release criteria and verifies each one against evidence files - the UAT record (one passing step per acceptance criterion, run by a non-builder, plus the end-to-end pass, or the owner's recorded waiver), a review-code record with 0 Fix per in-story, test reports that show every criterion passing, the name trace N of N, the M-nn measure test, every infra-readiness line (through log-decision's readiness tool), Playwright at phone and laptop size, axe 0 violations, npm audit 0 high, and the rollout's review. Writes docs/APP/release/G5-evidence.md and .json with met / met (checked parts) / gap / waived per criterion and the parts no script checks. Use at Stage 6, before G5, or when asked whether the release evidence is complete. Never says go: the product owner decides.
---

# release-gate — the evidence for G5, never the decision

**Why it exists.** At the last gate the pressure to say "it's fine" is highest, and the people who built the app
are the worst judges of whether it is ready. So the gate gets a checker that reads files, not people's word: the
UAT record, the review records, the test reports, the readiness lines. It counts what is there and names what is
missing. It never says go. **AI drafts, code checks, people decide.**

## Commands

```bash
G=.claude/skills/release-gate/tools/gate_evidence.py
python3 -I $G --app <app>                     # → docs/<app>/release/G5-evidence.md + .json; exit 1 on any gap
python3 -I $G --app <app> --no-write          # look without writing
python3 -I $G --app <app> --json              # print the record
python3 -I $G --app <app> --builder "Name"    # someone else who built it (repeatable)
python3 -I .claude/skills/release-gate/tools/test_release_gate.py   # self-test
```

## Inputs

| Input | Where | Who makes it |
|---|---|---|
| Release criteria, Stories in, UAT plan, end-to-end line, Change control, Roles | `docs/<app>/03-mvp-slice.md` | `slice-mvp`, approved at G4 |
| The criteria of each story | `docs/<app>/01-prd.md`, read through `_shared/prd.py` | `write-prd`, approved at G2 |
| UAT record | `docs/<app>/uat/uat-record.md`, shape in `assets/uat_record_template.md` | the UAT helper, while testing |
| One review per story | `docs/<app>/reviews/code/ST-nn.review.json` (schema `review-code/1`) | `review-code` |
| Build records: author agent and session (builders), deferrals to close | `docs/<app>/build/*.build.json` (`build-story/1`) | `build-story` |
| Test reports | `docs/<app>/release/evidence/`: `vitest*.json`, `playwright*.json`, `*junit*.xml` | CI, read through `_shared/test_report.py` |
| axe and npm audit | `…/evidence/axe*.json`, `…/evidence/npm-audit.json` | CI |
| Infra readiness | the architecture ADRs in `docs/<app>/adr/` | `log-decision`; checked by its `readiness.py --gate` |
| Rollout and its review | `docs/<app>/05-rollout.md`, `docs/<app>/reviews/05-rollout.review.json` | Stage 6; `review-doc` |
| Drops and additions | Change control rows and `program/plan.yaml` change requests with status approved or applied | the owner, through `run-program` |
| Waiver of the non-builder rule | `docs/<app>/gates/G5.md` | the owner's words |

## What it produces

| File | Contents |
|---|---|
| `docs/<app>/release/G5-evidence.md` | Status line, one row per release criterion quoting the slice word for word with its verdict and the parts of it no script checks, the rollout row (X1, not counted), the findings (gaps, then waived, then checks), the evidence read, what it did NOT check, and "The owner decides go or no-go at G5." |
| `docs/<app>/release/G5-evidence.json` | The same (`schema: release-gate/1`): counts, stories listed / dropped / added / counted, builders (people, agents, roles), waiver, evidence summary, findings with rule ids |

It does not write `docs/<app>/gates/G5.md`. That record holds the owner's words and is written in a session when he
decides (template: `assets/g5_record_template.md`).

## The flow — do not reorder, do not skip

1. **Collect the evidence.** CI writes the test, Playwright, axe and npm audit reports into
   `docs/<app>/release/evidence/`. The UAT helper fills `uat/uat-record.md` from the template while testing. Every
   in-story already has its review-code record.
2. **Run** `gate_evidence.py --app <app>`. Exit 2 means the slice, the PRD, a report or the readiness folder can't be
   read: stop and say which. No record is written.
3. **Read the gaps back** to the owner in this order: the status line as printed, the number of gaps, the gaps grouped
   by release criterion, then any waived item and any check. Never round, merge or soften them.
4. **The waiver.** If the slice allows it and no UAT helper was named, the owner writes the waiver with its reason
   into `gates/G5.md`, then step 2 runs again. The script shows waived items as waived, never as met.
5. **The owner decides** at G5, in his own words, recorded in `gates/G5.md`. This skill does not ask for the decision,
   does not suggest one, and does not mark anything passed.
6. **Close** with `_shared/run_report.py`, including what was not checked (the record's last section).

## What it enforces

| Rule | How |
|---|---|
| The checker never decides | Status words are only "Evidence complete" or "Evidence incomplete: N gaps". The self-test fails if the script's own words say go, ship, approved or recommend |
| The slice is the source | Release criteria are read from the slice (any list style) and matched by kind; every kind an item names runs on that item's own text; a criterion with no check is a gap (G16); the slice must read `status: approved` (G20) |
| "Met" never hides what was not checked | Each kind declares the words it checks; every other clause of an item is listed as not checked and the item reads "met (checked parts)"; a check that read no evidence is a gap (G00) |
| A tester is a named person | "Run by" must name a person (first and last name); TBD, initials or a role alone is a gap |
| Missing evidence is a gap | A missing report, record or file is never assumed to pass (G01, G08, G09, G12–G15) |
| A test that exists is not a test that passes | Test names (the trace, G18) and test results (the reports, G09) are both read |
| UAT is run by someone who did not build it | Builders come from the slice's Roles (role titles in "Run by" resolve to their holder; "product owner", "me" to the header owner), `--builder`, the build workstream's role and the build records' agent and session; no known person-builder is a gap; a waiver covers only the person the slice's waiver item names, never an AI agent, and only from a G5 waiver section with an affirmative sentence and a real reason |
| Readiness has one owner | `readiness.py --gate` is run as a subprocess; its rules are not copied here |
| Scope changes are decided, not assumed | Only a CR with status approved or applied (or a Change control row decided Accepted / Approved / Applied) drops or adds a story; an added story needs its review, UAT and trace |
| Records belong to what they claim | A review-code record must name its story; the rollout review must be of `05-rollout.md` at its current version |
| Malformed input is never a pass | Each unreadable or odd input is a gap naming the file; an unreadable slice, PRD, plan or test report (any shape the reader does not know) is exit 2 |
| History is kept, the last word counts | End-to-end runs are ordered by date; the final run is judged, earlier runs are listed as a check |
| Same files, same record | No clock time in the record; `--today` pins the date; a second run writes the same bytes |

## Honesty rules

- Never write "go", "ready to ship" or "approved" about the release, in the record or in chat. Say what the evidence
  shows and that the owner decides.
- Never edit an input to close a gap: not the UAT record, not a review, not a report, not an ADR line. The gap goes
  back to whoever owns that input.
- Never re-grade a gap as a check, and never leave out a waived item.
- When a report is old, say so: the script does not read the commit a report came from (see "not checked").

## Anti-patterns

- ⛔ Pasting test results into the UAT record, or a UAT result into a report, to make the counts match.
- ⛔ Marking a planned readiness line `done` so G11 clears. The line changes when its evidence file exists.
- ⛔ Writing the G5 gate record from this script's output. The owner's words are the record.
- ⛔ Running UAT as the builder and calling it "the helper". The name is matched against the build records.
- ⛔ Summarizing the gaps in chat instead of pointing at `G5-evidence.md`.

## Files

`tools/gate_evidence.py` (the checks and the record) · `tools/test_release_gate.py` (self-test) ·
`reference/review_rules.md` (G00–G22, kinds, builders, the waiver, scope changes) · `assets/uat_record_template.md`,
`assets/g5_evidence_template.md` (the record's layout; the script fills it), `assets/g5_record_template.md` (the
owner's G5 record, filled in a session) · `examples/perfect/`, `examples/broken/` (invented room-booking mini repos),
`examples/expected.json`. Reads, never changes: `slice-mvp/tools/check_slice.py` (slice parsing, builder words),
`_shared/prd.py`, `_shared/ac_tests.py`, `_shared/test_report.py`, `log-decision/tools/readiness.py`.
