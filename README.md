# AI-SDLC

**AI drafts, code checks, people decide.**

A software development lifecycle with six stages, five human gates and twelve skills. It took one small app from a
policy sentence to a live release: a business-travel request app, built on Walmart's public travel guidelines, on demo
data.

| See it | Where |
|---|---|
| The site: lifecycle, skills, documents, decisions | https://eugenetarasov.com/ai-sdlc/ |
| The live app | https://eugenetarasov.com/ai-sdlc/app/ |
| The walkthrough deck | https://eugenetarasov.com/ai-sdlc/site/present/ |
| The program dashboard | https://eugenetarasov.com/ai-sdlc/program/dashboard/ |

## Three rules

1. **A maker never grades its own work.** Every maker skill has a separate checker, run in a fresh context.
2. **The model writes, code counts.** Scores, policy checks, coverage and the trace are computed by scripts.
3. **Nothing is done until it is read back.** Every run ends with a report that says what it did not do.

## The run, measured

61 logged runs, 25 hours of agent time, 301 defects caught by checkers before a person had to
(`metrics/run_metrics.json`). 12 of 12 stories traced: every acceptance criterion has a passing test.

## What is where

| Folder | What is in it |
|---|---|
| `sdlc/` | The lifecycle, the ids, the kickoff prompt of every stage, the corrections log |
| `.claude/skills/` | The twelve skills: recipe, tools, a perfect and a broken example each |
| `docs/travel/` | Brief, PRD, wireframes, prototype, decisions, gate records, reviews, release evidence |
| `program/` | The plan and the dashboard computed from it |
| `policy/` | Travel-policy rules as data, each with its public source |
| `app/`, `supabase/` | MVP 1: a static web app and a database that enforces every rule |
| `site/`, `scripts/build-site.ts` | The site, generated from the files above |

Independent work, not affiliated with Walmart.
