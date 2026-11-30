# Run report · log-decision · Ten decision records (ADR-000 to ADR-009), two review rounds to Ready

Stage 3a Decide · 2026-11-29

## Yours to do

- [ ] Read the ten ADRs at G3 (Stage 3b) and approve or overturn them; they stay draft until then
- [ ] Q-13: test on your iPhone and one Android phone whether the seat survives into the installed app (by 2026-12-02)
- [ ] Q-20: the panel size, from the coordinator (by 2026-12-04)
- [ ] Read back the Claude Console spend limit for the model workspace, at or below $20 a month (by 2026-12-02)

## Decisions

- **Model and Q-11** Recommendation: Claude Haiku 5.5, pinned; worst month $4.65 at the caps (Haiku 4.5 would be $46.50); counted before the call, retries off, max_tokens 400, instructions under 1,500 tokens (To reverse: a new ADR superseding ADR-003)
- **Rooms and seats (Q-13)** Recommendation: 16-character code (about 80 bits), 24 seats a room, 3 seats a browser, Continue as lists seats no open window uses; installed-app survival measured, not assumed (To reverse: change NL-17 / NL-18 in the PRD and ADR-007)
- **Architecture** Recommendation: reads through row-level security, every write one database function per action (seat + status + screen version in one transaction), one Edge Function for the model (To reverse: a new architecture ADR before the first Stage 5 story (about 15 minutes before, about 4 hours after MVP 1))
- **Q-12 and Q-18** Recommendation: 30 new guests per hour per network address (Supabase's rule, read back from the project); 500 characters for free text (To reverse: NL-10 / NL-16 in the PRD)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/adr/ADR-000 … ADR-009 (10 files) + README.md (script-written index)` | ADR-000 approved (format only); ADR-001 to ADR-009 draft; rule checks pass; review Ready · Fix 0 · Check 0 · 90 of 90 |
| `docs/travel/infra/supabase-settings.json` | read back from the Supabase Management API (region us-east-2, anonymous sign-ins 30 per hour); non-secret fields only |
| `docs/travel/infra/threat-model.md` | 11 threats, each with its answer and its proof |
| `docs/travel/reviews/adr.review.md / .json` | Ready · Fix 0 · Check 0 |
| `.claude/skills/log-decision/SKILL.md` | new honesty rule: size work at the measured pace (owner's correction) |

## Findings

- Before the interview ADR-000 failed the rule checks with Fix 7 (no header); after the reformat, Fix 0 with the decision unchanged.
- Review round 1 (two fresh-context reviewers, 45 rows each): Fix 1 (ADR-000 read as setting a product rule, 'every screen shows the room name') and 14 Checks (missing rivals: a UUID code, flags in an Edge Function, another vendor; unsourced panel size; a wrong skill count). Round 2: Fix 0, Check 3, among them a wrong argument the maker had written (the sign-in limit does not bound code guesses). Rounds 2b to 4 re-judged only the rows that changed after later edits: one of them (round 3) caught the maker again, when a late ADR-007 edit decided where a PRD requirement stops applying (Web Locks); routed back to the PRD as a confirm, then 0. Final merge: Ready · Fix 0 · Check 0 · 90 of 90.
- The owner corrected the maker's effort sizes twice; the rule now lives in log-decision.
- Readiness: 3 of 13 done (region, keep-alive, threat model), 9 planned by 2026-12-01 to 2026-12-03, 1 n/a (Pages has no preview deploys).

## What I did NOT do

- No ADR is approved except ADR-000: their gate is G3 in Stage 3b
- None of the 9 planned readiness lines is built (no CI, deploy workflow, attack tests, secret scan, Dependabot)
- Prices of other vendors' models were not checked (ADR-003 says so)
- The installed-app question (Q-13) was not tested on a phone
- Rounds 2 and later were judged by the round-1 reviewers re-reading, not by new agents
