# HOWTO — reuse plan-program

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Stories and requirements (approved at G2) |
| `docs/<app>/adr/*.md` | read | Infra-readiness checklists (CloudOps, DevOps, SecOps) that become dependencies |
| `docs/<app>/03-mvp-slice.md` | read | Build-order table with columns Order, ST, Title, Depends on, Workstream |
| The PRD named in the slice header's `prd:` line | read by `slice_to_plan.py` | Story titles (`### ST-nn — Title`): the PRD is the source, the slice's title is only compared |
| The owner's answers, the owing teams' promises | read (interview) | Owners, dates, promises, go-live |
| `assets/plan_template.yaml`, `reference/plan_schema.md` | read | Shape and meaning of the plan |
| `program/plan.yaml` | write | The plan; change requests are added to it after G4 |
| `assets/rollout_template.md` → `docs/<app>/05-rollout.md` | write (Stage 6) | The rollout, `doc_type: rollout` |

## 2. Point it at a new app
Approve that app's slice first, then set `app:` in the plan to the folder under `docs/`. Nothing else is app-specific.

## 3. Values hard-coded today
Interview batches of 3–5 questions, each with a proposed answer · ids `WS-nn`, `MS-nn`, `DEP-nn`, `CR-nn` · placeholder
format `confirm — <who>, by <YYYY-MM-DD>` · build-order column names in `tools/slice_to_plan.py` · CR change types
(milestone `add_days`, dependency `promise`/`need`, `new_milestone` with `days`, `after`, `before`).

## 4. Files that make it run
`SKILL.md` · `assets/plan_template.yaml` · `assets/rollout_template.md` · `reference/plan_schema.md` ·
`tools/slice_to_plan.py` (standard library only, imports no other skill; exit 0 printed, 1 a cycle or a repeated
story so nothing is printed, 2 no slice or no build-order table) · `tools/test_slice_to_plan.py` (reads
`../slice-mvp/examples/perfect/` as its fixture) · the checker `../run-program/tools/check_plan.py` and
`check_rollout.py` for the structure self-check (both need PyYAML:
`uv run --with pyyaml python3 .claude/skills/run-program/tools/check_plan.py`).

## 5. Reuse it elsewhere
The schema is not tied to this app: any program with teams, dated outcomes and cross-team hand-offs fits. To add a
field, change `reference/plan_schema.md`, the template, and the matching rule in `run-program/tools/program_lib.py`
together, then rerun `run-program`'s self-test. If the slice uses other column names, change `read_table()` in
`tools/slice_to_plan.py`. A GitHub Action in the host repo rebuilds the dashboard from the plan on every push and
nightly (see `run-program/HOWTO.md`); this skill never sends anything.
