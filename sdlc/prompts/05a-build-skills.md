# Stage 5a kickoff prompt: the Stage 5 and Stage 6 skills, built in parallel (30 Nov 2026)

The owner's go came at gate G4 preparation, answer S5 on the Stage 4 page ("OK" to "Go"). It is dependency DEP-01 in
`program/plan.yaml`: owed by the Product owner to App build, needed 2026-11-30, before the first story (ST-11).
Paste the block below as the first message of a fresh Claude Code session started in this folder, in a second
terminal, while the Stage 4 session closes G4.

```
App: travel. Owner: Eugene Tarasov. This is Stage 5a: the skills Stage 5 and Stage 6 run on. No app code in this session.
Read CLAUDE.md, CLAUDE.local.md, assignment.local.md, sdlc/LIFECYCLE.md, docs/travel/03-mvp-slice.md (definition of done, release criteria, UAT plan) and docs/travel/adr/ADR-009 (infra readiness) first.

Work in a git worktree so the Stage 4 session's tree is never touched:
  git worktree add ../ai-sdlc-build -b stage5a-skills
Commit on that branch only. Do not merge to main; the owner merges after his OK.

Build three skills in the shape of the nine that exist (SKILL.md with the "why", inputs, outputs, flow, what it enforces, honesty rules, anti-patterns, files; HOWTO.md; assets/; tools/ with self-tests; reference/review_rules.md; examples/perfect and examples/broken):
1. build-story (maker). One story at a time from the slice's build order: reads the story pack (_shared/story_pack.py), writes tests named by AC id (and row id where a criterion cites a table) before the code, one database function per write (ADR-009), commits that cite the ST id. It never reviews its own work and never marks a story done.
2. review-code (checker). Runs in a fresh context, never the author. Rule pass in code: every AC of the story has a test named for it, tests pass, the trace for the story reads N of N, no secret patterns, the screen exists in the prototype or an ADR covers the difference; then judgment criteria a fresh reviewer answers with quotes verified against the diff. Fix / Check / Note, like review-doc.
3. release-gate (checker, G5). Verifies the slice's release criteria: UAT record (one step per AC, run by a non-builder, plus the end-to-end pass; the S4 waiver recorded when it applies), the trace, the M-01 unit test (G1 condition C1), every ADR-009 readiness line except preview-deploys done with its evidence file, axe 0 violations, npm audit 0 high. It never says "go": it prints the evidence, the owner decides.

Also: move the readers in check_prototype, coverage, check_slice, check_adr and check_doc onto _shared/prd.py (G2 owed item 1), give prd_json.py --check a caller in CI (item 2), and add tests for the three hand-verified fixes listed in walmart_craftdemo.md (the 29 Nov ~5 PM resume block).

Run every skill's self-test with python3 -I; all suites green. Then one fresh-context reviewer per new skill (review the SKILL.md against its tools: does the tool enforce what the SKILL.md claims?). Loop until 0 Fix.

Close: run report per skill in docs/travel/run-reports/, metrics entries, corrections, owner cards for the three skills in ~/Personal/Resume/Walmart_CraftDemo_Owner_Cards.html, copy this session's JSONL to logs/raw/2026-11-30-stage5a/, commit on the branch, push the branch, and tell me it is ready to merge.
```
