---
name: run-program
description: Checker and tracker on the AI-SDLC program rail, from Stage 4 to release. Checks program/plan.yaml in code (PR rules - missing owner, uncommitted date shown as a date, unknown ids, cycles, promise after need, two owners) and docs/APP/05-rollout.md (RO rules), merges quoted judgments, computes the critical path, slip, needs-attention list and change-request impact, renders one static dashboard with exec, eng lead and owner views from the plan plus the lifecycle's own records (gates, confirms, metrics), and drafts one nudge digest per owner. Use when asked to check or track the program, show the critical path, rebuild the dashboard, size a change request, draft nudges, or before G4 and G5. Never edits the plan and never sends anything; plan-program changes the plan.
---

# run-program — the program view, computed from the lifecycle's own records

**Why it exists.** Status written by hand drifts from the truth, and the person writing it is the worst judge of it.
Here the program view is computed: the same plan and the same records always give the same critical path, the same
slip and the same page. The model's job is only to answer the judgment criteria, with quotes a script verifies.
**AI drafts, code checks, people decide.**

## Commands

All tools need PyYAML; run them through uv (no install):

```bash
T=.claude/skills/run-program/tools; R="uv run --with pyyaml python3"
$R $T/check_plan.py program/plan.yaml                         # PR rules; exit 1 on any Fix
$R $T/check_plan.py program/plan.yaml --stub > /tmp/j.json    # judgment criteria J1–J10 to answer
$R $T/check_plan.py program/plan.yaml --judgments /tmp/j.json --rollout docs/<app>/05-rollout.md
$R $T/critical_path.py program/plan.yaml [--json -]           # path to go-live, float, status
$R $T/change_impact.py CR-nn program/plan.yaml                # go-live shift in days, milestones that move
$R $T/build_dashboard.py program/plan.yaml                    # → program/dashboard/index.html + snapshot.json
$R $T/nudges.py program/plan.yaml                             # → program/nudges/outbox/<date>/<role>.md (drafts)
$R $T/check_rollout.py docs/<app>/05-rollout.md               # RO rules; exit 1 on any Fix
cd .claude/skills/run-program && uv run --with pyyaml python3 -I tools/test_run_program.py   # self-test
```

## What it produces

| File | Contents |
|---|---|
| `program/dashboard/index.html` | One self-contained page, five tabs: 1 Exec (status, path to green, decisions needed, lifecycle progress, outcome burndown) · 2 Eng lead (needs attention, every dependency once as "what · from → to · needed · status", next 14 days, blocked) · 3 Owner (gates, open confirms grouped by who owes the answer, change requests with computed impact) · 4 Timeline (derived Gantt in its own scroll box with three zoom levels, a link from each predecessor to its successor, critical path in gold; hover a row to light its links, click to pin) · 5 Changes and sources (diff against the last build, what was read and NOT read, plan findings). A row is one short line (id chip, short name cut from the plan's title in code, status chips) and opens in place to the full record; dates read "3 Dec" |
| `program/dashboard/snapshot.json` | What this build saw; the next build diffs against it ("what changed since the last build") |

No workflow rebuilds the page yet: run `build_dashboard.py` by hand. The page shows the date it was built and the
command, so a stale board never looks current. A trace input (`--trace`) is optional; without one the page says
"Trace: not built yet".
| `program/nudges/outbox/<date>/<role>.md` | One digest per owner role, changes only; `state.json` remembers what was drafted |
| printed / `--json` | Plan findings (`run-program/plan-check/1`), critical path, CR impact, rollout findings |

## The flow — do not reorder, do not skip

1. **Rule checks.** `check_plan.py`. Exit 2: the plan can't be read; stop and say why. Fix findings go back to
   `plan-program` or the owner; this skill never edits the plan.
2. **Compute.** `critical_path.py`. Read the status line and the path aloud as printed; never round or restate a date.
3. **Judge (at G4, and when the owner asks).** `--stub`, then read `reference/review_rules.md` in full and answer every
   J criterion. **Every verdict, a pass included, quotes** the plan or the rollout **word for word** (12+ characters,
   2+ words; case and line breaks aside), and a `check` or `fix` adds a one-sentence `finding` and paste-ready
   `suggested` text. This is review-doc's rule, so one judgment file passes both (2026-11-30, after the same JSON was
   "accepted by one and 7 of 10 rejected by the other"). Write the JSON with a script, then merge with `--judgments`. **A rejected judgment is
   re-asked, never dropped**, until `rejected` is 0 and nothing is `missing`.
4. **Change requests.** For every CR that is `proposed` or `approved`, run `change_impact.py CR-nn` and give the owner
   its printed result. The owner decides; `plan-program` applies.
5. **Render.** `build_dashboard.py`. Then check the page says what it did NOT read (tab 5) and that its status matches
   step 2. The board updates silently: nobody is pinged with status.
6. **Nudges (drafts only).** `nudges.py`. Report how many digests were drafted and skipped, and why. Do not send.
7. **At G5:** `check_rollout.py` on `docs/<app>/05-rollout.md`, plus J7–J10.
8. **Report.** In this order: the status, the go-live target and forecast, the Fix count with the top three findings in
   one line each, the decisions needed, the dashboard path. Close with `_shared/run_report.py`.

## What it enforces

| Rule | How |
|---|---|
| Owners are roles; one owner per milestone | PR03, PR04, PR13 |
| An uncommitted date is never drawn as a date | PR06; an open milestone shows "no committed date" and no bar, with its `confirm — who, by when` in the row's fold |
| Slip is computed | PR09: promise minus need, in days; the forecast carries it down the critical path |
| Each item once | Needs-attention picks one category per item: overdue > no promise > due in 14 days |
| Progress counts outcomes, not activity | Burndown = stories on accepted milestones + gates passed; tickets are never read |
| Nudges people don't mute | One digest per owner per local day, max 8 items, changes only, only on working days, timed to the start of their working hours; all caps are constants in `nudges.py` |
| Nothing sends without the owner's go | `send()` refuses without `--go` **and** `program/nudges/SEND_ENABLED`, and even then only prints. Sending is not implemented; there is no transport in the repo |
| A finding must be real | Judgment quotes are verified against the plan and the rollout text |

## Honesty rules

- **Every number on the page is computed.** If a record is missing, the page says so under "NOT read"; it never fills
  the gap with an estimate.
- Never soften a Fix (a slip is a Fix until someone decides), and never raise a Check to look thorough.
- Never mark a gate passed, a milestone done or a CR applied. Those need the owner's words, via `plan-program`.
- Report status as computed. "Off track by 2 days" is said as such, with the path to green next to it.

## Anti-patterns

- ⛔ Editing the dashboard HTML or a digest by hand. Rerun the tool.
- ⛔ Sending a digest, or adding a sender. The kill switch lives in the sender, and the sender only prints.
- ⛔ Pinging people with status. The board is pulled, not pushed; nudges are only for items due or unblocked.
- ⛔ Counting ticket updates, commits or messages as progress.
- ⛔ Restating a CR's impact from memory instead of running `change_impact.py`.

## Files

`tools/program_lib.py` (rules, schedule, attention) · `tools/check_plan.py` · `tools/critical_path.py` ·
`tools/change_impact.py` · `tools/build_dashboard.py` · `tools/nudges.py` · `tools/check_rollout.py` ·
`tools/test_run_program.py` · `reference/review_rules.md` (PR01–PR23, RO01–RO08, J1–J10) · `examples/perfect/plan.yaml`,
`examples/broken/plan.yaml` (each PR rule once), `examples/broken/05-rollout.md` (each RO rule once),
`examples/records/` (demo gate records, confirms, metrics, a perfect rollout and a slice) ·
`examples/wave2-seed.yaml` (scale-out seed: DEMO DATA, roles not people) → `examples/wave2-dashboard.html`.
