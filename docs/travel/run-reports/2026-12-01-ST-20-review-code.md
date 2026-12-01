# Run report · review-code · ST-20 reviewed: Ready in 2 rounds (round 1 Needs work 1 Fix 3 Check; round 2 Ready 0 Fix 2 Check)

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] Nothing.

## Decisions

- **Merge with 2 Checks** Recommendation: Merge (standing rule: Ready 0 Fix); Checks carried (PM-18 to ST-12; ReviseTrip failed-load state) (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/reviews/code/ST-20.review.json + .md` | Ready, Fix 0, Check 2 (round 2) |

## Findings

- Round 1 J1 Fix: PM-07's insert and PM-15's role change could not fail (check constraint, unique index); fixed with rows the table accepts and 42501 / admin role read-back.
- Round 1 J2: the not-yours screen lacked the prototype's heading and back button; fixed.
- Round 2 J5: ReviseTrip shows 'You can't open this trip' on a dropped connection (from ST-02).

## What I did NOT do

- Neither reviewer ran the suites (no node_modules in the worktree); both judged from the committed reports and by reasoning.
