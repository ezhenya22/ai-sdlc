# Run report · review-doc · PRD v5 reviewed: Ready, Fix 0, Check 3

Stage 2 Define · 2026-11-29

## Yours to do

- [ ] Read the 3 Checks in docs/travel/gates/G2.md (addendum, condition C5)
- [ ] Say which message a Traveler sees on a seeded trip opened by link (proposed: "You can't open this trip")

## Produced

| Artifact | State |
|---|---|
| `docs/travel/reviews/01-prd.review.md` | v5 · Ready · Fix 0 · Check 3 · 8 of 8 criteria · coverage 17 of 17 · since last run: 3 new, 7 resolved |
| `docs/travel/reviews/01-prd.rules.md` | v5 · Rules pass · Fix 0 · Check 0 (rerun after the status changed to approved) |

## Findings

- Two reviews on 2026-11-29: the gate review of v4 was read by the owner (Fix 0, Check 7), then v5 (Fix 0, Check 3). All 7 findings of v4 and the 5 items outside the rubric are closed in v5; the reviewer checked each against the new text.
- The 3 new Checks: AC-13.7 un-marks the wrong confirmation in one rare sequence (Booked, change approved, second change declined); a Traveler on a seeded trip gets two possible messages (created by the v5 fix of AC-20.1); NL-16 has no value, message, criterion or story.
- Clean by script: every cited row id exists, every range is right, every number equals its row in Numbers and limits, all 11 worked examples follow from the definitions.
- Biggest remaining gap, outside the rubric: Q-13. The walkthrough runs several seats on one device and the stories do not say what 'Continue as' offers then.
- Six reviews of this PRD and its brief: the count of Checks ends at 3. A cold read keeps finding something; Fix stayed at 0 for four versions.

## What I did NOT do

- Did not edit the PRD: the checker never edits.
- Did not fetch the policy PDF again: v5 changed no quote.
- Did not keep the v4 review as a file: the v5 run overwrote it. It is in git at 1496e99.
- Did not grade readability: criterion J9 is owed.
