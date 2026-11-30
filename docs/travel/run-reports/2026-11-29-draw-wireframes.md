# Run report · draw-wireframes · 21 lo-fi frames, one per story, ST-04 first; three review rounds to Ready

Stage 3b Design + prototype · 2026-11-29

## Yours to do

- [ ] C1: PRD v7 (Copy link on Invite, Copy summary on Booked), re-reviewed, before G4
- [ ] C2: redraw ST-05, ST-06, ST-11, ST-13 after v7

## Decisions

- **Flag layout, history line, home screens and seat line (round 1)** Recommendation: accepted by the owner: "ok" (To reverse: change the ST-04 frame and the design note)
- **How the 21 frames were drawn** Recommendation: ST-04 by the coordinator and shown first; the other 20 by three parallel drawing agents with one shared style block (To reverse: draw serially)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/02-wireframes.md` | v3, approved at G3; coverage table script-written |
| `docs/travel/wireframes/ST-01 … ST-21 (21 frames)` | grayscale, system font, 390 x 844, tagged |

## Findings

- Coverage 21 of 21 stories; 86 of 97 criteria drawn, 11 not drawn with a reason (build, release and server checks, timings); 0 unaccounted.
- The fresh reviewer's round 1 found Fix 1 + Check 5 + 10 extra defects; most extras were one demo trip drawn with different data in different frames, the cost of drawing in parallel without a shared data registry.
- A generator regenerated over a hand fix once ("Record confirmation"): fixes now go into the generator.

## What I did NOT do

- The six open questions were answered at G3, but the two that change the PRD (Copy link, Copy summary on Booked) are not drawn yet: they wait for PRD v7 (C1, C2)
- No frame for a desktop layout: the app is one phone-width column on a laptop (design note)
- The frames were not checked with a screen reader; accessibility is judged here and measured by axe in Stage 5
