---
doc_type: adr
app: <app-folder>
id: ADR-<nnn>
title: <the decision, as one statement>
kind: decision            # decision | tool-choice | architecture
version: 1
status: draft             # draft | in-review | approved | superseded (only the owner's words change it)
owner: <person who decides>
prd: docs/<app-folder>/01-prd.md
sources:
  - docs/<app-folder>/01-prd.md
---

# ADR-<nnn> — <the decision, as one statement>

## Context
<!-- Two to five sentences: what forces a decision now, which requirements and constraints bear on it, and what is
     already known (a spike's measurements, a policy line). Quote sources; no options here. -->

## Options
<!-- At least two real options: each one someone could defend. One row per option, one column per criterion that
     decides it. Criteria come from the PRD (REQ, non-functional), the brief's constraints, or the owner. -->
| Option | <criterion 1> | <criterion 2> | <criterion 3> |
|---|---|---|---|
| A. <option> |  |  |  |
| B. <option> |  |  |  |

## Decision
**Chosen: <letter>.** <The decision in one sentence, and the one reason that tips it.>

## Door and cost to reverse
- Door: <one-way | two-way>
- Cost to reverse: <size: hours, days, weeks or dollars> — <what would be redone>. <Whose estimate.>

## Consequences
<!-- What gets easier, what gets harder, and what this decision now rules out. -->
- 
- 
- Revisit when: <the fact or date that would reopen this decision>

## Requirements served
<!-- One line per REQ id this decision serves, with why. A process-level decision writes `Lifecycle: <why>`. -->
- REQ-<nn> — 

<!-- ── kind: tool-choice only. Delete this section for other kinds. ───────────────────────────────────────── -->
## Why this tool
| Question | Answer |
|---|---|
| Job | <the one job this tool does here> |
| Needs | <what the job needs from a tool, as checkable points> |
| Runner-up | <the second choice and the one reason it lost> |
| Lock-in and exit | <what we'd be stuck with, and how we'd leave> |
| Cost | <price or limit, with its source, or `confirm — <who>, by <YYYY-MM-DD>`> |

<!-- ── kind: architecture only. Delete this section for other kinds. ────────────────────────────────────────
     Every line: status done (Evidence names a real file in the repo: not a folder, not empty, not this ADR),
     planned (Evidence names where the proof will land, plus Owner and By date), or n/a (Plan says why, in a
     sentence). Keep all 13 lines: release-gate runs tools/readiness.py --gate at G5 and a missing line fails it. -->
## Infra readiness
| Area | Item | Plan | Status | Evidence | Owner | By |
|---|---|---|---|---|---|---|
| CloudOps | hosting |  | planned |  |  |  |
| CloudOps | region |  | planned |  |  |  |
| CloudOps | cost-caps |  | planned |  |  |  |
| CloudOps | keep-alive |  | planned |  |  |  |
| DevOps | ci |  | planned |  |  |  |
| DevOps | tests |  | planned |  |  |  |
| DevOps | preview-deploys |  | planned |  |  |  |
| DevOps | release-freeze |  | planned |  |  |  |
| SecOps | row-level-security |  | planned |  |  |  |
| SecOps | secrets |  | planned |  |  |  |
| SecOps | abuse-caps |  | planned |  |  |  |
| SecOps | threat-model |  | planned |  |  |  |
| SecOps | dependency-scan |  | planned |  |  |  |
