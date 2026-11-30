---
doc_type: mvp-slice
app: room-booking
version: 1
status: in-review
owner: Dana Example (facilities lead)
prd: docs/rooms/01-prd.md
---

# Room booking: MVP 1 slice

## Summary
MVP 1 lets a team lead book a free room and keeps that booking from being silently taken: ST-01 and ST-02, both Must.

## Stories in
| ST | Title | Requirement | Priority | Why in |
|---|---|---|---|---|
| ST-01 | Book a free room | REQ-01 | Must | Without it nobody can book |
| ST-02 | No silent overwrite | REQ-02 | Must | Overwrites cause the collisions M-01 counts |

## Stories out
| ST | Title | Requirement | Priority | Reason out | Comes back when |
|---|---|---|---|---|---|
| ST-03 | Facilities day view | REQ-03 | Should | It does not reduce collisions (owner's decision) | Release 2 |

## Cut line
In: booking and protection. Out: views for people who don't book.

**Roles.** Facilities lead (WS-01), Build lead (WS-02), UAT helper (WS-03). In MVP 1, Dana Example holds the first
two; the UAT helper is a person who did not build the app.

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-01 | Book a free room | — | WS-02 App build |
| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 App build |

## Risks
| Risk | Owner | Mitigation |
|---|---|---|
| Two bookings land in the same second | Build lead | A uniqueness rule in the database, proven by a test named AC-02.1 |

## Definition of done
- Tests are written from the acceptance criteria; each test name starts with its AC id, and all pass in CI.

## Release criteria
- UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.
- The trace reads 3 of 3 stories, and every acceptance criterion of each in-story has a passing test.
- The M-01 unit test computes M-01 from the seeded history and equals its known value.
- Every infra-readiness line in ADR-001 except preview-deploys (n/a) reads done with its evidence file; `npm audit`
  reports 0 high findings.
- Playwright passes at 360 CSS pixels and at laptop size, and the automated accessibility scan (axe) reports 0
  violations on every screen.
- The pilot coordinator signs the training sheet before the first booking.
- If no UAT helper is named by 2026-12-01, the product owner runs every UAT step, and the waiver of the non-builder
  rule is recorded in the G5 record with the reason.
- Go / no-go at G5: Dana Example (facilities lead).

## UAT plan
| Step | AC | What the tester does and sees | Run by |
|---|---|---|---|
| 1 | AC-01.1 | Book room 4A for 10:00 to 11:00; the slot shows your name | UAT helper (did not build it) |
| 2 | AC-01.2 | Try to book a slot that has passed; see "That time has passed" | UAT helper (did not build it) |
| 3 | AC-02.1 | From a second lead's sign-in, try to book the held slot; the booking is refused | UAT helper (did not build it) |

End-to-end pass: ST-01 then ST-02 on one phone and one laptop · run by the UAT helper (did not build it)

## Change control
| Id | Change | Critical-path impact | Decision |
|---|---|---|---|
| — | None yet | — | — |

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Can facilities cancel a lead's booking? | Dana Example | 2026-12-04 |
