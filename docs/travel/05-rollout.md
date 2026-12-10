---
doc_type: rollout
app: travel
version: 2
status: draft
owner: Eugene Tarasov
sources:
  - docs/travel/00-brief.md
  - docs/travel/01-prd.md
  - program/plan.yaml
---

# Business travel requests: rollout

MVP 1 runs on demo data only. Its first real users who did not build it are the interview panel (WS-05), joining one
room from their own devices during the walkthrough. That session is the pilot. Wave 2 is the labeled scale-out seed in
`.claude/skills/run-program/examples/wave2-seed.yaml`: four invented teams in three time zones, shown to explain how the
program would scale. It is not a commitment, a real team or a real person.

## Pilot org
| Item | Value |
|---|---|
| Pilot org(s) | One room on eugenetarasov.com/ai-sdlc/app/, opened by the product owner for the walkthrough; seeded demo org, rule "approval required" (SAMPLE: configurable, not Walmart policy) |
| Why them | The panel are the first people who did not build the app, they use their own phones and laptops (the PRD's install and join path), and the session has a fixed start and end |
| People in the pilot | The panel plus the product owner; a room holds 24 seats (NL-17), so the panel's size must fit: confirm — Panel lead, by 2026-12-04 (DEP-10, PRD Q-20) |
| Start | The walkthrough timeslot: Monday 2026-12-14, 1:00 to 3:00 PM Central, on Zoom (DEP-13; confirmed 2026-12-07) |
| End | The end of the walkthrough session for active use; the room closes by itself 30 days after it opened (NL-09) |
| Pilot owner (role) | Product owner |

## Comms
| When | Audience | Message | Channel | Owner |
|---|---|---|---|---|
| Walkthrough start, minute 0 (walkthrough date: 2026-12-14, confirmed 2026-12-07) | Panel | The room's QR code on the shared screen and its short link in the meeting chat; "open it on your phone, no sign-up, no app store" | Video-call screen share and chat | Product owner |
| Walkthrough, act 1, minutes 0 to 5 (walkthrough date: 2026-12-14, confirmed 2026-12-07) | Panel | Pick Traveler or Manager; every name is invented and every record is demo data | Spoken, on the shared screen | Product owner |
| Within 1 day after the walkthrough (walkthrough date: 2026-12-14, confirmed 2026-12-07) | Panel | Thank-you note with the site link and how to give feedback after the session | Email through the recruiter | Product owner |
| Before wave 2 go-live, with training and comms ready by 2027-03-31 (seed MS-08) | Travelers and managers in each of the three wave 2 orgs (seed) | What changes: requests, decisions and hand-offs move into the app; booking stays with the approved agency | Each org's own team channel, from the comms copy the product owner approves (seed DEP-07) | Enablement lead (WS-09, seed) |

## Training
| When | Who | What | Format | Owner |
|---|---|---|---|---|
| Walkthrough, act 1, minutes 0 to 5 (walkthrough date: 2026-12-14, confirmed 2026-12-07) | Panel as travelers | Submit a trip and read its policy flags with their source | Live, guided on the shared screen (panel's time zone, inferred as America/Chicago: confirm — Panel lead, by 2026-12-04) | Product owner |
| Walkthrough, act 1, minutes 0 to 5 (walkthrough date: 2026-12-14, confirmed 2026-12-07) | Panel as managers | Approve or decline with a reason; see the traveler's screen update within 2 seconds | Live, guided on the shared screen (panel's time zone, inferred as America/Chicago: confirm — Panel lead, by 2026-12-04) | Product owner |
| Before wave 2 go-live, ready by 2027-03-31 (seed MS-08) | Travelers and managers in each of the three wave 2 orgs, by each org's time zone: confirm — Enablement lead, by 2027-03-15 (seed) | The same two paths, plus the hand-off summary and recording the agency's confirmation | One recorded 10-minute walkthrough plus one live session per org time zone, in that zone's working hours | Enablement lead (WS-09, seed) |

## Metric baseline and target
| Id | Metric | Baseline | Target | Measured by |
|---|---|---|---|---|
| M-01 | Median business days from request submitted to the manager's decision, in orgs that require approval | Not measured yet: confirm — the panel (asked by the product owner in the walkthrough), by 2026-12-04 | 1 business day or less (owner's target, not a Walmart figure) | The org report (ST-09), computed from each room's history; in the pilot it reads demo data and proves the computation, not the outcome |

## Feedback loop
| Channel | Read by (role) | Cadence | Lands in |
|---|---|---|---|
| The panel's annotations and questions during the walkthrough | Product owner | Same day, after the session | A change request (CR-nn in program/plan.yaml) the product owner decides, or a bug on a story branch |
| A wrong check or a missed finding seen in the session | Product owner | Same day, after the session | sdlc/corrections.jsonl, one entry each |
| The thank-you note's replies | Product owner | Once, within 3 days of the walkthrough | A change request (CR-nn) or no action, with the reason in the run report |

## Go / no-go for the next wave
| # | Criterion | Threshold | Measured from |
|---|---|---|---|
| 1 | UAT passed | 61 of 61 steps plus the end-to-end pass | docs/travel/uat/uat-record.md |
| 2 | Every story reviewed by a fresh context | 0 Fix in 12 of 12 review records | docs/travel/reviews/code/ |
| 3 | Live updates fast enough | NL-01: every 2-second check passes in the release run, 0 misses | docs/travel/release/evidence/playwright*.json |
| 4 | No seat sees what it may not | 0 failures of the PM-01 to PM-20 cases | docs/travel/release/evidence/vitest*.json |
| 5 | The pilot room held the panel | 0 refused joins below 24 seats during the walkthrough | The product owner's note after the session |
| 6 | The metric can be computed | M-01 shown in the org report with its baseline confirmed | The org report and the brief |

## Rollback
The product owner decides. Turning the pilot off takes minutes: set the repository variable DEPLOY_LIVE to "off" and
redeploy the previous Pages deployment from GitHub, or, if the app itself misbehaves during the walkthrough, switch to
the recorded full pass and the offline org-report snapshot (MS-19). Records in flight are demo data in the live
project: they stay, nobody acts on them, and the room closes by itself after 30 days (NL-09). No real booking is ever
made by the app, so nothing outside it needs undoing.

## Open questions
- The panel's size, people and devices, so the room's 24 seats hold everyone: confirm — Panel lead, by 2026-12-04.
- The walkthrough timeslot, which also sets the release freeze: answered. Monday 2026-12-14, 1:00 to 3:00 PM Central, on Zoom (confirmed 2026-12-07); the release freeze starts Sunday 2026-12-13, 1:00 PM Central.
- M-01's baseline at Walmart today: confirm — the panel (asked by the product owner in the walkthrough), by 2026-12-04.
