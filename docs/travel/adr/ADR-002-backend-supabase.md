---
doc_type: adr
app: travel
id: ADR-002
title: Keep trips, seats and their rules in Supabase (Postgres with row-level security, Realtime, anonymous sign-in)
kind: tool-choice
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-000-risk-spike-before-framing.md
  - spike/schema.sql
  - https://supabase.com/pricing
  - https://supabase.com/docs/guides/realtime/quotas
  - https://supabase.com/docs/guides/auth/rate-limits
  - https://supabase.com/docs/guides/auth/auth-anonymous
---

# ADR-002 — Keep trips, seats and their rules in Supabase (Postgres with row-level security, Realtime, anonymous sign-in)

## Context
The PRD puts every rule on the server: "Every read and write is checked on the server against the room and the seat"
(Non-functional requirements, Security), records are permanent (REQ-03, REQ-17), a change shows on the other screen
within 2 seconds (NL-01), guests join with no account (REQ-10), and the model cap is checked on the server before
every call (REQ-11). The org leader sees M-01, M-02 and M-03 but may not read a single trip (PM-01, PM-12), so the
report must be computed where the rows are. The risk spike (ADR-000) already ran on Supabase: realtime 5 of 5 in 0.1
to 0.8 seconds, and reads and writes without a sign-in, or as another user, refused.

## Options
| Option | Seat rules on the server (REQ-17) | Live within 2 seconds (NL-01) | Guests with no account (REQ-10) | Report over rows a seat may not read (REQ-09) | Model cap and key on the server (REQ-11) | Measured here | Cost for MVP 1 |
|---|---|---|---|---|---|---|---|
| A. Supabase: Postgres with row-level security, Realtime, anonymous sign-in, one Edge Function | In the database: a policy on every table, tested by attack in the spike | Yes: 0.1 to 0.9 seconds measured (ADR-000) | Built in, rate-limited per network address | A SQL function that returns totals only | One Edge Function holds the key (stored as a project secret on 2026-11-23) and counts calls in a table | Yes, the spike | Free plan |
| B. Firebase: Firestore with security rules, anonymous auth, listeners (the common default for realtime with guests) | Security rules per document | Yes, by design; not measured here | Built in | Server code outside the database (Cloud Functions), since rules are per document | Cloud Functions, as for the report | No | Free tier for the data; not priced here for functions |
| C. Our own server: a small Node service with Postgres and WebSockets on a hosting provider | Whatever we write | Whatever we build; not measured | We build sign-in and its rate limit | A SQL query in our own code | Our own endpoint and secret store | No | A hosting bill, not priced here |

## Decision
**Chosen: A.** Supabase, because it is the only option already measured against NL-01 and attacked for REQ-17, and
row-level security puts the seat rule in the one place every request passes through.

## Door and cost to reverse
- Door: one-way from the first Stage 5 story. Until then nothing but the spike uses it. From then on every server
  rule (the policies, the cap function, the report function) is written in Supabase's terms: `auth.uid()`, its client
  calls for realtime and sign-in, and its Edge Function runtime.
- Cost to reverse: about 4 hours after MVP 1 — about 2 hours of agent time to rewrite sign-in, seats, the trip tables'
  rules, realtime and the cap function for the new back end, then about 2 hours to rerun the tests and for the owner
  to review. No data moves: rooms hold demo data and are deleted after 30 days (NL-09). Before Stage 5: about 15
  minutes. Claude's estimate; basis: skill build times of 16 to 25 minutes each on 2026-11-28, used as a proxy until
  story build times are measured in Stage 5.

## Consequences
- Easier: REQ-17 is enforced in the database, so a request sent straight to the server (AC-20.4, AC-12.4) meets the
  same rule as the app's screens, and the tests attack it directly.
- Easier: M-01's median and the guardrail percentages are one SQL function that returns totals, never rows (AC-09.4).
- Harder: the rules live in SQL as well as in the app, so the reviewer of a story reads the policies, not only the
  TypeScript.
- Harder: anonymous users stay in the database until removed ("Automatic cleanup of anonymous users is currently not
  available", Supabase docs), so closing a room must also delete its guests.
- Harder: the Free plan pauses a project "after 1 week of inactivity"; the daily keep-alive job covers it until the
  walkthrough.
- Revisit when: a pilot uses company sign-in (A-02), more than 200 connections must be live at once (the Free plan's
  limit), or the data must live in a cloud the company has approved.

## Requirements served
- REQ-03 — the decision record is a row no seat may update or delete (a policy plus a trigger).
- REQ-05 — Realtime pushes a trip's new status and history to the other screen.
- REQ-09 — the org report is computed in a SQL function over rows the org leader may not read.
- REQ-10 — anonymous sign-in gives a guest an identity with no account.
- REQ-11 — the Edge Function checks and counts the cap on the server before any model call, and holds the key.
- REQ-17 — every table has a row-level security policy keyed on the room and the seat.

## Why this tool
| Question | Answer |
|---|---|
| Job | Hold every trip, seat and history entry; decide on the server what each seat may read or write; push changes to the other screens; give each guest an identity with no account; run the one function that checks the model cap and holds the model key |
| Needs | Row-level rules testable by attack · a change on another screen within 2 seconds · sign-in with no account, rate-limited · SQL for a median over decisions · a server function that keeps a secret · a free plan for a demo |
| Runner-up | B, Firebase: it does realtime and guest sign-in as well, but a report over rows a seat may not read needs server code outside the database, and nothing of it was measured in the spike |
| Lock-in and exit | Locked in: `auth.uid()` in the policies, the client calls for sign-in and realtime, the Edge Function runtime. Exit: the data is standard Postgres (`pg_dump`), the policies are SQL; sign-in, realtime and the function are rewritten (about 4 hours, above) |
| Cost | Free plan: 500 MB database, 5 GB egress, 50,000 monthly active users, 2 active projects (supabase.com/pricing); 200 concurrent realtime connections and 100 messages per second (supabase.com/docs/guides/realtime/quotas); paused after 1 week of inactivity (supabase.com/pricing) |
