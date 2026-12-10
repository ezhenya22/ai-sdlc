# The AI-SDLC

**AI drafts, code checks, people decide.**

An AI-assisted software development lifecycle in six stages. AI agents run **skills** — packaged instructions that do
one job each. Every document and every line of code is drafted by one skill and checked by a different one, and a
person decides at every gate.

## Three principles

1. **A generator never grades its own work.** Each maker skill has a separate checker skill. The writer of a PRD is
   not the one who says it's ready; the writer of code is not the one who reviews it.
2. **Scripts measure and verify. People approve.** (Earlier records call this "the model extracts, code decides".) The
   model drafts and judges; scripts produce the evidence; the owner decides. Wherever a verdict can be computed — coverage,
   traceability, policy, a score — a script computes it. The model's job is to read, draft and judge what a script can't, and even then it must
   quote the evidence, which a script checks.
3. **Nothing is done on a "success" message.** Every output is read back and traced from requirement to code. Every run
   ends with a report that says what it did **not** do, so nobody assumes coverage that isn't there.

## Two readers for every document

Every lifecycle document is read twice: by the person who decides at its gate, and by the agent that runs the next
stage. It has to work for both.

- **For the person:** a one-screen summary, short sections, tables for rules, one-sentence stories. A document that
  passes every check and can't be skimmed is not ready.
- **For the agent:** everything it may be asked to build or test has an id it can cite: requirements, stories,
  criteria, the rows of a rules table, open questions. The document says which sections bind the build, each number
  lives in one place, and a story that rests on an open question says so. Until the answer comes the story is
  built as written; nobody fills a gap by guessing.
- **Markdown is the source.** People edit it and gates approve it. Anything a tool needs in another form is derived
  from it by a script, never written by hand.

## Six stages, five gates

| # | Stage | Maker skill | Checker | Gate (a person decides) | Output |
|---|---|---|---|---|---|
| 1 | Frame | `frame-problem` | `review-doc` | **G1** problem and metric agreed | `00-brief.md` |
| 2 | Define | `write-prd` | `review-doc` | **G2** PRD has no Fix findings | `01-prd.md` (requirements, stories, acceptance criteria) |
| 3 | Design + prototype | `log-decision`, `draw-wireframes`, `build-prototype` | `review-doc` | **G3** prototype walkthrough | ADRs, wireframes (one per story), clickable prototype |
| 4 | Plan MVP 1 | `slice-mvp`, `plan-program` | `review-doc`, `run-program` | **G4** scope and program plan locked | `03-mvp-slice.md`, `program/plan.yaml` |
| 5 | Build | `build-story` | `review-code` | each story merged | code + tests, one story at a time |
| 6 | Release | — | `release-gate` | **G5** go / no-go | UAT record, release report, trace matrix, `05-rollout.md` |
| ⇣ | Program rail (every stage) | `plan-program` | `run-program` | change requests after G4 | dashboard (exec · eng lead · owner), nudge digests |

**Fix and Check.** A checker grades every finding. A **Fix** means the gate should send the work back. A **Check** is
worth a second look before the gate. "G2 PRD has no Fix findings" means the review found nothing that sends the PRD back.

**The last row is not a stage.** The program rail is the planning and tracking that runs alongside all six stages: `plan-program` writes the program plan
and `run-program` checks it. See "The program rail" below.

**What a gate records.** The decider's own words, the review at the gate, the conditions carried forward, and **what the
owner decided or overturned** against the draft, each with the reason. If the owner accepted a draft unchanged, the
record says so in those words. A gate where the person only clicked "approve" is visible as exactly that.

**Learn loop.** Every checker finding and every correction a person makes is appended to `sdlc/corrections.jsonl`.
When a correction repeats, it becomes a rule in the skill that should have prevented it, with the date and the quote
that caused it. The corrections are the backlog for the skills.

**Exception path: a risk spike.** When an unknown is external, slow to resolve and not a product question (a domain, a
certificate, a hosting choice), it may be tested before Stage 1. It always gets its own decision record and a throwaway
folder, and nothing in the PRD may rely on it. See [ADR-000](../docs/travel/adr/ADR-000-risk-spike-before-framing.md).

## The program rail

**The lifecycle is a program; the app is its product.** A product team rarely ships alone: platform, cloud ops, security,
QA and the launch team all owe it something, often from other time zones. The rail makes that visible without meetings.

- **One source of record.** `program/plan.yaml`: workstreams with an owner role and a time zone, milestones with a
  committed date (or an open question with an owner — an uncommitted date is never drawn as a date), and dependencies
  worded "owed to <team>, needed <date>".
- **Computed, not authored.** `run-program` derives the critical path, slip (days a promise sits after its need) and a
  needs-attention list (overdue · no delivery promise · due in 14 days) from the plan plus the lifecycle's own records:
  gate files, `confirm — who, by when` items, `metrics/run_metrics.json` and, once Stage 5 has produced one, the trace.
  The burndown counts outcomes (stories accepted, gates passed), never ticket updates.
- **Three audiences, one dashboard.** Exec: on track, path to green, decisions needed. Eng lead: what is owed to whom
  and when, the next 14 days, what is blocked. Owner: gates, open confirms, change requests. One command rebuilds it
  from the files; the board updates silently, nobody is pinged with status. (Rebuilding on every push is a workflow
  this repo does not have yet; until it does, the page shows the date it was built.)
- **Nudges that people don't mute.** Items due in the next 2 working days and resolved dependencies go to the owner as
  one digest, at their local morning, changes only. Caps live in code, the kill switch lives in the sender, and
  nothing sends without the owner's go.
- **Scope protection.** After G4, a new requirement is a change request (`CR-nn`) with its critical-path impact computed;
  the product owner decides. Engineers are never asked to absorb it silently.
- **Infrastructure before code.** Stage 3 decisions carry a readiness checklist — CloudOps (hosting, region, cost caps,
  keep-alive), DevOps (CI, tests, preview deploys, freeze), SecOps (row-level security, secrets, abuse caps, threat
  model, dependency scan). `release-gate` verifies every line at G5.
- **UAT and rollout are part of release.** Each acceptance criterion becomes a UAT step, run by someone who did not build
  it, plus one end-to-end pass. `05-rollout.md` sets the pilot org, comms, training, the metric baseline and the go/no-go
  criteria for the next wave.

## How a skill is built

Every skill is a folder in `.claude/skills/<name>/`:

| File | Job |
|---|---|
| `SKILL.md` | The recipe the agent follows: when to run, the steps, what it enforces, honesty rules, anti-patterns, outputs |
| `HOWTO.md` | How to reuse it: data sources, how to point it at a new app, hard-coded values, files, copy steps |
| `assets/` | Templates the maker fills |
| `reference/` | Rubrics and depth loaded only when a step needs them |
| `tools/` | Deterministic scripts: the parts that must be exactly right |
| `examples/` | A `perfect` and a `broken` case per skill, used as its test fixtures |

## Ids and traceability

`REQ-nn` requirement → `ST-nn` story → `AC-nn.m` acceptance criterion → a test whose name cites the AC → a commit that
cites the story. `A-nn` assumption, `M-nn` metric, `ADR-nnn` decision. Full rules: [ids.md](ids.md).

## What gets measured

Per stage: time taken, Fix findings on the first draft vs the approved version, defects each checker caught vs
defects that escaped, how much the person edited each draft, acceptance-criteria coverage (N of M). Entries live in
`metrics/run_metrics.json`.
