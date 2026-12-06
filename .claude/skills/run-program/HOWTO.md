# HOWTO — reuse run-program

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `program/plan.yaml` | read | Workstreams, milestones, dependencies, change requests (schema: `plan-program/reference/plan_schema.md`) |
| `docs/<app>/gates/G1.md` … `G5.md` | read | Gate date and decision (the `Date` and `Decision` table rows) |
| `docs/<app>/*.md` | read | Every `confirm — <who>, by <YYYY-MM-DD>` line (top level only) |
| `metrics/run_metrics.json` | read | Runs, minutes, defects caught, Fix first vs final (lifecycle progress) |
| `docs/<app>/05-rollout.md` | read | The rollout, at G5 |
| `program/dashboard/index.html`, `snapshot.json` | write | The page and what this build saw |
| `program/nudges/outbox/<date>/<role>.md`, `state.json` | write | Digest drafts and what was drafted |
| `program/nudges/SEND_ENABLED` | read | Kill switch: absent = the sender refuses (it only ever prints) |

Not read, on purpose: tickets, boards, commits, chat, calendars, `reviews/`, `sdlc/corrections.jsonl`. No trace input
exists yet, and the page says so.

## 2. Point it at a new app
Set `app:` in the plan to the folder under `docs/`. Gate files must keep the `| Date | … |` and `| Decision | … |`
rows. Run the tools from the repo root (they find it by the `sdlc/` folder) or pass `--repo`.

## 3. Values hard-coded today
Needs-attention horizon 14 days (`ATTENTION_DAYS`, `program_lib.py`) · status rule: Off track when go-live forecast is
after its date, At risk when an item on the way to go-live is overdue, unpromised or uncommitted · durations in
calendar days, not working days · five gates G1–G5 · nudges: window = next 2 working days (`WINDOW_WORKING_DAYS`),
max 8 items (`MAX_ITEMS`), 1 digest per owner per local day (`MAX_DIGESTS_PER_DAY`), resolved-dependency notes for 7
days (`RESOLVED_LOOKBACK_DAYS`), working days Mon–Fri unless the workstream says otherwise · a list on the page shows 6
rows before its "show all N" control (`MAX_ROWS`) · a short label is 56 characters or fewer (`SHORT_LIMIT`, `program_lib.py`;
the words it shortens are in `_ABBREVIATIONS`) and an open question 70 (`QUESTION_LIMIT`) · dates on the page read "3 Dec",
with the year only when it is not the year the page is as of · Gantt zoom: 28 and 56 pixels a day for Weeks and Days
(`ZOOM`), Fit is measured in the browser · the look: the site's design tokens for both themes, copied into `LIGHT` and `DARK` (palette
`#0053e2`, `#001e60`, `#ffc220` plus status colors that are not brand colors), font stack `"DM Sans", system-ui` with the
two font files loaded from `../../site/assets/` (none embedded; system fonts stand in), links back to the site under
`../..` (`SITE`, `SITE_PAGES`), the byline (`BYLINE`) · role words for PR13 (`ROLE_WORDS`).

## 4. Files that make it run
`tools/program_lib.py` and the tools beside it · `reference/review_rules.md` (the J criteria are parsed from its
`### Jn · …` headings) · Python 3.11+ with PyYAML, run as `uv run --with pyyaml python3 …`; the self-test runs as
`cd .claude/skills/run-program && uv run --with pyyaml python3 -I tools/test_run_program.py`.

To re-render the seed example after changing the builder (the self-test fails while it is stale), from the repo root:
```bash
cd .claude/skills/run-program && uv run --with pyyaml python3 -I tools/build_dashboard.py examples/wave2-seed.yaml \
  --repo examples/records --out examples/wave2-dashboard.html --previous examples/wave2-previous-snapshot.json --save-snapshot none
```
`examples/wave2-previous-snapshot.json` is a computed snapshot of the same seed one week earlier (DEP-05 still on time, DEP-01 not yet resolved,
CR-01 not yet raised), so the seed page can show "what changed since the last build".

**No workflow rebuilds the page yet.** It is rebuilt by hand with `build_dashboard.py program/plan.yaml`, and the page
says so: it shows the date it was built and the command that rebuilds it. A GitHub Action that reruns `check_plan.py`
and `build_dashboard.py` on every push that touches `program/` or `docs/`, and nightly so dates roll over, is possible
later; it would never run `nudges.py --send`.

## 5. Reuse it elsewhere
Nothing here is specific to travel. To reuse: copy the folder plus `plan-program/`, write a plan to the schema, and
point `--repo` at the folder that holds `docs/<app>/` and `metrics/`. To add a rule: add it to `check()` in
`program_lib.py`, add a row to `reference/review_rules.md`, break it once in `examples/broken/plan.yaml`, and rerun
the self-test (it requires every PR rule to fire exactly once on the broken fixture). To change the look, edit `LIGHT`, `DARK`
and `BASE_CSS` in `build_dashboard.py` and re-render the seed. To change the wording of a row, edit the sentence in
`program_lib.py` (`path_to_green`, `attention`, `blocked`, `program_status`): the page shows the short line and keeps the
full sentence in the row's fold.
