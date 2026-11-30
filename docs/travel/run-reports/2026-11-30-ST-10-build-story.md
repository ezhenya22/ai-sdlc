# Run report · build-story · ST-10 built: join from my own device (2 rounds, merged)

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Nothing for ST-10: merged on your word ("merge"). Next: ST-01, then the MS-14 forecast and the drop question.

## Decisions

- **AC-10.7 names 'Continue as' (ST-18)** Recommendation: Build a minimal Continue as in ST-10 (owner: OK) (To reverse: Raise a CR moving the clause to ST-18)
- **AC-10.6 can't hit the real limit** Recommendation: Simulated 429 plus a check of the recorded live limit of 30 (owner: OK) (To reverse: A live test from 31 addresses)

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261130150000_st10_seat_caps.sql` | applied to the test project |
| `app/src (Continue as, full room, rate limit, persona on arrival, sign-in check)` | merged |

## Findings

- Review round 1: 1 Fix (the AC-10.6 test let the room count grow by one) and 3 Checks, all fixed; round 2 Ready with 4 Checks.
- The tests use about 90 guest sign-ins a run; the test project's 300 an hour ran out and the owner raised it.
- Phone screenshots came out 945 px wide until the phone test device was set to scale 1.

## What I did NOT do

- Round 2's Checks: J5 (a duplicated tab shares one seat) carried to ST-18; J7 (misplaced comment, copied fill helper) to be tidied in ST-01; J2 and J6 stated in the record.
- The live NL-10 limit was never hit; the 'scan' is a decoded QR image, the camera test is the 2026-12-06 dry run.
- Tokens for the builder session are not known.
