# MS-14 — The drop decision after the first three merged stories

Date: 2026-11-30 (evening, Pacific) · Decided by: Eugene Tarasov (product owner) · Prepared by: the Stage 5 build
session (forecast computed by a script from `metrics/run_metrics.json`).

## The forecast it rests on
| Story | Build, agent minutes | Review, agent minutes | Total | Review rounds |
|---|---|---|---|---|
| ST-11 | 18 | 13 | 31 | 3 (+ a second independent read of round 1) |
| ST-10 | 26 | 7 | 33 | 2 |
| ST-01 | 44 | 18 | 62 | 5 |

Mean 42 agent minutes a story. The 9 stories left: about 6.3 hours at the mean, 9.3 hours if each is like ST-01.
Plan days: 2026-12-01 three stories (2.1 to 3.1 hours), 2026-12-02 six stories (4.2 to 6.2 hours).

## What the owner decided (answer: "Accept all three")
1. **No story drops today.** The drop order of the slice stands, armed with a time: on 2026-12-02 at 3:00 PM PT, if
   ST-20 is not merged, ST-18 drops by change request; if ST-20 is still not merged at 6:00 PM PT, ST-05 drops too.
   Each drop is a CR with its computed impact, as the slice's change control says.
2. **CR-01 stays held for MVP 1** (proposed, not approved): with 0 days of float and 0 planned UAT days (PR23), it
   would add one more hard story to 2026-12-02. It is shown in the walkthrough as the change request it is.
3. **Four on-screen phrases the PRD does not fix** (ST-01 review J2) stay as written: "Your trip was not sent. Check
   your connection and submit again.", "Your trips couldn't be loaded. Check your connection and try again.", "This
   trip couldn't be loaded. Check your connection and try again.", and "Choose a class".

Also decided the same evening, to go faster: a story merges as soon as a fresh review-code run reads Ready with 0 Fix,
and the owner sees the story pages afterwards in a batch ("Yes, merge on Ready 0 Fix").

## Decided on 2026-12-01
- **DEP-12 (G1 condition C1):** the owner worked out the seed's measures by hand from the seed rows and found no
  difference: "weekday hours = 6/24/24/5/28/33/44/4/3/24; M-01 = 1.0 business days; M-02 = 86%; M-03 = 89%". Signed in
  `supabase/seed/expected.md`.
- **DEP-09 (UAT helper):** "i run uat myself". The slice's rule applies: the owner runs every UAT step and the end-to-end
  pass, the waiver of the non-builder rule is recorded in the G5 record with this reason (he also holds the Build lead
  role), and the fresh-context review-code records stand as the independent check (owner's decision at G4, 2026-11-29).
- **Fable audit (05f):** run once the owner's tokens reset; not run yet.
