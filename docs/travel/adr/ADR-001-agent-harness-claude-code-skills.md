---
doc_type: adr
app: travel
id: ADR-001
title: Run the lifecycle in Claude Code, with each skill as files in this repo
kind: tool-choice
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - sdlc/LIFECYCLE.md
  - .claude/skills/review-doc/SKILL.md
  - assignment.local.md
---

# ADR-001 — Run the lifecycle in Claude Code, with each skill as files in this repo

## Context
The assignment defines a skill as "a reusable, packaged set of instructions that an AI agent executes to perform a
specific task", and the panel grades "the skills that power each stage". The lifecycle's thesis needs three things
from whatever runs the skills: a maker never grades its own work (a fresh-context reviewer), the model extracts and
code decides (checker scripts run in the same loop), and every run leaves a record (run reports, session logs that
become excerpts). By 2026-11-29 nine of the twelve skills exist under `.claude/skills/`, each with a `SKILL.md`, a
`HOWTO.md`, tools and fixtures, and their self-tests ran 481 of 481 checks on 2026-11-29 (run report
`docs/travel/run-reports/2026-11-29-skill-fixes.md`; each skill's `tools/test_*.py`, run with `python3 -I`). The cost
to reverse below counts all twelve, as they will be by the time it could happen.

## Options
| Option | A skill is a versioned package | Checker scripts in the same loop | A fresh-context reviewer | Session logs for excerpts | Work to set up |
|---|---|---|---|---|---|
| A. Claude Code, skills as folders in the repo (`SKILL.md` + tools + tests) | Yes: a folder in git, reviewed like code | Yes: it runs `python3` and reads the result | Yes: a separate agent with no access to the maker's chat | Yes: each session is a JSONL file | None beyond what exists |
| B. A custom agent on the Claude Agent SDK, with its own orchestrator | Yes, in whatever shape the orchestrator reads | Yes, through tools the orchestrator defines | Yes, if the orchestrator spawns one | Only what the orchestrator logs | About 1 hour, then kept up for good: one agent build (about 25 minutes, like one skill on 2026-11-28), one fresh review, the owner's reading; after that it is one more piece of code to test and keep working |
| C. An IDE coding agent that reads rules files from the repo (the common default on coding teams) | Partly: a rules file holds instructions, the tools sit beside it | Yes: it runs terminal commands | Not verified here: needs a second run or tool | Not verified here | About 1 hour to port the instructions; the scripts stay as they are |

## Decision
**Chosen: A.** Claude Code runs every stage, and each skill is a folder in this repo; it is the only option that
already does all four jobs with no new code, and the assignment grades the skills, not an orchestrator.

## Door and cost to reverse
- Door: two-way. The checkers are plain Python and the instructions are Markdown; only the `SKILL.md` header and the
  way a skill is invoked are specific to Claude Code.
- Cost to reverse: about 2 hours — an agent rewrites the twelve `SKILL.md` files into another agent's format (about
  an hour of agent time), the 481 checks rerun in minutes, and the owner reads the diff (about an hour). The tools,
  fixtures and checks move as they are. Claude's estimate, from this project's build times (six skills built in 16 to
  25 minutes each on 2026-11-28).

## Consequences
- Easier: a skill is reviewed, versioned and diffed like code, and the panel can open any skill as files.
- Easier: checker, reviewer and run report happen in one session, so "a generator never grades its own work" is
  shown, not described.
- Harder: a person must be at the terminal. Nothing in this lifecycle runs on a schedule without a person, except the
  keep-alive job.
- Harder: the session logs hold everything said, so they go through scrubbing and a person's reading before any excerpt
  is committed (CLAUDE.md, Session logs).
- Revisit when: the lifecycle has to run for a team without a person at the terminal (in CI or on a schedule); then
  option B, the Agent SDK, is reopened.

## Requirements served
- Lifecycle: it is the harness that runs every stage's maker, checker and gate record; it serves the process, not a
  requirement of the app.

## Why this tool
| Question | Answer |
|---|---|
| Job | Run each stage with the owner: interview in short batches, draft the artifact from the skill's template, run the skill's checker script, hand the judging to a fresh-context reviewer, merge its quotes, write the run report |
| Needs | Reads a skill from a folder in the repo · runs `python3` and reads exit codes · spawns a reviewer that cannot see the maker's chat · writes files only where told · keeps a full session log |
| Runner-up | B, the Agent SDK: building it is cheap (about an hour), but it duplicates what Claude Code already does and adds one more component that needs its own checker and upkeep, which the assignment does not grade |
| Lock-in and exit | The `SKILL.md` header and invocation are Claude Code's. Exit: keep the tools and tests, rewrite the twelve instruction files for the new agent (about 2 hours, above) |
| Cost | No added cost for this project: it runs under the owner's existing Claude subscription (owner's statement). Model use by the app is a separate cost, in ADR-003 |
