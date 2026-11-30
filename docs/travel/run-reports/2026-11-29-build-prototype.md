# Run report · build-prototype · Clickable static prototype: 130 screens, 52 walkthrough paths; four review rounds to Ready

Stage 3b Design + prototype · 2026-11-29

## Yours to do

- [ ] C4: open eugenetarasov.com/ai-sdlc/docs/travel/prototype/ on a phone over cellular and confirm it loads (by 2026-12-02)
- [ ] C2: after PRD v7, the prototype gains Copy link, Copy summary on Booked, the notice persona and drops "in force"

## Decisions

- **Role switching** Recommendation: a bottom bar labeled on screen as a demo seat switch; in the app each window holds one seat (ADR-007) (To reverse: open each seat on its own start screen)
- **One demo world** Recommendation: a trip registry: one owner per trip, one rule timeline (notice only 10:15 to 10:28 CT), every list showing the same rows (To reverse: one scenario per path with no shared data)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/prototype/index.html, styles.css, app.js, manifest.webmanifest, icon.svg` | static, no network, demo data only; approved at G3 |
| `docs/travel/prototype/WALKTHROUGH.md` | 52 paths (25 failure), map screen first; approved at G3 |

## Findings

- Rule checks: Fix 0; 21 of 21 stories; 130 of 130 screens reachable; 92 of 97 criteria walked (the other 5 have no screen).
- The reviewer caught a Must broken by a fix (round 2: removing a link left Booked trips without their hand-off summary, AC-06.1) and a seat rule shown wrong (round 1: a second window got the first window's persona).
- Served by GitHub Pages from the repo; the build machine's network resets TLS to the domain, so the live page was verified by build status, not by loading it.

## What I did NOT do

- No backend, sign-in, model call or real QR code: those are Stage 5
- The live URL was not loaded from this machine (C4)
- No axe scan or keyboard pass on the prototype; Stage 5 measures accessibility
- The 88 PT07 Checks on the required label "SAMPLE: configurable, not Walmart policy" were not silenced: the checker flags the word outside the footer, and the label is PRD text
