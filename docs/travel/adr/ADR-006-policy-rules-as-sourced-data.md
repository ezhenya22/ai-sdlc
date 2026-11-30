---
doc_type: adr
app: travel
id: ADR-006
title: Keep each policy rule as data with its quote and section, compute flags in the database, and fail the build on an unsourced rule
kind: decision
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/gates/G1.md
  - https://one.walmart.com/content/dam/gts-spark/home/company/policies/policies-documents/travel/Global-Travel-and-Expenses-Guidelines.pdf
---

# ADR-006 — Keep each policy rule as data with its quote and section, compute flags in the database, and fail the build on an unsourced rule

## Context
This is the walkthrough's golden thread: ST-04, "See policy flags with their source". REQ-04 says each request is
checked against the policy rules in code, each flag shows "the guideline's exact words and section, or the SAMPLE
label", and a flag never blocks and never decides. AC-04.4 says the build fails and names a rule that has neither the
SAMPLE label nor a source, a section and a quote found word for word in the guidelines text. G1 condition C3 says
quotes are copied from the PDF's text, not from the brief (the brief has a straight apostrophe where the PDF has a
curly one). AC-04.3 keeps the flags shown at the time of a decision, and the model never reads policy (REQ-13).

## Options
| Option | Exact words and section on every flag (REQ-04) | The build fails on an unsourced rule (AC-04.4) | A guest can't forge or hide a flag (REQ-17) | Same answer every time (WE, PF rows as tests) | One write path with the other actions, no cold start, no service key (ADR-009, NL-01) |
|---|---|---|---|---|---|
| A. Rules as data in `policy/rules.yaml` (quote, section, URL or SAMPLE label, threshold); a check script matches each quote against the PDF's text; flags computed by one database function at submit and kept with the submission | Yes: the text comes from the rule's row | Yes: `scripts/check-sources.ts` fails and names the rule | Yes: the browser never sends flags | Yes: a pure function of the trip's values and the rules | Yes: the submit is a database function like every other action |
| B. Rules written in the app's TypeScript, quotes as strings in the screens | Yes, if every string is copied right | Only with a separate scan of the code for strings | No: the browser computes them, so a guest could change what is stored | Yes | No: the browser writes the flags |
| C. The model reads the guidelines and flags each trip (a common AI-demo pattern) | No: wording can change from one call to the next | No: there is no rule to check | Yes, if run on the server | No, and REQ-13 says the model never flags or reads policy | No: a model call sits in front of every submit |
| D. The same `policy/rules.yaml` and check script; flags computed in TypeScript inside a submit Edge Function and stored with the submission | Yes: the text comes from the rule's row | Yes: the same check script | Yes, if that function is the only write path for submissions | Yes, and the PF tests run in memory | No: the one write path through an Edge Function, with a cold start and a service key that bypasses row-level security |

## Decision
**Chosen: A.** Each rule is a row of data carrying its own quote, section and source; a script proves every quote
against the PDF text before anything is built, and the database computes the flags, so what the manager sees is what
the policy says and what the traveler cannot change. A over D: every other action already writes through one database
function (ADR-009), so a submit through an Edge Function would be the one write path with a cold start in front of it
and a service key that bypasses row-level security; D's gain, PF tests in memory, is smaller than that.

## Door and cost to reverse
- Door: two-way. The rules file is the source; the database rows are generated from it, and the check script stands
  alone.
- Cost to reverse: about 1 hour — about 30 minutes of agent time to move the flag function from SQL into the app or
  into an Edge Function, then the PF tests rerun and the owner checks one flag on screen. Claude's estimate; basis: five
  rules and one function, no measured run yet.

## Consequences
- Easier: the walkthrough can show one rule end to end on screen: the PDF sentence → the YAML row → the build check
  failing when its quote is changed by one character → the flag on the manager's screen.
- Easier: a new rule is one row plus one test; the 14-day sample (NL-13) is a value in the same file, labeled SAMPLE.
- Harder: the PDF's text has to be extracted once into `policy/guidelines.txt`, with the PDF's SHA-256 recorded, and
  the release checks that the public PDF still has that fingerprint (a dependency the PRD already lists).
- Harder: the flag logic is in SQL, so PF tests run against the hosted database (ADR-005) rather than in memory.
- Harder: matching a quote "word for word" needs one rule for spaces and line breaks of the extracted text, and that
  rule must not loosen anything else (curly and straight apostrophes stay different, as C3 requires).
- Revisit when: the guidelines PDF changes its fingerprint, a rule needs something a trip does not record, or the panel
  gives the real advance-booking number (Q-10).

## Requirements served
- REQ-04 — flags are computed in code from sourced rules, show the exact words and section or the SAMPLE label, and
  the build refuses a rule without them.
- REQ-17 — flags are computed and stored on the server, so no seat can forge or remove them.
- REQ-03 — the flags shown at a decision are kept with that decision's submission (AC-04.3).

## How the thread is built (for Stage 5)
1. `policy/guidelines.txt`: the PDF's text, extracted once by a script, with the PDF's SHA-256 next to it.
2. `policy/rules.yaml`: PF-01 to PF-05, each with `id`, `shows`, `quote`, `section`, `source_url` or `label: SAMPLE`,
   and its threshold (9 hours, NL-14; 14 days, NL-13).
3. `scripts/check-sources.ts`: fails and names the rule when a quote is not found word for word in
   `guidelines.txt`, or a rule has neither a source nor the SAMPLE label. Its own tests include the C3 apostrophe.
4. A generated migration writes the rules into a `policy_rules` table; a check fails if it is older than the YAML.
5. `compute_flags()` in the database runs inside the submit and change functions and stores the flags with the
   submission; the screens only read them.
