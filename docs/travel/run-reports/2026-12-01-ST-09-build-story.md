# Run report · build-story · ST-09 built: the org report (M-01, M-02, M-03), merged on Ready 0 Fix

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] DEP-12: redo supabase/seed/expected.md from the seed rows and sign it (you or the UAT helper, not the builder), by 2026-12-01.

## Decisions

- **Where the measures are computed** Recommendation: In the database, one pure function per measure, fed by the history; the worked examples call the same functions (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `supabase/migrations/20261201080000 + 083000 (measures, org_report)` | applied to the test project |
| `supabase/seed/expected.json + .md, scripts/check-seed.ts` | check-seed passes: M-01 1.0, M-02 86%, M-03 89% |
| `Org report screen, Demo data labels` | merged |

## Findings

- Two reviewers recomputed the seed's values independently and got the recorded ones.
- My first M-03 fix dropped a trip booked before its approval: check-seed caught it (78% vs 89%) before review.

## What I did NOT do

- DEP-12's human check is open.
- Round 2 Check carried to ST-13: a declined change must stop the M-01 clock, and a Booked trip changed back to waiting must leave M-02.
- check-seed goes into CI on main now.
