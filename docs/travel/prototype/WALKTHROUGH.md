---
doc_type: prototype
app: travel
version: 2
status: approved
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
wireframes: docs/travel/02-wireframes.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/02-wireframes.md
  - docs/travel/adr/ADR-007-rooms-and-seats.md
  - docs/travel/adr/ADR-008-join-qr-link-installable-app.md
---

# Business travel requests: prototype walkthrough (G3)

2026-11-29: G3 condition C2 (PRD v7: AC-11.2, AC-11.5, AC-11.6, AC-06.3; G3 decisions G4 and G5)

## How to run it
Open `docs/travel/prototype/index.html` in a browser at phone width, or on a phone at
eugenetarasov.com/ai-sdlc/docs/travel/prototype/ once it is pushed. It is static: no sign-in, no network, no backend,
no model, demo data only. Nothing you tap is saved. The first screen is the map: one line per path below, each opening
the path's first screen. The bar at the bottom switches between the Traveler (Avery (demo)), Manager (Jordan (demo))
and Org leader (Morgan (demo)) seats; that bar is a prototype shortcut, because in the app each window holds one seat
(ADR-007). Things a static page can only simulate (an update within 2 seconds, a refusal on the server, the model's
recorded answer, a second phone scanning the QR code) are marked "Prototype note" on the screen.

Each path is its own scenario in one demo room, opened 2026-11-29 09:58 CT under "approval required". Paths that need
"notice only" (ST-02's notice, ST-06's Montreal trip, ST-05's first change, ST-08, ST-17, ST-21's Denver trip) happen
while the rule is "notice only", from 10:15 to 10:28 CT; the lists show the room after the org leader set it back to
"approval required" at 10:28, and the rule line on each trip screen says which rule applies. One London trip carries the golden
thread; after it is Booked, ST-13 (change) and ST-19 (cancel) are two alternative endings. Every other trip belongs to
one story, so a list row always opens the trip it names.

## Paths
Path 1 is the golden thread (ST-04, one requirement end to end). Each step starts with its screen id; on the page the
id is the part of the address after `#`.

### Path 1 — ST-04 the golden thread: request → wait → decide with the flags → hand-off → confirmation → Booked
Story: ST-04 · Kind: happy · Shows: AC-04.1, AC-04.3
1. `#t-home` — Avery's window (Traveler in the bottom bar). Tap "New trip".
2. `#st01-form` — The London trip is filled in: Business class, longest segment 8 h, no cost saving, a non-US government official, 2026-12-08 to 2026-12-11, $4,200, "Supplier review". Tap "Submit request".
3. `#st01-submitted` — London is on top of My trips as "Waiting for manager". Tap the London row.
4. `#st01-trip` — Avery sees "Waiting for your manager" and three flags, each with the guideline's own words and its section. Tap "Manager" in the bottom bar.
5. `#m-home` — Jordan's Team trips: London is under "Waiting for manager" with "⚑ 3 flags". Tap it.
6. `#st04-trip` — Three flags: "Business class", "Government official" (with "This app flags it and does not decide it") and "Short notice" (with "14 days is a sample threshold. SAMPLE: configurable, not Walmart policy"). Approve is open. Tap "Approve".
7. `#st04-approved` — "Cleared to book"; the history line reads "Flags shown at the decision: Business class · Government official · Short notice". Tap "Prototype: switch to Avery's window".
8. `#st06-handoff` — The hand-off summary with "Approved by Jordan (demo) · 2026-11-29 10:15 CT", the three flags and "Booking happens at the approved agency or booking tool, not here". Tap "Copy summary".
9. `#st06-copied` — "Copied". Tap "Record the agency's confirmation".
10. `#st07-form` — Tap "Get the demo agency reply".
11. `#st07-demo` — "Demo data: not a real booking", reference DEMO-7Q4K2, booked date 2026-11-29 (today), total $4,200 (the estimated cost). Tap "Record the confirmation".
12. `#st07-booked` — "Booked". The hand-off summary stays on the trip (persona, destination, dates, business reason, class, estimated cost, "Approved by Jordan (demo) · 2026-11-29 10:15 CT", the three flags' words, "Additional approvals may be required. This app does not give them." and "Booking happens at the approved agency or booking tool, not here"), with no "Record the confirmation". The history ends with "Booked · Avery (demo) · 2026-11-29 11:40 CT · Reference DEMO-7Q4K2 · booked date 2026-11-29 · total $4,200".

### Path 2 — ST-01 request a trip
Story: ST-01 · Kind: happy · Shows: AC-01.1
1. `#t-home` — Tap "New trip".
2. `#st01-form` — Every field meets its rules. Tap "Submit request".
3. `#st01-submitted` — The trip is in My trips with "Waiting for manager", the status the org's rule gives it. Tap the London row.
4. `#st01-trip` — The history shows "Submitted · Avery (demo) · 2026-11-29 10:02 CT".

### Path 3 — ST-01 broken fields and a text that is too long
Story: ST-01 · Kind: failure · Shows: AC-01.2, AC-01.3
1. `#t-home` — Tap "New trip".
2. `#st01-form` — Tap "Prototype: submit with broken fields".
3. `#st01-errors` — Each broken field shows its message: "Needed to submit", "Start date has passed", "End date is before the start date", "Add the business reason", "Enter a cost above 0", "Enter hours above 0", "Needed for Business class". Travel class meets its rule, so it shows none; no trip is created. Tap "Submit request".
4. `#st01-form` — Tap "Prototype: a business reason over 500 characters".
5. `#st01-toolong` — The business reason shows "Use 500 characters or fewer"; nothing is saved.

### Path 4 — ST-02 approval required: the trip waits
Story: ST-02 · Kind: happy · Shows: AC-02.1, AC-02.3
1. `#t-home` — Tap "London · 2026-12-08 to 2026-12-11 · Waiting for manager".
2. `#st02-waiting` — "Waiting for your manager"; no hand-off summary is offered. Tap "Manager" in the bottom bar.
3. `#m-home` — London is under "Waiting for manager" (the app shows it within 2 seconds, without a reload).

### Path 5 — ST-02 notice only: a separate Montreal trip is cleared at once
Story: ST-02 · Kind: happy · Shows: AC-02.2
1. `#t-home` — Tap "New trip".
2. `#st01-form` — Tap "Prototype: a separate trip, Montreal, submitted after the rule became notice only".
3. `#st02-notice` — The separate Montreal trip, under the rule line "notice only": "Cleared to book" at once; the history shows "Notice sent to manager · Avery (demo) · 2026-11-29 10:25 CT". Tap "Manager" in the bottom bar.
4. `#m-home` — The Montreal notice sits under "Notices (2)".

### Path 6 — ST-02 a separate Boston trip: declined, revised and submitted again
Story: ST-02 · Kind: happy · Shows: AC-02.4
1. `#t-home` — Tap the separate Boston trip, "Boston · 2026-12-15 to 2026-12-17 · Declined".
2. `#st02-declined` — "Declined by Jordan (demo)" with "Reason: Combine it with the January visit". Tap "Revise and submit again".
3. `#st02-revise` — New dates. Tap "Submit again".
4. `#st02-resubmitted` — "Waiting for manager"; the history shows "Submitted", "Declined", then "Resubmitted · Avery (demo) · 2026-11-29 11:05 CT".

### Path 7 — ST-02 a revision that breaks a rule
Story: ST-02 · Kind: failure · Shows: AC-02.5
1. `#t-home` — Tap the separate Boston trip, "Boston · Declined".
2. `#st02-declined` — Tap "Revise and submit again".
3. `#st02-revise` — Tap "Prototype: revise with a start date that has passed".
4. `#st02-revise-error` — The start date shows "Start date has passed"; nothing is submitted and the status stays "Declined".

### Path 8 — ST-03 approve from the decision screen, then the decided list
Story: ST-03 · Kind: happy · Shows: AC-03.1
1. `#st03-trip` — London from Jordan's Manager seat (from the Map), the reason field empty. Tap "Approve".
2. `#st03-approved` — "Cleared to book" with "Approved · Jordan (demo) · 2026-11-29 10:15 CT". Tap "Back to Team trips".
3. `#st03-list` — London stays under "Decided" with "Approved by Jordan (demo) · 2026-11-29 10:15 CT".

### Path 9 — ST-03 decline, first with no reason, then with one
Story: ST-03 · Kind: failure · Shows: AC-03.2, AC-03.3
1. `#st03-trip` — London from Jordan's Manager seat (from the Map). Leave the reason empty and tap "Decline".
2. `#st03-noreason` — "Add a reason for declining"; the status does not change. Tap "Prototype: type the reason".
3. `#st03-reason` — The reason field reads "Combine it with the January visit". Tap "Decline".
4. `#st03-declined-t` — Avery's window: "Declined by Jordan (demo)" and "Reason: Combine it with the January visit", the reason Jordan typed.

### Path 10 — ST-03 refused decisions: already decided, changed meanwhile
Story: ST-03 · Kind: failure · Shows: AC-03.4, AC-03.7
1. `#st03-trip` — London from Jordan's Manager seat (from the Map). Tap "Prototype: another manager decided first".
2. `#st03-already` — "Already decided · Approved by Casey (demo) · 2026-11-29 10:14 CT"; the first decision stands. Tap "Prototype: start this scenario again".
3. `#st03-trip` — London is waiting again (a new scenario). Tap "Prototype: the traveler changed the trip meanwhile".
4. `#st03-changed` — "This trip changed. Review it again." with the current values and the change (old dates and cost, new ones, the reason); no decision is recorded.

### Path 11 — ST-03 no decision on a trip that is no longer waiting
Story: ST-03 · Kind: failure · Shows: AC-03.5
1. `#st03-trip` — London from Jordan's Manager seat (from the Map). Tap "Approve".
2. `#st03-approved` — "Cleared to book": no Approve or Decline any more. Tap "Prototype: later, when the trip is Booked".
3. `#st03-booked` — London is Booked: no Approve or Decline; a decision sent to the server is refused (a server test).

### Path 12 — ST-03 a separate Dallas trip whose start date has passed
Story: ST-03 · Kind: failure · Shows: AC-03.6
1. `#m-home` — Tap the separate Dallas trip, "Avery (demo) · Dallas · start date passed".
2. `#st03-passed` — "Start date has passed"; Approve is disabled, Decline is open. Tap "Decline".
3. `#st03-passed-declined` — "Declined" with the reason.

### Path 13 — ST-04 a cost saving stated, and a trip with no flag
Story: ST-04 · Kind: happy · Shows: AC-04.1, AC-04.2
1. `#t-home` — Tap the separate Toronto trip, "Toronto · 2027-01-11 to 2027-01-13".
2. `#st04-traveler` — Avery's own trip shows "Business class: the traveler states a cost saving" with the same words. Tap "Manager" in the bottom bar.
3. `#m-home` — Tap Riley's separate Shenzhen trip, "Riley (demo) · Shenzhen".
4. `#st04-noflags` — Business class on an 11-hour flight: "No policy flags".

### Path 14 — ST-05 the decision arrives, and the full history
Story: ST-05 · Kind: happy · Shows: AC-05.1, AC-05.2
1. `#t-home` — Tap "London · Waiting for manager".
2. `#st02-waiting` — Tap "Prototype: the manager declines now".
3. `#st03-declined-t` — The same trip now shows "Declined" and the reason, without a reload (the app does it within 2 seconds). Tap "‹ My trips".
4. `#t-home` — Tap the separate Phoenix trip, "Phoenix · Cancelled".
5. `#st05-hist-a` — One trip that lists every kind of event, oldest first, each with a persona and a time: submitted, declined, resubmitted, approved, booked, changed, confirmation replaced, notice sent, commented, change declined, cancelled. "Notice sent to manager" carries Avery's persona: her change sent it.

### Path 15 — ST-06 a separate Montreal trip, cleared by notice
Story: ST-06 · Kind: happy · Shows: AC-06.1, AC-06.2, AC-06.3
1. `#t-home` — Tap the separate Montreal trip, "Montreal · 2027-01-18 to 2027-01-20 · Cleared to book".
2. `#st06-notice` — Rule line "notice only". The hand-off summary: persona, destination, dates, business reason, travel class, estimated cost, "Notice sent to manager · Avery (demo) · 2026-11-29 10:25 CT", the government-official flag with its words, "Additional approvals may be required. This app does not give them." and "Booking happens at the approved agency or booking tool, not here". Tap "Copy summary".
3. `#st06-notice-copied` — "Copied" above the same summary.

### Path 16 — ST-06 no summary while waiting, and the copy fails
Story: ST-06 · Kind: failure · Shows: AC-06.4, AC-06.5
1. `#t-home` — Tap "London · Waiting for manager".
2. `#st02-waiting` — No hand-off summary is offered while the trip waits. Tap "‹ My trips".
3. `#t-home` — Tap the separate Montreal trip, "Montreal · Cleared to book".
4. `#st06-notice` — Tap "Prototype: the browser refuses the copy".
5. `#st06-notice-copyfail` — "Couldn't copy. Select the text and copy it by hand."; the summary stays on the screen.

### Path 17 — ST-06 a Booked trip keeps Copy summary
Story: ST-06 · Kind: happy · Shows: AC-06.1, AC-06.3
1. `#st07-booked` — The Booked London trip (end of the golden path, or from the Map): its hand-off summary stays on the trip, with "Copy summary". Tap "Copy summary".
2. `#st06-booked-copied` — "Copied" above the same summary; the trip stays "Booked".

### Path 18 — ST-07 record the confirmation the agency sent
Story: ST-07 · Kind: happy · Shows: AC-07.1, AC-07.5
1. `#st06-handoff` — The approved London trip's hand-off summary (golden path step 8, or from the Map). Tap "Record the agency's confirmation".
2. `#st07-form` — The three fields are empty: the traveler types them from the agency's reply or pastes the reply (ST-15). Tap "Get the demo agency reply".
3. `#st07-demo` — "Demo data: not a real booking", reference DEMO-7Q4K2, booked date 2026-11-29 (today), total $4,200 (the estimated cost). Tap "Record the confirmation".
4. `#st07-booked` — "Booked"; the history shows "Booked · Avery (demo) · 2026-11-29 11:40 CT · Reference DEMO-7Q4K2 · booked date 2026-11-29 · total $4,200".

### Path 19 — ST-07 no confirmation on a trip that is not cleared
Story: ST-07 · Kind: failure · Shows: AC-07.4
1. `#t-home` — Tap "London · Waiting for manager".
2. `#st02-waiting` — No "Record the confirmation" on a trip that is not "Cleared to book"; a confirmation sent to the server is refused and the status does not change (a server test).

### Path 20 — ST-07 mistakes, an empty booked date, and a separate early booking
Story: ST-07 · Kind: failure · Shows: AC-07.2, AC-07.3
1. `#st06-handoff` — The approved London trip's hand-off summary (from the Map). Tap "Record the agency's confirmation".
2. `#st07-form` — Tap "Prototype: record with mistakes".
3. `#st07-errors` — "Add the booking reference", "The booked date can't be in the future", "Enter a total above 0"; the status stays "Cleared to book". Tap "Record the confirmation".
4. `#st07-form` — Tap "Prototype: record with the booked date left empty".
5. `#st07-nodate` — "Add the booked date"; the status stays "Cleared to book". Tap "Record the confirmation".
6. `#st07-form` — Tap "Prototype: a separate Austin trip, booked before it was cleared".
7. `#st07-early` — The separate Austin trip: "Booked before it was cleared"; it counts against M-02 in the org report.

### Path 21 — ST-08 Switch the org to notice only
Story: ST-08 · Kind: happy · Shows: AC-08.1, AC-08.2, AC-08.4
1. `#o-home` — Tap "Notice only", then "Save rule".
2. `#st08-saved` — You see "Rule saved. The next trip submitted is "Cleared to book" at once." and the rule log entry "Approval required → Notice only · Morgan (demo) · 2026-11-29 10:15 CT". Tap "Simulate: switch to the Manager seat".
3. `#st08-waiting` — Team trips at 10:15: London, Toronto, Shenzhen, Nashville and Dallas stay under "Waiting for manager (5)", each marked "Submitted when approval was required". Tap "Rule log".
4. `#st08-log` — The Manager's rule log, oldest first: "Room opened with Approval required · Morgan (demo) · 2026-11-29 09:58 CT", then "Approval required → Notice only · Morgan (demo) · 2026-11-29 10:15 CT", then "Notice only → Approval required · Morgan (demo) · 2026-11-29 10:28 CT", with the SAMPLE label.

### Path 22 — ST-08 The traveler sees the rule a change would follow
Story: ST-08 · Kind: happy · Shows: AC-08.3
1. `#st08-saved` — Tap "Simulate: switch to the Manager seat".
2. `#st08-waiting` — Tap "Simulate: switch to Avery's Traveler seat".
3. `#st08-trav` — Avery's waiting trip shows the current rule "Notice only" with "SAMPLE: configurable, not Walmart policy" and "Submitted when approval was required".

### Path 23 — ST-09 Read the org report
Story: ST-09 · Kind: happy · Shows: AC-09.1, AC-09.2, AC-09.3, AC-09.4, AC-09.5
1. `#o-home` — Tap "Org report".
2. `#st09-report` — M-01, M-02 and M-03 with their targets, the number of decisions and requests waiting (0: every seeded request is already decided), each labeled "Demo data". The `#` values are placeholders until the seed exists. Tap "Simulate: a manager approves a live request".
3. `#st09-live` — "From ## decisions · Demo data + 1 live": one decision more, M-01 recomputed in place. Tap "Back to the report".
4. `#st09-report` — Tap "Show the worked-example fixture".
5. `#st09-empty` — "No wait to measure", "No booked trips yet", "No finished trips yet", with no number. Tap "Back to the report".
6. `#st09-report` — Tap "Scroll to the end: trips by status".
7. `#st09-end` — Counts by status only; no trip, destination, business reason or cost. Tap "Back to the top".
8. `#st09-report` — Tap "Simulate: switch to the Manager seat".
9. `#st09-seeded` — The seeded trip "Sam (demo) · Kansas City" carries the label "Demo data" in the Manager's list.

### Path 24 — ST-10 Join the room from a second phone
Story: ST-10 · Kind: happy · Shows: AC-10.1, AC-10.3, AC-10.4
1. `#st11-invite` — On the Invite screen, tap "Simulate: a second phone scans this QR".
2. `#st10-scan` — The room opens in the phone's browser: "Pick a seat" with Traveler and Manager only, no sign-up and no app store. Tap "Traveler".
3. `#st10-persona` — The phone gets its own invented persona: "You are Taylor (demo), Traveler." Nothing was asked. Tap "Go to My trips".
4. `#st10-mytrips` — Taylor's first screen, My trips: "No trips yet." Tap "Simulate: open the room link in a second window".
5. `#st10-window2` — The second window is offered Traveler and Manager again; window 1 keeps Traveler · Taylor (demo). Tap "Traveler".
6. `#st10-persona2` — "You are Quinn (demo), Traveler." Window 1 keeps its own seat and persona. Tap "Go to My trips".
7. `#st10-mytrips2` — Quinn's My trips: "No trips yet."

### Path 25 — ST-10 Join from a laptop by the chat link
Story: ST-10 · Kind: happy · Shows: AC-10.2
1. `#st11-invite` — Tap "Simulate: a laptop opens the link from the chat".
2. `#st10-laptop` — The same room (same code) opens and asks you to pick a seat. Tap "Traveler".
3. `#st10-persona` — You see "You are Taylor (demo), Traveler."

### Path 26 — ST-10 Joining goes wrong
Story: ST-10 · Kind: failure · Shows: AC-10.5, AC-10.6, AC-10.7
1. `#o-home` — Under "Simulate (prototype only)", tap "When joining goes wrong (ST-10, ST-11)".
2. `#st10-refusals` — Tap "Simulate: a room that closed or never existed".
3. `#st10-closed` — You see "This room has closed" and no trip, persona or other room. Tap "Open my own room".
4. `#o-home` — Tap "When joining goes wrong (ST-10, ST-11)" again.
5. `#st10-refusals` — Tap "Simulate: 30 new guests already joined this hour".
6. `#st10-limit` — You see "Too many people joined in the last hour. Try again in a few minutes." and no seat is taken. Tap "Back".
7. `#st10-refusals` — Tap "Simulate: all 24 seats are taken".
8. `#st10-full` — You see "This room is full. Ask the person who invited you to open a new room." and "Continue as" still lists Traveler · Avery (demo).

### Path 27 — ST-11 Open a room and invite a second phone
Story: ST-11 · Kind: happy · Shows: AC-11.1, AC-11.2, AC-11.5
1. `#o-home` — You hold the org-leader seat (Morgan (demo)) of a new room: "Your demo room is ready, with its seeded demo history." and the rule "Approval required" with "SAMPLE: configurable, not Walmart policy". Tap "Invite".
2. `#st11-invite` — You see the room code `7KQ2 M9XA 4P3D R8TN`, the QR code placeholder, the short link and "Copy link"; both the code and the link open this same room. Tap "Copy link".
3. `#st11-copied` — "Copied": the short link is now on this device's clipboard (the prototype really copies it; nothing leaves the device). If the browser refuses, the prototype opens `#st11-copyfail` instead (Path 28).

### Path 28 — ST-11 A guest can't take the org-leader seat, a room closes after 30 days, and the copy is refused
Story: ST-11 · Kind: failure · Shows: AC-11.3, AC-11.4, AC-11.6
1. `#st10-refusals` — Tap "Simulate: a guest who joined by link asks for the org-leader seat".
2. `#st11-guest` — Only Traveler and Manager are offered: "Only Traveler and Manager. The org-leader seat belongs to the guest who opened the room." Tap "Simulate: back to the joining cases" (the bottom bar is the prototype's seat switch; a guest has no org-leader seat, so use "Map" there, not "Org leader").
3. `#st10-refusals` — Tap "Simulate: a room opened 30 days ago".
4. `#st11-closed` — You see "This room has closed"; its trips, personas and history were deleted. Tap "Open my own room".
5. `#o-home` — Morgan's Org screen. Tap "Invite".
6. `#st11-invite` — Tap "Prototype: the browser refuses the copy".
7. `#st11-copyfail` — You see "Couldn't copy. Select the text and copy it by hand."; the short link stays on the screen.

### Path 29 — ST-12 Under the caps the call is made
Story: ST-12 · Kind: happy · Shows: AC-12.1, AC-12.5
1. `#st14-ask` — Tap "Ask the assistant".
2. `#st14-filled` — The call is made and the fields are filled. The prototype note says both server counts rose by one, and that on a new UTC day the count starts from 0 and the call is made the same way.

### Path 30 — ST-12 The assistant is resting, or the text is out of bounds
Story: ST-12 · Kind: failure · Shows: AC-12.2, AC-12.3, AC-12.6
1. `#st14-ask` — Tap "Simulate: Avery has used 10 calls today (UTC)".
2. `#st12-resting` — You see "The assistant is resting. Fill the form by hand." and the typed sentence is still there. Tap "Back to the new trip form".
3. `#st14-ask` — Tap "Simulate: all guests together reached 200 calls today".
4. `#st12-global` — Riley (demo), a brand-new guest, gets the same message on a first ask. Tap "Back to the new trip form".
5. `#st14-ask` — Tap "Simulate: ask with an empty sentence".
6. `#st12-empty` — You see "Use 1 to 500 characters"; no call is made and no count rises.

### Path 31 — ST-12 A pasted reply over 4,000 characters
Story: ST-12 · Kind: failure · Shows: AC-12.6
1. `#st15-paste` — On Avery's cleared London trip (a different screen from the New trip form), tap "Simulate: paste a reply over 4,000 characters".
2. `#st12-paste-long` — You see "Use 1 to 4,000 characters"; no call is made.

### Path 32 — ST-13 change a Booked trip, and the manager approves the change
Story: ST-13 · Kind: happy · Shows: AC-13.1, AC-13.6
1. `#st07-booked` — The Booked London trip (end of the golden path, or from the Map). Tap "Change trip".
2. `#st13-form` — New dates 2026-12-09 to 2026-12-12, with the business reason "Supplier review moved by a day". Tap "Save change".
3. `#st13-cc04` — "Change the booking at the agency after your manager approves the change"; "Waiting for manager"; the history shows the old dates, the new dates and the reason; DEMO-7Q4K2 is "Replaced". Tap "Prototype: the manager approves the change".
4. `#st13-recleared` — "Cleared to book" again; a new confirmation DEMO-M4V8C with booked date 2026-11-30. Tap "Record the confirmation".
5. `#st13-rebooked` — "Booked" with "Booked before it was cleared", because 2026-11-30 is before the clearance on 2026-12-01.

### Path 33 — ST-13 the flags follow the new values
Story: ST-13 · Kind: happy · Shows: AC-13.5
1. `#m-home` — Tap the separate Seattle trip, "Avery (demo) · Seattle · changed to Business class".
2. `#st13-flags` — The history shows "Submitted", then "Class: Economy → Business" with the reason, and the trip now carries the "Business class" flag that the new values give.

### Path 34 — ST-13 the other rows of the change table, and a declined change
Story: ST-13 · Kind: happy · Shows: AC-13.1, AC-13.7
1. `#st07-booked` — The Booked London trip. Tap "Change trip".
2. `#st13-form` — Tap "Prototype: the same change if the org rule were notice only".
3. `#st13-cc05` — Rule line "notice only": "Change the booking at the agency too"; "Cleared to book" with a new notice; DEMO-7Q4K2 "Replaced". Tap "‹ Change London".
4. `#st13-form` — Tap "Prototype: a separate Atlanta trip that was Cleared to book".
5. `#st13-cc02` — The separate Atlanta trip is back to "Waiting for manager", with the old cost, the new cost and the reason. Tap "‹ Change London".
6. `#st13-form` — Back on London, tap "Save change".
7. `#st13-cc04` — Tap "Prototype: the manager declines the change".
8. `#st13-declined` — "Change declined" with the reason; the trip is back to its last cleared values and shows confirmation DEMO-7Q4K2 with no label, no longer "Replaced".

### Path 35 — ST-13 a trip that has started, or was declined, can't be changed
Story: ST-13 · Kind: failure · Shows: AC-13.2
1. `#t-home` — Tap the separate Dallas trip, "Dallas · 2026-11-27 to 2026-11-28".
2. `#st13-dallas` — Tap "Change trip".
3. `#st13-started` — "This trip has started. It can't be changed here."; nothing changes. Tap "‹ My trips".
4. `#t-home` — Tap the separate Boston trip, "Boston · Declined".
5. `#st02-declined` — No "Change trip": a declined trip offers "Revise and submit again" instead.

### Path 36 — ST-13 a change with no reason or a broken value
Story: ST-13 · Kind: failure · Shows: AC-13.3, AC-13.4
1. `#st07-booked` — The Booked London trip. Tap "Change trip".
2. `#st13-form` — Tap "Prototype: save with no reason".
3. `#st13-noreason` — "Add the business reason"; nothing changes. Tap "Save change".
4. `#st13-form` — Tap "Prototype: end date before the start date".
5. `#st13-badvalue` — "End date is before the start date"; nothing changes.

### Path 37 — ST-14 The assistant fills the form from a sentence
Story: ST-14 · Kind: happy · Shows: AC-14.1, AC-14.5
1. `#st14-ask` — On the New trip form, the sentence "Bentonville, Dec 8 to 10, supplier review, about $900" is typed. Tap "Ask the assistant".
2. `#st14-filled` — Destination "Bentonville", start 2026-12-08, end 2026-12-10, business reason "supplier review" and cost 900 are filled, each marked "Check this". Nothing is submitted. Tap "Prototype shortcut: show all five confirmed".
3. `#st14-confirmed` — All five fields read "✓ Confirmed". Tap "Submit".
4. `#st14-submitted` — The trip is "Waiting for manager" and shows the short-notice flag, the same flag the same values give when typed by hand.

### Path 38 — ST-14 Submit before confirming
Story: ST-14 · Kind: failure · Shows: AC-14.2
1. `#st14-ask` — Tap "Ask the assistant".
2. `#st14-filled` — Tap "Submit" without confirming every field.
3. `#st14-unconfirmed` — You see "Confirm the highlighted fields"; no trip is created and two fields still say "Check this".

### Path 39 — ST-14 The sentence names no cost, or the model fails
Story: ST-14 · Kind: failure · Shows: AC-14.3, AC-14.4
1. `#st14-ask` — Tap "Simulate: the sentence names no cost".
2. `#st14-nocost` — The estimated-cost field is empty and says "Not found in your sentence". Tap "Back to the new trip form".
3. `#st14-ask` — Tap "Simulate: the model errors or takes over 8 seconds".
4. `#st14-error` — You see "The assistant couldn't read that. Fill the form by hand."; the sentence is still there and the fields are empty for typing.

### Path 40 — ST-15 The assistant reads the agency's reply
Story: ST-15 · Kind: happy · Shows: AC-15.1
1. `#st15-paste` — The demo agency reply is pasted. Tap "Ask the assistant".
2. `#st15-filled` — Booking reference DEMO-7Q4K2, booked date 2026-11-29 and total 4,200 are filled, each marked "Check this"; nothing is recorded yet. Tap "Prototype shortcut: show all three confirmed".
3. `#st15-confirmed` — All three read "✓ Confirmed". Tap "Record the confirmation".
4. `#st15-recorded` — The trip is "Booked" and the history shows the reference, date and total.

### Path 41 — ST-15 The reply lacks a reference, the model fails, or a field is unconfirmed
Story: ST-15 · Kind: failure · Shows: AC-15.2, AC-15.3, AC-15.4
1. `#st15-paste` — Tap "Simulate: a reply with no booking reference".
2. `#st15-noref` — The reference field is empty and says "Not found in the reply". Tap "Back".
3. `#st15-paste` — Tap "Simulate: the model errors or takes over 8 seconds".
4. `#st15-error` — You see "The assistant couldn't read that. Fill the fields by hand."; the pasted text is still there. Tap "Back".
5. `#st15-paste` — Tap "Ask the assistant".
6. `#st15-filled` — Tap "Record the confirmation" before confirming every field.
7. `#st15-unconfirmed` — You see "Confirm the highlighted fields"; the status stays "Cleared to book".

### Path 42 — ST-16 A booking that cost more than the estimate
Story: ST-16 · Kind: happy · Shows: AC-16.1, AC-16.2
1. `#m-home` — From the Manager seat (Jordan (demo)), under "Decided", tap "Avery (demo) · Chicago · ⚑ Booked total above the estimate".
2. `#st16-over` — Avery's Chicago trip was cleared at $900 and booked at $1,050. You see "Booked total is above the cleared estimate" with "SAMPLE: configurable, not Walmart policy"; the trip stays "Booked". Tap "Compare: the same trip booked at $900".
3. `#st16-equal` — The same trip booked at $900: "No policy flags".

### Path 43 — ST-17 The manager comments on a notice
Story: ST-17 · Kind: happy · Shows: AC-17.1
1. `#m-home` — From the Manager seat, in the notice-only window (10:15 to 10:28 CT), under "Notices", tap "Avery (demo) · Denver · Notice sent to manager · 2026-11-29 10:20 CT".
2. `#st17-notice` — Avery's Denver trip: "Submitted" and "Notice sent to manager", each with Avery (demo) and 10:20 CT, and no Approve or Decline. The comment is typed. Tap "Send comment".
3. `#st17-sent` — Now on Avery's screen: the history shows "Commented · Jordan (demo) · 2026-11-29 10:26 CT" with the comment; the trip stays "Cleared to book" and still shows its hand-off summary.

### Path 44 — ST-17 An empty comment
Story: ST-17 · Kind: failure · Shows: AC-17.2
1. `#m-home` — Under "Notices", tap "Avery (demo) · Denver · Notice sent to manager · 2026-11-29 10:20 CT".
2. `#st17-notice` — Tap "Simulate: send an empty comment".
3. `#st17-empty` — You see "Write a comment first"; nothing is sent.

### Path 45 — ST-18 Come back to my seat
Story: ST-18 · Kind: happy · Shows: AC-18.1, AC-18.2, AC-18.3, AC-18.4, AC-18.5, AC-18.6
1. `#o-home` — Tap "Come back to my seat (ST-18)".
2. `#st18-start` — Tap "Simulate: reload the page".
3. `#st18-reload` — Avery's 11 trips, and "The page was reloaded: Avery (demo) keeps the Traveler seat and her trips." Tap "Back to the come-back cases".
4. `#st18-start` — Tap "Simulate: close the window, open the room link again".
5. `#st18-continue` — "Continue as" offers Traveler · Avery (demo). Tap it.
6. `#st18-reload` — The same seat and trips are back. Tap "Back to the come-back cases".
7. `#st18-start` — Tap "Simulate: the room's opener opens the app with no room link".
8. `#st18-own-room` — "Continue as Org leader · Morgan (demo)" is offered before any new room. Tap it.
9. `#o-home` — Tap "Come back to my seat (ST-18)".
10. `#st18-start` — Tap "Simulate: offered "Add to Home Screen"".
11. `#st18-install` — "Add to Home Screen" and "Not now", with the written iPhone steps. Tap "Add to Home Screen".
12. `#st18-icon` — Opened from the icon: the same room and "Continue as Traveler · Avery (demo)", no new room.

### Path 46 — ST-18 Another device and a browser with several seats
Story: ST-18 · Kind: failure · Shows: AC-18.6, AC-18.7
1. `#st18-start` — Tap "Simulate: open the link on another device".
2. `#st18-other` — No "Continue as"; "Pick a seat". Tap "Traveler".
3. `#st18-new-persona` — "You are Rowan (demo), Traveler." Avery's trips are not in the list. Tap "Back to the come-back cases".
4. `#st18-start` — Tap "Simulate: this browser holds 2 seats, none open".
5. `#st18-two` — "Continue as" lists Manager · Jordan (demo), then Traveler · Avery (demo), newest first, and "Take a new seat". Tap "Back to the come-back cases".
6. `#st18-start` — Tap "Simulate: all 3 seats are open in other windows".
7. `#st18-three` — "This browser already holds 3 seats in this room. Use one of its windows."

### Path 47 — ST-19 Cancel a Booked trip
Story: ST-19 · Kind: happy · Shows: AC-19.1
1. `#st19-cancel` — Avery's Booked London trip (an alternative ending of the golden thread). The reason "Supplier review moved to January" is typed. Tap "Cancel the trip".
2. `#st19-cancelled` — The trip is "Cancelled", you see "Cancel the booking at the agency too", and the history ends with "Cancelled · Avery (demo)" and the reason. Tap "Switch: see the manager's screen".
3. `#st19-manager` — Jordan (demo) sees the same London trip's cancellation and its reason; the record stays readable.

### Path 48 — ST-19 Cancel refused
Story: ST-19 · Kind: failure · Shows: AC-19.2, AC-19.3
1. `#st19-cancel` — On the London trip, tap "Simulate: cancel with no reason".
2. `#st19-noreason` — You see "Add the business reason"; the trip stays "Booked". Tap "Back".
3. `#st19-cancel` — Tap "Open a different trip: Avery's declined Boston trip (no cancel offered)".
4. `#st19-declined` — A different trip: Avery's Boston trip (2026-12-15 to 2026-12-17), declined by Jordan (demo) with "Combine it with the January visit". It offers no "Cancel the trip"; nothing changes.

### Path 49 — ST-20 A seat is refused what it may not do
Story: ST-20 · Kind: failure · Shows: AC-20.1, AC-20.2, AC-20.3
1. `#o-home` — Tap "What a seat may not do (ST-20)".
2. `#st20-start` — Tap "Simulate: a Traveler opens a link to the org report".
3. `#st20-trav-report` — "Your seat can't do this" and none of the report's data. Tap "Simulate: back to the refusal cases".
4. `#st20-start` — Tap "Simulate: the Org leader opens a link to a trip".
5. `#st20-org-trip` — "Your seat can't do this"; the org leader reads totals only. Tap "Simulate: back to the refusal cases".
6. `#st20-start` — Tap "Simulate: a Traveler opens another traveler's trip".
7. `#st20-other-trip` — "You can't open this trip" and none of its details. Tap "Simulate: back to the refusal cases".
8. `#st20-start` — Tap "Simulate: a Manager reads a traveler's trip".
9. `#st20-team-trip` — Riley's Shenzhen trip is shown to the Manager seat with the org rule line and Approve and Decline open: within its reach, so not refused.

### Path 50 — ST-21 A short drop shows nothing
Story: ST-21 · Kind: happy · Shows: AC-21.3
1. `#st16-over` — Tap "Simulate: Casey (demo)'s connection drops for 10 seconds". This moves to Casey (demo)'s Team trips.
2. `#st21-blip` — No notice was shown; the list shows the current status without a reload.

### Path 51 — ST-21 The screen goes stale and comes back
Story: ST-21 · Kind: failure · Shows: AC-21.2
1. `#st16-over` — Tap "Simulate: Casey (demo)'s Team trips loses the live connection for 30 seconds". This moves to a different seat: Casey (demo), a second manager.
2. `#st21-notlive` — Casey's Team trips shows "Not live. Reconnecting." above "Waiting for manager (7)", the same rows as the Manager list. Tap "Simulate: the connection comes back".
3. `#st21-back` — The notice is gone and Avery's London trip has moved under "Decided" with Jordan's approval, without a reload.

### Path 52 — ST-21 Offline on submit
Story: ST-21 · Kind: failure · Shows: AC-21.1
1. `#st14-ask` — On Avery's New trip form, tap "Simulate: you are offline and tap Submit".
2. `#st21-offline` — A different trip is typed (Phoenix). You see "You're offline. Nothing is saved until you're back."; what was typed stays and nothing is sent later without a new tap.

### Path 53 — ST-21 A save that fails, then one retry
Story: ST-21 · Kind: failure · Shows: AC-21.4
1. `#st16-over` — Tap "Simulate: Casey (demo)'s Team trips loses the live connection for 30 seconds".
2. `#st21-notlive` — Tap "Simulate: the connection comes back".
3. `#st21-back` — Tap "Open Riley (demo) · Nashville". This opens a different trip: Riley's Nashville request.
4. `#st21-decide` — The reason is typed in "Reason (needed to decline, optional to approve)". Tap "Decline".
5. `#st21-savefail` — You see "Couldn't save. Try again."; the reason stays and the status is the last one the server confirmed. Tap "Decline" again.
6. `#st21-saved` — The Nashville trip is "Declined" by Casey (demo) with one history entry.

## Questions for the owner at G3
- The 10 Stage 3 ADRs (ADR-000 to ADR-009) are approved at this gate: approve them as written, or name the one to reopen.
- The Open questions of `02-wireframes.md` (each with a proposed answer at the gate): a "Copy link" button on the
  Invite screen; a persona on "Notice sent to manager"; "Copy summary" on a Booked trip; "Open a new room" next to
  "Continue as" (AC-18.3); whether the traveler also sees the booked-total flag (AC-16.1). All answered at G3 as
  proposed; the first three are built (G3 condition C2, PRD v7).
- Every Design note in `02-wireframes.md` is a choice the PRD does not make: accept them as a set, or name the ones to change.
- Does the walkthrough order (map first, golden thread as path 1) work for the panel, or should the app open on a seat screen?

## Not in this prototype
- A real room, sign-in, seat or persona: the bottom bar switches seats; in the app a seat belongs to a window (ADR-007).
- Saved data and live updates between devices: Stage 5 builds them on Supabase; the risk spike proved two devices in
  one room (ADR-000).
- The model: the assistant screens show the recorded answer the tests replay (ST-14, ST-15); no call is made.
- A real QR code: the Invite screen shows a placeholder box; the QR is drawn in the browser in Stage 5 (ADR-008).
- The seeded history's real values: the org report shows placeholders until the seed and its hand-checked expected
  values exist (PRD Dependencies).
- The non-goals: booking or paying in the app, notifications by email or chat, company sign-in, spend reporting.
- The build check of AC-04.4 (scripts/check-sources.ts), the release check of AC-09.6 and the requests sent straight
  to the server (AC-12.4, AC-20.4): they have no screen; tests prove them in Stage 5.
