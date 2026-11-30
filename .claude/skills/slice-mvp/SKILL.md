---
name: slice-mvp
description: Stage 4 of the AI-SDLC. From the approved PRD and the prototype that passed G3, interviews the product owner and writes the MVP 1 slice - stories in and out (a reason for every out), the cut line, a build order that respects dependencies (order, ST, title, depends on, workstream), risks with owners, the definition of done (tests from ACs, review-code by a fresh agent, trace), release criteria for G5 including UAT (one step per AC, run by a non-builder, one end-to-end pass) and the change-control rule after G4 (a new requirement becomes CR-nn with computed critical-path impact; the owner decides). Produces docs/APP/03-mvp-slice.md from the slice template and self-checks it with tools/check_slice.py. Use when asked to cut scope, slice an MVP, plan MVP 1 or order the build. Refuses to start before G3. Only drafts; review-doc checks it, plan-program turns it into milestones, and a person locks it at gate G4.
---

# slice-mvp — what ships first, in what order, and what "done" means

**Why it exists.** Every PRD is bigger than the first release. If the cut isn't written down with its reasons, it is
re-argued in every standup, scope creeps in through side doors, and "done" means whatever the last person said. This
skill puts the cut, the build order and the finish line on one page that a script can check and `plan-program` can
read.

## Inputs

- `docs/<app>/01-prd.md` with `status: approved` (G2).
- `docs/<app>/gates/G3.md` with the owner's words from the prototype walkthrough. **If G3 hasn't passed, stop** and say so.
  `check_slice.py` checks it too (S01): the record's latest `| Decision | … |` row must start with "Approved".
  "Sent back", "Pending" and a missing record are Fix.
- `docs/<app>/prototype/WALKTHROUGH.md` (what the owner saw) and the Stage 3 ADRs (what the build relies on).

## What it produces

`docs/<app>/03-mvp-slice.md` from `assets/mvp_slice_template.md`, header per `sdlc/ids.md` (`doc_type: mvp-slice`,
`prd: docs/<app>/01-prd.md`, `status: draft`). The **Build order** table (`Order | ST | Title | Depends on |
Workstream`) is the hand-off to `plan-program`; `check_slice.py --order` prints it as JSON.

## The flow

1. **Read the PRD, the G3 record and the walkthrough.** Summarize in one paragraph: the metric, the Must requirements,
   what the owner changed or questioned at G3.
2. **Propose a cut, then interview in two rounds of 3–5 questions**, one round at a time, with a proposed answer for
   each that the owner can accept or edit:

   | Round | Covers | Push back when |
   |---|---|---|
   | 1 | In and out, the reason for each out, the cut line, which Musts wait and the wave or release each moves to | A Must is out with no reason or no wave; the slice is a layer ("all the screens", "the database") instead of a path a person can finish; the reason is "no time" for everything |
   | 2 | Build order and dependencies (stories, other teams' `DEP-nn`, ADRs), workstreams, risks and owners, UAT runner, G5 owner | A dependency is "we'll see"; a risk has no owner; UAT is run by whoever built it; a release criterion is an adjective |

   "Without an owner it's a worry." "Without a date it's a hope." Unknowns become `confirm — <who>, by <YYYY-MM-DD>`.
3. **Write the slice.** Copy ST, Title, Requirement and Priority from the PRD exactly, in the story tables and in the
   build order (the checker compares them; the PRD is the source). Order the build so every story comes after what it
   depends on; keep `DEP-nn` and `ADR-nnn` in "Depends on", `plan-program` reads them. Generate the UAT rows with
   `check_slice.py <slice> --uat-stub`: one per AC of every in-story, in build order, and when the criterion cites
   rows of a rules table the AC cell cites them too (`AC-01.2 (RF-01 to RF-12)`). Keep those row ids: each row is a
   case the tester runs. Then write each step as what the tester does and sees, and name a runner who did not build it.
4. **Self-check the structure**: run `python3 .claude/skills/slice-mvp/tools/check_slice.py docs/<app>/03-mvp-slice.md`
   and fix every Fix finding until it reads `Rules pass`, UAT N of N and `cycle no`. "Must in N of M" with M above N
   is not a failure when every Must that waits is recorded as below. Leave the judgment criteria to `review-doc`.
5. **Hand off** to `review-doc` (criteria J1–J9 in `reference/review_rules.md`) and to `plan-program`, which reads the
   build order into `program/plan.yaml`. The owner locks scope and plan together at G4. Close with
   `_shared/run_report.py` (minutes, questions asked, stories in/out, Musts out, UAT steps, open `confirm —` items).

## When a Must waits

A first release is often smaller than the PRD's Must list. That is the owner's call, and the slice can pass with it:

- **Where it is recorded.** The story's row in **Stories out**: "Reason out" holds the owner's reason as a sentence
  (what waiting costs or unblocks, and that the owner decided), and "Comes back when" names the wave or release it
  moves to (`Wave 2`, `Release 2`, or `confirm — <who>, by <YYYY-MM-DD>` when the wave is not set yet). The Cut line
  states the rule that put it there.
- **What the checker does.** Rule S03 reports each Must requirement that is out, or only partly in, as a **Check**:
  "Must REQ-nn is out of MVP 1: ST-nn waits for Wave 2". A Check does not block `Rules pass`. It becomes a **Fix**
  only when the row is missing, the reason is not a sentence (`.`, "no time", "out of scope") or no wave is named.
- **Who signs it.** The owner, at G4. The summary line counts the Musts that wait, `--json` lists them under
  `must_out` (requirement, stories, reason, where it moves), and the G4 record lists each one under what the owner
  decided, in the owner's words. Never write the reason for the owner and present it as decided.

## What it enforces

| Rule | How |
|---|---|
| The gates before it passed | S01: the PRD is approved (G2) and `gates/G3.md` holds a decision that is an approval |
| No silent drops | S03: every Must story is in, or out with the owner's reason and the wave it moves to (a Check the owner signs at G4); S04: every story is in or out, exactly once; S05: a reason is a sentence |
| Nothing is read as zero | A PRD whose requirements, priorities, stories or criteria cannot be read is a Fix (S03, S04, S10) or exit 2, never "0 of 0" |
| Nothing new sneaks in | S02: every in-story exists in the PRD, with the PRD's requirement and priority |
| The order can be built | S06: one row per in-story with the PRD's title, numbered 1..N, dependencies only on in-stories and built first, no cycle. With a cycle, `--order` and `--uat-stub` exit 1 and name it |
| Done is checkable | S08: said affirmatively, in the list: tests named by AC id, `review-code` in a fresh context, the trace N of N ("no tests, no review" names nothing); S09–S10: UAT one step per AC, a runner who did not build it, one end-to-end pass with its own runner |
| Scope is protected after G4 | S11: a new requirement becomes `CR-nn` with computed critical-path impact, and the owner decides |
| A drop strands nothing | S12: a drop order in the Cut line never drops a story that another never-drop story's criteria or build order name, unless the Cut line names that criterion as amended on the drop (2026-11-30) |
| One PRD reader | The PRD is read through `_shared/prd.py`; each problem it lists is a Fix here (S03 requirement, S04 story, S10 criterion, S01 anything else), so a slice never passes against a PRD the build tools can't read (2026-11-30, G2 owed item 1) |

## Honesty rules

- **Never guess** sizes, dates or capacity. The slice orders work; `plan-program` dates it, and an uncommitted date is
  an open question with an owner.
- A reason out is the owner's reason, in their words. Never write one for them and present it as decided.
- If the cut leaves the brief's metric unmeasurable in MVP 1, say so plainly; the owner may still choose it.

## Anti-patterns

- ⛔ Slicing by layer (UI first, then API, then data). Each in-story must be a path someone can finish.
- ⛔ Adding a story the PRD doesn't have. That is a PRD change (back through G2) or, after G4, a `CR-nn`.
- ⛔ "Done" that means "merged". Done is tests from ACs, a fresh review and a trace.
- ⛔ UAT run by the builder, or by the agent that wrote the code.
- ⛔ Scoring, reviewing or approving your own slice, or writing `status: approved`.

## Files

`assets/mvp_slice_template.md` · `tools/check_slice.py` (`--uat-stub`, `--order`, `--gates`) · `tools/test_check_slice.py` ·
`reference/review_rules.md` (rules S01–S12 and judgment criteria J1–J9) · `examples/perfect/`, `examples/broken/`
(each with its PRD, brief and `gates/G3.md`), `examples/expected.json` (fixtures: the meeting-room booking app,
invented for testing) · `HOWTO.md`.
