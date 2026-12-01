# Run report · build-story · ST-04 built: policy flags with their source (golden thread), merged on Ready 0 Fix

Stage 5 Build · 2026-11-30

## Yours to do

- [ ] Nothing to merge: done under your standing rule (merge on Ready, 0 Fix). The page comes in the next batch.

## Decisions

- **PF-04's line before or after the quote** Recommendation: After, as the PRD row and the prototype order it (To reverse: policy/rules.yaml: move the line to `lines`)

## Produced

| Artifact | State |
|---|---|
| `policy/guidelines.txt (+ .sha256), policy/rules.yaml` | 5 rules, check-sources passes |
| `compute_flags + submit_trip + generated policy_rules migration` | applied to the test project |
| `Flags on the trip screen for traveler and manager` | merged |

## Findings

- Round 1's only Fix was a disagreement between review-code (K05) and build-story about a slice-deferred skipped test: a checker bug, fixed on main (02a5e70) and the rule pass rerun on the three merged stories (0 Fix each).
- build-story's self-check caught that it scans only app/ and supabase/ for tests while trace.ts also reads scripts/: AC-04.4's test moved under app/tests.
- A generated migration is stamped with UTC time; a hand-written one sorted after it and failed (rolled back), renamed.

## What I did NOT do

- AC-04.3 closes with ST-03 (test written, skipped).
- Round 2 Checks carried: on-screen order of flag lines not asserted; trips submitted before the migration keep empty flags (test project only); flag_seeded hard-codes US Central; an unknown rule id never fires.
- The release re-check of the PDF fingerprint is DEP-14 (2026-12-03).
- Tokens for the builder session are not known.
