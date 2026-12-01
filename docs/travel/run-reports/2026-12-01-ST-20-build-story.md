# Run report · build-story · ST-20 built: be refused what my seat may not do (DEP-04, the RLS attack test), merged on Ready 0 Fix after 2 review rounds

Stage 5 Build · 2026-12-01

## Yours to do

- [ ] Nothing new: ST-20 adds no migration. The live project's deploy word stays as before.

## Decisions

- **How to prove rows with no screen or function in MVP 1 (PM-03, PM-07, PM-08, PM-10, PM-11, PM-18)** Recommendation: No such function is granted to a seat, and a direct write of a row the table accepts changes nothing (42501); the slice's UAT rows 49-52 accept the security tests (To reverse: n/a)
- **Evidence run when the full Playwright suite drops sign-ups on the TEST project** Recommendation: Run the full suite with one worker for the committed report; record the failed runs in not_done (To reverse: n/a)

## Produced

| Artifact | State |
|---|---|
| `app/tests/security/st20-seats.test.ts (22 server tests, AC-20.2/20.3/20.4)` | merged |
| `app/e2e/st20-refused.spec.ts (21 tests x 2 widths, AC-20.1 + AC-20.2)` | merged |
| `refusedTitle() routing + Refused and NotYours screens` | merged |

## Findings

- Builder's own first draft sent no x-seat header, so its refused reads passed for the wrong reason; caught before the commit, controls added.
- Two e2e errors at the first run (PM-09 Org leader's rule card, PM-16 second window), fixed after the code commit.
- Full Playwright suite failed 21/9/2 tests on three runs (sign-up got no response, status -1); 220/220 and then 222/222 with one worker. Cause unconfirmed.

## What I did NOT do

- PM-18 proves only that the 501 stub returns no fields; the seat check inside extract is owed by ST-12.
- No database code: the server already refused every no cell.
