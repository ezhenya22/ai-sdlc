# HOWTO — reuse slice-mvp

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2); requirements, priorities, stories, AC ids |
| `docs/<app>/gates/G3.md`, `docs/<app>/prototype/WALKTHROUGH.md` | read | G3 passed; what the owner saw and changed |
| `docs/<app>/adr/` | read | Decisions a story depends on |
| The owner's answers | read (two rounds) | Cut, reasons, order, risks, UAT runner, G5 owner |
| `assets/mvp_slice_template.md` | read | Shape of the slice |
| `docs/<app>/03-mvp-slice.md` | write | The slice, `status: draft` |
| `program/plan.yaml` | not written | `plan-program` reads the Build order table (or `check_slice.py --order`) |

## 2. Point it at a new app
Pass G2 and G3 for that app first; the slice header's `prd:` line points at its PRD. Run
`python3 .claude/skills/slice-mvp/tools/check_slice.py docs/<app>/03-mvp-slice.md`.

## 3. Values hard-coded today
Required sections (`REQUIRED` in `check_slice.py`) · priorities Must / Should / Could · build-order columns
`Order | ST | Title | Depends on | Workstream` · dependency ids `ST-nn`, `DEP-nn`, `ADR-nnn` · workstream `WS-nn` ·
UAT runner may not match builder, build-story, Claude, author, AI, agent or model · end-to-end line starts
`End-to-end pass:` · change requests `CR-nn` with an impact and a decision.

## 4. Files that make it run
`SKILL.md` · `assets/mvp_slice_template.md` · `tools/check_slice.py` · `tools/test_check_slice.py` + `examples/` ·
`reference/review_rules.md` (what review-doc must check).

## 5. Reuse it elsewhere
Keep the id formats and the build-order columns (plan-program and the trace read them). Change sections only together
with `REQUIRED` in `check_slice.py` and the template, then rerun `python3 -I tools/test_check_slice.py`. To let
review-doc check slices, follow "How review-doc adopts this" in `reference/review_rules.md`.
