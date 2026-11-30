# Review: docs/travel/adr

**Status: Ready** · Fix 0 · Check 0 · Note 0 · reviewed 2026-11-29

Rule pass: `log-decision/tools/check_adr.py` (exit 0) · 10 ADRs.
Quotes are checked against: docs/travel/adr/ADR-000-risk-spike-before-framing.md, docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md, docs/travel/adr/ADR-002-backend-supabase.md, docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md, docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md, docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md, docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md, docs/travel/adr/ADR-007-rooms-and-seats.md, docs/travel/adr/ADR-008-join-qr-link-installable-app.md, docs/travel/adr/ADR-009-architecture-and-infra-readiness.md.
Judgment criteria answered: 90 of 90.
Since last run: 0 new, 0 resolved.

## Passed, with the passage each pass rests on (90)

- **ADR-000 · J1** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > The riskiest unknowns surface last, when they're most expensive
- **ADR-000 · J2** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > only B retires the three lead-time risks before Day 7 and keeps the live proof the panel asked for
- **ADR-000 · J3** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > Run a one-day risk spike before Stage 1. Its only output is evidence
- **ADR-000 · J4** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > Door: two-way. The spike is throwaway; nothing in it is assumed by the PRD.
- **ADR-000 · J5** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > Harder: the spike's tools (Supabase, GitHub Pages, the domain) reach Stage 3 already measured
- **ADR-000 · J6** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > 5 of 5 messages delivered, 0.1–0.8 s from send to arrival
- **ADR-000 · J7** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > kind: decision
- **ADR-000 · J8** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > The architecture is decided in Stage 3 by
- **ADR-000 · J9** (docs/travel/adr/ADR-000-risk-spike-before-framing.md)
  > is not in the PRD and does not bind the build
- **ADR-001 · J1** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > An IDE coding agent that reads rules files from the repo (the common default on coding teams)
- **ADR-001 · J2** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > a maker never grades its own work (a fresh-context reviewer)
- **ADR-001 · J3** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > it is the only option that already does all four jobs with no new code
- **ADR-001 · J4** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > Door: two-way. The checkers are plain Python and the instructions are Markdown
- **ADR-001 · J5** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > Harder: a person must be at the terminal.
- **ADR-001 · J6** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > self-tests ran 481 of 481 checks on 2026-11-29
- **ADR-001 · J7** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > Run each stage with the owner: interview in short batches
- **ADR-001 · J8** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > kind: tool-choice
- **ADR-001 · J9** (docs/travel/adr/ADR-001-agent-harness-claude-code-skills.md)
  > it serves the process, not a requirement of the app
- **ADR-002 · J1** (docs/travel/adr/ADR-002-backend-supabase.md)
  > Firebase: Firestore with security rules, anonymous auth, listeners (the common default for realtime with guests)
- **ADR-002 · J2** (docs/travel/adr/ADR-002-backend-supabase.md)
  > Model cap and key on the server (REQ-11)
- **ADR-002 · J3** (docs/travel/adr/ADR-002-backend-supabase.md)
  > the only option already measured against NL-01 and attacked for REQ-17
- **ADR-002 · J4** (docs/travel/adr/ADR-002-backend-supabase.md)
  > Door: one-way from the first Stage 5 story.
- **ADR-002 · J5** (docs/travel/adr/ADR-002-backend-supabase.md)
  > Harder: the rules live in SQL as well as in the app
- **ADR-002 · J6** (docs/travel/adr/ADR-002-backend-supabase.md)
  > 200 concurrent realtime connections and 100 messages per second
- **ADR-002 · J7** (docs/travel/adr/ADR-002-backend-supabase.md)
  > Hold every trip, seat and history entry; decide on the server what each seat may read or write
- **ADR-002 · J8** (docs/travel/adr/ADR-002-backend-supabase.md)
  > kind: tool-choice
- **ADR-002 · J9** (docs/travel/adr/ADR-002-backend-supabase.md)
  > REQ-17 — every table has a row-level security policy keyed on the room and the seat.
- **ADR-003 · J1** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > it is a fair alternative this record does not price
- **ADR-003 · J2** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > Worst month at the caps (NL-12: $20)
- **ADR-003 · J3** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > at the caps its worst month is $4.65, so the answer to Q-11 is yes
- **ADR-003 · J4** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > Door: two-way. The model is one pinned id in one Edge Function
- **ADR-003 · J5** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > Harder: how well Haiku 5.5 reads a real agency reply is not measured
- **ADR-003 · J6** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > $0.10 per million input tokens, $0.50 per million output tokens (Haiku 5.5, prompts up to 100,000 tokens)
- **ADR-003 · J7** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > Turn one typed sentence into destination, dates, reason and cost
- **ADR-003 · J8** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > kind: tool-choice
- **ADR-003 · J9** (docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md)
  > REQ-11 — the four conditions above make the cap a hard bound on spend, not only on calls.
- **ADR-004 · J1** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > GitHub Pages with Astro for the site (considered 2026-11-28)
- **ADR-004 · J2** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > Preview of a change before it is live
- **ADR-004 · J3** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > one script is enough to turn files that already exist into pages, and the address and certificate are already proven
- **ADR-004 · J4** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > The host can change without changing the address
- **ADR-004 · J5** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > Harder: no preview address per change.
- **ADR-004 · J6** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > a soft bandwidth limit of 100 GB per month
- **ADR-004 · J7** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > the previews are the one thing Pages lacks, but they need a second account
- **ADR-004 · J8** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > kind: tool-choice
- **ADR-004 · J9** (docs/travel/adr/ADR-004-hosting-github-pages-generated-pages.md)
  > REQ-10 — the app opens from a QR code or a link at a fixed HTTPS address, with no app store.
- **ADR-005 · J1** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > B. Jest + Cypress + axe (`cypress-axe`), the long-standing default
- **ADR-005 · J2** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > Pure rules and server attacks without a browser (WE-01 to WE-11, PF-01 to PF-05, AC-20.4, AC-12.4)
- **ADR-005 · J3** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > against C it is the only option that tests the WE and PF rows and the server attacks without driving a screen
- **ADR-005 · J4** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > Tests are named by criterion id; the ids and the cases move to any runner.
- **ADR-005 · J5** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > Harder: server attacks run against the hosted project (no Docker here)
- **ADR-005 · J6** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > Claude's estimate; basis: the size of the change, no measured run yet.
- **ADR-005 · J7** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > B, Jest + Cypress: well known, but a test can't hold two screens at once
- **ADR-005 · J8** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > kind: tool-choice
- **ADR-005 · J9** (docs/travel/adr/ADR-005-test-stack-vitest-playwright-axe.md)
  > keyboard and screen-reader checks stay a UAT step by a person
- **ADR-006 · J1** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > D. The same `policy/rules.yaml` and check script; flags computed in TypeScript inside a submit Edge Function
- **ADR-006 · J2** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > Exact words and section on every flag (REQ-04)
- **ADR-006 · J3** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > Yes: the submit is a database function like every other action
- **ADR-006 · J4** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > The rules file is the source; the database rows are generated from it
- **ADR-006 · J5** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > Harder: the flag logic is in SQL, so PF tests run against the hosted database (ADR-005) rather than in memory.
- **ADR-006 · J6** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > and its threshold (9 hours, NL-14; 14 days, NL-13)
- **ADR-006 · J7** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > kind: decision
- **ADR-006 · J8** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > kind: decision version: 1
- **ADR-006 · J9** (docs/travel/adr/ADR-006-policy-rules-as-sourced-data.md)
  > the 14-day sample (NL-13) is a value in the same file, labeled SAMPLE
- **ADR-007 · J1** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > D. The room's database UUID in the link (about 122 bits); seats as in A
- **ADR-007 · J2** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > Seat reaches the installed app (AC-18.5)
- **ADR-007 · J3** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > A over D: the same answers, with a shorter link and a sparser QR code for the scan from a shared screen
- **ADR-007 · J4** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > Room codes are inside every link, QR code and room already handed out
- **ADR-007 · J5** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > Harder: the installed-app question is answered only by a test on real phones
- **ADR-007 · J6** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > (panel size: confirm — Eugene Tarasov, by 2026-12-04; PRD Q-20)
- **ADR-007 · J7** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > kind: decision
- **ADR-007 · J8** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > kind: decision version: 1
- **ADR-007 · J9** (docs/travel/adr/ADR-007-rooms-and-seats.md)
  > this record does not decide what a browser without them does; whether MVP 1 states supported browsers goes back to the PRD as a change
- **ADR-008 · J1** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > B. One address for everyone plus a short room code typed on a join screen (the common quiz-game pattern)
- **ADR-008 · J2** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > One step from a shared screen, on a phone
- **ADR-008 · J3** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > is the only option where no guest types anything, which is where the spike failed
- **ADR-008 · J4** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > Both ways in open the same link; dropping one costs nothing to the other.
- **ADR-008 · J5** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > Harder: the QR code must be readable from a shared video screen
- **ADR-008 · J6** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > about 15 minutes of agent time to add or remove a join screen and its test
- **ADR-008 · J7** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > kind: decision
- **ADR-008 · J8** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > kind: decision version: 1
- **ADR-008 · J9** (docs/travel/adr/ADR-008-join-qr-link-installable-app.md)
  > the invite screen shows the QR code and the short link, as AC-11.2 says
- **ADR-009 · J1** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > B. The app writes tables directly, guarded by row-level security policies only
- **ADR-009 · J2** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > Races: first decision stands, stale screen refused (AC-03.4, AC-03.7)
- **ADR-009 · J3** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > only a function inside the transaction can check the seat, the status and the version the screen saw at once
- **ADR-009 · J4** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > Door: one-way from the first Stage 5 story.
- **ADR-009 · J5** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > Harder: business rules are written in SQL; the reviewer of each story reads SQL as well as TypeScript.
- **ADR-009 · J6** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > a panel of up to 15 makes 30 sign-ins, the burst limit
- **ADR-009 · J7** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > kind: architecture
- **ADR-009 · J8** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > Supabase project in us-east-2 (East US, Ohio), read back from the Management API
- **ADR-009 · J9** (docs/travel/adr/ADR-009-architecture-and-infra-readiness.md)
  > This record decides how the limit is enforced, not that it exists.

