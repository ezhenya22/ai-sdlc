---
doc_type: prd
app: room-booking
version: 1
status: draft
owner: Dana Example
brief: broken/00-brief.md
sources:
  - broken/00-brief.md
---

# Room booking: product requirements (broken on purpose)

## Summary
A room booking app.

## Users and jobs
| Role | Job to be done | How often |
|---|---|---|
| Team lead | Book rooms | Often |

## Requirements
| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | Book a room using a dropdown | High | M-01 |
| REQ-02 | Prevent overwrites | Must | M-01 |
| REQ-03 | Facilities day view | Should | |

## Rules and limits

**Booking fields**

| Id | Field | Rule | Message |
|---|---|---|---|
| BF-01 | Room | Required | "Pick a room" |
| BF-02 | Slot | Not in the past | "That time has passed" |

**Numbers and limits**

| Id | Limit | Value | Where the number comes from |
|---|---|---|---|
| NL-01 | A booking shows for everyone | Within 2 seconds | The owner |

## User stories

### ST-01 — Book a room
As a team lead, I want to book a room, so that I have a room.
Requirement: REQ-01
Acceptance criteria:
- **AC-01.1** Given a free room, When I book it, it works.

### ST-02 — Protected booking
As a team lead, I want my booking protected.
Requirement: REQ-09
Acceptance criteria:
- **AC-01.2** Given I hold a room, When someone else books it, Then they are refused.

### ST-04 — Follow the rules tables
As a team lead, I want the booking rules applied, so that bad bookings are stopped.
Requirement: REQ-01
Depends on: Q-07
Acceptance criteria:
- **AC-04.1** Given a booking breaks a rule (BF-01 to BF-05), When I save it, Then I see that rule's message.
- **AC-04.2** Given a slot is held by another lead (BF-07), When I book it, Then I am refused.
- **AC-04.3** Given a free room, When I book it, Then every lead sees the booking within 5 seconds (NL-01).
- **AC-04.4** Given the limit in NL-01 applies, When 3 leads book at once, Then all 3 see one booking.
- **AC-04.5** Given the room list (XR-02), When I open it, Then I see every room.
- **AC-04.6** Given a booking, When I open it, Then I see who holds it.
- **AC-04.7** Given a booking, When I cancel it, Then the slot is free.
- **AC-04.8** Given a cancelled booking, When I open the day, Then the slot shows "Free".

## Non-functional requirements
- **Performance:** fast.

## Non-goals
- Advanced features.

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Who can cancel? | | |

## Dependencies
- None.
