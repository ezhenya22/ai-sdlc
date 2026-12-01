# Run report · build-story · ST-02 built: wait or book, live updates (ADR-011), merged on Ready 0 Fix

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Nothing to merge (standing rule). Page in the next batch.

## Decisions

- **How live updates respect the window's seat** Recommendation: ADR-011 option A, the owner's choice: a private room signal, then a seat-checked re-read (To reverse: ADR-011: drop the trigger and the policy (about 1 hour))

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261201060000 + 063000 (room signal, listen policy, resubmit_trip, submitted_at)` | applied to the test project |
| `Team trips, live refresh, waiting/declined messages, Revise` | merged |

## Findings

- A change made right after a reload was missed until the next change: found by repeating an intermittent test, fixed by a re-read when the channel joins.
- Seeded trips got the room's opening time as their submission time (would move M-01): found by reading the Team trips screenshot.
- A backfill UPDATE in a migration fires a room signal per trip and briefly floods the live channel.

## What I did NOT do

- Carried to ST-03 (review Checks): a real resubmit after a lost reply and a second decline can be taken for a retry; not_declined shows the connection message; the NL-01 screen tests start the clock after the traveler's own list shows; declineByManager duplicates the helper.
- B03 Check stands: the tests commit carried two test helpers.
- Tokens for the builder session are not known.
