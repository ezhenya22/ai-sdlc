---
doc_type: prototype
app: room-booking
version: 1
status: in-review
owner: Dana Example (facilities lead)
prd: perfect/01-prd.md
wireframes: perfect/02-wireframes.md
sources:
  - perfect/01-prd.md
  - perfect/02-wireframes.md
---

# Room booking: prototype walkthrough (G3)

## How to run it
Open `prototype/index.html` in a browser at phone width, or on a phone. It is static: no sign-in, no network, no
backend, demo data only. Nothing you tap is saved.

## Paths

### Path 1 — ST-01 Book a free room
Story: ST-01 · Kind: happy · Shows: AC-01.1
1. `#home` — Tap "4A · 10:00–11:00 Free".
2. `#book-4a` — Tap "Book".
3. `#booked-4a` — You see "Booked. Room 4A · 10:00–11:00 · Dana Example": the slot shows your name.

### Path 2 — ST-01 Try to book a slot that has passed
Story: ST-01 · Kind: failure · Shows: AC-01.2
1. `#home` — Tap "4A · 08:00–09:00 (earlier today)".
2. `#past-error` — You see "That time has passed" and "Nothing was booked".

### Path 3 — ST-02 Another lead tries to take a held room
Story: ST-02 · Kind: failure · Shows: AC-02.1
1. `#home` — Tap "Demo: see it as another lead".
2. `#other-lead` — 4A shows "Booked by Dana". Tap "Try to book 4A at 10:00".
3. `#refused-4a` — You see "Booked by Dana" and "Your booking was refused".

### Path 4 — ST-03 Facilities checks tomorrow
Story: ST-03 · Kind: happy · Shows: AC-03.1
1. `#day-view` — Tap "Day view" in the tab bar. You see 12 rows, each with room, time and owner.

## Questions for the owner at G3
- Does the refusal on `#refused-4a` say enough, or should it name another free room?
- Open from the PRD: can facilities cancel a lead's booking? confirm — Dana Example, by 2026-12-04.

## Not in this prototype
- Company sign-in (the role switch on `#home` stands in for it).
- Saved bookings: every tap is a link to the next screen.
- Desk and parking booking, and recurring bookings (PRD non-goals).
