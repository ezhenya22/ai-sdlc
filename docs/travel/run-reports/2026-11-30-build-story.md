# Run report · build-story · build-story built and reviewed (rules B01-B14)

Stage 5a Build skills · 2026-11-30

## Yours to do

- [ ] Read the branch summary and merge stage5a-skills into main (git merge, no squash needed) when you are OK with it
- [ ] 1 Dec: run the Fable adversarial audit of build-story, review-code and release-gate; hand it the 'What it cannot check' lists
- [ ] Then start Stage 5 (build) in a fresh session: CI and scaffolding land on main first (DEP-02), then ST-11

## Produced

| Artifact | State |
|---|---|
| `.claude/skills/build-story/` | self-test 175 of 175 |

## Findings

- Round 1 review: 11 Fix (e.g. tests read from the working tree, so uncommitted tests passed). Round 2: realistic Fixes F7, F9, Fix 2, 6, 8 and Checks 1-4 fixed. Lean round 3: 0 Fix, 4 Checks, all fixed (R3b).
- Shared change: tests marked expected to fail (test.fails, it.failing, test.fail()) are 'inverted' in _shared/ac_tests and never count as proof.

## What I did NOT do

- Did not merge to main: the owner merges
- Did not run the full adversarial audit: held for Fable on 1 Dec (owner decision 29 Nov)
- Did not fix deliberate-evasion findings: logged as documented limits (owner's threat-model rule, 30 Nov ~12:38 AM PT)
- Did not run the skill on a real story: the first real run is ST-11 in Stage 5
- B03 (tests first) still decides 'code' by CODE_DIRS, so a lib/ file committed before its tests is not caught
- Documented limits: describe-level test.fail(), .each titles with %s in the B11 filter, nested .claude/ and .gitignore not guarded
