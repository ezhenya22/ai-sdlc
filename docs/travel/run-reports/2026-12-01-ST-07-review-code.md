# Run report · review-code · ST-07 reviewed: Ready in 1 round, 0 Fix, 3 Check

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] Nothing.

## Decisions

- **Merge with 3 Checks** Recommendation: Merge (standing rule: Ready 0 Fix); Checks carried (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/reviews/code/ST-07.review.json + .md` | Ready, Fix 0, Check 3 |

## Findings

- J5: the server accepts Postgres date words (-infinity, epoch, today in UTC) as the booked date and a non-text reference; no server test for the 501-character reference.
- J2: the confirmation screen lacks the prototype's Hand-off summary element; history casing differs from #st07-early.
- J7: a moved comment now sits on the wrong line.

## What I did NOT do

- The reviewer did not rerun the suites; it probed the test DB directly.
