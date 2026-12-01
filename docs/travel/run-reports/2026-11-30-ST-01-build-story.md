# Run report · build-story · ST-01 built: request a trip (5 review rounds, merged)

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Confirm four on-screen phrases the PRD does not fix, before UAT: "Your trip was not sent. Check your connection and submit again.", "Your trips couldn't be loaded. Check your connection and try again.", "This trip couldn't be loaded. Check your connection and try again.", and the "Choose a class" option.

## Decisions

- **Merge with round 4's Check (a different trip after Back or an edit reused a lost reply's key)** Recommendation: Fix then merge (owner: "fix and merge") (To reverse: n/a: fixed)

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261130160000..180000 (submit_trip, trip_field_errors, acting_seat, trim_space)` | applied to the test project |
| `app/src/screens/Trips.tsx, app/src/lib/trips.ts` | merged |

## Findings

- Rounds 1 to 3 each found a server gap the form hid (NaN and rounding, Unicode blanks) or a request-key defect (a new trip after a lost reply); round 4 a narrower key case (Back, edited form); round 5 Ready.
- build-story's own self-check caught a run-time test name (B02) and an unlisted database function (B06).
- The golden-thread line where ST-04 attaches flags is marked inside submit_trip.

## What I did NOT do

- Realtime can't send the x-seat header: ST-02 must decide how live updates respect the seat.
- A notice-only org already writes 'Notice sent to manager' (review J6): ST-02's AC-02.2 inherits it.
- The form uses US Central for RF-03; the server uses the room's zone (all rooms are US Central today).
- Tokens for the builder session are not known.
