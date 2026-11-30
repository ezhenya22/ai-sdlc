# Review: docs/travel/03-mvp-slice.md (v2)

**Status: Ready** · Fix 0 · Check 5 · Note 0 · reviewed 2026-11-30

Rule pass: `slice-mvp/tools/check_slice.py` (exit 0) · 12 stories in · Must in 10 of 13 · UAT 61 of 61.
Quotes are checked against: docs/travel/03-mvp-slice.md.
Judgment criteria answered: 9 of 9.
Since last run: 2 new, 8 resolved.

## Check (5)

- **S03 · REQ-05** — Must REQ-05 is only partly in MVP 1: ST-21 waits for "Release 2".
  Suggested: Not a defect: the owner signs each Must that waits at G4, and the G4 record lists it with its reason.
- **S03 · REQ-08** — Must REQ-08 is out of MVP 1: ST-08 waits for "Release 2".
  Suggested: Not a defect: the owner signs each Must that waits at G4, and the G4 record lists it with its reason.
- **S03 · REQ-11** — Must REQ-11 is out of MVP 1: ST-12 waits for "Release 2, with ST-14".
  Suggested: Not a defect: the owner signs each Must that waits at G4, and the G4 record lists it with its reason.
- **S03 · REQ-12** — Must REQ-12 is out of MVP 1: ST-13, ST-19 wait for "CR-01 after G4: if the owner accepts its computed impact, ST-13 joins MVP 1 as a".
  Suggested: Not a defect: the owner signs each Must that waits at G4, and the G4 record lists it with its reason.
- **J7 · G5 can be decided from the release criteria** — The new fallback line covers only the end-to-end pass. If no UAT helper is named by 2026-12-02, the 61 per-criterion UAT steps that the first release criterion requires "run by a non-builder" have no runner. The fallback runner is the product owner, who also holds the Build lead role (WS-02) under Roles, and the line gives no reason why his run is still an independent check. So G5 would be decided on a criterion that cannot be met as written.
  > the product owner runs the end-to-end pass and the waiver of the  (docs/travel/03-mvp-slice.md)
  Suggested: - If no UAT helper is named by 2026-12-02, the product owner runs every UAT step and the end-to-end pass. Because he also holds the Build lead role (WS-02), the waiver of the non-builder rule is recorded in the G5 record with this reason and shown on the program board, and the fresh-context review-code records stand as the independent check (owner's decision, 2026-11-30).

## Passed, with the passage each pass rests on (8)

- **J1** (docs/travel/03-mvp-slice.md)
  > ST-09 never drops: G1 condition C1 needs M-01 computed
- **J2** (docs/travel/03-mvp-slice.md)
  > every step a guest takes on the request, approve, book path
- **J3** (docs/travel/03-mvp-slice.md)
  > ST-13 joins MVP 1 as a 13th story and the CR amends this slice
- **J4** (docs/travel/03-mvp-slice.md)
  > AC-04.3's test is written with ST-04 and passes when ST-03 merges
- **J5** (docs/travel/03-mvp-slice.md)
  > a larger panel shares seats on the presenter's screen instead of opening a second room
- **J6** (docs/travel/03-mvp-slice.md)
  > holds a 360 CSS pixel screenshot of each new screen beside the prototype screen it matches
- **J8** (docs/travel/03-mvp-slice.md)
  > Rows PM-03, PM-07, PM-08, PM-10, PM-11, PM-14, PM-15, PM-16 and PM-18 have no screen in MVP 1
- **J9** (docs/travel/03-mvp-slice.md)
  > Engineers are never asked to absorb it silently.

