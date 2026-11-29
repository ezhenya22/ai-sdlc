---
name: log-decision
description: Stage 3 of the AI-SDLC. Interviews the product owner in short batches and records each design or tool decision as an ADR - context, at least two real options in a tradeoff table, the decision, door type (one-way or two-way) and cost to reverse, consequences, and the REQ ids it serves. Tool-choice ADRs add a why-this-tool table; architecture ADRs add an infra-readiness checklist (CloudOps, DevOps, SecOps) with status and evidence that release-gate verifies at G5. Produces docs/APP/adr/ADR-nnn-slug.md and a script-written index docs/APP/adr/README.md. Use when asked to log, record or document a decision, write an ADR, justify a tool, or check infra readiness. Proposes answers the owner accepts or edits; only drafts, review-doc checks it and the owner decides.
---

# log-decision — every design and tool choice, with its options, its cost to undo, and its proof of readiness

**Why it exists.** Decisions made in chat are lost by the next session, and a decision nobody wrote down can't be
challenged, reversed on purpose, or traced to the requirement it serves. A record also lets the team spend its care
where it counts: a two-way door is decided fast, a one-way door gets the options and the cost laid out first. And
the infrastructure a design needs (hosting, CI, secrets, access rules) is owed by teams who are not in the room, so
it is listed with an owner and a date in Stage 3, not discovered in Stage 6.

## Inputs

- `docs/<app>/01-prd.md` with `status: approved` (G2 passed). **If it isn't approved, stop**: requirements come first.
  The one exception is a risk spike (see `docs/travel/adr/ADR-000-risk-spike-before-framing.md`), which writes
  `Lifecycle:` under Requirements served.
- The brief's constraints, the PRD's non-functional requirements, and any spike measurements.
- `docs/<app>/adr/` as it stands: read the index and every ADR first, so ids continue and nothing is decided twice.

## What it produces

| File | Contents |
|---|---|
| `docs/<app>/adr/ADR-nnn-<slug>.md` | One decision, from `assets/adr_template.md`, header per `sdlc/ids.md` plus `id`, `title`, `kind`, `prd` (`doc_type: adr`, `status: draft`) |
| `docs/<app>/adr/README.md` | The index (id, title, kind, door, status, cost to reverse, REQ ids served). **Written by `tools/index_adr.py`, never by hand** |

Three kinds. `decision`: the base sections. `tool-choice`: adds **Why this tool** (job, needs, runner-up, lock-in and
exit, cost with source). `architecture`: adds **Infra readiness**, 13 lines in three areas, each `done` with evidence
that exists, `planned` with an evidence path, owner and date, or `n/a` with a reason.

## The flow

1. **Read first.** PRD, brief constraints, existing ADRs, spike results. Summarize in one paragraph what is already
   decided, then **propose the decision list**: one line per decision, its kind, and why it is needed now. For this
   repo that list includes the tool choices (Claude Code with skills as files, Supabase, Claude Haiku for extraction
   only, GitHub Pages with Astro, the test stack) and the architecture. The owner picks the order and strikes any
   that aren't decisions.
2. **Interview one ADR at a time, in batches of at most 3 questions.** Each batch proposes answers the owner can
   accept or edit ("I propose A, B and C with these tradeoffs — accept, edit or add one?"). A proposal stays labeled
   *proposed* until the owner's words accept it.

   | Batch | Covers | Push back when |
   |---|---|---|
   | 1 | Context, options, the criteria that decide it | An option is a straw man; the no-build or market-default option is missing; a criterion traces to nothing in the PRD |
   | 2 | The decision, door type, cost to reverse, consequences, revisit trigger | A choice that locks in data, an address or another team's work is called two-way; the cost has no size; there is no downside |
   | 3 (tool-choice) | Why this tool: job, needs, runner-up, lock-in and exit, cost | "Job" names a category, not the work; the price has no source |
   | 3–5 (architecture) | Infra readiness, one batch per area: CloudOps, then DevOps, then SecOps | A line is "done" with no file to show; a "planned" line has no owner or date; an n/a reason is a preference |

   Readiness batches propose every line pre-filled (plan, status, where the evidence will live, owner role, date).
   A value nobody has (a region, a cost cap, an owner on another team) becomes `confirm — <who>, by <YYYY-MM-DD>`.
3. **Write the ADR** from the template. Next free `ADR-nnn` (ids are never reused), lowercase slug, `status: draft`.
   Delete the kind-specific section that doesn't apply.
4. **Index it**: `python3 -I .claude/skills/log-decision/tools/index_adr.py docs/<app>/adr`.
5. **Self-check the structure**: `python3 -I .claude/skills/log-decision/tools/check_adr.py docs/<app>/adr` and fix
   every **rule** finding until it reads `Rules pass`. For architecture ADRs, `tools/readiness.py docs/<app>/adr`
   shows what is still open. Do not answer the judgment criteria in `reference/review_rules.md`: that is
   `review-doc`'s job, run separately.
6. **Hand off** to `review-doc`, and close with `_shared/run_report.py` (minutes, questions asked, ADRs written, door
   types, readiness lines done / planned / n/a, open `confirm —` items).

## What it enforces

| Rule | How |
|---|---|
| A decision has real alternatives | ≥2 labeled options in a tradeoff table (D03); one chosen from it (D04); straw men judged by J1 |
| Reversibility is stated, not implied | Door type and a sized cost to reverse on every ADR (D05, D06); honesty judged by J4 |
| Traceable to requirements | Every REQ id cited exists in the PRD (D07) |
| Tools are justified by their job | Why-this-tool table complete on tool-choice ADRs (D09) |
| Infrastructure before code | 13 readiness lines with status and evidence (D10); `readiness.py --gate` at G5 passes only on `done` + existing evidence or a reasoned `n/a` |
| Only the owner approves | `approved` needs `approved_on` (D11); the index is script-written (D12) |

## Honesty rules

- **Never guess.** A price, limit, region, owner or date nobody has given becomes `confirm — <who>, by <YYYY-MM-DD>`.
  A cost to reverse is an estimate and says whose.
- Never mark a readiness line `done` without a file that proves it. A design note is not evidence that row-level
  security works; a test that tries the attack is.
- Never write an option you would not defend, to make the chosen one look better.
- If the owner's choice contradicts the PRD or the brief, say so and stop: the requirement may need to go back
  through its gate. An ADR decides how, never what.

## Anti-patterns

- ⛔ Writing the ADR from the chat summary without the owner choosing. The interview is where the decision is made.
- ⛔ Asking every question at once, or proposing nothing and making the owner write the options.
- ⛔ Editing `README.md` by hand. Rerun `index_adr.py`.
- ⛔ Writing `status: approved`, or reviewing your own ADR. Only the owner approves; only `review-doc` judges.
- ⛔ Rewriting an approved ADR to change its decision. Write a new ADR and set the old one `superseded` with
  `superseded_by`.

## Files

`assets/adr_template.md` · `tools/check_adr.py` (rules D01–D12 + common C01–C05) · `tools/index_adr.py` (writes the
index) · `tools/readiness.py` (readiness list and the G5 gate) · `tools/adrlib.py` (shared parsing) ·
`tools/test_log_decision.py` (fixtures self-test) · `reference/review_rules.md` (what `review-doc` checks: rules
D00–D12, criteria J1–J9) · `examples/perfect/`, `examples/broken/`, `examples/expected.json` (fixtures: the
meeting-room booking app, invented for testing) · `HOWTO.md`.
