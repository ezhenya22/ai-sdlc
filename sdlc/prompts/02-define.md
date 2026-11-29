# Stage 2 kickoff prompt (verbatim, 28 Nov 2026)

Pasted as the first message of a fresh Claude Code session started in this folder.

```
/write-prd
App: travel. Owner: Eugene Tarasov.
Brief: docs/travel/00-brief.md (approved at G1). Carry the conditions C1–C3 from docs/travel/gates/G1.md.
Read assignment.local.md and CLAUDE.local.md first.
The PRD must cover request, approve AND book (the book step = hand-off to the approved agency + confirmation recorded; the app never books).
It's a Zoom panel: panelists must be able to join from their own phones or laptops (QR on screen + a link for the Zoom chat, both carrying the room; installable PWA, no app store). Make that a Must.
Also a Must: a server-side model-call cap (daily + per guest), checked before any Haiku call.
The program rail (CLAUDE.local.md rule 8) is lifecycle-level: don't add it to the PRD.
We're moving fast: ask in batches of 3–5 questions, and propose an answer for each that I can accept or edit.
Write docs/travel/01-prd.md, then run review-doc on it with a fresh-context reviewer. Loop until 0 Fix, then ask me for G2.
After G2: write docs/travel/gates/G2.md with my words, a run report, the metrics entry, copy this session's JSONL to logs/raw/2026-11-28-stage2/, and commit (ST/REQ ids in the message) and push.
```
