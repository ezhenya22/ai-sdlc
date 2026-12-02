---
doc_type: adr
app: travel
id: ADR-010
title: Run database tests and CI against a second Supabase project used only for tests
kind: decision
version: 1
status: approved
approved_on: 2026-11-30
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-002-backend-supabase.md
  - docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md
  - docs/travel/adr/ADR-009-architecture-and-infra-readiness.md
  - https://supabase.com/pricing
  - https://supabase.com/docs/guides/auth/rate-limits
---

# ADR-010 — Run database tests and CI against a second Supabase project used only for tests

## Context
Every write is a database function and every server rule is attacked by a test (ADR-009), so most Stage 5 tests need
a real Postgres with Supabase's sign-in and row-level security. This Mac has no Docker and no Supabase CLI, and the
one project (`ai-sdlc`, us-east-2) is the one the panel joins. ADR-009 sets the guest limit at "30 per hour per network
address" (Q-12, NL-10), and every test makes its own guests, so tests in that project would use up the panel's limit.
The Free plan allows 2 active projects (supabase.com/pricing); on 2026-11-30 the account had 1.

## Options
| Option | Runs on the owner's Mac | Runs in CI | Guest limit (NL-10) | Live room data untouched | Cost |
|---|---|---|---|---|---|
| A. A local Supabase stack (`supabase start`) in CI | No: needs Docker, which this Mac does not have, so build-story can't run database tests or take screenshots locally | Yes: GitHub's Linux runners have Docker; start-up time per run is `confirm — Eugene Tarasov, by 2026-12-01` (not measured) | Not shared | Yes | $0 |
| B. A second cloud project `ai-sdlc-test` in us-east-2, used only by tests and CI | Yes | Yes | Raised in the test project only | Yes | $0 (the second free project); it pauses after a week idle, and CI runs on every push |
| C. A `test` schema in the one project | Yes | Yes | Shared: tests use up the panel's limit | Tables only: sign-in users, realtime and secrets are project-wide | $0 |

## Decision
**Chosen: B.** A second free project for tests and CI, because it is the only option that runs on this Mac and in CI
without sharing the panel's guest limit, and its row-level security and sign-in are the same as the live project's.

## Door and cost to reverse
- Door: two-way
- Cost to reverse: about 15 minutes — change one address and three GitHub secrets and rerun CI, plus the owner's
  check. Claude's estimate; basis: the size of the change, no measured run yet.

## Consequences
- Easier: tests never touch the live project; migrations reach it only at the deploy step (2026-12-02), on the owner's word.
- Easier: CI holds only test-project secrets (`SUPABASE_TEST_URL`, `SUPABASE_TEST_PUBLISHABLE_KEY`,
  `SUPABASE_TEST_DB_URL`); the account-wide access token and the model key stay out of GitHub, and CI tests the Edge
  Function with a stub model.
- Harder: the same migrations must be applied to two projects, so the deploy step checks that both have the same
  list of applied migration files.
- Harder: the owner created the project in the dashboard (the access token in `.env` could not create projects,
  Supabase answered 403), so its settings are read back and recorded, not created by a script.
- Harder: tests can't run offline, as ADR-005 already says.
- Revisit when: Docker is installed on the owner's Mac, the account needs its second free project for something else,
  or a full CI run takes longer than a story's build.

## Read back after approval (owner, 2026-12-02)
- Guest limit ("Rate limit for anonymous users", per hour per network address), read by the owner in the dashboard:
  **TEST `ai-sdlc-test` = 2000**, **LIVE `ai-sdlc` = 30**, the NL-10 value, left unchanged. LIVE matches the value the Management API read back on 2026-11-29
  (`docs/travel/infra/supabase-settings.json`).
- The guest limit was not what slowed tests down. On 2026-12-02, 120 guest sign-ups sent straight to TEST were all
  answered in under 1 s. What slowed them down was the test project's size: tests never delete what they create, and by
  2026-12-02 it held 23,594 guests, 44,785 trips and 3,943 rooms. With that size, a 2-second live-update check (NL-01)
  missed once in each of two full runs. The owner chose a cleanup: every room and every guest left without a seat was
  deleted on TEST only. The next full run passed 244 of 244, with NL-01 at 519 to 902 ms (it had been up to 1,768 ms).
- New consequence (harder): the test project must be emptied regularly, or NL-01 drifts toward its limit again.
  `scripts/clean-test.ts` (`npm run clean:test`) does it at the end of every CI run: rooms opened more than 2 hours ago,
  and guests older than that who hold no seat. It refuses a connection string that names the live project.

## Requirements served
- REQ-10 — the panel's guest limit (NL-10) is never used up by tests.
- REQ-17 — the attack tests run against a project with the same row-level security and sign-in as the live one.
