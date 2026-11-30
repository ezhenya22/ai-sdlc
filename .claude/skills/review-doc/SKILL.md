---
name: review-doc
description: Checks a lifecycle artifact before its gate and grades every finding Fix, Check or Note - a problem brief, a PRD, decision records (ADRs), wireframes, a prototype, an MVP slice, a program plan or a rollout document. Runs deterministic rule checks in code (its own for the brief and the PRD; the maker skill's own checker, as a subprocess, for every other type), then judgment criteria a fresh-context reviewer answers with word-for-word quotes that the script verifies against the artifact, frame and page files included. Produces reviews/NAME.review.md and .review.json with a computed status, coverage and a since-last-run count. Use when asked to review, check, validate or gate any of these, or before G1, G2, G3, G4 or G5. Never edits the artifact and never writes it; the maker skill changes it.
---

# review-doc — the checker for every lifecycle document

**Why it exists.** A generator never grades its own work. The skill that wrote a brief, a PRD, a decision record, a
set of frames, a prototype, a slice or a plan is the worst judge of it, so a separate checker decides whether it is
ready for its gate. Anything a script can decide, a script decides; the model only judges what code can't, and must
prove each judgment with a quote.

## Commands

```bash
C=.claude/skills/review-doc/tools/check_doc.py
python3 $C <target>                          # rule pass only → reviews/<name>.rules.md
python3 $C <target> --stub > /tmp/j.json     # the criteria to answer (for the reviewer)
python3 $C <target> --judgments /tmp/j.json  # rule pass + judgments → reviews/<name>.review.md
python3 -I .claude/skills/review-doc/tools/test_check_doc.py   # self-test on fixtures
```

`<target>` is what the table below says. The program plan and the rollout need PyYAML for their rule pass; with `uv`
installed nothing changes (the script fetches it through `uv run --with pyyaml`).

## Doc types

| Doc type | Target | Rule pass (run as a subprocess) | Rubric the reviewer loads | A quote may come from | Record (under `reviews/`) | Gate |
|---|---|---|---|---|---|---|
| `brief` | `docs/<app>/00-brief.md` | this script: C01–C05, B01–B04 | `rubric_brief.md` J1–J6 | the brief | `docs/<app>/reviews/00-brief.*` | G1 |
| `prd` | `docs/<app>/01-prd.md` | this script: C01–C05, P01–P13 | `rubric_prd.md` J1–J9 | the PRD | `docs/<app>/reviews/01-prd.*` | G2 |
| `adr` | `docs/<app>/adr` (the folder) or one `ADR-nnn-<slug>.md` | `log-decision/tools/check_adr.py`: D00–D12, C01–C05 | `rubric_adr.md` J1–J9, answered **per ADR** | that ADR's file | `docs/<app>/reviews/adr.*` or `ADR-nnn-<slug>.*` | G3 |
| `wireframes` | `docs/<app>/02-wireframes.md` | `draw-wireframes/tools/check_wireframes.py`: W01–W12, C01–C05 | `rubric_wireframes.md` J1–J8 | the doc and **every frame file** in the folder its header names | `docs/<app>/reviews/02-wireframes.*` | G3 |
| `prototype` | `docs/<app>/prototype` (the folder, or its `WALKTHROUGH.md`) | `build-prototype/tools/check_prototype.py`: PT01–PT10, C03, C04 | `rubric_prototype.md` J1–J8 | `WALKTHROUGH.md` and **every `.html` page** of the prototype | `docs/<app>/reviews/prototype.*` | G3 |
| `mvp-slice` | `docs/<app>/03-mvp-slice.md` | `slice-mvp/tools/check_slice.py`: S01–S11, C01–C04 | `rubric_mvp-slice.md` J1–J9 | the slice | `docs/<app>/reviews/03-mvp-slice.*` | G4 |
| `program` | `program/plan.yaml` | `run-program/tools/check_plan.py`: PR rules | `rubric_program.md` J1–J7 | the plan | `program/reviews/plan.*` | G4 |
| `rollout` | `docs/<app>/05-rollout.md` | `run-program/tools/check_rollout.py`: RO01–RO08 | `rubric_rollout.md` J8–J10 | the rollout | `docs/<app>/reviews/05-rollout.*` | G5 |

- The type comes from the header (`doc_type:`). A folder is a prototype (it holds `WALKTHROUGH.md`) or a set of
  ADRs. **The plan is routed by its file name** (`*.yaml`, `*.yml`): YAML has no Markdown header to read.
- For the six types below the PRD, no rule code lives here. The maker's checker runs with `--json`, and its findings
  join the review's list under their own ids (D, W, PT, S, PR, RO). The registry is `REGISTRY` in `check_doc.py`.
- Findings this script adds for any type: **R01** (Fix) nothing to review, **R02** (Fix) the rule checker failed
  without saying why, **R03** (Note) three or more passes rest on the same quote.

## What it produces

| File | Contents |
|---|---|
| `reviews/<name>.rules.md` / `.rules.json` | Rule pass only (step 1, or a maker's self-check). Status is `Rules pass` or `Needs work`, never `Ready`. Never touches the judged review |
| `reviews/<name>.review.md` | Written only by a judged run (`--judgments`). Status (Ready / Needs work), counts, coverage, findings grouped Fix → Check → Note, each with location, quote and paste-ready suggestion; for the six registered types also every pass with the passage it rests on |
| `reviews/<name>.review.json` | The same, machine-readable (`schema: review-doc/1`): stable finding ids, `since_last_run` new/resolved against the previous judged review, `rule_pass` (which checker, its exit code), `units`, `artifact_files` (the files quotes were checked against) |

## What "Ready" means

`Ready` is computed, never stated, and only a judged run can print it. All of these hold:

1. **The rule pass ran and has 0 Fix.** If the type's checker can't read the artifact, crashes or gives no report,
   the script exits 2 and writes no record: no rule pass, no verdict.
2. **There is something to review.** Zero ADRs under review, zero frames, zero screens, zero stories in a slice,
   zero milestones, or a PRD with no requirement or no story is an R01 Fix.
3. **Every criterion of the type's rubric has an accepted judgment**: 0 missing, 0 rejected. On an ADR folder that is
   every criterion for every ADR (2 ADRs = 18 judgments), so reading one ADR never passes the folder.
4. **Every quote is found in the artifact**, word for word (case and line breaks aside), and is at least
   **12 characters and 2 words** long, so it points at one place. For the six registered types a `pass` needs a quote
   too: the passage the pass rests on, or the line that shows the criterion does not apply. For the brief and the
   PRD a `pass` needs none (unchanged).

A rule-only run prints `Rules pass … judgments not run`. A judged run with nothing answered prints
`Needs work … judgments 0/N`.

| Type | Never Ready when | "N" in `judgments n/N` |
|---|---|---|
| `adr` | any D or C Fix; no ADR under review (a file marked legacy on purpose is listed, not reviewed); an ADR with an unanswered criterion | 9 × the ADRs the checker checked |
| `wireframes` | any W or C Fix; the frames folder is missing or empty | 8 |
| `prototype` | any PT or C Fix; no element with class `screen` in its pages | 8 |
| `mvp-slice` | any S or C Fix; "Stories in" lists no story | 9 |
| `program` | any PR Fix; no milestone | 7 |
| `rollout` | any RO Fix | 3 |
| `prd` | any P or C Fix; no requirement or no story | 9 |
| `brief` | any B or C Fix | 6 |

## The flow — do not reorder, do not skip

1. **Rule pass.** Run `check_doc.py <target>`. Exit 2 means the artifact or its checker can't be read: stop and say
   why. For the brief and the PRD it checks structure, ids, blanks (`TBD` counts as blank), `confirm —` placeholders,
   metric fields, the requirement → story → criterion chain and coverage (N of M), and for the PRD: every table row
   a criterion cites exists and a cited range exists end to end (P09), at most 7 criteria per story (P10, a Check),
   a number written with a citation of "Numbers and limits" equals its row (P11), every cited `Q-nn` exists (P12), and the shared reader `_shared/prd.py` reads the
   whole PRD (P13: each problem it lists is a Fix, so G2 never passes a PRD the build tools can't read). Since
   2026-11-30 P01–P12 also read the PRD through that reader (G2 owed item 1): the old private story reader counted
   any line carrying an AC id as a criterion, so pointer lines became "five phantom AC-01.3 criteria". An id the
   reader refuses is a P01 Fix in its words.
2. **Hand the judging to a fresh-context reviewer** (a new agent, never the session that made the artifact). Brief
   it with exactly this, filled in from the table below:

   > Review `<target>` for gate `<Gn>`. You did not write it. Read `.claude/skills/review-doc/reference/rubric_<type>.md`
   > in full, then read **`<what to read>`** in full. Run `check_doc.py <target> --stub`. Answer every row: a
   > verdict (pass, check or fix) and a quote copied word for word from `<where quotes come from>`; for check and
   > fix also `finding` (one sentence: what is wrong and why it matters at the gate) and `suggested` (paste-ready
   > text). Print the filled rows as JSON. Do not edit the artifact. Do not read the maker's run report or chat.

   | Type | What the reviewer reads in full | Where quotes come from |
   |---|---|---|
   | `brief` | the brief and its sources | the brief |
   | `prd` | the PRD and the approved brief | the PRD |
   | `adr` | each ADR, the PRD it names, the files its readiness lines point at | that ADR (each row of the stub names its ADR in `unit`) |
   | `wireframes` | `02-wireframes.md`, **every frame file**, the PRD | the doc or a frame (its source, or the text a person reads on it) |
   | `prototype` | `WALKTHROUGH.md`, **every page**, the PRD, the wireframes; walk each path | the walkthrough or a page (source or visible text) |
   | `mvp-slice` | the slice, the PRD, the brief's metric, the G3 record | the slice |
   | `program` | `plan.yaml`, the slice's build order, the Stage 3 ADRs | the plan |
   | `rollout` | `05-rollout.md`, the brief's metric, the plan's workstreams | the rollout |

3. **Merge.** Write the reviewer's JSON to a temp file with a script (never by hand-editing the review files) and
   run `check_doc.py <target> --judgments <file>`. The script rejects any judgment whose quote it can't find, whose
   quote is too short, whose criterion or ADR it doesn't know, or whose verdict is not pass, check or fix.
   **A rejected judgment is re-asked, never dropped**: fix the quote or change the verdict, then merge again until
   `rejected` is 0 and every criterion is answered.
4. **Report.** Tell the person at the gate, in this order: the status, the Fix count, the top three Fix findings in
   one line each, and the path to `.review.md`. Then close with `_shared/run_report.py`.

## What it enforces

| Rule | How |
|---|---|
| Ready means what the section above says | `status` is computed by the script, not stated by the model |
| A finding must be real | Quote verified against the artifact's text; invented and too-short quotes are rejected |
| The reviewer read the artifact, not its summary | Registered types: every verdict carries a quote; frames and pages are part of the text; ADRs are judged one by one |
| A generator never grades its own work | The maker's checker supplies rule findings only; the judgments come from a fresh-context reviewer and are merged here |
| Coverage is counted, not estimated | Requirements with a story, N of M, from the document's own ids; the makers' own counts for the other types |
| Same artifact, same findings | Rule checks are deterministic; finding ids are stable hashes |
| Progress is visible | `since_last_run`: findings new vs resolved since the previous judged review |
| A self-check can't erase a review | Rule-only runs write `.rules.*`; only judged runs write `.review.*` (added 2026-11-23 after "the tool lost the previous review": a rule-only run wiped the v1 travel-brief review) |
| A placeholder is complete or it is a Fix | `confirm — <who>, by <YYYY-MM-DD>` in lower case, with a real calendar date (2026-02-30 is a Fix). A capitalized "Confirm — sends the request" with no `<who>, by <date>` after it is read as a label, not a placeholder (added 2026-11-29 after two reviewer findings) |

## Honesty rules

- **Judge the artifact, never the bet.** Whether the idea is worth building is the gate owner's decision.
- Never soften a Fix to a Check to get a document through. Never raise a Check to a Fix to look thorough.
- If a criterion doesn't apply, say `pass`, quote the line that shows why, and explain in `finding`.
- Never edit the artifact under review. The fix goes back to its maker skill or its author.
- P10 (more than 7 criteria in a story) is a Check on purpose: a style limit must not send an approved document back.

## Anti-patterns

- ⛔ Summarizing findings in chat instead of merging them through the script. Chat is not the record.
- ⛔ Paraphrasing in `quote`, or quoting two words that could come from anywhere. The script will reject it, and it should.
- ⛔ One quote pasted under every pass. The record shows it (R03) and the person at the gate will ask.
- ⛔ Declaring "Ready" before the merge reports 0 rejected and 0 missing.
- ⛔ The maker's session answering the criteria. The maker runs the rule pass; a fresh-context reviewer judges.
- ⛔ Reviewing a document with no header. Send it back to its maker skill.

## Files

`tools/check_doc.py` (brief and PRD rules, the registry, the merge, the record) · `tools/test_check_doc.py`
(self-test) · `reference/rubric_brief.md`, `rubric_prd.md`, `rubric_adr.md`, `rubric_wireframes.md`,
`rubric_prototype.md`, `rubric_mvp-slice.md`, `rubric_program.md`, `rubric_rollout.md` (judgment criteria; the last
six carry the maker skills' criteria word for word, and the self-test fails if they drift) · `examples/perfect/`,
`examples/broken/`, `examples/expected.json` (brief and PRD fixtures: a meeting-room booking app, invented for
testing; the other types are tested on the maker skills' own `examples/`).
