# Stage 6 kickoff prompt: release, UAT and G5 (2 Dec 2026)

Stage 5 closed on 2026-12-02: 12 of 12 stories merged, trace 12 of 12, CI green on main (Playwright 244 of 244),
DEP-03 and DEP-09 resolved (the owner is the UAT helper; he did not write the code). The owner asked to "keep going";
the lifecycle runs each stage in a fresh session, so this prompt starts Stage 6. `release-gate --no-write` on
2026-12-02 listed 13 gaps (below); they are the scope.

Paste the block below as the first message of a fresh Claude Code session started in this folder.

```
App: travel. Owner: Eugene Tarasov. This is Stage 6, release: close the release gaps, deploy MVP 1 to LIVE on my word, I run UAT, then G5 (go / no-go) on 2026-12-03. Go-live target 2026-12-03 (MS-17).
Read CLAUDE.md, CLAUDE.local.md, assignment.local.md, sdlc/LIFECYCLE.md, docs/travel/03-mvp-slice.md (release criteria RC-1 to RC-7, the UAT steps), docs/travel/adr/ADR-009 (the infra readiness table) and ADR-010 (TEST vs LIVE), program/plan.yaml (MS-15 to MS-17, MS-22, DEP-05 to DEP-08, DEP-11, DEP-14), and the release-gate skill's SKILL.md and reference/, including "What it cannot check". Run release-gate with --no-write first and show me the gap list.

Known gaps on 2026-12-02 (release-gate --no-write), each closed with its evidence file, never by editing the checker:
- RC-4 readiness lines still "planned": hosting (.github/workflows/deploy-pages.yml, DEP-06), release-freeze (docs/travel/infra/release-freeze.md + the freeze in the deploy workflow, DEP-08), abuse-caps (app/tests/security/caps.test.ts at the room's maximum, 24 seats, DEP-05), cost-caps (docs/travel/infra/cost-caps.md: I read the Claude Console spend limit back, DEP-07: ask me), row-level-security (ST-20 built the attack tests in app/tests/security/st20-seats.test.ts; the line names rls-attack.test.ts: propose the honest fix to the line, as an "after approval" note like the ones already in ADR-009, and ask me).
- RC-2/RC-5: no test, Playwright, axe or npm-audit report in docs/travel/release/evidence/. Produce them from one run of main at the release commit (Playwright with --workers=1; the TEST project is cleaned by npm run clean:test).
- RC-2: AC-04.3 was deferred to ST-03 and reads "no result". RC-3: no passing unit test whose name cites M-01. Find out why (a name, a missing test, or a real gap) and show me before changing anything.
- X1: no docs/travel/05-rollout.md. Write it (pilot, comms, training, go/no-go for wave 2, the labeled scale-out seed), review it with review-doc type rollout until 0 Fix (MS-22).
- DEP-14: check the guidelines PDF fingerprint again.

Deploy (MS-17): migrations reach LIVE only now and only on my word (ADR-010: the deploy step checks both projects list the same applied migration files). Show me the exact commands first. Never print a key. LIVE's guest limit stays 30 per hour (NL-10).

UAT (MS-15): docs/travel/uat/ — one step per acceptance criterion plus one end-to-end pass, written for me to run on LIVE from my phone and laptop. I run it; you record only what I report. Include the Q-13 check (DEP-11): Add to Home Screen on an iPhone and an Android phone, open the icon, does it open the same room and offer "Continue as".

G5 (MS-16): release-gate writes docs/travel/release/G5-evidence.md; show me the gaps and the waivers it would need. I decide go or no-go; never mark G5 passed without my words in this session.

Close: corrections for every checker finding and every correction I make, a run report per task, metrics, copy this session's JSONL to logs/raw/2026-12-03-stage6/, commit (ids in the messages) and push. Update walmart_craftdemo.md and tell me what's next (the dry runs on 6 and 7 Dec).
```
