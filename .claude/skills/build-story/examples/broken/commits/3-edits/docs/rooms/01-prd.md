---
doc_type: prd
app: rooms
version: 2
status: approved
owner: Dana Example (facilities lead)
brief: docs/rooms/00-brief.md
sources:
  - docs/rooms/00-brief.md
---

# Room booking: product requirements

## Summary
Room collisions cost meetings their first minutes about four times a week. This release lets team leads see the
rooms and book a free one without anyone silently overwriting them. Demo data only: an invented app for testing.

## Users and jobs
| Role | Job to be done | How often |
|---|---|---|
| Team lead | Book a room for a meeting | Several times a week |

## Requirements
| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | A lead sees every room and whether it is free now | Must | M-01 |
| REQ-02 | A lead can book a free room, and a held slot cannot be taken | Must | M-01 |

## Rules and limits

The stories point at these tables by row id. Each row is a test case. Prefix: **BF** booking fields.

**Booking fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| BF-01 | Room | Required | "Pick a room" |
| BF-02 | Slot | Starts within the next year | "That time has passed" |
| BF-03 | Slot | Not held by another lead | "Booked by" and the holder's demo name |

## User stories

### ST-01 — See the rooms
As a team lead, I want to see every room and whether it is free now, so that I pick one quickly.
Requirement: REQ-01
Acceptance criteria:
- **AC-01.1** Given there are 3 rooms, When I open the app, Then I see all 3 with "Free" or "Held".

### ST-02 — Book a free room
As a team lead, I want to book a free room for a slot, so that my meeting has a place.
Requirement: REQ-02
Acceptance criteria:
- **AC-02.1** Given room 4A is free from 10:00 to 11:00, When I book it with every field valid (BF-01 to BF-03), Then
  the slot shows my demo name.
- **AC-02.2** Given I break one booking field (BF-01 to BF-03), When I book, Then that field shows its row's message
  and nothing is booked.

## Non-functional requirements
- **Security:** every write goes through one database function per action; tables accept no direct write.
- **Privacy:** demo names only.

## Non-goals
- Recurring bookings.

## Open questions
| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-01 | How long may one booking be? | Dana Example | 2026-12-04 |

## Dependencies
- None: the room list is seeded demo data.
