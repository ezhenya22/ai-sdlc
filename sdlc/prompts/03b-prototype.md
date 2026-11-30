# Stage 3b kickoff prompt: wireframes, prototype and gate G3 (verbatim, 29 Nov 2026)

Pasted as the first message of a fresh Claude Code session started in this folder, after Stage 3a is committed.

```
/draw-wireframes
App: travel. Owner: Eugene Tarasov. This is Stage 3b: wireframes, then the clickable prototype, then gate G3.
PRD: docs/travel/01-prd.md (v6, approved). Decisions: docs/travel/adr/ (read the index first; the rooms record says how seats and "Continue as" work).
Read assignment.local.md and CLAUDE.local.md first.

Part 1, wireframes. One lo-fi frame per story, 21 of 21, phone size first. Every acceptance criterion is either shown in a frame or listed as not shown with its reason. Start with ST-04 (policy flags with their source): it is the walkthrough's golden thread, so show me that frame before you draw the rest. Run coverage and the rule checks, then review-doc with a fresh-context reviewer. Loop until 0 Fix.

Part 2, prototype (/build-prototype). A clickable prototype from the frames that I can open on my phone and click through: request → wait or cleared → decide with the policy flag → hand-off to the agency → confirmation recorded → Booked, plus joining a room from a second device. Demo data only, nothing leaves the device, no 3D phone. Write the walkthrough document, run the rule checks, then review-doc with a fresh-context reviewer. Loop until 0 Fix.

Gate G3. Give me the link and the walkthrough paths, and wait while I click through it. Then write docs/travel/gates/G3.md with my words, the reviews, the conditions carried forward and what I decided or overturned.

Close: run reports, the metrics entries, corrections, copy this session's JSONL to logs/raw/2026-11-29-stage3b/, commit (ST ids in the message) and push. Tell me the next session is Stage 4.
```
