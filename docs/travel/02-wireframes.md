---
doc_type: wireframes
app: travel
version: 4
status: approved
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
frames: docs/travel/wireframes
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md
  - docs/travel/adr/ADR-007-rooms-and-seats.md
  - docs/travel/adr/ADR-008-join-qr-link-installable-app.md
---

# Business travel requests: wireframes

This version was updated on 2026-11-29, after gate G3, to meet that gate's condition C2: the frames now match PRD v7, in which the criteria AC-11.2, AC-11.5, AC-11.6 and AC-06.3 changed, and they apply G3 decisions G4 and G5. Here "G4" and "G5" are the numbers of two decisions taken at gate G3, not gates.

## Summary
21 stories, 21 frames, one per story, each a set of phone states at 390 x 844 in grayscale and the system font. Every
acceptance criterion of PRD v7 is drawn or listed as not drawn with its reason; the table below is counted by the
script from the frames' own tags. Look first at ST-04 (the golden thread: each policy flag with the guideline's own
words), then at the refusal and error states in ST-03, ST-10, ST-18 and ST-20, then at the Design notes: they list
every choice the frames make that the PRD does not, for the owner to accept or change at G3. Lo-fi on purpose: these
settle content and flow, not visual design.

## Coverage
<!-- coverage:start (written by .claude/skills/draw-wireframes/tools/coverage.py; do not edit by hand) -->
| Story | Frame | AC shown | Not shown (why) |
|---|---|---|---|
| ST-01 Request a trip | [ST-01-request-a-trip.html](wireframes/ST-01-request-a-trip.html) | AC-01.1, AC-01.2, AC-01.3 | — |
| ST-02 Know whether I wait or can book | [ST-02-wait-or-book.html](wireframes/ST-02-wait-or-book.html) | AC-02.1, AC-02.2, AC-02.3, AC-02.4, AC-02.5 | — |
| ST-03 Decide a request | [ST-03-decide-a-request.html](wireframes/ST-03-decide-a-request.html) | AC-03.1, AC-03.2, AC-03.3, AC-03.4, AC-03.6, AC-03.7 | AC-03.5: The screens offer no Approve or Decline on a trip in that status, as state 7 shows untagged; a request sent anyway is refused on the server, the status does not change and nothing is recorded, which a test proves. |
| ST-04 See policy flags with their source | [ST-04-policy-flags-with-source.html](wireframes/ST-04-policy-flags-with-source.html) | AC-04.1, AC-04.2, AC-04.3 | AC-04.4: It is a build check with no screen; scripts/check-sources.ts fails and names the rule, and the walkthrough shows that terminal output, not an app screen. |
| ST-05 Follow my trip without asking | [ST-05-follow-my-trip.html](wireframes/ST-05-follow-my-trip.html) | AC-05.1, AC-05.2 | — |
| ST-06 Hand the cleared trip to the agency | [ST-06-hand-off-to-agency.html](wireframes/ST-06-hand-off-to-agency.html) | AC-06.1, AC-06.2, AC-06.3, AC-06.4, AC-06.5 | — |
| ST-07 Record the agency's confirmation | [ST-07-record-confirmation.html](wireframes/ST-07-record-confirmation.html) | AC-07.1, AC-07.2, AC-07.3, AC-07.5 | AC-07.4: The screens offer no Record the confirmation on a trip in that status, as state 6 shows untagged; a request sent anyway is refused on the server, the status does not change and nothing is recorded, which a test proves. |
| ST-08 Set my org's rule | [ST-08-set-my-org-rule.html](wireframes/ST-08-set-my-org-rule.html) | AC-08.1, AC-08.2, AC-08.3, AC-08.4 | — |
| ST-09 See my org's numbers | [ST-09-see-my-org-numbers.html](wireframes/ST-09-see-my-org-numbers.html) | AC-09.1, AC-09.2, AC-09.3, AC-09.4, AC-09.5 | AC-09.6: It is a release check with no screen; the check compares the computed M-01, M-02 and M-03 with the values recorded next to the seed and names the measure that differs, in the terminal. |
| ST-10 Join from my own device | [ST-10-join-from-my-own-device.html](wireframes/ST-10-join-from-my-own-device.html) | AC-10.1, AC-10.2, AC-10.3, AC-10.4, AC-10.5, AC-10.6, AC-10.7 | — |
| ST-11 Open a room and invite others | [ST-11-open-a-room-and-invite.html](wireframes/ST-11-open-a-room-and-invite.html) | AC-11.1, AC-11.2, AC-11.3, AC-11.4, AC-11.5, AC-11.6 | — |
| ST-12 Keep model spend capped | [ST-12-keep-model-spend-capped.html](wireframes/ST-12-keep-model-spend-capped.html) | AC-12.1, AC-12.2, AC-12.3, AC-12.6 | AC-12.4: A request sent straight to the server bypasses every screen; the refusal is a server rule a test proves.; AC-12.5: The reset at the start of a UTC day is a clock rule a test proves; the screen is the same as state 1. |
| ST-13 Change a trip | [ST-13-change-a-trip.html](wireframes/ST-13-change-a-trip.html) | AC-13.1, AC-13.2, AC-13.3, AC-13.4, AC-13.5, AC-13.6, AC-13.7 | — |
| ST-14 Describe my trip in a sentence | [ST-14-describe-trip-in-a-sentence.html](wireframes/ST-14-describe-trip-in-a-sentence.html) | AC-14.1, AC-14.2, AC-14.3, AC-14.4 | AC-14.5: It is an equality between two paths (assistant-filled and hand-typed) that a test proves; the flags themselves look as in the ST-04 frame.; AC-14.6: What the request to the model contains is a server-side fact a test proves by inspecting the request; no screen shows it. |
| ST-15 Paste the agency's reply | [ST-15-paste-agency-reply.html](wireframes/ST-15-paste-agency-reply.html) | AC-15.1, AC-15.2, AC-15.3, AC-15.4 | — |
| ST-16 Know when a booking cost more | [ST-16-booking-cost-more.html](wireframes/ST-16-booking-cost-more.html) | AC-16.1, AC-16.2 | — |
| ST-17 Comment on a notice | [ST-17-comment-on-a-notice.html](wireframes/ST-17-comment-on-a-notice.html) | AC-17.1, AC-17.2 | — |
| ST-18 Come back to my seat | [ST-18-come-back-to-my-seat.html](wireframes/ST-18-come-back-to-my-seat.html) | AC-18.1, AC-18.2, AC-18.3, AC-18.4, AC-18.5, AC-18.6, AC-18.7 | — |
| ST-19 Cancel a trip | [ST-19-cancel-a-trip.html](wireframes/ST-19-cancel-a-trip.html) | AC-19.1, AC-19.3 | AC-19.2: The screens offer no Cancel the trip on a Declined or Cancelled trip, as state 4 shows untagged; a cancel sent anyway is refused on the server and nothing changes, which a test proves. |
| ST-20 Be refused what my seat may not do | [ST-20-be-refused-what-my-seat-may-not-do.html](wireframes/ST-20-be-refused-what-my-seat-may-not-do.html) | AC-20.1, AC-20.2, AC-20.3 | AC-20.4: A request sent straight to the server bypasses every screen, so there is nothing to draw; server tests send each PM row that says "no" and prove it is refused, nothing changes and no data comes back. |
| ST-21 Know when my screen is not live | [ST-21-screen-not-live.html](wireframes/ST-21-screen-not-live.html) | AC-21.1, AC-21.2, AC-21.4 | AC-21.3: A drop shorter than 30 seconds shows nothing on purpose; the screen is the ordinary list of state 3, and the timing is proved by a test. |

Stories with a frame: 21 of 21 · AC shown: 88 of 99 · not shown with a reason: 11 · unaccounted: 0
<!-- coverage:end -->

## Frames
### ST-01 — Request a trip
- Frame: `wireframes/ST-01-request-a-trip.html`
- State 1 (no tag): the New trip form with every field valid (Bentonville, 2026-12-15 to 2026-12-17, Economy, $900; government official answered No).
- State 2 (AC-01.1): "My trips" after submit; the trip shows "Waiting for manager", the status the org's rule (approval required) gives it.
- State 3 (AC-01.1): the trip opened; history shows "Submitted · Avery (demo) · 2026-11-29 10:02 CT".
- State 4 (AC-01.2): top of the form after a submit with broken fields: "Needed to submit", "Start date has passed", "End date is before the start date", "Add the business reason", "Enter a cost above 0"; no trip is created.
- State 5 (AC-01.2): bottom of the same form: "Enter hours above 0", "Needed for Business class" (cost saving), "Needed to submit" (government official). Travel class meets its rule (Business), so it shows no message. No trip is created.
- State 6 (AC-01.3): a 512-character business reason shows "Use 500 characters or fewer"; nothing is saved (the server refusal is a test).

### ST-02 — Know whether I wait or can book
- Frame: `wireframes/ST-02-wait-or-book.html`
- State 1 (AC-02.1): the traveler's list shows "Waiting for manager".
- State 2 (AC-02.1): the manager's "Team trips" list with the trip under "Waiting for manager (1)"; the 2-second timing (NL-01) is a test.
- State 3 (AC-02.2): notice only: "Cleared to book" at once; history "Notice sent to manager · Avery (demo) · 2026-11-29 10:02 CT".
- State 4 (AC-02.2): the notice under "Notices (1)" in the manager's list.
- State 5 (AC-02.3): "Waiting for your manager", and no hand-off summary.
- State 6 (no tag): a declined trip with its reason and "Revise and submit again".
- State 7 (AC-02.4): after resubmit, history "Submitted", "Declined", "Resubmitted"; the status follows the org's rule and the M-01 clock restarts.
- State 8 (AC-02.5): revising with "Start date has passed"; the trip stays "Declined".

### ST-03 — Decide a request
- Frame: `wireframes/ST-03-decide-a-request.html`
- State 1 (no tag): the manager's trip view with the reason field, Approve and Decline.
- State 2 (AC-03.1): "Cleared to book"; history "Approved · Jordan (demo) · 2026-11-29 10:15 CT · Reason: Fits the Q1 supplier plan".
- State 3 (AC-03.1): the trip stays in "Team trips" under "Decided" with "Approved by Jordan (demo)".
- State 4 (AC-03.2): the traveler sees "Declined by Jordan (demo)" and the reason on the trip.
- State 5 (AC-03.3): decline with no reason shows "Add a reason for declining"; the status does not change.
- State 6 (AC-03.4): "Already decided · Approved by Casey (demo) · 2026-11-29 10:14 CT"; the first decision stands.
- State 7 (no tag): a Booked trip from a Manager seat offers no Approve or Decline.
- State 8 (AC-03.6): "Start date has passed"; Decline open, Approve disabled.
- State 9 (AC-03.7): "This trip changed. Review it again." with the current values; the history shows the change with old and new values and the reason; no decision recorded.
- Not drawn (AC-03.5): the screens offer no Approve or Decline on a trip in that status, as state 7 shows untagged; a request sent anyway is refused on the server, the status does not change and nothing is recorded, which a test proves.

### ST-04 — See policy flags with their source
- Frame: `wireframes/ST-04-policy-flags-with-source.html` (the walkthrough's golden thread; drawn first and shown to the owner, who said "ok")
- State 1 (AC-04.1): the manager opens Avery's London trip (Business, longest segment 8 h, no cost saving, a non-US government official, start 2026-12-08 submitted 2026-11-29). Approve and Decline stay open. Three flags, each with the words of its PF row. Each shows its section:
  - "Business class" with "Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving."
  - the government-official words with "This app flags it and does not decide it"
  - "14 days is a sample threshold. SAMPLE: configurable, not Walmart policy", "The guidelines give no number here. They say:", "Generally, airfare increases significantly closer to the travel date."
- State 2 (AC-04.1): the traveler opens her own trip with a cost saving stated: "Business class: the traveler states a cost saving" with the same words (PF-02).
- State 3 (AC-04.2): Business class on an 11-hour flight (PF-03): "No policy flags".
- State 4 (AC-04.3): after the approval: "Cleared to book"; the history line "Flags shown at the decision: Business class · Government official · Short notice".
- Not drawn (AC-04.4): a build check with no screen; `scripts/check-sources.ts` fails and names the rule, shown as terminal output in the walkthrough.

### ST-05 — Follow my trip without asking
- Frame: `wireframes/ST-05-follow-my-trip.html`
- State 1 (no tag): the traveler has the waiting trip open.
- State 2 (AC-05.1): the same screen after the manager declines: new status and reason, no reload (timing NL-01 is a test).
- State 3 (AC-05.2): Avery's Phoenix trip (2027-01-06 to 2027-01-08, now "Cancelled"), the same trip as the prototype's `#st05-hist-a`, history top: submitted, declined, resubmitted, approved, booked (DEMO-KX7P2Q, booked date, total), changed (old → new dates, reason, while the rule was "notice only"), confirmation replaced.
- State 4 (AC-05.2): the same history scrolled: notice sent, commented, booked (DEMO-KX9R4T), changed (class, reason), confirmation replaced, change declined, cancelled. Together the two list all 11 event kinds on one trip, oldest first, each with a persona and a time ("Notice sent to manager" carries the persona of the traveler whose submit or change sent it, G3 decision G4).

### ST-06 — Hand the cleared trip to the agency
- Frame: `wireframes/ST-06-hand-off-to-agency.html`
- State 1 (AC-06.1): the canonical London trip's hand-off summary, top: Avery (demo), London, 2026-12-08 to 2026-12-11, "Supplier review", Business, $4,200, "Approved by Jordan (demo) · 2026-11-29 10:15 CT", then the Business class and Government official flags with their exact words.
- State 2 (AC-06.1): the same summary scrolled: the Short notice flag, "Additional approvals may be required. This app does not give them." (AC-06.2) and "Booking happens at the approved agency or booking tool, not here", with "Copy summary".
- State 3 (AC-06.2): a notice-cleared Montreal trip ("Notice sent to manager · Avery (demo) · 2026-11-29 10:25 CT", "Non-US government official: Yes") with the government-official flag and the AC-06.2 line.
- State 4 (AC-06.3): after "Copy summary": "Copied".
- State 5 (AC-06.4): "Couldn't copy. Select the text and copy it by hand."; the summary stays.
- State 6 (AC-06.5): a waiting trip with no hand-off summary; Declined and Cancelled are the same.
- State 7 (AC-06.3): the London trip after it is Booked: the same summary, "Copy summary", "Copied".

### ST-07 — Record the agency's confirmation
- Frame: `wireframes/ST-07-record-confirmation.html`
- State 1 (no tag): the empty confirmation form on the cleared London trip, with "Get the demo agency reply".
- State 2 (AC-07.5): the demo reply labeled "Demo data: not a real booking", reference DEMO-7Q4K2, booked date 2026-11-29 (today), total $4,200 (the estimated cost), filling the fields; the traveler taps "Record the confirmation".
- State 3 (AC-07.1): "Booked"; history "Booked · Avery (demo) · 2026-11-29 11:40 CT · Reference DEMO-7Q4K2 · booked date 2026-11-29 · total $4,200".
- State 4 (AC-07.2): "Add the booking reference", "The booked date can't be in the future", "Enter a total above 0"; the status stays "Cleared to book".
- State 5 (AC-07.3): an Austin trip (history from "Submitted") cleared 2026-11-29 with booked date 2026-11-27: "Booked before it was cleared"; counts against M-02 (ST-09).
- State 6 (no tag): a waiting trip offers no "Record the confirmation".
- Not drawn (AC-07.4): the screens offer no Record the confirmation on a trip in that status, as state 6 shows untagged; a request sent anyway is refused on the server, the status does not change and nothing is recorded, which a test proves.

### ST-08 — Set my org's rule
- Frame: `wireframes/ST-08-set-my-org-rule.html`
- State 1 (AC-08.1): the org leader (Morgan (demo)) switches the rule to Notice only and saves. The rule log shows
  "Room opened with Approval required · Morgan (demo) · 2026-11-29 09:58 CT", then "Approval required → Notice only ·
  Morgan (demo) · 2026-11-29 10:15 CT" (the same log as state 4); a status line says the next trip submitted
  is "Cleared to book" at once (the submit itself is drawn in ST-02, AC-02.2).
- State 2 (AC-08.2): the manager's Team trips after the change: under "Waiting for manager (2)", two trips still
  "Waiting for manager", each marked "Submitted when approval was required". A "Rule log" button sits under the rule line.
- State 3 (AC-08.3): the traveler opens her waiting trip and sees the current rule, Notice only, with
  "SAMPLE: configurable, not Walmart policy", and "Submitted when approval was required".
- State 4 (AC-08.4): the manager opens the rule log: every change in order, oldest first, each with persona and time.

### ST-09 — See my org's numbers
- Frame: `wireframes/ST-09-see-my-org-numbers.html`
- State 1 (AC-09.1): a new room's org report: M-01, M-02, M-03, the number of decisions behind M-01, requests waiting
  and trips by status, each labeled "Demo data". Requests waiting and "Waiting for manager" are 0 (every seeded request
  is already decided); the other values are drawn as `#.#` / `##%` placeholders: the seed and its expected values
  don't exist yet.
- State 2 (AC-09.2): after a manager decides a live request: "From ## decisions (Demo data) + 1 live" and M-01
  recomputed in place, no reload. The note saying so sits outside the phone and names no trip (PM-01, AC-09.4).
- State 3 (AC-09.3): the worked examples that produce text, not a number: "No wait to measure" (WE-05), "No booked
  trips yet" (WE-08), "No finished trips yet" (WE-10). Labeled a test fixture: a real room always has its seed.
- State 4 (AC-09.4): the report scrolled to the end: counts only; no trip, destination, business reason or cost, and
  no count opens a list.
- State 5 (AC-09.5): the manager's Team trips ("Waiting for manager (1)", then Decided): seeded trips carry the label "Demo data" and offer no action (PM-14).
- Not drawn (AC-09.6): a release check with no screen; it compares computed M-01, M-02, M-03 with the values recorded
  next to the seed and names the measure that differs, in the terminal.

### ST-10 — Join from my own device
- Frame: `wireframes/ST-10-join-from-my-own-device.html`
- State 1 (AC-10.1): the phone's camera opened the QR link: the room's code and "Pick a seat" (Traveler, Manager); no
  sign-up, no app store.
- State 2 (AC-10.2): the short link from the call's chat, on a laptop: the same room, "Pick a seat".
- State 3 (AC-10.3): after picking Traveler: "You are Avery (demo), Traveler." on My trips, nothing asked.
- State 4 (AC-10.4): a second window of the same browser is offered Traveler and Manager; window 1 keeps its seat.
- State 5 (AC-10.5): "This room has closed", no trip, persona or other room.
- State 6 (AC-10.6): "Too many people joined in the last hour. Try again in a few minutes."
- State 7 (AC-10.7): "This room is full. Ask the person who invited you to open a new room.", with "Continue as"
  still listing the browser's unused seat (Traveler · Avery (demo)).

### ST-11 — Open a room and invite others
- Frame: `wireframes/ST-11-open-a-room-and-invite.html`
- State 1 (AC-11.1): the app opened with no room link: a new room with its seeded history, the org-leader seat
  (Morgan (demo)) and the rule "Approval required" with its SAMPLE label; buttons Org report, Rule log, Invite.
- State 2 (AC-11.2): Invite: the room code, a QR code placeholder, the short link and "Copy link"; both the code and
  the link open this same room. Offered to the org-leader seat only (PM-20).
- State 3 (AC-11.3): a guest who joined by link sees only Traveler and Manager; the direct request for the org-leader
  seat is refused on the server.
- State 4 (AC-11.4): a room opened 30 days ago: "This room has closed"; its trips, personas and history are deleted.
- State 5 (AC-11.5): after "Copy link": "Copied"; the clipboard holds the short link.
- State 6 (AC-11.6): "Couldn't copy. Select the text and copy it by hand."; the short link stays on the screen.

### ST-12 — Keep model spend capped
- Frame: `wireframes/ST-12-keep-model-spend-capped.html`
- State 1 (AC-12.1): Avery is under both caps; "Ask the assistant" fills the form, each field marked "Check this". A note on the state says Avery's count for the UTC day and the all-guests count each rise by one on the server; guests never see the counts.
- State 2 (AC-12.2): Avery has made 10 calls today (UTC). The message reads "The assistant is resting. Fill the form by hand." and the typed sentence is still there.
- State 3 (AC-12.3): all guests together reached 200; a brand-new guest, Riley (demo), asks for the first time and gets the same message.
- State 4 (AC-12.6): empty trip sentence: "Use 1 to 500 characters"; no call, no count rises.
- State 5 (AC-12.6): a pasted agency reply of 4,312 characters: "Use 1 to 4,000 characters".
- Not drawn (AC-12.4): a request sent straight to the server bypasses every screen; the refusal is a server rule a test proves.
- Not drawn (AC-12.5): the reset at the start of a UTC day is a clock rule a test proves; the screen is the same as state 1.

### ST-13 — Change a trip
- Frame: `wireframes/ST-13-change-a-trip.html` (held until CR-01; drawn as written)
- State 1 (no tag): the change form on the Booked London trip, new dates 2026-12-09 to 2026-12-12, "Business reason for the change".
- State 2 (AC-13.1): CC-04: "Change the booking at the agency after your manager approves the change"; "Waiting for manager"; history with old values, new values and the reason; DEMO-7Q4K2 marked "Replaced".
- State 3 (AC-13.1): CC-05, the same trip in a notice-only room: "Change the booking at the agency too"; "Cleared to book" with a new notice; DEMO-7Q4K2 "Replaced".
- State 4 (AC-13.1): CC-02 on a Denver trip (history from "Submitted"): back to "Waiting for manager", cost $1,050 → $1,250 with the reason.
- State 5 (AC-13.2): CC-08: "This trip has started. It can't be changed here."
- State 6 (AC-13.2): CC-06: a declined trip offers "Revise and submit again" instead of a change.
- State 7 (AC-13.3): no reason: "Add the business reason".
- State 8 (AC-13.4): "End date is before the start date"; nothing changes.
- State 9 (AC-13.5): a Seattle trip (history from "Submitted") changed from Economy to Business: the manager sees the Business class flag the new values give.
- State 10 (AC-13.6): London re-cleared 2026-12-01, new confirmation DEMO-M4V8C with booked date 2026-11-30 and total $4,350: "Booked before it was cleared".
- State 11 (AC-13.7): "Change declined" with the reason; values back to the last cleared submission; DEMO-7Q4K2 no longer "Replaced" and shown with no label (G3 decision G5).

### ST-14 — Describe my trip in a sentence
- Frame: `wireframes/ST-14-describe-trip-in-a-sentence.html`
- State 1 (AC-14.1): today 2026-12-01, the sentence "Bentonville, Dec 8 to 10, supplier review, about $900" fills destination "Bentonville", start 2026-12-08, end 2026-12-10, business reason "supplier review" and estimated cost 900, each marked "Check this" with its own Confirm button; nothing is submitted. Labels read "Estimated cost, in US dollars".
- State 2 (AC-14.2): Submit with two fields not confirmed: "Confirm the highlighted fields"; no trip is created.
- State 3 (AC-14.3): the sentence names no cost; the estimated-cost field stays empty and says "Not found in your sentence", with no "Check this" and no Confirm: it is typed by hand.
- State 4 (AC-14.4): model error or no answer in 8 seconds: "The assistant couldn't read that. Fill the form by hand."; the sentence stays and the fields are empty for typing.
- Not drawn (AC-14.5): an equality between two paths (assistant-filled and hand-typed) that a test proves; the flags look as in the ST-04 frame.
- Not drawn (AC-14.6): what the request to the model contains is a server-side fact a test proves by inspecting the request.

### ST-15 — Paste the agency's reply
- Frame: `wireframes/ST-15-paste-agency-reply.html`
- State 1 (AC-15.1): on a "Cleared to book" trip, the pasted demo reply fills booking reference DEMO-7Q4K2, booked date 2026-11-29 and total 4,200 ("Total, in US dollars"), each marked "Check this"; nothing is recorded until each is confirmed.
- State 2 (AC-15.2): a reply with no reference: the reference field stays empty and says "Not found in the reply", with no "Check this" and no Confirm: it is typed by hand.
- State 3 (AC-15.3): "The assistant couldn't read that. Fill the fields by hand."; the pasted text stays.
- State 4 (AC-15.4): "Record the confirmation" with the total not confirmed: "Confirm the highlighted fields"; the status stays "Cleared to book".

### ST-16 — Know when a booking cost more
- Frame: `wireframes/ST-16-booking-cost-more.html`
- State 1 (AC-16.1): manager view of a trip cleared at $900 and booked at $1,050: the flag "Booked total is above the cleared estimate" labeled "SAMPLE: configurable, not Walmart policy"; the status stays "Booked".
- State 2 (AC-16.2): the same trip booked at $900: no booked-total flag ("No policy flags").

### ST-17 — Comment on a notice
- Frame: `wireframes/ST-17-comment-on-a-notice.html`
- State 1 (untagged, context): the manager opens a notice (trip row "Estimated cost, in US dollars" $820) in a notice-only org (rule line "notice only · SAMPLE: configurable, not Walmart policy"), types a comment; no Approve or Decline is offered.
- State 2 (AC-17.1): the history reads "Submitted · Avery (demo) · 2026-11-29 09:40 CT", "Notice sent to manager · Avery (demo) · 2026-11-29 09:40 CT", then "Commented · Jordan (demo) · 2026-11-29 10:15 CT" with the comment; the status stays "Cleared to book".
- State 3 (AC-17.2): an empty comment: "Write a comment first"; nothing is sent.

### ST-18 — Come back to my seat
- Frame: `wireframes/ST-18-come-back-to-my-seat.html`
- State 1 (AC-18.1): after a reload, Avery (demo) keeps the Traveler seat and both trips.
- State 2 (AC-18.2): the room link opened again after the window closed: "Continue as" → "Traveler · Avery (demo)",
  and "Take a new seat".
- State 3 (AC-18.3): the app opened with no room link: "Continue as Org leader · Morgan (demo)" for the room this
  device opened, before any new room.
- State 4 (AC-18.4): "Add to Home Screen" (opens the browser's own prompt where there is one) and "Not now"; the
  written iPhone steps where there is no prompt.
- State 5 (AC-18.5): opened from the home-screen icon: the same room and "Continue as" with Avery (demo); no new room.
- State 6 (AC-18.6): another device: no "Continue as", "Pick a seat", a new persona; Avery's trips stay in the room
  but this seat can't open them.
- State 7 (AC-18.7): a browser holding 2 unused seats lists "Manager · Jordan (demo)" then "Traveler · Avery (demo)",
  newest first, and "Take a new seat" (fewer than 3 held).
- State 8 (AC-18.7): all 3 seats open in other windows: "This browser already holds 3 seats in this room. Use one of
  its windows."

### ST-19 — Cancel a trip
- Frame: `wireframes/ST-19-cancel-a-trip.html`
- State 1 (untagged, context): the traveler opens "Cancel this trip" on a Booked trip, with a "Business reason for cancelling" field and "Cancel the trip" / "Keep the trip".
- State 2 (AC-19.1): cancel accepted on a Booked trip in an approval-required org (CC-04): status "Cancelled", message "Cancel the booking at the agency too", the canonical London history ("Submitted · Avery (demo) · 2026-11-29 10:02 CT", "Approved · Jordan (demo) · 2026-11-29 10:15 CT", "Booked · Avery (demo) · 2026-11-29 11:40 CT · Reference DEMO-7Q4K2 · booked date 2026-11-29 · total $4,200", worded as in ST-07) ends "Cancelled · Avery (demo) · 2026-11-29 14:20 CT" with the reason; the record stays readable. A note says this is one alternative ending of the London trip; ST-13 shows the other (a change).
- State 3 (AC-19.1): the manager's view of the same trip, status "Cancelled", full history with the reason, arrived without a reload.
- State 4 (untagged, context): a Declined trip offers no "Cancel the trip"; it offers "Revise and submit again" (CC-06).
- Not drawn (AC-19.2): the screens offer no Cancel the trip on a Declined or Cancelled trip, as state 4 shows untagged; a cancel sent anyway is refused on the server and nothing changes, which a test proves.
- State 5 (AC-19.3): cancel with no reason: "Add the business reason"; the trip stays "Booked".

### ST-20 — Be refused what my seat may not do
- Frame: `wireframes/ST-20-be-refused-what-my-seat-may-not-do.html`
- State 1 (AC-20.1): a Traveler seat opens a direct link to the org report: "Your seat can't do this", no data. Covers
  the Traveler's "no" rows PM-04, PM-07, PM-10 (setting the rule), PM-11, PM-12, PM-20, which its screens never offer.
  The Traveler may still see the rule (PM-09, AC-08.3).
- State 2 (AC-20.1): the org-leader seat opens a direct link to a trip: "Your seat can't do this" (PM-01, PM-06,
  PM-13); a Manager opening Invite (PM-20) or a hand-off summary (PM-17) gets the same message.
- State 3 (AC-20.2): a Traveler opens another traveler's trip, or a seeded one: "You can't open this trip", none of
  its details (the "own" rows PM-01, PM-05, PM-06, PM-08, PM-17, PM-19).
- State 4 (AC-20.3): a Manager reads Riley's trip (PM-01 "team"; "Estimated cost, in US dollars" $780): shown, with Approve and Decline; refusals for other
  reasons, such as "Already decided", still apply.
- Not drawn (AC-20.4): a request sent straight to the server bypasses every screen; server tests send each "no" row
  and prove it is refused, nothing changes and no data comes back.

### ST-21 — Know when my screen is not live
- Frame: `wireframes/ST-21-screen-not-live.html`
- State 1 (AC-21.1): offline on Submit: "You're offline. Nothing is saved until you're back."; what was typed stays and nothing is sent later without the traveler's action.
- State 2 (AC-21.2): Casey (demo)'s "Team trips" list, grouped "Waiting for manager (2)" and "Decided (1)", after 30 seconds without a live connection: "Not live. Reconnecting."
- State 3 (AC-21.2): connection back: the London trip has moved to "Decided (2)" with "approved by Jordan (demo) · 2026-11-29 10:15 CT", without a reload, and the notice is gone.
- State 4 (AC-21.4): with the field "Reason (needed to decline, optional to approve)" (as in ST-03), a decline that the server answers with an error or not in time: "Couldn't save. Try again."; the typed reason stays, the status shown is the last one the server confirmed, and tapping Decline again makes one record.
- Not drawn (AC-21.3): a drop shorter than 30 seconds shows nothing on purpose; the screen is the ordinary list of state 3 and the timing is proved by a test.

## Design notes
The notes are grouped by theme first, then by story.

#### Round 1 choices the owner accepted
The owner accepted these round 1 choices on 2026-11-29 ("ok").

1. A flag has a title from the PF "Flag" column with ⚑, the guideline's words in italics, then "Source: Guidelines, section …". Meaning never rests on color.
2. After a decision on a flagged trip the history reads "Flags shown at the decision: …".
3. Traveler starts on "My trips" with "New trip"; Manager on "Team trips", waiting trips on top; Org leader on "Org" (rule, report, Invite).
   - Every screen says the seat and persona under the title bar ("Manager seat · Jordan (demo)").
   - Personas are a first name plus "(demo)" (ADR-007's example).
   - Times read "2026-11-29 10:15 CT" in the org's time zone.

#### Across all frames
- Guest personas in the frames: Avery (demo) and Riley (demo) travelers, Jordan (demo) and Casey (demo) managers, Morgan (demo) org leader. The room's pool of 24 names is a Stage 5 seed item.
- Every free-text field has the hint "Demo: don't enter real personal data" (Non-functional requirements, Privacy).
- Inputs are at least 44 px tall. Each Yes/No question is two 44 px option rows, so either answer is a full-size tap target.
- Field errors sit under each field, bold, with a left bar, so they don't depend on color. Field labels are taken from the RF/CF "Field" column.
- Money is labeled "Estimated cost, in US dollars" and "Total, in US dollars" everywhere: in every form, in every trip detail and in the demo reply (ST-12, ST-14, ST-15, ST-17 and ST-21 included).
- Every booking reference has the DEMO- prefix, including those typed by hand, so none can be mistaken for a real record.
- The confirm button reads "Record the confirmation" in every frame.
- A criterion whose Then is a timing (NL-01, NL-07) is drawn as its after-state, with an annotation that a test proves the time. The 2-second live updates (NL-01) are drawn this way.
- Notes about a frame (not words the app shows) are drawn as annotations (class `anno`, dashed, starting "Note:") outside the phone, never as app text inside it, so the prototype does not copy them as screen text.
- To save space, the trip screens outside ST-08 and ST-17 leave out the org-rule line with its SAMPLE label (AC-08.3, drawn in ST-08). Every trip screen in the prototype has it.

#### The London trip and the other demo trips
- One London trip runs through every frame. It is the canonical trip:
  - Avery (demo), 2026-12-08 to 2026-12-11, Business, longest segment 8 h, a non-US government official, $4,200.
  - Submitted 2026-11-29 10:02 CT, approved by Jordan (demo) 10:15 CT, booked DEMO-7Q4K2 on 2026-11-29 at 11:40 CT for a total of $4,200.
- The canonical London trip is used wherever London appears (ST-04, ST-06, ST-07, ST-13, ST-15, ST-18, ST-19, ST-21).
- Other cases use other demo trips (Bentonville, Toronto, Montreal, Phoenix, Chicago, Austin, Denver, Seattle, Dallas), each with its own booking reference, so no London state contradicts the canonical one.
- Waiting trips in ST-08 and ST-09 use Avery's Toronto trip, so the canonical London trip (approved 10:15 CT, later Booked) is never shown as waiting.
- ST-13 (change) and ST-19 (cancel) are two alternative endings of the London trip after it is Booked; the prototype offers both from the Booked trip.
- Histories in ST-13 that start mid-trip on the London trip (states 2, 3, 10, 11) have an annotation "History excerpt: earlier entries above"; other histories start at "Submitted".

#### ST-01 · New trip form
- The New trip form shows the Business-class questions (longest segment, cost saving) only when the class is Business; the PRD requires them only then (RF-09, RF-11).

#### ST-02, ST-03 · Team trips and the manager's decision
- The manager's "Team trips" list is grouped "Waiting for manager (n)", then "Notices", then "Decided". The PRD sets no order within a group (proposed: newest first). ST-21 shows the two non-empty groups.
- The manager's decision screen has one reason field labeled "Reason (needed to decline, optional to approve)" for both buttons. The PRD says a decline needs a reason and an approval does not, but not whether it's one field or two.
- AC-03.6: Approve is shown disabled (dashed) rather than hidden, so the manager can see why only Decline is open.
- Declined trips show a status card "Declined by Jordan (demo) · 2026-11-29 10:15 CT" with "Reason: …". The words "Declined by" are the frame's own; the PRD says only that the traveler "sees my reason on the trip".
- A decided trip opened from a Manager seat shows no Approve or Decline, and a trip that isn't "Cleared to book" has no "Record the confirmation".
  - The PRD names no message for these refusals, so AC-03.5 and AC-07.4 are not drawn.
  - Their screens are drawn untagged, and the server refusal is a test.

#### ST-05 · Trip history
- The history runs oldest first, numbered. An accepted change shows old → new values and the reason. A Booked entry shows the reference, booked date, total and persona.
- "Notice sent to manager" has the persona of the traveler whose submit or change sent it (owner, G3 decision G4). A list row that already starts with the traveler's persona does not repeat it.
- "Confirmation replaced" is its own history entry, and the confirmation row has a "Replaced" label (the PRD names both, AC-05.2 and CC-04/CC-05).
  - When a declined change un-marks it, the label simply goes away and the row shows no label (owner, G3 decision G5).

#### ST-06, ST-07 · Hand-off summary and confirmation
- The hand-off summary is a section of the trip screen. On the canonical London trip it runs past one screen, so it is drawn as two states (top, then scrolled), with "Copy summary" at the bottom.
- "Copy summary" is drawn on "Cleared to book" and on "Booked" (AC-06.3, PRD v7; G3 decision G7).
- The demo agency reply button reads "Get the demo agency reply" (PM-19 says "Ask for the demo agency reply"). The reply fills the three fields and the traveler then taps "Record the confirmation"; the PRD says only "which I can record".

#### ST-08 · Org rule and rule log
- Org leader home "Org" holds the rule (radio Approval required / Notice only + "Save rule"), Org report, Rule log and Invite. The rule is saved with a button, not on tap, so a mis-tap does not change the org's rule. For the owner.
- After saving the rule, a status line reads "Rule saved. The next trip submitted is "Cleared to book" at once." The PRD names no message here.
- The Manager reaches the rule log from a "Rule log" button (44 px) under the rule line on Team trips. Team trips groups trips under "Waiting for manager (n)" and "Decided".
  - The rule log lists oldest first, and its first entry is "Room opened with Approval required". The room's start is not a change, but without it the first change has no "from".
  - For the owner.
- Traveler and Manager see the current rule on every trip they open (AC-08.3) as "Notice only — a new request or a change follows this rule" with the SAMPLE label; the PRD names the label, not the sentence.

#### ST-09 · Org report
- Org report: each measure is a card with its value, its target from "Goals and measures" (1 business day or less, 100%, 90%) and, for M-01, the number of decisions. Showing the targets is not asked by an AC.
- Seed values are drawn as `#.#` / `##%` placeholders until the seed and its recorded expected values exist (Dependencies, needed 2026-11-30); live additions read "+ 1 live" next to the seeded count.
- Seeded trips use seeded personas (Sam (demo), Lee (demo), Kai (demo)), distinct from the guests' persona pool.

#### ST-10, ST-11, ST-18 · Rooms, seats and invites
- Room code shown as four groups of four in a monospace face (ADR-007); the demo code `7KQ2 M9XA 4P3D R8TN` is invented for the frames.
- Seat picker. None of these words are in the PRD:
  - Two buttons, Traveler and Manager, under the room code, with the line "You get an invented demo name. No sign-up, no name, email or phone number."
  - After picking, a status line "You are Avery (demo), Traveler."
  - The empty list reads "No trips yet."
- On a laptop the app is the same phone-width column, centered (AC-10.2); no separate desktop layout in MVP 1.
- New room: a status line "Your demo room is ready, with its seeded demo history." (not in the PRD).
- "This room has closed" offers "Open my own room", which opens the app with no room link (AC-11.1). The PRD gives the message but no next step.
- Invite screen (ADR-008 asks this wireframe to propose anything beyond the QR code and the short link): adds the room code as a label. The QR code is a placeholder box.
- "Copy link" sits at the bottom of the Invite screen (ADR-008 invited it; G3 decision G3, PRD v7 AC-11.2), with "Copied" (AC-11.5) and "Couldn't copy. Select the text and copy it by hand." (AC-11.6) above it.
- "Add to Home Screen" is offered on the seat's first screen as a card "Open this room in one tap next time" with "Add to Home Screen" and "Not now".
  - The iPhone steps read "Tap Share in Safari. Tap Add to Home Screen."
  - Where and when the card appears (every visit, or until dismissed) is for the owner.

#### ST-12, ST-14, ST-15 · The assistant
- The assistant sits above the new-trip form: a "Describe your trip" box and an "Ask the assistant" button.
  - It fills only the five fields AC-14.1 names (destination, start, end, business reason, estimated cost).
  - Travel class, longest segment, cost saving and the government-official question are always answered by hand.
  - The PRD does not say which fields the model may fill.
- A field the assistant filled has a dashed border, a "Check this" tag and its own "Confirm" button (44 px); after confirming it shows "✓ Confirmed".
  - The "highlighted fields" of AC-14.2 and AC-15.4 are the dashed ones.
  - The PRD does not say how a field is confirmed (per field vs. one "confirm all").
- A field the assistant could not fill (AC-14.3, AC-15.2) stays empty with its "Not found …" line and has no "Check this" tag and no Confirm button.
  - The traveler types it by hand, and only assistant-filled fields need confirming.
  - "Not found in your sentence" / "Not found in the reply" is shown only on the field an AC names (estimated cost; booking reference).
  - Whether other unfound fields say the same is left open.
- The model-call counts are never shown to guests (no "3 of 10 left" counter). The PRD neither asks for nor forbids a counter.
- The 4,000-character message (AC-12.6) is drawn on the "Record the agency's confirmation" section of a "Cleared to book" trip, where the paste box lives (ST-15).

#### ST-13, ST-19 · Change and cancel
- A change reason field is labeled "Business reason for the change", because AC-13.3's message is "Add the business reason".
- Cancel is a second step on the trip: "Cancel this trip" with a "Business reason for cancelling" field, then "Cancel the trip" or "Keep the trip". No separate "are you sure" dialog.
  - The CC message ("Cancel the booking at the agency too") shows after the cancel is accepted, at the top of the trip.
- On a Declined or Cancelled trip "Cancel the trip" is simply not offered (CC-06, CC-07 say "Refused" with no message); the PRD names no refusal message for a cancel sent anyway, so AC-19.2 is marked not drawn.

#### ST-16, ST-17 · Booked-total flag and comments
- The booked-total flag (ST-16) sits in the trip's "Policy flags" list on the manager's screen, as AC-16.1 says. Whether the traveler also sees it on their own trip is not drawn: the PRD names only the manager.
- Cleared trips are shown with "Estimated cost when cleared" and "Cleared: Approved by … · date" on the manager's booked-trip screen (ST-16).
- In ST-17 the notice's screen shows the org rule line "Org rule: notice only · SAMPLE: configurable, not Walmart policy" (AC-08.3) and no Approve or Decline. The comment appears in the trip's history as "Commented" (the event name in AC-05.2).

#### ST-20, ST-21 · Refusals and connection messages
- Refusal screens keep the seat line and offer one way back ("Back to My trips", "Back to Org"). Direct links are drawn as `…?r=<code>#report` / `#trip`; the real route format is a build choice.
- "You're offline …" and "Not live. Reconnecting." are banners under the seat line; "Couldn't save. Try again." is an alert above the form, and the retry is the same action button (no separate "Try again" button).
- The not-live states use Casey (demo) as the viewer so that Jordan's approval of the London trip arrives while the screen is not live.

## Open questions
All six questions were answered by the owner at gate G3 on 2026-11-29, and none is open. Each answer is the one proposed; the answers and what they change are in `docs/travel/gates/G3.md`. Two of them changed the PRD (v7: AC-11.2, AC-11.5, AC-11.6, AC-06.3); the frames draw them (G3 condition C2). In the Answer column, "G3 decision G4" means the decision numbered G4 in that gate record, not gate G4.

| Question | Owner | Answer by | Answer |
|---|---|---|---|
| Should the history's "Notice sent to manager" entry carry a persona (the app's own event), or is a time enough for AC-05.2? | Eugene Tarasov | 2026-12-02 | The traveler's persona, whose submit sent it (G3 decision G4). No PRD change: AC-05.2 already asks for a persona. |
| Does a "Booked" trip still offer "Copy summary" on its hand-off summary? | Eugene Tarasov | 2026-12-02 | Yes, the same summary (G3 decision G7). In PRD v7, AC-06.3 covers "Cleared to book" or "Booked". |
| A confirmation no longer marked "Replaced" after a declined change shows "in force": keep that label or show no label? | Eugene Tarasov | 2026-12-02 | No label; "Replaced" simply goes away (G3 decision G5). The frames and the prototype drop the invented "in force". |
| AC-18.3 offers the opener their room "before any new room is created", while AC-11.1 creates a new room only when this device has no open room. May the screen in AC-18.3 also offer "Open a new room", or is the open room the only choice until it closes? The frame shows only "Continue as". | Eugene Tarasov | 2026-12-02 | The open room is the only choice until it closes; no "Open a new room" (G3 decision G6). Nothing changes: the ST-18 frame already shows only "Continue as". |
| Does the Invite screen get a "Copy link" button (proposed under ADR-008)? If yes, AC-11.2 gains it with its messages before the ST-11 frame shows it. | Eugene Tarasov | 2026-12-02 | Yes (G3 decision G3). In PRD v7, AC-11.2 gains the button with "Copied" and "Couldn't copy. Select the text and copy it by hand." |
| Does the traveler also see the "Booked total is above the cleared estimate" flag on their own trip, or only the manager (AC-16.1 names only the manager)? | Eugene Tarasov | 2026-12-02 | No, the manager only, as AC-16.1 says (G3 decision G8). Nothing changes. |
