---
doc_type: prd
app: rooms
version: 3
status: approved
owner: Facilities lead (demo role)
brief: docs/rooms/00-brief.md
sources:
  - docs/rooms/00-brief.md
---

# Room booking: product requirements

**What binds the build:** Requirements, "Who may do what", Rules and limits, User stories and Non-functional
requirements. The other sections explain them. If two places disagree, the document has a defect: stop and ask.

**How to cite it:** every requirement, story, criterion, table row and open question has an id. A test's name starts
with the criterion it proves and, when that criterion points at a table, the row: `AC-01.2 RF-02 slot in the past`.

## Summary

| | |
|---|---|
| **Problem** | Two teams book the same room. |

## Goals and measures

| Id | Kind | Measure | Target |
|---|---|---|---|
| M-01 | Success metric | Share of meetings that start in a free room | 95% |

**How each is computed**

- **M-01** counts every booked slot.

**Worked examples** (each row is a test)

| Id | Measure | Given | Expected |
|---|---|---|---|
| WE-01 | M-01 | Four slots, one double-booked | 75% |

## Users and jobs

| Role | Job to be done | How often |
|---|---|---|
| Team lead | Book a room | confirm — the facilities lead, by 2026-12-04 |

**Who may do what**

Each cell is one word. **own:** only on bookings this person made. **yes:** allowed. **no:** refused.

| Id | Action | Team lead | Coordinator |
|---|---|---|---|
| PM-01 | Book a slot | yes | no |
| PM-02 | Cancel a booking | own | yes |

- **Records are permanent.** A cancelled booking stays in the history (RF-01).

## Requirements

| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | A lead can book a free room for a time slot | Must | M-01 |
| REQ-02 | A booked slot cannot be taken by someone else | Must | M-01 |

## Rules and limits

Prefixes: **RF** request fields, **NL** numbers and limits.

**Request fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| RF-01 | Room | Required | "Pick a room" |
| RF-02 | Start | Now or later | "That time has passed" |
| RF-04 | End | After the start | "End is before the start" |

**Numbers and limits**

A criterion that uses one of these numbers cites its row.

| Id | Limit | Value | Where the number comes from |
|---|---|---|---|
| NL-01 | A booking shows for everyone | Within 2 seconds | Owner's number, 2026-11-28 (Q-02) |
| NL-02 | Longest booking | confirm — the facilities lead, by 2026-12-02 | To be set (Q-01) |

## User stories

| Story | Title | Role | Requirement | Priority |
|---|---|---|---|---|
| ST-01 | Book a free room | Team lead | REQ-01 | Must |
| ST-02 | Keep my booking | Team lead | REQ-02 | Must |

### ST-01 — Book a free room

**As a** team lead, **I want** to book a free room, **so that** my meeting has a place.

Requirement: REQ-01 · Must

Depends on: Q-01

Acceptance criteria:

- **AC-01.1** **Given** every field meets its rules (RF-01 to RF-04), **When** I book, **Then** the slot shows my persona within 2 seconds (NL-01).
- **AC-01.2** **Given** a field breaks a rule (RF-01 to RF-04), **When** I book, **Then** that field shows the rule's message and nothing is booked.
- **AC-01.3** **Given** the booking is longer than the limit (NL-02), **When** I book, **Then** it is refused.

### ST-02 — Keep my booking

**As a** team lead, **I want** my booking protected, **so that** nobody takes my room.

Requirement: REQ-02 · Must

Acceptance criteria:

- **AC-02.1** **Given** I hold a slot, **When** another lead books it, **Then** they see "Booked" and the request is refused (the same refusal as AC-01.2 gives for a past slot).
- **AC-02.2** **Given** my seat's cell in "Who may do what" (PM-01, PM-02) says "no", **When** I try, **Then** the request is refused.

## Non-functional requirements

- **Accessibility:** WCAG 2.2 level AA.
    - Every action works by keyboard.
- **Privacy:** no real personal data.
- **Security:** the server decides (Q-02). A booking longer than NL-02 is refused on the server.

## Non-goals

- **Desk booking.** Not now.
- **Recurring bookings.** Deferred.

## Open questions

A story that says "Depends on: Q-nn" can change with that answer. Until the answer comes, the story is built as
written.

| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-01 | How long may one booking be (NL-02)? | The facilities lead | 2026-12-02 |
| Q-02 | Is 2 seconds right once measured? | The builder | 2026-12-04, or sooner |

## Dependencies

- **The room list:** owed by facilities, needed 2026-12-01, for ST-01.

## Terms

| Term | Meaning |
|---|---|
| Slot | One room for one stretch of time |
