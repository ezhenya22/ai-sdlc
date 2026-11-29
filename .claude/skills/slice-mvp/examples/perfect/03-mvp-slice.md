---
doc_type: mvp-slice
app: room-booking
version: 1
status: in-review
owner: Dana Example (facilities lead)
prd: perfect/01-prd.md
sources:
  - perfect/01-prd.md
---

# Room booking: MVP 1 slice

## Summary
MVP 1 lets a team lead book a free room and keeps that booking from being silently taken. That is ST-01 and ST-02,
both Must. The facilities day view (ST-03, Should) waits for the next release.

## Stories in
| ST | Title | Requirement | Priority | Why in |
|---|---|---|---|---|
| ST-01 | Book a free room | REQ-01 | Must | Without it nobody can book; M-01 cannot move |
| ST-02 | No silent overwrite | REQ-02 | Must | Overwrites are what cause collisions (M-01) |

## Stories out
| ST | Title | Requirement | Priority | Reason out | Comes back when |
|---|---|---|---|---|---|
| ST-03 | Facilities day view | REQ-03 | Should | It does not reduce collisions; the coordinator can open each room's day in ST-01 for the pilot (owner's decision) | Release 2, or sooner if the coordinator asks for it during the pilot |

## Cut line
In: everything a lead needs to book a room and keep it. Out: views for people who don't book. The line serves M-01
(collisions per month): only booking and protection move it.

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-01 | Book a free room | — | WS-01 App |
| 2 | ST-02 | No silent overwrite | ST-01 | WS-02 Data |

## Risks
| Risk | Owner | Mitigation |
|---|---|---|
| The facilities room list is out of date, so the app offers rooms that don't exist | Dana Example (facilities lead) | Load the list from facilities before UAT and have the coordinator check it |
| Two bookings land in the same second and both succeed | WS-02 Data lead | A uniqueness rule in the database, proven by a test named AC-02.1 |

## Definition of done
- Tests are written from the acceptance criteria; each test name starts with its AC id (`AC-01.1 …`), and all pass in CI.
- `review-code` has run in a fresh context (never the author) and reports 0 Fix findings.
- The trace reads N of N for the story: requirement → story → AC → test → commit that cites the ST id.
- The screen matches its prototype screen from G3, or the difference has an ADR.

## Release criteria
- UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.
- The trace reads 2 of 2 requirements and 3 of 3 acceptance criteria.
- Go / no-go at G5: Dana Example (facilities lead).

## UAT plan
| Step | AC | What the tester does and sees | Run by |
|---|---|---|---|
| 1 | AC-01.1 | Book room 4A for 10:00 to 11:00; the slot shows your name | Facilities coordinator (did not build it) |
| 2 | AC-01.2 | Try to book a slot that has passed; see "That time has passed" and nothing is booked | Facilities coordinator (did not build it) |
| 3 | AC-02.1 | From a second lead's sign-in, try to book the held 4A slot; see "Booked by Dana" and the booking is refused | Facilities coordinator (did not build it) |

End-to-end pass: ST-01 then ST-02 on one phone and one laptop · run by the facilities coordinator (did not build it)

## Change control
After G4, a new requirement is not added to this slice. It becomes a change request `CR-nn` in `program/plan.yaml`;
`run-program` computes its critical-path impact; the owner decides (accept and move a date, swap it for a story of the
same size, or defer it). Engineers are never asked to absorb it silently.

| Id | Change | Critical-path impact | Decision |
|---|---|---|---|
| — | None yet | — | — |

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Can facilities cancel a lead's booking? (carried from the PRD) | Dana Example | 2026-12-04 |
