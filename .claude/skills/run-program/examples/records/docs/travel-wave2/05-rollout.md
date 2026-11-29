---
doc_type: rollout
app: travel-wave2
version: 1
status: draft
owner: Product owner (demo fixture)
sources:
  - .claude/skills/run-program/examples/wave2-seed.yaml
---

<!-- DEMO DATA — roles, not people. Fixture for run-program: the wave 2 rollout of the travel request app.
     Expected: check_rollout → Rules pass, Fix 0, Check 0 (today pinned to 2027-02-15). -->

# Business travel requests, wave 2: rollout

## Pilot org
| Item | Value |
|---|---|
| Pilot org(s) | Three orgs that require manager approval (demo: Org A, Org B, Org C) |
| Why them | Each sits in a different region, so the second region and the per-region agency handoff get used from day one |
| People in the pilot | confirm — Enablement lead, by 2027-03-01 |
| Start | 2027-04-12 |
| End | 2027-05-12 |
| Pilot owner (role) | Product owner |

## Comms
| When | Audience | Message | Channel | Owner |
|---|---|---|---|---|
| 2027-03-29 | Org leaders in the three orgs | What changes on 2027-04-12, and the approval rule each org picked | Email from the org leader | Enablement lead |
| 2027-04-05 | Travelers and managers | Requests move to the app; booking stays with the approved agency | Team channel post | Enablement lead |
| 2027-04-12 | Travelers and managers | It is live; where to ask for help | Email | Product owner |

## Training
| When | Who | What | Format | Owner |
|---|---|---|---|---|
| 2027-04-01 | Managers | Approve, decline, and delegate while away | 20-minute live session in each time zone | Enablement lead |
| 2027-04-05 | Travelers | Submit a request and follow its status | Two-page guide | Enablement lead |

## Metric baseline and target
| Id | Metric | Baseline | Target | Measured by |
|---|---|---|---|---|
| M-01 | Median business days from request submitted to the manager's decision, per org | confirm — Reporting team engineering lead, by 2027-03-19 (estimate from each org, labeled as such) | 1 business day or less | Org report, 30 days after go-live |

## Feedback loop
| Channel | Read by (role) | Cadence | Lands in |
|---|---|---|---|
| In-app feedback link | Product owner | Every working day | A bug, a correction in sdlc/corrections.jsonl, or a change request |
| Office hours with the three orgs | Enablement lead | Weekly during the pilot | Notes, then a change request if scope is asked for |

## Go / no-go for the next wave
| # | Criterion | Threshold | Measured from |
|---|---|---|---|
| 1 | Decision time | M-01 at or under 1 business day in at least 2 of the 3 orgs | Org report |
| 2 | Managers decide in the app | 90% or more of decisions recorded in the app, not by email | Org report |
| 3 | No open Sev-1 defects | 0 | Defect list at G5 |

## Rollback
The product owner can switch an org back to email approval in the org settings within one working day. Requests
already submitted keep their records and their decision history; nothing in flight is deleted.

## Open questions
- Whether a fourth org joins mid-pilot: confirm — Product owner, by 2027-03-15.
