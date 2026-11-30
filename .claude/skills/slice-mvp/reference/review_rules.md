# What review-doc must check: MVP slice

Document: `docs/<app>/03-mvp-slice.md`, `doc_type: mvp-slice`. Required header keys: `doc_type`, `app`, `version`,
`status`, `owner`, `prd`. Required sections: Summary, Stories in, Stories out, Cut line, Build order, Risks,
Definition of done, Release criteria, UAT plan, Change control, Open questions.

## Rule checks (computed by `tools/check_slice.py`)

The common rules apply with the same meaning as in review-doc: `C01` header keys, `C02` required sections present
and not empty, `C03` blanks (TBD, TODO, `???`, and leftover template text: anything in angle brackets that is not an
HTML tag or a link, such as `<person who decides at gate G4>` or `<role>`, and `{{…}}`; HTML comments are guidance
and are never scanned), `C04` `confirm — <who>, by <YYYY-MM-DD>` format and expiry (a date that is not on the
calendar, such as 2026-02-30, is a Fix).

| Id | Grade | What it checks |
|---|---|---|
| S01 | Fix | The PRD named in `prd:` exists, is for the same `app` and is `status: approved` (G2). **G3 has passed:** `gates/G3.md` beside the slice (or under `--gates`) exists and its latest `\| Decision \| … \|` row starts with Approved, Passed or Accepted; "Sent back", "Pending" and no record are Fix. Check when the G3 record quotes no words of the owner, and when the slice itself says `status: approved` (only G4 sets it) |
| S02 | Fix | Every story in Stories in and Stories out is an `ST-nn` id that exists in the PRD, with the PRD's requirement and priority; no title, requirement or priority cell is empty. Check when the title differs from the PRD |
| S03 | Fix | No Must is dropped silently. For every Must requirement, each of its stories is in, or is in Stories out with a reason that is a sentence and a "comes back when" that names the wave or release it moves to. **Check** (never Fix) for each Must requirement that is out, or only partly in, with those two things recorded: the owner signs it at G4. Fix when the PRD yields no requirement, a requirement id or priority that cannot be read, or a Must with no story |
| S04 | Fix | Every PRD story is in or out, exactly once; at least one story is in. Fix when a PRD story heading has no `ST-nn` id, or the PRD's story index names a story with no block |
| S05 | Fix | Every out row has a reason, and a reason is a sentence: at least four words, not a stock phrase ("out of scope", "no time", "later"). Check when it has no "comes back when" |
| S06 | Fix | Build order: columns Order, ST, Title, Depends on, Workstream; one row per in-story and no others; **the title is the PRD's title** (the PRD is the source; `--order` prints the PRD's); orders are 1..N with no gaps or repeats; every ST dependency is an in-story built earlier; a malformed id (`ST-1`) is not a dependency; no cycle (the finding prints it, e.g. `ST-01 → ST-07 → ST-01`). Check when a dependency is not an `ST-nn`/`DEP-nn`/`ADR-nnn` id (a note in brackets is allowed), or a workstream is not `WS-nn` |
| S07 | Fix | At least one risk; every risk has an owner ("someone" and "the team" are not owners). Check when it has no mitigation |
| S08 | Fix | The definition of done says, affirmatively and each in one line of its list: tests named by AC id, review by `review-code`, in a fresh context (never the author), and the trace reading N of N. A line that negates them ("no tests from the AC, no review-code", "tests are not required") names nothing. "Not done until …" is read as a requirement |
| S09 | Fix | Release criteria name UAT, one step per acceptance criterion, a runner who did not build it, one end-to-end pass, and the G5 go / no-go owner |
| S10 | Fix | UAT plan: every AC of every in-story has its own row (one row, one AC) with the step written out; no step for an AC that doesn't exist or belongs to an out-story; every step is run by a role that did not build the story; an `End-to-end pass: … · run by <role>` line whose runner did not build it either. An in-story whose criteria cannot be read from the PRD is a Fix. Check when an AC has more than one step, and when a step does not name the table rows its criterion cites |
| S11 | Fix | Change control names `CR-nn`, the computed critical-path impact and that the owner decides; every CR row has a `CR-nn` id, an impact and a decision (or a `confirm —` placeholder; "pending" is not a decision) |
| S12 | Fix | When the Cut line has a drop order (numbered `1. ST-nn` items in a paragraph that says "drop order", and sentences that say "never drop(s)"): no dropped story is out of MVP 1 or also said to never drop, and dropping one strands no story that never drops: no never-drop story's criterion names the dropped story or its criteria (`ST-nn`, `AC-nn.m`), and none depends on it in the build order. **Check** when the stranded story is not said to never drop (or drops later). **Note** when the Cut line names the stranded criterion, so the drop's change request amends it. Added 2026-11-30 after the Stage 4 review: the maker's drop order "let ST-09 and ST-05 drop, though ST-07, ST-20 and G1 condition C1 need ST-09"; the proposed rule was "list each candidate's in-story dependents from the criteria text, not only from the build order". It reads ids, not meaning: a need written without an id still takes a reviewer (J4) |

**Who built the story (S10).** Always a builder: the build skill (`build-story`), Claude, an AI / build / coding agent
or model, "the builder", "the author", and anyone described as having built or written it. A developer is a builder
unless the cell says otherwise ("a developer from another team, did not build it"). Words that say someone did not
build it ("non-builder", "did not build it", "not the author") are read first, so "QA lead, a non-builder" passes.
A role that only shares a word with a builder passes: travel agent, policy author, operating model lead. A
`confirm — <who>, by <date>` runner counts as answered.

**A Must that waits (S03).** The record is the story's Stories out row: the owner's reason and the wave. The run
lists each one as a Check, in the summary line ("3 Must wait … the owner signs at G4") and in `--json` under
`must_out` (`req`, `out`, `in`, `whole`, `reasons`, `moves_to`). A slice with most Musts out can read `Rules pass`.

Status is computed: `Rules pass` (no Fix) or `Needs work`. A rule-only run never says Ready. `--order` prints the
build order as JSON (`order`, `st`, `title` from the PRD, `depends_on` (ST ids), `deps` (DEP ids), `adrs` (ADR ids),
`workstream`) for `plan-program`. `--uat-stub` prints one row per AC of every in-story, in build order; when the
criterion cites rows of a rules table the AC cell cites them (`AC-01.2 (RF-01 to RF-12)`). With a cycle in the
build order both exit 1, print nothing to stdout and name the cycle on stderr. `--json` also carries
`coverage.must_out`, `coverage.must_partial`, `coverage.g3` (passed, not passed, no record) and `coverage.cycle_path`.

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
   calls `check_slice.check_slice(path, raw, head, sections, F)` so rules S01–S12 appear in `reviews/03-mvp-slice.*`.
   It returns `(stats, stories, ins, build, prd_path)`; `stats['must_waiting']` is the list of Musts that wait. An
   optional sixth argument `gates_dir` names the folder that holds `G3.md` (default: `gates/` beside the slice).
   The C03 and C04 rules here are stricter than `check_doc.py`'s (template leftovers, calendar dates): call
   `check_slice.check_common()` for a slice, or the two will disagree.
2. Copy the judgment criteria above into `review-doc/reference/rubric_mvp-slice.md` (`criteria()` builds the file name
   from `doc_type`, and the `### Jn · title` headings are already in the format it reads).
3. Add the two fixtures here to `review-doc/examples/expected.json`, then run its self-test. Copy each fixture as a
   whole folder: without its `gates/G3.md` a slice gets an S01 Fix.
