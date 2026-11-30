# Stage 4 kickoff: G3's open items, the MVP 1 slice, the program plan and gate G4 (29 Nov 2026)

This stage started differently from Stages 1 to 3b. The owner did not paste a prompt. He opened a fresh session in
this folder and chose option 1, "Start Stage 4 now", on the start page. His words:

> "run stage 4 here. I'll do the fable check in another window, unless fable check can hold off till later, as i'm
> almost out of week's use of fable tokens (93% used, resets Dec 1s in two days)"

The session then followed the brief below. It was written at the start of the session and saved before any work, so
it can be reused as the paste-in prompt the next time this stage runs.

```
/slice-mvp
App: travel. Owner: Eugene Tarasov. This is Stage 4: G3's two open items first, then the MVP 1 slice, then the program plan, then gate G4.
Read assignment.local.md and CLAUDE.local.md first, then docs/travel/gates/G3.md (conditions C1 to C4).

Part 0, G3 conditions.
- C1: PRD v7. AC-11.2 gets a "Copy link" button with "Copied" and "Couldn't copy. Select the text and copy it by hand."; AC-06.3 covers "Cleared to book" or "Booked". Rerun the PRD rule checks, regenerate 01-prd.json, then review-doc with a fresh-context reviewer. Loop until 0 Fix. Bring v7 back to me for approval: that is G2 addendum 3.
- C2: after v7, redraw the ST-05, ST-06, ST-11 and ST-13 frames and update the prototype (Copy link, Copy summary on Booked, the traveler's persona on "Notice sent to manager", no "in force" label). Rerun coverage and the rule checks.

Part 1, the slice (/slice-mvp). Propose a cut that a person can finish end to end, aimed at about 6 stories, keeping the golden thread ST-04 in. Interview me in two rounds of 3 to 5 questions, each with a proposed answer. Every Must that waits needs my reason and the wave it moves to. UAT steps from check_slice.py --uat-stub, run by someone who did not build it. Run check_slice.py until Rules pass, then review-doc with a fresh-context reviewer. Loop until 0 Fix.

Part 2, the plan (/plan-program). Draft program/plan.yaml from the slice's build order, the ADR readiness lines and the gates. Interview me in short batches with proposed answers. Owners are roles; a date nobody committed to stays open. Run check_plan.py, critical_path.py, the judgments, then build the dashboard and the nudge drafts (never send).

Gate G4. Show me the slice, the plan, the critical path and every Must that waits, on one page. Wait for my words. Then write docs/travel/gates/G4.md with my words, the reviews, what I decided or overturned and the conditions carried forward. CR-01 (the held ST-13 defect) is raised right after G4.

Close: run reports, the metrics entries, corrections, copy this session's JSONL to logs/raw/2026-11-29-stage4/, commit (ST ids in the message) and push. Tell me the next session is Stage 5.
```
