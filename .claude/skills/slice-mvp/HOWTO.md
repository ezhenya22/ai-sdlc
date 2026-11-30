# HOWTO — reuse slice-mvp

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2); requirements, priorities, stories, AC ids |
| `docs/<app>/gates/G3.md` | read by the maker and by `check_slice.py` | G3 passed: the latest `Decision` row starts with "Approved" (S01). `--gates DIR` when the record is not in `gates/` beside the slice |
| `docs/<app>/prototype/WALKTHROUGH.md` | read | What the owner saw and changed |
| `docs/<app>/adr/` | read | Decisions a story depends on |
| The owner's answers | read (two rounds) | Cut, reasons, order, risks, UAT runner, G5 owner |
| `assets/mvp_slice_template.md` | read | Shape of the slice |
| `docs/<app>/03-mvp-slice.md` | write | The slice, `status: draft` |
| `program/plan.yaml` | not written | `plan-program` reads the Build order table (or `check_slice.py --order`) |

## 2. Point it at a new app
Pass G2 and G3 for that app first; the slice header's `prd:` line points at its PRD. Run
`python3 .claude/skills/slice-mvp/tools/check_slice.py docs/<app>/03-mvp-slice.md`.

The PRD it can read: a `## Requirements` table with one `REQ-nn` per row (in any column) and a `Priority` column
(Must, Should, Could); under `## User stories`, one `### ST-nn — Title` block per story with a `Requirement: REQ-nn`
line and one criterion per line that starts with its id (`- **AC-nn.m** …`); rules tables whose first cell is a
two-letter row id (`RF-05`). A story index table before the first block is compared with the blocks. Anything that
looks like one of these and cannot be read is a Fix, so check the counts the first time: the summary line prints
stories in / out of N, Must in N of M and UAT N of M.

## 3. Values hard-coded today
Required sections (`REQUIRED` in `check_slice.py`) · priorities Must / Should / Could · build-order columns
`Order | ST | Title | Depends on | Workstream` · dependency ids `ST-nn`, `DEP-nn`, `ADR-nnn` · workstream `WS-nn` ·
who counts as a builder (`BUILDER_RX`, `BUILD_ROLE_RX`: `build-story`, Claude, an AI / build / coding agent or model,
"the builder", "the author", whoever "built / wrote it", developer) and the words that say someone is not one
(`NOT_BUILDER_RX`: non-builder, did not build it) · end-to-end line starts `End-to-end pass:` and ends
`run by <role>` · a gate passes when its decision starts with Approved, Passed or Accepted (`APPROVAL_RX`) · a reason
has at least four words and is not a stock phrase (`STOCK_REASON`); a wave is not "later" (`STOCK_WHEN`) · the
definition of done's naming and negation words (`NAMING`, `NEGATION`, `WAIVED`) · HTML tags that are not template
leftovers (`HTML_TAGS`) · change requests `CR-nn` with an impact and a decision.

## 4. Files that make it run
`SKILL.md` · `assets/mvp_slice_template.md` · `tools/check_slice.py` · `tools/test_check_slice.py` + `examples/`
(each fixture is a folder: slice, PRD, brief, `gates/G3.md`; copy the whole folder) · `reference/review_rules.md`
(what review-doc must check).

## 5. Reuse it elsewhere
Keep the id formats and the build-order columns (plan-program and the trace read them). Change sections only together
with `REQUIRED` in `check_slice.py` and the template, then rerun `python3 -I tools/test_check_slice.py`. To let
review-doc check slices, follow "How review-doc adopts this" in `reference/review_rules.md`.
