---
doc_type: adr
app: travel
id: ADR-009
title: A static app reads through row-level security and writes only through one database function per action; one Edge Function calls the model
kind: architecture
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/infra/supabase-settings.json
  - docs/travel/infra/threat-model.md
  - https://supabase.com/docs/guides/auth/rate-limits
  - https://supabase.com/docs/guides/realtime/quotas
---

# ADR-009 — A static app reads through row-level security and writes only through one database function per action; one Edge Function calls the model

## Context
The tool choices are made: Supabase (ADR-002), Claude Haiku 5.5 (ADR-003), GitHub Pages (ADR-004), the test stack
(ADR-005), rules as sourced data (ADR-006), rooms and seats (ADR-007) and joining by link (ADR-008). What is left is
how the pieces talk. The PRD's hardest lines for that: "Every read and write is checked on the server against the room
and the seat"; a second decision on a decided trip is refused and "the first decision stands" (AC-03.4); a decision
from a stale screen is refused (AC-03.7); "the same request sent twice ... makes one record and one history entry"
(Reliability); a change shows on the other screen within 2 seconds (NL-01). This record also answers Q-12 (the
new-guest limit) and Q-18 (the free-text limit) in its security lines.

## Options
| Option | Seat and status checked on the server for every action (REQ-17, CC rows) | Races: first decision stands, stale screen refused (AC-03.4, AC-03.7) | A retry makes one record (Reliability) | Live within 2 seconds (NL-01) |
|---|---|---|---|---|
| A. Reads through row-level security; every write is one database function per action that checks the seat against "Who may do what" and the trip's status against "What a change or a cancel does", in one transaction, with a request key; tables accept no direct writes; one Edge Function only for the model | Yes: one function per action, one place per rule | Yes: the function locks the trip row and compares the version the screen saw | Yes: a unique request key per action | Yes: Realtime sends the table change to every seat allowed to read it |
| B. The app writes tables directly, guarded by row-level security policies only | Seat yes; status rules are hard to state as row policies | No: two managers' writes can both pass a policy check | Only with extra constraints on every table | Yes |
| C. Every write goes through Edge Functions with the service key; rules in TypeScript | Yes, in code | Yes, if each function locks rows | Yes, with a request key | At risk: a function's cold start sits in front of every write, and the service key bypasses row-level security |

## Decision
**Chosen: A.** Writes go only through one database function per action, and reads through row-level security, because
only a function inside the transaction can check the seat, the status and the version the screen saw at once, and
it keeps every rule in the one place every request passes through.

### The system on one page
| Part | What it is | What it may do |
|---|---|---|
| App | React + TypeScript + Vite, installable web app, on GitHub Pages (ADR-004) | Read through row-level security; call the action functions; call the model function; never holds a secret |
| Sign-in | Supabase anonymous sign-in, one per browser (ADR-007) | Gives each guest an id; 30 new guests per hour per network address |
| Data | Postgres: rooms, seats, trips, submissions (with their flags), history, rule log, comments, model-call counts, policy rules | No direct insert, update or delete for any guest; history, decisions, rule log and comments are never updated or deleted (PM-15) |
| Action functions | `submit_trip`, `decide_trip`, `change_trip`, `cancel_trip`, `record_booking`, `set_org_rule`, `comment_notice`, `join_room`, `org_report`… | Check seat (PM) and status (CC) and the screen's version; compute flags (ADR-006); write once per request key |
| Live updates | Supabase Realtime on table changes, filtered by the same row-level security | Pushes a change to every seat allowed to read it |
| Model function | One Edge Function, `extract` (ADR-003) | Checks and counts the caps, then calls Claude Haiku 5.5 with the key it holds; returns fields only |
| Room close job | A daily database job | Deletes rooms 30 days old (NL-09) with their trips, seats and anonymous guests |

### Q-12: the limit of 30 new guests per hour
- **Counted per network address, not for the whole app.** Supabase limits anonymous sign-ins per IP address ("Limited
  by: IP Address", 30 per hour by default, with "a burst capacity equal to the configured limit"); the project's
  setting reads 30 (`supabase-settings.json`, read 2026-11-29). There is no whole-app limit on sign-ins; the whole-app
  bounds are the model total (NL-03), 24 seats a room (ADR-007) and deletion after 30 days (NL-09).
- **Enough for a panel that joins at once: yes.** Each panelist joins from their own network, so each address sees one
  or two sign-ins. In the worst case, every panelist behind one office address on a phone and a laptop, a panel of up
  to 15 makes 30 sign-ins, the burst limit; a panel of 8 makes 16
  (panel size: confirm — Eugene Tarasov, by 2026-12-04; PRD Q-20). One browser counts once, however many windows it opens (ADR-007).
- What changes in the PRD: NL-10 says "per network address" and cites this record. AC-10.6's message stays.

### Q-18: the longest free-text entry (NL-16)
- **500 characters** for each free-text field NL-16 lists, counted as Unicode characters the same way in the app
  (`[...text].length`) and in the database (`char_length`), so an emoji counts once in both.
- The field says nothing until the limit is passed; then it shows **"Use 500 characters or fewer"**, the same words
  the server returns when a longer entry is sent straight to it, and nothing is saved.
- Why 500: it matches the trip sentence limit (NL-04), it is ample for a reason or a booking reference, and it bounds
  what one guest can store per entry.
- What changes in the PRD: NL-16 reads "500 characters" and cites this record; the message and when it shows go into
  PRD v6 as a criterion (G2 condition C5, item 3, asks for the value, the unit and the message) and pass gate G2
  there. This record decides how the limit is enforced, not that it exists.

## Door and cost to reverse
- Door: one-way from the first Stage 5 story. Every story writes through these functions and every server test attacks
  them; the data model is shaped by them.
- Cost to reverse: about 4 hours after MVP 1 — about 3 hours of agent time to move the rules into another write path
  and rerun the attack tests, and about 1 hour of the owner's review. Before Stage 5: about 15 minutes. Claude's
  estimate; basis: skill build times of 16 to 25 minutes each on 2026-11-28, used as a proxy until story build times are
  measured.

## Consequences
- Easier: each rule of "Who may do what" and "What a change or a cancel does" lives in one function, so its test is one
  attack on one function.
- Easier: the races in AC-03.4 and AC-03.7 are settled by a row lock and a version number, not by timing.
- Harder: business rules are written in SQL; the reviewer of each story reads SQL as well as TypeScript.
- Harder: every action needs its own function and its own attack test, about ten functions for MVP 1.
- Harder: preview deploys don't exist on Pages, so the release freeze carries more weight on walkthrough day.
- Revisit when: an action needs work outside the database (an email, an agency call), or the database's CPU on the
  Free plan becomes the bottleneck.

## Requirements served
- REQ-03 — decisions are written once by `decide_trip`, and never updated or deleted.
- REQ-05 — Realtime delivers each change to the seats allowed to read it.
- REQ-10 — `join_room` hands out seats within the room's limits; the sign-in limit is set per network address.
- REQ-11 — the model function checks the caps on the server before every call.
- REQ-17 — no table accepts a direct write, and every action function checks the seat and the status.

## Infra readiness
| Area | Item | Plan | Status | Evidence | Owner | By |
|---|---|---|---|---|---|---|
| CloudOps | hosting | A GitHub Actions workflow builds the app and the generated site and publishes both to Pages at `eugenetarasov.com/ai-sdlc` (the domain and HTTPS were proven in the spike); first LIVE deploy 2026-12-03, read back | done | docs/travel/infra/deploy-2026-12-03.md | Eugene Tarasov | 2026-12-03 |
| CloudOps | region | Supabase project in us-east-2 (East US, Ohio), read back from the Management API | done | docs/travel/infra/supabase-settings.json | Eugene Tarasov | 2026-11-29 |
| CloudOps | cost-caps | Supabase stays on the Free plan, which has no bill that can grow; the Claude Console organization spend limit is $20 a month (the Default workspace has no own limit, so $20 applies), read back by the owner 2026-12-03 | done | docs/travel/infra/cost-caps.md | Eugene Tarasov | 2026-12-03 |
| CloudOps | keep-alive | A daily scheduled workflow writes one heartbeat row so the Free project does not pause after a week | done | .github/workflows/keepalive.yml | Eugene Tarasov | 2026-11-23 |
| DevOps | ci | On every push: type check, `vitest run`, `npx playwright test` with the axe scan, `scripts/check-sources.ts`, `scripts/trace.ts` (in `app.yml`), the skills' self-tests (in `skills.yml`) | done | .github/workflows/app.yml | Eugene Tarasov | 2026-11-30 |
| DevOps | tests | One test per criterion and table row, named by its id; Playwright at 360 CSS pixels and laptop size, in real time; the trace reports N of N | done | app/playwright.config.ts | Eugene Tarasov | 2026-11-30 |
| DevOps | preview-deploys | GitHub Pages publishes one site per repository and offers no preview address per change, so each change is checked by the CI run and a local preview build before it is merged (ADR-004) | n/a | — | Eugene Tarasov | — |
| DevOps | release-freeze | No merge to main from 24 hours before the walkthrough except a fix the owner approves in writing; the deploy workflow skips a push in the freeze unless its message carries `freeze-exception:` and a reason; wired and live, freeze_from set once the walkthrough time is known (DEP-13) | done | docs/travel/infra/release-freeze.md | Eugene Tarasov | 2026-12-03 |
| SecOps | row-level-security | Every "no" cell of "Who may do what" (PM-01 to PM-20) sent straight to the server is refused and returns no data; a seat the sign-in does not hold is refused (AC-20.4) | done | app/tests/security/st20-seats.test.ts | Eugene Tarasov | 2026-12-01 |
| SecOps | secrets | The model key only in the Supabase project's secrets (stored 2026-11-23); `.env` gitignored; the shared scanner `.claude/skills/_shared/secret_scan.py` fails CI when the repo or the built app holds a key pattern | done | .github/workflows/app.yml | Eugene Tarasov | 2026-12-02 |
| SecOps | abuse-caps | New guests: 30 per hour per network address (Q-12, above), read back from the live project (AC-10.6); model: 10 per guest and 200 a day counted before the call, retries off (ADR-003), returns with ST-12 (MVP 1 makes no model calls); free text: 500 characters refused on the server (Q-18, above); 24 seats a room; tested by requests sent straight to the server, at the room's maximum | done | app/tests/security/caps.test.ts | Eugene Tarasov | 2026-12-02 |
| SecOps | threat-model | Eleven threats, each with what answers it and the test that proves it | done | docs/travel/infra/threat-model.md | Eugene Tarasov | 2026-11-29 |
| SecOps | dependency-scan | Dependabot alerts on the repo and `npm audit --audit-level=high` in CI; a high finding fails the CI run, and a story merges only on a green run | done | .github/dependabot.yml | Eugene Tarasov | 2026-12-02 |

Date change after approval (owner's decision, 2026-11-30, gate G4 answer P1): `ci` and `tests` moved from 2026-12-01 to
2026-11-30, so CI exists before the first story (ST-11) merges. The decision itself is unchanged.

Secrets and dependency-scan after approval (owner's decision, 2026-12-02: "decide what's right"): the `secrets` line
uses the scanner review-code and release-gate already use (`.claude/skills/_shared/secret_scan.py`, one pattern list)
instead of a second one in `scripts/check-secrets.ts`; app.yml runs it on the repository before `npm ci` and on
`dist` after the build. "Blocks the merge" means: the CI run fails, and a story is merged (locally, fast-forward,
after review-code) only on a green run. GitHub branch protection is not used: one owner merges locally, and an
admin can bypass it, so it would add a setting without adding a check. Door: two-way; cost to reverse: one repository
setting. Both lines were due 2026-12-01 and landed 2026-12-02 (DEP-03).

Row-level-security and abuse-caps after approval (2026-12-02, Stage 6): ST-20 built the attack tests as
`app/tests/security/st20-seats.test.ts` (merged 2026-12-01, DEP-04), so the evidence names that file instead of the
planned `rls-attack.test.ts`. `app/tests/security/caps.test.ts` runs the caps at a full room: 23 guests, each its own
sign-in, take seats at once; the 25th and a second seat are refused; 12 travelers submit at once with one 501-character
reason refused. The model caps in the same line are not tested in MVP 1: ST-12 moved to Release 2 with the first story
that calls the model (owner's decision, 2026-11-29). Door: two-way.


Evidence path and status after approval (owner's decision, 2026-11-30, "ci_file: OK"): the app's CI lives in
`.github/workflows/app.yml`, not `ci.yml`, beside the skills' own `skills.yml`; the decision is unchanged. `ci` and
`tests` read done on 2026-11-30: both workflows green on GitHub for the scaffolding (DEP-02) and for ST-11.
Live updates after approval (owner's decision, 2026-11-30, "A: room signal + re-read"): the "Live updates" line of the
Architecture table above ("Supabase Realtime on table changes, filtered by the same row-level security") cannot work
with one sign-in holding several seats (ADR-007), because Realtime sees the sign-in, not the window's seat. It is
replaced by ADR-011: a private room signal with no trip data, then a re-read through the window's seat. The rest of
this record is unchanged.
