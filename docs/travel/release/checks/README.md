# Automated runs of the UAT checklist on the live app

`scripts/live-checklist.mjs` drives the live app with a script (Chromium) through the steps of the UAT plan and saves
what it saw here. **It is not UAT.** UAT is run by a person who did not build the app, and only that person's results
go in `docs/travel/uat/uat-record.md`. This run answers one question: do the checklist's steps pass on the live app?

| Run | Steps | Passed on the live app | Passed in the release test report | Failed | Not run |
|---|---|---|---|---|---|
| `live-checklist-2026-12-05.json` | 62 | 48 | 12 | 0 | 2 |
| `live-checklist-2026-12-09.json` (after CR-03 and CR-04: the folded demo history, the shorter trip screen, the Travel class hint; button press states, the booking card and its early-date warning, the org report in plain words) | 62 | 48 | 12 | 0 | 2 |

- "Passed in the release test report" are the steps the UAT plan itself reads from the test report (a room that is 30
  days old, a full room, a refused copy, requests sent straight to the server).
- Not run: steps 58 and 59 need real phones (the install prompt belongs to the phone's browser).
- Step 7: the script decodes the QR code from the Invite screen. Scanning it through a video call needs a person.
- Step 25: RF-12 cannot be left blank on the revise form (it opens with the saved answer); the script checks the answer
  is kept, as the browser test of the same name does.
- The run made one demo room with about 20 demo trips and one more room for the seeded numbers, from five guest
  sign-ins (the live limit is 30 new guests per hour).
