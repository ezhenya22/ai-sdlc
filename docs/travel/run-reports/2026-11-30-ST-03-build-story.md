# Run report · build-story · ST-03 built: decide a request, merged on Ready 0 Fix (closes AC-04.3)

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Nothing to merge (standing rule). Note the NL-01 margin (0.8 to 1.65 s alone, once over 2 s under load) for the 2 Dec phone check (Q-14).

## Decisions

- **How the decision knows the screen is stale** Recommendation: trips.version, moved on every update; the screen sends what it read (To reverse: Drop the version check (AC-03.7 fails))

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261201070000_st03_decide_trip.sql` | applied to the test project |
| `Approve/Decline panel, Already decided, This trip changed, Start date has passed` | merged |

## Findings

- AC-04.3 closes here: the decision keeps the flags shown.
- ST-02's carried Checks fixed: resubmit key across a second decline; NL-01 now measured from the submit click (0.8-1.65 s).
- An aria-disabled button can't be clicked by Playwright without force: the test taps it as a person would.

## What I did NOT do

- Review Checks carried: AC-03.4's time is not compared with the first decision's; the Already decided screenshot was taken before the re-read; not_declined still shows the connection message (ST-02 J5).
- Tokens for the builder session are not known.
