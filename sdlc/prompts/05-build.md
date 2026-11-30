# Stage 5 kickoff prompt: the build, first three stories (30 Nov 2026)

The owner asked (30 Nov, ~10 AM PT): "why don't we do a stage 5 build and then do a broader fable audit, what do you
think?" Recommendation: yes. MS-02 to MS-04 (ST-11, ST-10, ST-01 accepted) are due 2026-11-30, MS-14 (the drop
decision) needs those three merged by 2026-12-01, and the plan has 0 days of float to go-live on 2026-12-03. The
Fable audit runs after the third merged story and covers skills, stories and the hand-offs between skills.
Then: "draft me the command line or instructions on how to do the stage 5 build".

Paste the block below as the first message of a fresh Claude Code session started in this folder.

```
App: travel. Owner: Eugene Tarasov. This is Stage 5, the build: scaffolding and CI on main first, then ST-11, ST-10, ST-01 in the slice's build order, each reviewed by a fresh context and merged on my word. Then the MS-14 forecast and the Fable audit brief.
Read CLAUDE.md, CLAUDE.local.md, assignment.local.md, sdlc/LIFECYCLE.md, docs/travel/03-mvp-slice.md (build order, definition of done, release criteria), docs/travel/adr/ (ADR-002, ADR-007, ADR-008, ADR-009 in full), program/plan.yaml (MS-02 to MS-04, MS-14, DEP-01 to DEP-04), and the three skills' SKILL.md and reference/review_rules.md (build-story, review-code, release-gate), including each "What it cannot check" list.

Part 0, decide before any code. There is no Docker and no Supabase CLI on this Mac; the Supabase project lives in the cloud (us-east-2). Tests that hit the database need a place to run, locally and in CI. Use /log-decision: propose the options (for example a local Supabase stack, a second cloud project for test and CI, or a test schema in the one project), with the tradeoff, door type and cost to reverse, and ask me. Also list what CI needs as GitHub secrets, by name only. Never print a key.

Part 1, scaffolding on main (DEP-02), never on a story branch (build-story's B12 refuses .github/ and CLAUDE.md on a story branch).
- app/: React + TypeScript + Vite PWA, DM Sans, Walmart palette as tokens only, the footer "Independent work, not affiliated with Walmart."
- supabase/: migrations folder and the Edge Function stub for Haiku extraction (ADR-009), no real data.
- Test config: Vitest with the JSON reporter; Playwright with one project whose metadata.viewportWidth is 360 and one at 1024 or more (B14, G12), axe on every page.
- scripts/check-sources.ts (every rule in policy/rules.yaml carries a source URL + section + exact quote, or the SAMPLE label; fails otherwise; policy/ is empty today, so it passes with "0 rules" until a story writes rules.yaml) and scripts/trace.ts (REQ → ST → AC → test name → commit, N of N), with their own tests. CLAUDE.md names both; neither exists yet.
- .github/workflows/app.yml: type check, vitest, Playwright with axe, check-sources, trace, on every push. The skills workflow (skills.yml) stays as it is.
- Commit on main as "Stage 5 scaffolding (DEP-02)", push, and wait for both workflows to go green on GitHub before ST-11. DEP-02 is done only then.

Part 2, the stories, one at a time: ST-11, then ST-10, then ST-01.
- /build-story on branch story/ST-nn, exactly as its SKILL.md flow says: fresh pack, a gap in the pack is a stop and a question to me (never a guess), tests named by AC id first and committed, then the code (every write is one database function), reports and 360 screenshots saved, check_story.py until 0 Fix, the record through write_record.py.
- /review-code in a fresh context (a sub-agent that did not write the code), on the story branch. Loop build-story → review-code until Ready, 0 Fix.
- ST-11 only: a second, independent review-code read by another fresh agent. If the two disagree on any rule or criterion, stop: that is a checker bug. Log it, fix the checker on main, rerun review-code's rule pass on every merged story, then go on.
- Show me each story on one page: what was built, the review status, the screenshots beside the prototype screens, and what the AI got wrong that a checker caught. Merge only on my words. After the merge, on main: commit the review record (ST-nn: review-code record), then the run reports (ST-nn: run report), as the two skills' step 11 and step 6 say.
- Keep ST-04's stop easy to show: ST-01's code is where a flag will attach (golden thread).

Part 3, after the third merged story.
- /run-program: rebuild the dashboard and the forecast for MS-14 (the drop decision), and bring me the drop question with a proposed answer.
- Draft sdlc/prompts/05f-fable-audit.md: a full adversarial audit (Fable model) of build-story, review-code and release-gate against the three real stories, their build and review records, the trace and the hand-offs between skills (where a file one skill writes is read by another). Hand it each skill's "What it cannot check" list. Do not run it; I start it.

Close: corrections for every checker finding and every correction I make, metrics, copy this session's JSONL to logs/raw/2026-11-30-stage5/, commit (ST ids in the messages) and push. Update walmart_craftdemo.md and tell me what's next.
```
