---
doc_type: mvp-slice
app: room-booking
version: 1
status: draft
owner: Dana Example (facilities lead)
prd: broken/01-prd.md
sources:
  - broken/01-prd.md
---

# Room booking: MVP 1 slice (broken on purpose)

## Summary
<!-- left empty on purpose -->

## Stories in
| ST | Title | Requirement | Priority | Why in |
|---|---|---|---|---|
| ST-01 | Book a room | REQ-02 | Must | Core |
| ST-07 | Recurring bookings | REQ-07 | Must | Asked for |

## Stories out
| ST | Title | Requirement | Priority | Reason out | Comes back when |
|---|---|---|---|---|---|
| ST-03 | Facilities day view | REQ-03 | Should |  |  |

## Cut line
Whatever fits.

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-01 | Book a free room | ST-07 | App |
| 1 | ST-07 | Recurring bookings | ST-01 | WS-01 |
| 3 | ST-02 | No silent overwrite | ST-03 | WS-02 |

## Risks
| Risk | Owner | Mitigation |
|---|---|---|
| The room list is stale |  |  |

## Definition of done
- Code is merged and tests pass.

## Release criteria
- UAT passes.

## UAT plan
| Step | AC | What the tester does and sees | Run by |
|---|---|---|---|
| 1 | AC-01.1 | Book a room | Claude (build-story) |
| 2 | AC-03.1 | Open tomorrow | |

## Change control
Changes are discussed as they come up. Owner: TBD.

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| When is the pilot? | confirm — facilities, by next week | |
