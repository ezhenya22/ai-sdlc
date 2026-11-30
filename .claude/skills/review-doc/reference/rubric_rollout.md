# Judgment criteria: rollout (`doc_type: rollout`)

The criteria are run-program's (`run-program/reference/review_rules.md`: J8–J10, same ids, same words; J1–J7 judge the
program plan and live in `rubric_program.md`, which is why the numbering here starts at J8). This copy is the one the
fresh-context reviewer loads and the one `check_doc.py` reads. The rule pass (`run-program/tools/check_rollout.py`,
rules RO01–RO08) already covers the header, the sections, blanks, `confirm —` placeholders, the metric rows, and a
When and an Owner on every comms and training row. These criteria cover what code can't judge.

## What to read

`05-rollout.md` in full, the brief for the metric it must move, and `program/plan.yaml` for the workstreams and time
zones of the people the rollout reaches.

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the rollout meets the criterion. Quote the passage the pass rests on. If the criterion does not apply, it
  is still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from `05-rollout.md`, and is at least 12 characters and 2 words long. The script
rejects a quote it can't find there. A rejected judgment leaves its criterion unanswered, and an unanswered criterion
is never Ready: fix the quote or change the verdict, then merge again. Judge the rollout, never the product bet.

## Criteria

### J8 · The pilot is small, reversible and dated
Check when the pilot has no end date, covers everyone at once, or has no rollback that names who decides and how fast.

### J9 · Comms and training reach the people who change how they work, in their time zones
Check when a role that changes behavior (for travel: travelers and managers) gets no message or no training, or when a
live session is offered in one time zone only for a multi-zone audience.

### J10 · Feedback has an owner, a cadence and a destination
Check when feedback has no reader role or cadence, or does not say where it lands (a bug, a correction in
`sdlc/corrections.jsonl`, or a change request).
