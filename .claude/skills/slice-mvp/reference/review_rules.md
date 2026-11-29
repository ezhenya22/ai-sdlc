# What review-doc must check: MVP slice

Document: `docs/<app>/03-mvp-slice.md`, `doc_type: mvp-slice`. Required header keys: `doc_type`, `app`, `version`,
`status`, `owner`, `prd`. Required sections: Summary, Stories in, Stories out, Cut line, Build order, Risks,
Definition of done, Release criteria, UAT plan, Change control, Open questions.

## Rule checks (computed by `tools/check_slice.py`)

The common rules apply with the same meaning as in review-doc: `C01` header keys, `C02` required sections present
and not empty, `C03` blanks (TBD, TODO, `???`, leftover `<template text>`), `C04` `confirm — <who>, by <YYYY-MM-DD>`
format and expiry.

| Id | Grade | What it checks |
|---|---|---|
| S01 | Fix | The PRD named in `prd:` exists and is `status: approved` (G2). Check when the slice itself says `status: approved` (only G4 sets it) |
| S02 | Fix | Every story in Stories in and Stories out is an `ST-nn` id that exists in the PRD, with the PRD's requirement and priority. Check when the title differs from the PRD |
| S03 | Fix | Every Must requirement in the PRD has at least one story in, or every one of its stories is in Stories out with a written reason. Check when a Must is out (the owner confirms it at G4) |
| S04 | Fix | Every PRD story is in or out, exactly once; at least one story is in |
| S05 | Fix | Every out row has a reason. Check when it has no "comes back when" |
| S06 | Fix | Build order: columns Order, ST, Title, Depends on, Workstream; one row per in-story and no others; orders are 1..N with no gaps or repeats; every ST dependency is an in-story built earlier; no cycle (the finding prints it, e.g. `ST-01 → ST-07 → ST-01`). Check when a dependency is not an `ST-nn`/`DEP-nn`/`ADR-nnn` id, or a workstream is not `WS-nn` |
| S07 | Fix | At least one risk; every risk has an owner. Check when it has no mitigation |
| S08 | Fix | Definition of done names tests written from the ACs (named by AC id), `review-code`, a fresh reviewer who is never the author, and the trace |
| S09 | Fix | Release criteria name UAT, one step per acceptance criterion, a runner who did not build it, one end-to-end pass, and the G5 go / no-go owner |
| S10 | Fix | UAT plan: every AC of every in-story has a step; no step for an AC that doesn't exist or belongs to an out-story; every step names a runner who is not a builder (builder, build-story, Claude, author, AI, agent, model); an `End-to-end pass:` line. Check when an AC has more than one step |
| S11 | Fix | Change control names `CR-nn`, the computed critical-path impact and that the owner decides; every CR row has a `CR-nn` id, an impact and a decision (or a `confirm —` placeholder) |

Status is computed: `Rules pass` (no Fix) or `Needs work`. A rule-only run never says Ready. `--order` prints the
build order as JSON (`order`, `st`, `title`, `depends_on`, `workstream`) for `plan-program`.

## Judgment criteria

The rule checks cover ids, in/out accounting, Must coverage, the dependency graph, owners and the presence of the
done, release, UAT and change-control rules. These criteria cover what code can't judge. Verdicts and quoting rules are
the same as for the PRD: a check or fix must quote the slice word for word and give paste-ready replacement text. Judge
the slice, never the product idea.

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

## How review-doc adopts this

Not done yet, and not done by this skill (it may not edit review-doc). To adopt it:
1. Add `'mvp-slice': [the required sections above]` to `REQUIRED` in `check_doc.py`, and a `check_mvp_slice()` that
   calls `check_slice.check_slice(path, raw, head, sections, F)` so rules S01–S11 appear in `reviews/03-mvp-slice.*`.
2. Copy the judgment criteria above into `review-doc/reference/rubric_mvp-slice.md` (`criteria()` builds the file name
   from `doc_type`, and the `### Jn · title` headings are already in the format it reads).
3. Add the two fixtures here to `review-doc/examples/expected.json`, then run its self-test.
