# Judgment criteria: program plan (`program/plan.yaml`)

The criteria are run-program's (`run-program/reference/review_rules.md`: J1–J7, same ids, same words; J8–J10 judge the
rollout document and live in `rubric_rollout.md`). This copy is the one the fresh-context reviewer loads and the one
`check_doc.py` reads. The rule pass (`run-program/tools/check_plan.py`, rules PR01–PR19) already covers ids, owners,
time zones, uncommitted dates, unknown references, cycles, promises after need dates and the shape of change requests.
These criteria cover what code can't judge.

## What to read

`program/plan.yaml` in full, the MVP slice whose build order it carries, and the Stage 3 ADRs (J1: every team an ADR
relies on needs a workstream). The plan is YAML with no document header, so `check_doc.py` knows it by its file name
(`*.yaml`).

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the plan meets the criterion. Quote the passage the pass rests on. If the criterion does not apply, it is
  still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from `plan.yaml`, and is at least 12 characters and 2 words long. The script
rejects a quote it can't find there. A rejected judgment leaves its criterion unanswered, and an unanswered criterion
is never Ready: fix the quote or change the verdict, then merge again. Judge the plan, never the product bet.

## Criteria

### J1 · Every team that owes work has a workstream
Fix when a team the plan relies on appears only inside a dependency's text or not at all (for example, the ADRs need
hosting or a security review, but there is no CloudOps or SecOps workstream). Check when one workstream covers two teams
in different time zones.

### J2 · Owners are roles that can actually deliver the date
Check when an owner role can't control the outcome it owns (a QA lead owning "stories built"). Fix when an owner is a
named person; PR13 only catches the obvious cases.

### J3 · Milestones are outcomes someone can see, not activities
Check when a milestone title is an activity ("work on approvals", "continue testing"). A milestone says what is true
when it is done: "Delegated approval accepted", "UAT pass".

### J4 · Dependencies are specific enough to deliver and to check
Check when `what` can't be verified on the need date ("support from platform"). It should name the thing handed over.

### J5 · Need dates leave room
Check when a need date equals the date of the milestone that uses it, with no time for the waiting team to use what it
receives.

### J6 · Every date has a source
Fix when a date reads as guessed (no team promised it and the plan has no `open:` for it). Dates come from the owning
team's promise or the owner's words; anything else is `confirm — <who>, by <date>`.

### J7 · Change requests carry the owner's decision, and nothing new is hidden in milestones
Fix when scope appears in milestones after G4 without a `CR-nn`. Check when an approved CR has no quote of the owner's
words in its gate or CR record.
