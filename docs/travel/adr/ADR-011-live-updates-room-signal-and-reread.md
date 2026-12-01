---
doc_type: adr
app: travel
id: ADR-011
title: Live updates are a private "something changed in this room" signal, after which each window re-reads through its own seat
kind: decision
version: 1
status: approved
approved_on: 2026-11-30
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-000-risk-spike-before-framing.md
  - docs/travel/adr/ADR-007-rooms-and-seats.md
  - docs/travel/adr/ADR-009-architecture-and-infra-readiness.md
  - https://supabase.com/docs/guides/realtime/postgres-changes
  - https://supabase.com/docs/guides/realtime/authorization
  - https://supabase.com/docs/guides/realtime/broadcast
  - https://supabase.com/docs/guides/realtime/limits
---

# ADR-011 — Live updates are a private "something changed in this room" signal, after which each window re-reads through its own seat

## Context
A change must show on the other person's screen within 2 seconds, with no reload (NL-01; AC-02.1, AC-05.1, AC-09.2).
ADR-009 chose "Supabase Realtime on table changes, filtered by the same row-level security". That cannot work as
written. One browser holds one guest sign-in and up to 3 seats, one per window (ADR-007), so since ST-01 every read
names its window's seat in an `x-seat` request header and the read rules check it (`acting_seat()`). Realtime
authorizes a subscriber with the sign-in's token claims only: postgres_changes sets the role and the JWT claims before
it checks a change (supabase/realtime, `apply_rls.sql`), and a private Broadcast policy sees the topic, `auth.uid()`
and the claims, plus the WebSocket upgrade headers, which a browser cannot set. With the seat rules of ST-01,
postgres_changes would deliver nothing to any window. It fails closed, so nothing leaks, but the live updates would
quietly not happen. Research by a sub-agent on 2026-11-30, from the Supabase docs and source; nothing was measured live.

## Options
| Option | Leaks a row a seat may not read | Within 2 seconds (NL-01) | Where "who may read" lives | Moving parts | Door |
|---|---|---|---|---|---|
| A. A trigger sends a private Broadcast `room:<room id>` with no trip data (`{kind, at}`); its policy lets a sign-in join only a room where it holds a seat; each window then re-reads through its own seat | No: the only read path stays the seat-checked one | One push (0.1 to 0.9 s measured in ADR-000) plus one read; measured by the ST-02 tests | One place: the read rules | A trigger, a policy, a re-read on signal | Two-way |
| B. A trigger works out which seats may read a change and pushes the row to per-seat topics | Only if the trigger's choice drifts from the read rules | One push | Two places: the read rules and the trigger | A trigger with fan-out logic, a policy, a merge in the client | Two-way, harder to undo |
| C. One sign-in per window, so the sign-in is the seat; Realtime on table changes as documented | No | One push | One place | A rewrite of ADR-007, the seat binding and the client | One-way: loses "Continue as" across windows and the installed app (AC-18.2, AC-18.5), and each window counts against the 30-per-hour limit (NL-10) |

## Decision
**Chosen: A.** A private room signal with no trip data, then a re-read through the window's seat. It is the only option
that keeps "who may read" in one place, the read rules every other read already passes through. The owner chose it on
2026-11-30 ("A: room signal + re-read").

## Door and cost to reverse
- Door: two-way
- Cost to reverse: about 1 hour — drop the trigger and the policy, and move the live update to another channel; the
  read rules and the screens stay. Claude's estimate; basis: ST-10's build time of 26 agent minutes for a change of
  similar size.

## Consequences
- Easier: no row ever travels outside the seat-checked read. The org leader's window learns only that something changed
  in its room, then reads what its seat may read: no trip.
- Easier: a test that attacks it is short. A sign-in with no seat in the room is refused the channel, every message
  carries only `kind` and `at`, and the org leader's re-read returns no trip.
- Harder: each change costs every open window of the room one read. The Free plan allows 200 connections and 100
  messages a second (supabase.com/docs/guides/realtime/limits); a room has at most 24 seats (NL-17).
- Harder: whether one push plus one read stays within 2 seconds is measured by the ST-02 tests, not assumed.
- Harder: a channel's access is checked when it is joined and kept for the connection; a guest who loses a seat keeps
  receiving room signals until the connection ends. The signals carry no data, so the re-read returns nothing new.
- Changes ADR-009: its "Live updates" line ("Supabase Realtime on table changes, filtered by the same row-level
  security") is replaced by this record; ADR-009 carries a dated note that points here.
- Revisit when: a measured live update takes more than 2 seconds, or company sign-in replaces guests (A-02), which
  makes the sign-in the seat.

## Requirements served
- REQ-05 — a change to a trip reaches every open window of the room within NL-01, and each window shows only what its seat may read.
- REQ-17 — the seat rule stays on the server, in the read rules, for live updates too.
