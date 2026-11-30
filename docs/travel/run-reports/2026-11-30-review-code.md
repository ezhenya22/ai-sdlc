# Run report · review-code · review-code built and reviewed (rules K01-K28)

Stage 5a Build skills · 2026-11-30

## Yours to do

- [ ] Read the branch summary and merge stage5a-skills into main (git merge, no squash needed) when you are OK with it
- [ ] 1 Dec: run the Fable adversarial audit of build-story, review-code and release-gate; hand it the 'What it cannot check' lists
- [ ] Then start Stage 5 (build) in a fresh session: CI and scaffolding land on main first (DEP-02), then ST-11

## Produced

| Artifact | State |
|---|---|
| `.claude/skills/review-code/` | self-test 133 of 133 |

## Findings

- Round 1: 8 Fix. Round 2: 7 Fix (worst: it trusted the builder's stated base, so a secret could sit outside the reviewed range), New-1 to New-14 fixed. Lean round 3: 3 Fix, all fixed, including a regression from this morning's run-report move (the review record was never committed).
- K06 now drops passing results of tests marked expected to fail (coordinator fix, R3b Check5, revert-checked).

## What I did NOT do

- Did not merge to main: the owner merges
- Did not run the full adversarial audit: held for Fable on 1 Dec (owner decision 29 Nov)
- Did not fix deliberate-evasion findings: logged as documented limits (owner's threat-model rule, 30 Nov ~12:38 AM PT)
- Did not run the skill on a real story: the first real run is ST-11 in Stage 5
- The round-3 fixes were verified by self-tests and the reviewer's experiments, not by another fresh review (stop rule: one lean pass, then close)
- Mutant m3a (the redundant 't.ac in mine' guard) cannot be killed: it is equivalent; the guard is kept as defense in depth
- Removed lines are still one quote text per file; .rules.* files stay untracked on main after step 6
