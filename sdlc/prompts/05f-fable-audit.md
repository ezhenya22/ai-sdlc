# Stage 5f prompt: an adversarial audit of the three Stage 5 skills, run in Fable (drafted 30 Nov 2026)

The owner asked for it in the Stage 5 kickoff (`sdlc/prompts/05-build.md`, Part 3): "a full adversarial audit (Fable
model) of build-story, review-code and release-gate against the three real stories, their build and review records,
the trace and the hand-offs between skills (where a file one skill writes is read by another). Hand it each skill's
'What it cannot check' list. Do not run it; I start it." It was agreed on 30 Nov (~12:15 AM PT) as follow-up (1) of
Stage 5a, after the threat-model stop rule: the checkers guard against an honest but fallible builder; deliberate
evasion is logged as a documented limit, not fixed.

What the audit has to work with (all on `main` when this prompt is run):
- Three merged stories, built and reviewed in the Stage 5 session of 30 Nov: ST-11 (3 review rounds; round 1 read
  twice, independently, and the two reads disagreed on J1, J2, J3, which led to the rubric calibration in `6c81dba`),
  ST-10 (2 rounds) and ST-01 (5 rounds: three Fixes the form had hidden on the server or in the request key). Their build records `docs/travel/build/ST-nn.build.json`, review records
  `docs/travel/reviews/code/ST-nn.review.json`, test reports and screenshots under `docs/travel/build/ST-nn/`, run
  reports under `docs/travel/run-reports/`, and the corrections they produced in `sdlc/corrections.jsonl`.
- The earlier rounds' review records are not in git (a Needs-work round commits nothing, review-code step 6); the
  session's raw logs are in `logs/raw/2026-11-30-stage5/` (local, gitignored) if the owner wants them read.
- release-gate has never run on real evidence: no UAT record, no G5 evidence yet. Its audit is against fixtures and
  against what the three real stories already give it (review records, reports, trace).

Start it in a fresh Claude Code session in this folder, on the Fable model, then paste the block below:

```bash
cd ~/Personal/Walmart_CraftDemo && claude --model claude-fable-5-2
```

```
App: travel. Owner: Eugene Tarasov. This is the Stage 5f audit: a full adversarial audit of the three Stage 5 skills (build-story, review-code, release-gate) against the three real merged stories (ST-11, ST-10, ST-01), their records, the trace and the hand-offs between skills. You audit; you do not fix. Every finding goes to a report I decide on.

Threat model (my decision, 30 Nov): the checkers guard against an honest but fallible builder, not an attacker. A realistic miss (a mistake an honest builder or reviewer would make, and the checker lets through) is a Fix or a Check. Deliberate evasion (crafting input to fool a check) is a Note, logged as a documented limit. Say which is which for every finding.

Read first, in full: CLAUDE.md, sdlc/LIFECYCLE.md, sdlc/ids.md, docs/travel/03-mvp-slice.md (build order, definition of done, release criteria), and for each of the three skills its SKILL.md, HOWTO.md, reference/review_rules.md and (review-code) reference/rubric_code.md. Then read each skill's own list of what it cannot check, word for word, and treat every line as a claim to test, not a given:
- build-story: .claude/skills/build-story/reference/review_rules.md, section "What it cannot check (review-code and people do)"
- review-code: .claude/skills/review-code/reference/review_rules.md, section "What the script cannot see"
- release-gate: .claude/skills/release-gate/reference/review_rules.md, section "What it cannot check"
For each line: is it true (the tool really cannot), is someone downstream really checking it (the skill or person the line hands it to), and is anything missing from the list that the tool also cannot see?

Part 1, the three real stories. For ST-11, ST-10 and ST-01, read the pack, the build record, the committed review record, the diff (git diff <base>..<head> from the record), the migrations and the tests. Rerun the rule passes yourself, read-only, into a scratch folder (never docs/): build-story's check_story.py at each story's merged head, review-code's check_code.py with a fresh --reviewer-session, and _shared/ac_tests.py and _shared/test_report.py on each story's reports. Then hunt for what all of them passed but should not have:
- a test named for a criterion or row that does not assert its Then (rubric J1, with its calibration lines);
- a "no" refused only on screen (J3), a write that is not one database function or can run twice (J4), a read that row-level security lets through for the wrong seat (the x-seat header in ST-01's acting_seat());
- a screen that differs from its prototype screen with no ADR (J2), a not_done that hides something (J8);
- anything the three stories' review rounds disagreed on or let slide as a Check that should have been a Fix.
Also check what the build session itself flagged as limits: Web Locks and duplicated tabs (ST-10 J5, carried to ST-18), deleted guest sign-ins (ST-11 J5), test files serialized because rooms close globally, the test project's sign-in limit, screenshots taken by an env switch, reports produced locally rather than by CI.

Part 2, the hand-offs. List every file one skill writes and another reads, and test each contract with a real or fixture case:
- build-story writes docs/<app>/build/ST-nn.build.json (+ reports, screenshots, pack) → review-code reads it (K-rules) → release-gate reads review-code's ST-nn.review.json (status, counts.fix) and the reports;
- review-code's record is written untracked on the story branch and committed on main after the merge (step 6) → build-story's B08 reads it at the next story's base;
- run reports and metrics/run_metrics.json (both skills, on main after the merge) → run-program's dashboard and the MS-14 forecast;
- scripts/trace.ts reuses _shared/ac_tests.py and _shared/test_report.py → release-gate's trace criterion; does trace.ts's "commit starts with the story id" rule agree with build-story B07 and review-code's commit rule?
- the story pack (_shared/story_pack.py) read by both builder and reviewer; the PRD JSON twin (prd_json.py --check).
For each: does the reader validate what the writer promises, does a change to one side break the other silently, and what happens when the file is missing, stale, uncommitted or from another story.

Part 3, release-gate dry run. It has never seen real evidence. Run it read-only against the repo as it stands (3 of 12 stories merged, no UAT record, no rollout) into a scratch folder and check that it says gap, never met, for everything missing, and that every met it prints rests on a file you can open. Check its G12 width rule against app/playwright.config.ts, its trace rule against scripts/trace.ts, and its readiness rule against ADR-009 and ADR-010 (readiness.py --gate).

Rules for you:
- Never edit a skill, a record, the app or the PRD. Write only to a scratch folder, plus the two report files below.
- Every finding: skill, rule or criterion id, grade (Fix, Check, Note), realistic or evasion, the file and line, a reproduction (a command, a fixture, or the record and quote that shows it), and the change you suggest. No finding without a reproduction.
- Compare against what the skill claims, not what you would have designed.
- Measure your own run: wall-clock minutes and tokens if known.

Write docs/travel/reviews/audit/2026-12-01-stage5-skills-audit.md (and .json with the same findings) and tell me, in this order: the Fix count per skill, the top five findings in plain words with an example each, which "cannot check" lines turned out false or unowned, and which hand-off contracts can break silently. Do not commit; I read it first.
```

After the audit: each finding the owner accepts becomes a fix on main in a separate session (the skills' own builders),
logged in `sdlc/corrections.jsonl`; after any checker fix, review-code's rule pass reruns on every merged story
(the Stage 5a follow-up (2)).
