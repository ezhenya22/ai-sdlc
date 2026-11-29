---
doc_type: wireframes
app: room-booking
version: 1
status: in-review
owner: Dana Example (facilities lead)
prd: perfect/01-prd.md
frames: perfect/wireframes
sources:
  - perfect/01-prd.md
---

# Room booking: wireframes

## Summary
Three stories, three frames, each on a phone screen of 390 x 844. Four of the five acceptance criteria are drawn;
AC-02.2 is a server rule and says so in its frame. Look first at the two refusal screens (AC-01.2 and AC-02.1): they
carry the messages the PRD names, word for word.

## Coverage
<!-- coverage:start (written by .claude/skills/draw-wireframes/tools/coverage.py; do not edit by hand) -->
| Story | Frame | AC shown | Not shown (why) |
|---|---|---|---|
| ST-01 Book a free room | [ST-01-book-a-free-room.html](wireframes/ST-01-book-a-free-room.html) | AC-01.1, AC-01.2 | — |
| ST-02 No silent overwrite | [ST-02-no-silent-overwrite.html](wireframes/ST-02-no-silent-overwrite.html) | AC-02.1 | AC-02.2: Two requests at the same moment are a server rule that a test proves, and the losing lead sees the AC-02.1 screen. |
| ST-03 Facilities day view | [ST-03-facilities-day-view.html](wireframes/ST-03-facilities-day-view.html) | AC-03.1 | — |

Stories with a frame: 3 of 3 · AC shown: 4 of 5 · not shown with a reason: 1 · unaccounted: 0
<!-- coverage:end -->

## Frames
### ST-01 — Book a free room
- Frame: `wireframes/ST-01-book-a-free-room.html`
- State 1 (AC-01.1): the day list for room 4A after Dana books 10:00–11:00; that slot shows her name.
- State 2 (AC-01.2): she picked 08:00–09:00, which has passed. The message reads "That time has passed" and every
  slot keeps its state.

### ST-02 — No silent overwrite
- Frame: `wireframes/ST-02-no-silent-overwrite.html`
- State 1 (AC-02.1): Sam tries Dana's slot. The message reads "Booked by Dana" and the book button is disabled.
- Not drawn (AC-02.2): two requests at the same moment are a server rule; a test proves it.

### ST-03 — Facilities day view
- Frame: `wireframes/ST-03-facilities-day-view.html`
- State 1 (AC-03.1): tomorrow's 12 bookings, one row each, with time, room and owner.

## Design notes
- One room per screen, with the day's slots as a list. The PRD does not say how a lead picks the room; the frames
  assume a room is chosen before this screen. For the owner to accept or change at G3.
- A past slot stays visible and labeled "Free (past)" instead of being hidden, so the refusal in AC-01.2 has
  something to refuse.
- The day view sorts by time, then room. The PRD does not set an order.

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Should the day view group bookings by room instead of by time? | Dana Example | 2026-12-04 |
