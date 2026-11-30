# Run report · stage5a-close · Stage 5a closed: 3 skills built, 5 readers on _shared/prd.py, CI for the skills

Stage 5a Build skills · 2026-11-30

## Yours to do

- [ ] Read the branch summary and merge stage5a-skills into main (git merge, no squash needed) when you are OK with it
- [ ] 1 Dec: run the Fable adversarial audit of build-story, review-code and release-gate; hand it the 'What it cannot check' lists
- [ ] Then start Stage 5 (build) in a fresh session: CI and scaffolding land on main first (DEP-02), then ST-11

## Produced

| Artifact | State |
|---|---|
| `.claude/skills/_shared/` | prd.py readers, test_report.py, secret_scan.py, db_rules.py; self-test 136 of 136 |
| `.github/workflows/skills.yml` | new: prd_json --check + every self-test; not yet run on GitHub |
| `sdlc/corrections.jsonl` | 37 -> 53 lines |

## Findings

- All 11 suites green on the coordinator's own run: 1032 checks, PRD check OK, no __pycache__.
- Measured: lean review saved ~3.4 min and ~49K tokens per review vs full (5.3 min/127K vs 7.7 min/174K); the estimate before measuring was 15 min/0.4M.
- Wall clock about 198 minutes over two sessions (29 Nov 11:35 PM to 30 Nov 12:51 AM PT, and 30 Nov 7:22 to 9:24 AM PT), builders running in parallel. Sub-agent tokens about 5.5M (about 4.4M before the pause, 1.1M after).

## What I did NOT do

- Did not merge to main: the owner merges
- Did not run the full adversarial audit: held for Fable on 1 Dec (owner decision 29 Nov)
- Did not fix deliberate-evasion findings: logged as documented limits (owner's threat-model rule, 30 Nov ~12:38 AM PT)
- Did not run the skill on a real story: the first real run is ST-11 in Stage 5
- The workflow has not run on GitHub yet: it runs on the first push
- Session logs are copied to logs/raw/2026-11-30-stage5a/ but not scrubbed into logs/excerpts/: scrub-logs and the owner's read come before any excerpt is committed
