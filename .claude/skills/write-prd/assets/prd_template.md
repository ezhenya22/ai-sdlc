---
doc_type: prd
app: <app-folder>
version: 1
status: draft
owner: <person who decides at gate G2>
brief: docs/<app-folder>/00-brief.md
sources:
  - docs/<app-folder>/00-brief.md
---

# <App name>: product requirements

**What binds the build:** Requirements, "Who may do what", Rules and limits, User stories and Non-functional
requirements. The other sections explain them. If two places disagree, the document has a defect: stop and ask.

**How to cite it:** every requirement, story, criterion, table row and open question has an id. A test's name starts
with the criterion it proves and, when that criterion points at a table, the row: `AC-01.2 RF-05 <what it checks>`.

<!-- Shape rules (see SKILL.md "Shape rules"): a reader skims this top-down, so lead with tables and short bullets.
     Keep the eight required section names exactly as written. The others are recommended; drop one only by
     writing why in the run report. Leave a blank line before every list and table, or it renders as one paragraph. -->

## Summary

<!-- One screen. A key/value table, no prose paragraphs. -->
| | |
|---|---|
| **Problem** | <one sentence, from the brief> |
| **Who it serves** | <roles, in priority order> |
| **What it does** | <one sentence> |
| **What it never does** | <the boundary a reader must not miss> |
| **Success** | <M-01 and its target> |
| **Release** | <date, or confirm — who, by date> |

## Goals and measures

<!-- Three goals at most. One success metric from the brief; guardrails are added here, not in the brief. -->
1. **<Goal>.** <one sentence>

| Id | Kind | Measure | Target |
|---|---|---|---|
| M-01 | Success metric |  |  |
| M-02 | Guardrail |  |  |

**How each is computed**

- **M-01** <what counts, what does not, when the clock starts and stops, how it is rounded>

**Worked examples** (each row is a test)

| Id | Measure | Given | Expected |
|---|---|---|---|
| WE-01 | M-01 |  |  |

## Users and jobs

<!-- One row per role: what they need to get done, and how often. Then who may see and change what. -->
| Role | Job to be done | How often |
|---|---|---|
|  |  |  |

**Who may do what**

<!-- One row per action, one column per role, and only these words in a cell:
     own · team · yes · no. Define the first two for this app. Each cell is a test. -->
| Id | Action | <Role 1> | <Role 2> |
|---|---|---|---|
| PM-01 |  |  |  |

## In scope

<!-- What this release does, one bullet per capability, in the user's order. -->
- **<Capability>:** <one line>

## Non-goals

<!-- Out of scope for this release. Each one is something a stakeholder will ask for, with the reason in a few words. -->
- **<Thing>.** <why not now>
- 

## How it works

<!-- The flow end to end as numbered steps, then the states, then one decision table per rule that has
     more than two cases. A decision table replaces a dozen near-identical acceptance criteria. -->
1. **<Step>.** <one sentence>

| Status | Means | Who moves it there |
|---|---|---|
|  |  |  |

## Requirements

<!-- Capabilities, not designs. Priority is Must, Should or Could. "Traces to" names the brief item it serves. -->
| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 |  | Must | M-01 |

## Rules and limits

<!-- Field rules with their exact messages, policy rules with their source, and every number with where it
     comes from. Each row is a test case; the stories point here instead of repeating it. -->
<!-- Say which two-letter prefix names each table. One rule per row, so one row is one test. -->
**<Form> fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| RF-01 |  |  |  |

**Numbers and limits**

| Id | Limit | Value | Where the number comes from |
|---|---|---|---|
| NL-01 |  |  |  |

## User stories

<!-- An index table first. Then one block per story, in exactly this shape:
     a title that is the user's goal (verb first), ONE sentence "As a … I want … so that …",
     the requirement line, an optional `Depends on: Q-nn` line, then at most 7 acceptance criteria as bullets,
     each on one line, Given / When / Then in bold, citing the table rows and limits they rely on by id.
     More than 7 criteria: move the rule into a table above, or split the story.
     Add one story for refusals that points at "Who may do what" instead of a refusal criterion in every story.
     Never mention another story's AC id inside a story: every tool reads an AC id as belonging to its story. -->
| Story | Title | Role | Requirement | Priority |
|---|---|---|---|---|
| ST-01 |  |  | REQ-01 | Must |

### ST-01 — <the user's goal, verb first>

**As a** <role>, **I want** <capability>, **so that** <outcome>.

Requirement: REQ-01 · Must

Acceptance criteria:

- **AC-01.1** **Given** <state> and every field meets its rules (RF-01 to RF-0n), **When** <action>, **Then** <observable result>.
- **AC-01.2** **Given** a field breaks a rule (RF-01 to RF-0n), **When** <action>, **Then** that field shows the rule's message and <nothing is saved>.

## Non-functional requirements

- **Accessibility:** 
- **Privacy:** 
- **Security:** 
- **Performance:** 

## Assumptions and risks

| Id | Assumption | If it is wrong |
|---|---|---|
|  |  |  |

| Risk | What this document does about it |
|---|---|
|  |  |

## Open questions

| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-01 |  |  |  |

## Dependencies

<!-- One bullet each: what is owed, by which role, needed by which date. plan-program lifts these into DEP-nn rows. -->
- **<What>:** owed by <role>, needed <YYYY-MM-DD>.

## Trace to the brief and its gate

| From | Where this document carries it |
|---|---|
|  |  |

## Terms

| Term | Meaning |
|---|---|
|  |  |
