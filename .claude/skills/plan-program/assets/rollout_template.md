---
doc_type: rollout
app: <app-folder>
version: 1
status: draft
owner: <person who decides at gate G5>
sources:
  - docs/<app-folder>/00-brief.md
  - docs/<app-folder>/01-prd.md
  - program/plan.yaml
---

# <App name>: rollout

<!-- Written at Stage 6, checked by run-program/tools/check_rollout.py (RO rules) and judged against
     run-program/reference/review_rules.md (J7–J10). Owners are roles. A missing fact is
     `confirm — <who>, by <YYYY-MM-DD>`, never a blank or TBD. -->

## Pilot org
<!-- Who goes first and why them. Small and reversible: one org, or a few, with a named end date. -->
| Item | Value |
|---|---|
| Pilot org(s) |  |
| Why them |  |
| People in the pilot |  |
| Start |  |
| End |  |
| Pilot owner (role) |  |

## Comms
<!-- One row per message. When is a date or a confirm. Owner is a role. -->
| When | Audience | Message | Channel | Owner |
|---|---|---|---|---|
|  |  |  |  |  |

## Training
<!-- One row per session or guide. Cover every role that changes how it works (for travel: travelers and managers). -->
| When | Who | What | Format | Owner |
|---|---|---|---|---|
|  |  |  |  |  |

## Metric baseline and target
<!-- The brief's metric (M-nn), with the baseline as measured or estimated (say which) and the target. -->
| Id | Metric | Baseline | Target | Measured by |
|---|---|---|---|---|
| M-01 |  |  |  |  |

## Feedback loop
<!-- Where feedback lands, who reads it, how often, and where it goes next: a bug, a correction
     (sdlc/corrections.jsonl) or a change request (CR-nn) the product owner decides. -->
| Channel | Read by (role) | Cadence | Lands in |
|---|---|---|---|
|  |  |  |  |

## Go / no-go for the next wave
<!-- For MVP 1 the next wave is wave 2. Every threshold is a number or cites an M-nn; the product owner decides at G5. -->
| # | Criterion | Threshold | Measured from |
|---|---|---|---|
| 1 |  |  |  |

## Rollback
<!-- What turns the pilot off, who decides (a role), how fast, and what happens to records in flight. -->

## Open questions
<!-- Each one is `confirm — <who>, by <YYYY-MM-DD>`. -->
