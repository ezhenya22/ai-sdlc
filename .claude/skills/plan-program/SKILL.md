---
name: plan-program
description: Stage 4 of the AI-SDLC (after slice-mvp) and the maker on the program rail. Drafts program/plan.yaml from the PRD, the ADRs and the MVP slice build order - workstreams with an owner role and a time zone, milestones with a committed date or an open confirm, dependencies worded owed to a team and needed by a date, and change requests after G4. Interviews the product owner in short batches with proposed answers. Also drafts docs/APP/05-rollout.md at Stage 6 (pilot org, comms, training, metric baseline and target, feedback loop, go/no-go for the next wave). Use when asked to plan the program, build a program plan, add a dependency, record a change request or write the rollout. Only drafts; run-program checks it and the owner locks it at G4.
---

# plan-program — the program plan, drafted from the lifecycle's own documents

**Why it exists.** A product team rarely ships alone: cloud ops, security, QA and the launch team all owe it something,
often from other time zones. When those promises live in meetings and chat, nobody can compute whether go-live holds.
This skill writes them into one file in a shape a script can compute from, so `run-program` can derive the critical
path, the slip and the needs-attention list instead of anyone drawing them by hand.

## Inputs

- `docs/<app>/01-prd.md` (approved at G2): stories and their requirements.
- `docs/<app>/adr/*.md`: each decision's infra-readiness checklist (CloudOps, DevOps, SecOps) becomes dependencies.
- `docs/<app>/03-mvp-slice.md`: the build-order table (`Order | ST | Title | Depends on | Workstream`). **If the slice
  is not approved, stop**: scope comes before the plan.
- The owner's answers, and each owing team's promise dates. **A date nobody committed to is an open confirm.**

## What it produces

| Mode | Output |
|---|---|
| plan (Stage 4) | `program/plan.yaml` from `assets/plan_template.yaml`, schema in `reference/plan_schema.md` |
| change request (after G4) | a new `CR-nn` entry with its `changes`; the impact is computed by `run-program`, never typed |
| apply (after the owner decides) | the approved CR folded into milestones, `status: applied`, `decided_by`, `decided` |
| rollout (Stage 6) | `docs/<app>/05-rollout.md` from `assets/rollout_template.md` (`doc_type: rollout`) |

## The flow (plan mode)

1. **Read first.** Read the PRD, every ADR, and the slice. Draft milestone skeletons from the build order:
   `python3 .claude/skills/plan-program/tools/slice_to_plan.py docs/<app>/03-mvp-slice.md --start 2 --after MS-01`.
   It prints one milestone per story with `after:` mapped from "Depends on", and placeholders for every owner and
   date. Never fill a placeholder from your own head. Titles come from the PRD (the slice header's `prd:` line, or
   `--prd`); if the slice says something else, the PRD's title is printed and the difference is named. A `DEP-nn` in
   "Depends on" is printed as a dependency skeleton that blocks the story's milestone, and an `ADR-nnn` as a comment
   on it. If the build order has a cycle the tool prints nothing, names the cycle and exits 1: send the slice back
   to `slice-mvp`, never untangle it in the plan.
2. **Say what you found, then ask in short batches** (3–5 questions, one batch at a time). **Every question carries a
   proposed answer** taken from the documents, so the owner mostly confirms or corrects:

   | Batch | Covers | Proposed answer comes from | Push back when |
   |---|---|---|---|
   | 1 | Workstreams: which teams, one owner role each, IANA time zone, working hours | The slice's Workstream column; ADR readiness lines (CloudOps, DevOps, SecOps); QA / UAT; GTM / enablement | An owner is a person's name; one workstream spans two time zones; a team the ADRs rely on has no workstream |
   | 2 | Milestones: outcomes, owners, committed dates or open confirms; G4, G5, UAT, go-live, metric readout | The skeletons; the gates; the brief's metric | A title is an activity ("work on X"); a date is "around", "early March", "end of sprint"; two owners |
   | 3 | Dependencies: what each team owes whom, need date, the owing team's promise | ADR readiness checklists; cross-team "Depends on" in the slice | The promise came from the maker, not the owing team; "support from platform" with nothing to hand over |
   | 4 | Go-live and risk: which milestone is go-live; which promises are least certain | The plan so far | A go-live rests on an open date and nobody owns closing it |

   Coach in one line when a question's point isn't obvious: "Without an owner it's a hope; without a date it's a
   wish." "I don't know" becomes `confirm — <who>, by <YYYY-MM-DD>`, and you ask who can know and by when.
3. **Write `program/plan.yaml`** from the template. Owners are roles. A date that was not committed stays `open:`.
4. **Self-check the structure**: run
   `uv run --with pyyaml python3 .claude/skills/run-program/tools/check_plan.py program/plan.yaml` and fix every
   rule finding the owner's answers already cover. A slip (PR09) is not yours to fix: show it to the owner with the
   computed impact (`critical_path.py`), and let them decide. Leave the judgment criteria (J1–J10) to `run-program`.
5. **Hand off** to `run-program`, and close with `_shared/run_report.py` (minutes, questions asked, workstreams,
   milestones, dependencies, open confirms).

## Change requests (after G4)

1. Write the request as a `CR-nn` from the requester's words: `title`, `raised_by` (role), `raised`, `status: proposed`,
   and `changes` (more days on a milestone, a new promise date, or a new milestone with `days`, `after` and `before`).
   Reserve the next unused `MS-nn` id for new scope.
2. Run `run-program/tools/change_impact.py CR-nn` and show the owner its output word for word: the go-live shift in
   days and the milestones that move. **Engineers are never asked to absorb a change silently.**
3. Only after the owner's words: set `decided_by` and `decided`, then fold the change into the milestones and set
   `status: applied` (or `rejected`). The owner's words go in the gate or CR record.

## Rollout mode (Stage 6)

Fill `assets/rollout_template.md` into `docs/<app>/05-rollout.md` in two batches with proposed answers: (1) pilot org,
comms, training; (2) metric baseline and target (from the brief's `M-nn`), feedback loop, go / no-go thresholds for the
next wave, rollback. Then run `run-program/tools/check_rollout.py` and fix the rule findings.

## What it enforces

| Rule | How |
|---|---|
| Roles, not people | Template and interview; PR03, PR04, PR13 in `check_plan.py` |
| An uncommitted date is never drawn as a date | `open:` confirms; PR06; the dashboard never draws them |
| Every dependency is "owed to <team>, needed <date>" | Required `from`, `owed_to`, `what`, `need` (PR10) |
| Promises come from the owing team | Interview batch 3; a missing promise is PR12 and shows as "no promise" on the board |
| Scope after G4 is a change request with its impact computed | CR mode; `change_impact.py` |

## Honesty rules

- **Never guess.** No invented dates, durations, owners or promises. A placeholder with an owner instead.
- Never write a promise date on the owing team's behalf. Ask for it, or write the confirm.
- Never mark a milestone `done` or a CR `applied` without the owner's words in the session.

## Anti-patterns

- ⛔ Writing the whole plan from the documents without the interview. The interview is where the commitments are.
- ⛔ Padding dates "to be safe". Buffers hidden in dates make the critical path lie.
- ⛔ Typing a CR's impact by hand. It is computed.
- ⛔ Grading the plan or calling it "locked". Only `run-program` and the owner at G4 can.

## Files

`assets/plan_template.yaml` · `assets/rollout_template.md` · `reference/plan_schema.md` · `tools/slice_to_plan.py` ·
`tools/test_slice_to_plan.py` ·
`HOWTO.md` · examples live with the checker (`run-program/examples/`).
