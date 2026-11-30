# Review: program/plan.yaml

**Status: Ready** · Fix 0 · Check 3 · Note 0 · reviewed 2026-11-30

Rule pass: `run-program/tools/check_plan.py` (exit 0) · 22 milestones.
Quotes are checked against: program/plan.yaml.
Judgment criteria answered: 7 of 7.
Since last run: 2 new, 2 resolved.

## Check (3)

- **PR16 · MS-17** — The go-live date rests on milestones with no committed date: MS-22.
  Suggested: Close those confirms first; until then the go-live forecast is a floor, not a date.
- **J5 · Need dates leave room** — DEP-12 is needed 2026-12-02, the same day as MS-13 (ST-09) that uses it and the same day DEP-09 first names the UAT helper who owes it, so ST-09 has no time to use checked values; DEP-03, DEP-06, DEP-07, DEP-08 and DEP-14 are likewise needed on G5's own date (2026-12-03), and DEP-08 and DEP-14 are also promised that day, on the zero-float path.
  > The seed's M-01, M-02 and M-03 values, worked out by hand and checked by someone other than the builder (G1 condition C1)  (program/plan.yaml)
  Suggested:   - id: DEP-09
    need: 2026-12-01
    promise: "confirm — Product owner, by 2026-12-01"
    status: open
  - id: DEP-12
    need: 2026-12-01
    promise: "confirm — UAT helper, by 2026-12-01"
# or, if the owner keeps 2026-12-02: say in MS-13 that ST-09 merges against unchecked values and the check lands before MS-15
- **J6 · Every date has a source** — DEP-14 was added after the owner committed the plan's dates on 2026-11-30, and its source (PRD Dependencies) gives only a need date, so its promise of 2026-12-03 is nobody's recorded word yet, and it sits on G5's zero-float path.
  > The guidelines PDF still public and unchanged, its fingerprint checked again at release (PRD Dependencies)  (program/plan.yaml)
  Suggested:     promise: "confirm — Product owner, by 2026-12-02"
    status: open
# or keep promise: 2026-12-03 and record the owner's words for it in the G4 record

## Passed, with the passage each pass rests on (5)

- **J1** (program/plan.yaml)
  > name: Platform operations (CloudOps, DevOps, SecOps)
- **J2** (program/plan.yaml)
  > Panel walkthrough held at the confirmed timeslot
- **J3** (program/plan.yaml)
  > QR code scanned from a video-call screen share by a second device (dry run 1)
- **J4** (program/plan.yaml)
  > The deploy workflow publishes the app and the generated site to eugenetarasov.com/ai-sdlc
- **J7** (program/plan.yaml)
  > G4 scope and program plan locked

