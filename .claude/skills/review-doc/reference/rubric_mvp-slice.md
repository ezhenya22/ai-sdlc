# Judgment criteria: MVP slice (`doc_type: mvp-slice`)

The criteria are slice-mvp's (`slice-mvp/reference/review_rules.md`: same ids, same words). This copy is the one the
fresh-context reviewer loads and the one `check_doc.py` reads. The rule pass (`slice-mvp/tools/check_slice.py`, rules
S01–S11 and the common C01–C04) already covers ids, the in and out accounting, Must coverage, the dependency graph,
owners, and the presence of the done, release, UAT and change-control rules. These criteria cover what code can't
judge.

## What to read

`03-mvp-slice.md` in full, the PRD its header names (`prd:`), the brief for the metric (J1), and the G3 record for
what the owner said at the prototype walkthrough.

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the slice meets the criterion. Quote the passage the pass rests on. If the criterion does not apply, it is
  still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from `03-mvp-slice.md`, and is at least 12 characters and 2 words long. The script
rejects a quote it can't find there. A rejected judgment leaves its criterion unanswered, and an unanswered criterion
is never Ready: fix the quote or change the verdict, then merge again. Judge the slice, never the product idea.

## Criteria

### J1 · MVP 1 can move the brief's metric
Fix when the in-stories cannot produce or measure the brief's primary metric (for the travel app: no story records the
request and the decision, so days-to-decision cannot be computed). Check when the cut line does not name the metric.

### J2 · The slice is a path a person can finish, not a layer
Fix when MVP 1 is a technical layer ("all screens", "the data model") or stops before the end of the job (for the
travel app: request and approve, but no hand-off to the agency). Check when a role named in the PRD's users has
nothing to do in MVP 1 and the slice doesn't say why.

### J3 · Reasons out are real decisions
Check when a reason only restates the priority ("it's a Should") or says "no time" with no cost named. A reason says
what waiting costs or what it unblocks, and who decided.

### J4 · Dependencies are real and complete
Fix when an in-story clearly needs data or a capability from another story or team that the build order doesn't name.
Check when a dependency on another team has no `DEP-nn` (owed to whom, needed by when).

### J5 · Risks are specific and owned by someone who can act
Check when a risk could apply to any project ("timeline risk"), when its owner cannot act on it, or when the
mitigation is "monitor".

### J6 · Done can be verified by someone else
Check when a definition-of-done line is a feeling ("code is clean") or cannot be shown with an artifact (a test run,
a review file, the trace report).

### J7 · G5 can be decided from the release criteria
Fix when a release criterion is an adjective ("stable", "fast enough") with no number or artifact. Check when the UAT
runner, though not the builder, is still on the build team with no reason given.

### J8 · Unhappy paths survive the cut
Check when an in-story's failure ACs (refusal, invalid input, missing permission) have weaker UAT steps than its happy
path, or are deferred without saying so.

### J9 · Change control can actually be enforced
Check when the rule doesn't say where a change request is recorded, who decides, or what happens to the dates. It must
be clear that engineers are never asked to absorb a new requirement silently.
