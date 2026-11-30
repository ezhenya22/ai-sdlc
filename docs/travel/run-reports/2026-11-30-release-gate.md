# Run report · release-gate · release-gate built and reviewed (rules G00-G22)

Stage 5a Build skills · 2026-11-30

## Yours to do

- [ ] Read the branch summary and merge stage5a-skills into main (git merge, no squash needed) when you are OK with it
- [ ] 1 Dec: run the Fable adversarial audit of build-story, review-code and release-gate; hand it the 'What it cannot check' lists
- [ ] Then start Stage 5 (build) in a fresh session: CI and scaffolding land on main first (DEP-02), then ST-11

## Produced

| Artifact | State |
|---|---|
| `.claude/skills/release-gate/` | self-test 204 of 204 |

## Findings

- Round 1: 7 Fix (5 where a bad release read complete). Lean round 2: 3 Fix. Round 3: 4 Fix (e.g. a lowercase 'playwright' line read met with no check run). Lean round 3 review: R3 verified, 3 new Fix (a role like 'UAT Helper' passed as a person; a real condition in parentheses vanished; expected-to-fail tests counted at G09/G10), all fixed in R4.
- On the real travel repo, '(G1 condition C1)' now shows as an unchecked clause on RC-3.

## What I did NOT do

- Did not merge to main: the owner merges
- Did not run the full adversarial audit: held for Fable on 1 Dec (owner decision 29 Nov)
- Did not fix deliberate-evasion findings: logged as documented limits (owner's threat-model rule, 30 Nov ~12:38 AM PT)
- Did not run the skill on a real story: the first real run is ST-11 in Stage 5
- The R4 fixes were verified by self-tests and the reviewer's probes, not by another fresh review (stop rule)
- Documented limits: a middle initial or name particle reads 'no person named' (fails safe), hyphenated surnames, the readiness colon clause, Vitest test.fails matched by name only
