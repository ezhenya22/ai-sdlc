# Run report · build-story · ST-18 built: come back to my seat, merged on Ready 0 Fix

Stage 5 Build · 2026-12-02

## Yours to do

- [ ] Q-13 phone check: on a real iPhone and a real Android phone, Add to Home Screen from a seated room, then open the icon: does it open this room, and is "Continue as" offered?

## Decisions

- **Two full runs missed one NL-01 2-second check each** Recommendation: Owner (2026-12-02): clean the TEST project, then rerun; run 3 = 244 of 244, NL-01 519-902 ms (To reverse: n/a: test data only)

## Produced

| Artifact | State |
|---|---|
| `app/src/screens/Room.tsx (OwnRoom offer, InstallOffer)` | merged |
| `per-room blob manifest (start_url carries the room)` | merged |
| `app/e2e/st18-return.spec.ts (AC-18.1 to AC-18.7, NL-18)` | merged |

## Findings

- Four of seven criteria (AC-18.1, 18.2, 18.6, 18.7) passed before any ST-18 code: ST-10 built them.
- The NL-01 misses came from the TEST project growing to 23,594 guests and 44,785 trips, not from a sign-in throttle (that 2026-12-01 reading was disproved: TEST limit 2000 per hour, 120 direct sign-ups all answered in under 1 s).

## What I did NOT do

- Q-13 is open: installed-app behavior on real phones is not tested (desktop Chromium only, synthetic beforeinstallprompt).
- No cleanup after each test run: TEST will grow again (CI adds about 15,000 guests a day).
- The three review Checks (J2 icon line untested, J5 prompt() reuse, J7 dead busy flag) are carried, not fixed.
