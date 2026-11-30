---
doc_type: mvp-slice
app: <app-folder>
version: 1
status: draft
owner: <person who decides at gate G4>
prd: docs/<app-folder>/01-prd.md
sources:
  - docs/<app-folder>/01-prd.md
  - docs/<app-folder>/prototype/WALKTHROUGH.md
  - docs/<app-folder>/gates/G3.md
---

# <App name>: MVP 1 slice

## Summary
<!-- Three sentences: what MVP 1 lets people do end to end, which stories that takes, and what waits. -->

## Stories in
<!-- Copy ST, Title, Requirement and Priority from the PRD exactly; the checker compares them. -->
| ST | Title | Requirement | Priority | Why in |
|---|---|---|---|---|
| ST-01 |  | REQ-01 | Must |  |

## Stories out
<!-- Every PRD story not in MVP 1. A reason for each, in the owner's words: a sentence, not "no time" or "out of scope".
     A Must may wait: its row needs the owner's reason and, under "Comes back when", the wave or release it moves to
     (or confirm — who, by date). The checker lists each Must that waits as a Check; the owner signs them at G4. -->
| ST | Title | Requirement | Priority | Reason out | Comes back when |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## Cut line
<!-- One paragraph: the rule that splits in from out, so the next "can we add…" has an answer. Name the metric it serves. -->

## Build order
<!-- One row per in-story, with the PRD's title. Depends on: ST-nn (another in-story), DEP-nn (owed by another team)
     or ADR-nnn, or —. A story is built after everything it depends on. Workstream: WS-nn, as in program/plan.yaml
     (plan-program reads this table). -->
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-01 |  | — | WS-01 |

## Risks
| Risk | Owner | Mitigation |
|---|---|---|
|  |  |  |

## Definition of done
<!-- Per story. Every line must be something another person can verify. -->
- Tests are written from the acceptance criteria; each test name starts with its AC id (`AC-01.1 …`), and all pass in CI.
- `review-code` has run in a fresh context (never the author) and reports 0 Fix findings.
- The trace reads N of N for the story: requirement → story → AC → test → commit that cites the ST id.
- 

## Release criteria
<!-- What G5 decides on. Numbers, not adjectives. -->
- UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.
- 
- Go / no-go at G5: <person who decides at gate G5>.

## UAT plan
<!-- One row per AC of every in-story. Generate the rows with:
     python3 .claude/skills/slice-mvp/tools/check_slice.py docs/<app-folder>/03-mvp-slice.md --uat-stub
     When a criterion cites rows of a rules table, the AC cell cites them too (AC-01.2 (RF-01 to RF-12)): keep them.
     Run by: a role that did not build it. Never the build agent, a developer or the author. -->
| Step | AC | What the tester does and sees | Run by |
|---|---|---|---|
| 1 | AC-01.1 |  |  |

End-to-end pass: <stories in order> · run by <role who did not build it>

## Change control
After G4, a new requirement is not added to this slice. It becomes a change request `CR-nn` in `program/plan.yaml`;
`run-program` computes its critical-path impact; the owner decides (accept and move a date, swap it for a story of the
same size, or defer it). Engineers are never asked to absorb it silently.

| Id | Change | Critical-path impact | Decision |
|---|---|---|---|
| — | None yet | — | — |

## Open questions
| Question | Owner | Answer by |
|---|---|---|
|  |  |  |
