# Run report · build-story · ST-05 built: follow my trip without asking, merged on Ready 0 Fix

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] Nothing new: ST-05 adds no migration.

## Decisions

- **How to prove the six event kinds MVP 1 cannot make** Recommendation: A unit test of historyLine() over all eleven kinds in the prototype's words; the slice's UAT step 54 accepts it (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `app/src/lib/history.ts (one line per event, eleven kinds)` | merged |
| `app/e2e/st05-follow.spec.ts (AC-05.1, AC-05.1 NL-01, AC-05.2 on both seats)` | merged |

## Findings

- The three screen tests passed before any ST-05 code: ST-02, ST-03 and ST-07 built the live update and the history.

## What I did NOT do

- A Changed entry's from → to line waits for ST-13.
- Heading stays History, not History (oldest first).
