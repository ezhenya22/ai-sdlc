# Run report · skill-fixes · Review findings on the six skills fixed, re-attacked by a fresh reviewer

Stage Skill build (between G2 and Stage 3) · 2026-11-29

## Yours to do

- [ ] Paste sdlc/prompts/03a-decide.md into a fresh Claude Code session in this folder (Stage 3a: decisions, Q-11, Q-12, Q-13, Q-18, Checks 1-2, PRD v6)
- [ ] Still owed by you: UAT / dry-run helper (by 2026-12-02), panel-day place with solid internet (by 2026-12-04)

## Decisions

- **A PRD cites a row prefix no table declares (ZZ-02): Check or Fix?** Recommendation: Fix (P13), because the shared reader the build tools use refuses it; review-doc's own P09 still grades it a Check (To reverse: Relax _shared/prd.py to accept an undeclared prefix; the P09 Check then stands alone)
- **Commit now, or after every reader moves onto _shared/prd.py?** Recommendation: Commit now: P13 makes review-doc refuse what the shared reader refuses, which is what Stage 3a's PRD v6 review needs; the migration is the next commit, on its own branch (To reverse: Hold the commit until the migration lands)

## Produced

| Artifact | State |
|---|---|
| `.claude/skills/* (8 skills + _shared)` | fixed, 481 of 481 checks pass |
| `docs/travel/01-prd.json` | generated from PRD v5 by _shared/prd_json.py |
| `sdlc/corrections.jsonl` | +4 entries (reviews A, B, C, re-review) |

## Findings

- The build session closed with four fix agents still running; two were half done (the shared reader refused the real PRD; the dashboard crashed on a None or date field)
- The re-review found the main gap: the shared PRD reader existed but nothing read through it, so review-doc could pass a PRD the build tools refuse. Rule P13 closes that at the gate

## What I did NOT do

- The four other PRD readers (check_prototype, coverage, check_slice, check_adr) are not yet moved onto _shared/prd.py: G2 owed item 1 is still open
- Nothing runs prd_json.py --check yet (owed item 2 is half wired)
- B5: 'Me' or 'WS-02 Data lead' still pass as a non-builder UAT runner; the footer `x` is only a W11 Check
- The three post-review fixes (D10 ADR-folder evidence, null CR changes, slice answer-by date) were verified by hand, not added to the test suites
- build-story, review-code and release-gate are not built; owner cards not written
- The coordinator session's JSONL is not yet copied to logs/raw/
