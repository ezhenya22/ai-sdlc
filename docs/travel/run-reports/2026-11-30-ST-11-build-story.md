# Run report · build-story · ST-11 built: open a room and invite others (3 rounds, merged)

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Nothing for ST-11: merged on your words ("fix both and merge"). Next: ST-10, which needs your two answers (AC-10.7 'Continue as' and AC-10.6 test approach).

## Decisions

- **Where database tests run (Part 0)** Recommendation: A second free Supabase project, ai-sdlc-test (ADR-010, draft) (To reverse: Change one URL and three GitHub secrets (about 15 minutes))
- **PM-20 invite screen: server rule or screen rule** Recommendation: Screen rule under the rubric's J3 exception: the screen shows only the room link every seat already reads (To reverse: Add a server-side refusal if the invite screen ever shows data a seat may not read)

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261130120000_st11_rooms_and_seats.sql, 20261130130000_st11_request_keys.sql, 20261130140000_st11_keep_caller_sign_in.sql` | applied to the test project |
| `app/src/screens/Room.tsx, app/src/lib/session.ts, app/src/App.tsx` | merged |
| `docs/travel/build/ST-11.build.json` | ready for review, then Ready |

## Findings

- Review round 1 caught a missing request key on both write functions (Fix from both independent reviewers) and a self-compared QR assertion (Fix from one).
- Review round 2 caught that closing a room deleted the caller's own sign-in.
- 50+ results pass at 360 px and 1280 px with axe on every screen; 6 of 6 criteria, 2 of 2 rows.

## What I did NOT do

- The seed's M-01, M-02, M-03 values are not worked out (DEP-12, ST-09).
- The QR scan from a shared video screen is not tested (dry run 2026-12-06).
- Round 3's Check (a guest whose sign-in was deleted by another caller's close keeps a dead token) is carried into ST-10.
- The live project has none of these migrations; they reach it at the deploy step on the owner's word.
- Tokens for the builder session are not known.
