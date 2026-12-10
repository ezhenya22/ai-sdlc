---
doc_type: mvp-slice
app: travel
version: 2
status: approved
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/00-brief.md
  - docs/travel/prototype/WALKTHROUGH.md
  - docs/travel/gates/G1.md
  - docs/travel/gates/G3.md
  - docs/travel/adr/ADR-009-architecture-and-infra-readiness.md
---

# Business travel requests: MVP 1 slice

## Summary
MVP 1 lets a traveler request a trip, a manager decide it with the policy flags and their source, and the traveler
hand it to the agency and record the booking, in one room that guests join from their own phones and laptops. That
takes 12 stories: ST-01 to ST-07, ST-09, ST-10, ST-11, ST-18 and ST-20, all Must. Nine wait: five Musts (ST-08,
ST-12, ST-13, ST-19, ST-21), each with the owner's reason and where it moves, and the Should and Could stories.

## Stories in
| ST | Title | Requirement | Priority | Why in |
|---|---|---|---|---|
| ST-11 | Open a room and invite others | REQ-10 | Must | Every trip lives in a room; without it nothing else runs, and the invite screen is how the panel gets in |
| ST-10 | Join from my own device | REQ-10 | Must | The panel joins from their own phones and laptops by QR code or chat link (brief v6, remote walkthrough) |
| ST-18 | Come back to my seat | REQ-10 | Must | A locked phone or a reload must not lose a seat in the middle of the walkthrough; it also carries "Add to Home Screen" |
| ST-01 | Request a trip | REQ-01 | Must | The first step of "request, approve, and book" |
| ST-04 | See policy flags with their source | REQ-04 | Must | The golden thread of the walkthrough: each flag with the guideline's exact words and section |
| ST-02 | Know whether I wait or can book | REQ-02 | Must | The traveler sees at once whether the trip waits for the manager; M-01's clock starts here |
| ST-03 | Decide a request | REQ-03 | Must | The decision M-01 measures, kept as a record nobody can edit |
| ST-06 | Hand the cleared trip to the agency | REQ-06 | Must | The "book" step as the policy requires it: the hand-off to the approved agency, never a booking in the app |
| ST-07 | Record the agency's confirmation | REQ-07 | Must | The trip becomes Booked, which closes the path end to end |
| ST-20 | Be refused what my seat may not do | REQ-17 | Must | Anyone with the link reaches the server, so every "no" in "Who may do what" is refused there (readiness line `rls-attack`) |
| ST-05 | Follow my trip without asking | REQ-05 | Must | One live record on two screens is the problem the brief names ("one trusted record of a trip") |
| ST-09 | See my org's numbers | REQ-09 | Must | G1 condition C1: MVP 1 shows M-01 from a seeded demo history plus live requests |

## Stories out
| ST | Title | Requirement | Priority | Reason out | Comes back when |
|---|---|---|---|---|---|
| ST-08 | Set my org's rule | REQ-08 | Must | A new room starts as "approval required" (AC-11.1), which is the path the panel watches. Switching to "notice only" adds a second path to build and test and changes nothing in the walkthrough (owner's decision, 2026-11-29). | Release 2 |
| ST-12 | Keep model spend capped | REQ-11 | Must | MVP 1 makes no model calls, because ST-14 and ST-15 wait, and REQ-11 applies only when one of them is built. The cap comes back with the first story that calls the model (owner's decision, 2026-11-29). | Release 2, with ST-14 |
| ST-13 | Change a trip | REQ-12 | Must | Held on purpose for CR-01 (G2 condition C6): the rare declined-change defect is fixed through the change-request path after G4, and ST-13 is built only after it (owner's decision, 2026-11-29). | CR-01 after G4: if the owner accepts its computed impact, ST-13 joins MVP 1 as a 13th story and the CR amends this slice; otherwise Release 2 |
| ST-19 | Cancel a trip | REQ-12 | Must | A cancel is not on the request, approve, book path the panel watches. Its statuses and history rules are already written in the PRD, so it is built as written later (owner's decision, 2026-11-29). | Release 2 |
| ST-21 | Know when my screen is not live | REQ-05 | Must | It depends on Q-14 and on one open number (NL-15). On panel day the fallbacks for a lost connection are the second window and the recording (owner's decision, 2026-11-29). | Release 2 |
| ST-14 | Describe my trip in a sentence | REQ-13 | Should | The model is a Should, and MVP 1 proves the path without it; it also needs ST-12's cap first (owner's decision, 2026-11-29). | Release 2 |
| ST-15 | Paste the agency's reply | REQ-14 | Could | A Could that needs the model and ST-12's cap; recording the confirmation by hand (ST-07) closes the path (owner's decision, 2026-11-29). | Release 2 |
| ST-16 | Know when a booking cost more | REQ-15 | Could | A Could and a SAMPLE rule; the golden thread already shows how a flag carries its source (owner's decision, 2026-11-29). | Release 2 |
| ST-17 | Comment on a notice | REQ-16 | Could | A Could that only exists in a "notice only" org, and ST-08 waits (owner's decision, 2026-11-29). | Release 2 |

## Cut line
In: every step a guest takes on the request, approve, book path in a room the panel joins from their own devices,
plus what keeps that path honest (the server refuses what a seat may not do) and the M-01 report G1 asked for. Out:
second paths (notice only, change, cancel), the model, and notices about the connection. The line serves M-01 (a
decision within 1 business day): the stories in are the ones that start, stop and show its clock. A new "can we
add…" after G4 is a change request with its computed impact (see Change control).

**Drop order, agreed before the build (owner's decision, 2026-11-29; corrected in v2 after the review and confirmed
by the owner, 2026-11-30).** After the first 3 stories are merged, their measured agent time and tokens forecast all
12. If the forecast misses the MVP 1 date (2026-12-03), stories drop in this order, with no new discussion, each
recorded as a change request with its impact: 1. ST-18 (the panel uses the browser only; no "Add to Home Screen",
and a reload takes a new seat, so a panelist who reloads no longer sees their earlier trips in "My trips") · 2. ST-05 (the trip's full history and timeline wait; the live status update stays,
because ST-02 builds the live channel that AC-02.1 needs). ST-09 never drops: G1 condition C1 needs M-01 computed
and tested, its snapshot and recording are taken from ST-09's own screen, and AC-07.3 and AC-20.1 (PM-12) need the
org report. ST-01, ST-02, ST-03, ST-04, ST-06, ST-07, ST-09, ST-10, ST-11 and ST-20 never drop. The build runs in
the reverse of this order, so a drop never strands half-built work. A change request that drops a story also
amends this slice's Summary, release criteria, UAT plan and end-to-end line, and any in-story criterion that names
the dropped story (dropping ST-18 amends AC-10.7, which names AC-18.2 and AC-18.7, and its UAT step). Only two of
the 12 stories can drop; a forecast that misses by more than they save goes back to the owner as a change request
that moves the MVP 1 date.

**Release 2** is everything under Stories out. It is not dated in this plan: it starts after the panel walkthrough,
when the owner decides whether there is one (confirm — Eugene Tarasov, by 2026-12-10).

**Roles.** The owners named here are the workstream roles of `program/plan.yaml`: Product owner (WS-01), Build lead
(WS-02), Platform operations lead (WS-03), UAT helper (WS-04), Panel lead (WS-05). In MVP 1, Eugene Tarasov holds
the first three; the UAT helper is a person who did not build the app.

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-11 | Open a room and invite others | DEP-01, DEP-02, ADR-002, ADR-007, ADR-008, ADR-009 | WS-02 App build |
| 2 | ST-10 | Join from my own device | ST-11, ADR-008 | WS-02 App build |
| 3 | ST-01 | Request a trip | ST-11, ST-10 | WS-02 App build |
| 4 | ST-04 | See policy flags with their source | ST-01, ADR-006 | WS-02 App build |
| 5 | ST-02 | Know whether I wait or can book | ST-01, ADR-000 | WS-02 App build |
| 6 | ST-03 | Decide a request | ST-02, ST-04 | WS-02 App build |
| 7 | ST-09 | See my org's numbers | ST-03, DEP-12 | WS-02 App build |
| 8 | ST-06 | Hand the cleared trip to the agency | ST-03 | WS-02 App build |
| 9 | ST-07 | Record the agency's confirmation | ST-06, ST-09 | WS-02 App build |
| 10 | ST-20 | Be refused what my seat may not do | ST-03, ST-06, ST-07, ST-09, ST-10, DEP-04 | WS-02 App build |
| 11 | ST-05 | Follow my trip without asking | ST-02, ST-03 | WS-02 App build |
| 12 | ST-18 | Come back to my seat | ST-10, ADR-007, DEP-11 | WS-02 App build |

ST-02 builds the live channel (ADR-000) that AC-02.1, AC-03.4 and AC-09.2 rely on; ST-05 adds the full history on
top of it. AC-04.3 (the history keeps the flags after the manager approves) needs ST-03's approve, and ST-03 shows
ST-04's flags, so AC-04.3's test is written with ST-04 and passes when ST-03 merges: ST-04's trace reads 3 of 4
with AC-04.3 marked "closes with ST-03" until then, and both stories' traces read N of N after ST-03. The checkpoint after 3 merged stories falls after ST-01.

## Risks
| Risk | Owner | Mitigation |
|---|---|---|
| When this slice was approved, no story had been built, so nothing measured said 12 stories would fit before the MVP 1 date (2026-12-03) | Product owner | The forecast after the first 3 merged stories, and the drop order above, agreed before the build |
| When this slice was approved, the Stage 5 skills (`build-story`, `review-code`, `release-gate`) were not built yet (the owner's go came 2026-11-30) | Product owner | DEP-01 in the program plan, needed before story 1; built in a parallel session in a git worktree (`sdlc/prompts/05a-build-skills.md`); if it slips, ST-11 slips with it |
| On some phones the seat does not survive into the installed app (Q-13) | Product owner | The installed-app test on an iPhone and one Android phone by 2026-12-02; if it fails, AC-18.5 is shown in the browser only and the install card says so |
| The panel's own connection drops during the walkthrough, and ST-21 waits | Product owner | The second window on the presenter's screen and the recording; a fixed place with solid internet for panel day (confirm — Eugene Tarasov, by 2026-12-04) |
| More guests join at once than the free hosting plan or the per-network-address guest cap allows (Q-12, Q-20), or the panel needs more than the 24 seats one room holds (NL-17) | Platform operations lead | The caps test (`caps.test.ts`) runs at the room's maximum, 24 seats, before G5 (DEP-05; owner's decision, 2026-11-30); the panel size (Q-20) confirms it fits, and a larger panel shares seats on the presenter's screen instead of opening a second room |

## Definition of done
- Tests are written from the acceptance criteria; each test name starts with its AC id (`AC-01.1 …`), and, when the criterion cites a table, the row (`AC-01.2 RF-05 …`); all pass in CI.
- `review-code` has run in a fresh context (never the author) and reports 0 Fix findings.
- The trace reads N of N for the story: requirement → story → AC → test → commit that cites the ST id.
- The screen matches its screen in `docs/travel/prototype/` (WALKTHROUGH.md v2, after G3 condition C2), or the difference has an ADR; the story's `review-code` record holds a 360 CSS pixel screenshot of each new screen beside the prototype screen it matches.
- Every write the story adds is one database function, and the row-level-security test refuses each "no" cell of "Who may do what" the story touches (ADR-009).

## Release criteria
- UAT passes: one step per acceptance criterion of every in-story, run by a non-builder, plus one end-to-end pass.
- The trace reads 12 of 12 stories (fewer only after a change request drops one), and every acceptance criterion of each in-story has a passing test.
- The M-01 unit test computes M-01 from the seeded history and equals its known value (G1 condition C1).
- Every infra-readiness line in ADR-009 except preview-deploys (n/a) reads done with its evidence file: hosting, region, cost-caps, keep-alive, ci, tests, release-freeze, row-level-security, secrets, abuse-caps, threat-model, dependency-scan (12 of 12); `npm audit` reports 0 high findings.
- Playwright passes at 360 CSS pixels and at laptop size, and the automated accessibility scan (axe) reports 0 violations on every screen (PRD, non-functional requirements).
- If no UAT helper is named by 2026-12-01, the product owner runs every UAT step and the end-to-end pass, and
  hand-checks the seed values (DEP-12). Because he also holds the Build lead role (WS-02), the waiver of the
  non-builder rule is recorded in the G5 record with this reason and shown on the program board, and the
  fresh-context review-code records stand as the independent check (owner's decision at G4, 2026-11-29).
- Go / no-go at G5: Eugene Tarasov (product owner).

## UAT plan
Some criteria cannot be walked in full on a screen in MVP 1, and their steps say so. For those, the tester reads the named test in the CI report or runs `npx vitest run app/tests/security`. The reasons, with the criteria each one covers:

- A precondition needs a story that waits: AC-02.2 needs ST-08; AC-03.7 needs ST-13 or ST-19; the Cancelled and "Notice sent to manager" cases of AC-03.5, AC-05.2, AC-06.1 and AC-06.5.
- A build or release check has no screen: AC-04.4, AC-09.3, AC-09.6.
- A tester cannot set the condition up by hand: AC-10.6, AC-10.7, AC-11.4.
- A browser will not refuse a copy on demand: AC-06.4, AC-11.6.
- The request is sent straight to the server: AC-20.4.
- A permission row's screen waits: nine rows of AC-20.1 (step 49).
- A tester cannot time the case by hand, so it relies on CI: AC-03.4 and AC-03.6.

The criteria stay in the slice: they are built and tested as written, so the stories that wait come back without a rewrite.

| Step | AC | What the tester does and sees | Run by |
|---|---|---|---|
| 1 | AC-11.1 | On a laptop browser that has never opened the app, go to eugenetarasov.com/ai-sdlc/app/ with no room link: a new room opens with its seeded demo history, you hold the Org leader seat with an invented persona, and the rule reads "approval required" with "SAMPLE: configurable, not Walmart policy". | UAT helper (did not build it) |
| 2 | AC-11.2 (PM-20) | In the Org leader window tap "Invite" and see the QR code, the short link and "Copy link"; scan the code with a phone and open the link in a second laptop window, and both land in this same room. Then take a Traveler seat in that second laptop window and a Manager seat on the phone, and see that neither offers the invite screen (PM-20). | UAT helper (did not build it) |
| 3 | AC-11.3 | Open the room's short link on a phone that joined by link and look at the seat choice: only Traveler and Manager are offered, never Org leader. A direct request for the org-leader seat has no button, so the tester runs the provided security test command `npx vitest run app/tests/security` and reads that the case named AC-11.3 passes. | UAT helper (did not build it) |
| 4 | AC-11.4 (NL-09) | Not possible by hand during UAT, because a room closes only 30 days after it opens (NL-09): the tester reads in the CI test report that the test named AC-11.4 passes. If the Platform operations lead (WS-03) provides a room whose open date is set 30 days back, the tester opens its link and sees "This room has closed" with no trip, persona or history. | UAT helper (did not build it) |
| 5 | AC-11.5 | In the Org leader window, on the invite screen, tap "Copy link": see "Copied", then paste into a notes app and see the same short link the screen shows. | UAT helper (did not build it) |
| 6 | AC-11.6 | An ordinary browser cannot be made to refuse a copy on demand, so the tester reads in the CI test report that the test named AC-11.6 passes (copy refused, "Couldn't copy. Select the text and copy it by hand." shown, short link still on screen). If any browser refuses the copy during UAT, the tester checks those same words on screen. | UAT helper (did not build it) |
| 7 | AC-10.1 | With the Org leader's invite screen shared on a video call, scan its QR code with a phone camera: the room opens in the phone's browser and asks you to pick a seat, with no sign-up and no app store. | UAT helper (did not build it) |
| 8 | AC-10.2 | Send the short link from "Copy link" in a chat and open it on a second laptop: the same room opens (the same room code in the address) and asks you to pick a seat. | UAT helper (did not build it) |
| 9 | AC-10.3 | On the phone pick Traveler, and on the second laptop pick Manager: each gets an invented persona such as "Taylor (demo)" that no other guest in the room holds, nothing asks for a name, an email or a phone number, and each lands on its first screen (My trips, Team trips). | UAT helper (did not build it) |
| 10 | AC-10.4 (NL-18, NL-17) | Holding one seat in a laptop window, with fewer than 3 seats in this browser (NL-18) and fewer than 24 taken in the room (NL-17), open the room link in a second window of the same browser: Traveler and Manager are offered. Pick one, switch between the windows, and each keeps its own seat and persona. | UAT helper (did not build it) |
| 11 | AC-10.5 | Open the room link with one character of the room code changed (a room that never existed): see "This room has closed" and no trip, persona or other room. A room that has closed is the case in AC-11.4. | UAT helper (did not build it) |
| 12 | AC-10.6 (NL-10) | Not practical by hand, since it takes 31 new guests from one network address in an hour (NL-10): the tester runs the provided caps test (caps.test.ts, named in Risks) and reads that the case named AC-10.6 passes, including "Too many people joined in the last hour. Try again in a few minutes.", no seat taken, no room created, and seated guests still working. | UAT helper (did not build it) |
| 13 | AC-10.7 (NL-17, NL-18) | Filling all 24 seats (NL-17) takes eight browsers, so the tester runs the provided caps test (caps.test.ts) and reads that the case named AC-10.7 passes for each of its three ways in (a browser with no seat, a second window of a seated browser, "Take a new seat" with fewer than 3, NL-18). Each must show "This room is full. Ask the person who invited you to open a new room." with no seat taken and "Continue as" unchanged. | UAT helper (did not build it) |
| 14 | AC-01.1 (RF-01 to RF-12) | From the Traveler seat tap "New trip", fill every field with a valid value (Toronto, 2027-01-11 to 2027-01-13, "Supplier review", $1,200, Economy, government official No) and submit: the trip appears in My trips as "Waiting for manager", and its history shows "Submitted" with your persona and the time. Run each row RF-01 to RF-12 as its own case with a value that meets it, for example RF-10 with Business class and a longest segment of 0.5 hours. | UAT helper (did not build it) |
| 15 | AC-01.2 (RF-01 to RF-12) | From the Traveler seat run each row RF-01 to RF-12 as its own case: break only that field and submit, and see that field show the row's message, the other fields show none, and no new trip appears in My trips. For example RF-07, an estimated cost of 0, shows "Enter a cost above 0". | UAT helper (did not build it) |
| 16 | AC-01.3 (NL-16) | Paste 501 characters into each NL-16 field MVP 1 has (destination and business reason as Traveler, the approval and decline reasons as Manager, the booking reference as Traveler) and save: each shows "Use 500 characters or fewer" and nothing is saved. For the server half the tester runs `npx vitest run app/tests/security` and reads that the case named AC-01.3 passes; the change, comment and cancel reasons wait with ST-13, ST-17 and ST-19. | UAT helper (did not build it) |
| 17 | AC-04.1 (PF-01, PF-02, PF-04, PF-05) | Run each row PF-01, PF-02, PF-04 and PF-05 as its own case: submit a trip that meets the row's "Fires when", open it from the Traveler and the Manager seat, and see the row's "The trip shows" text word for word with its section. For example PF-01 (Business class, longest segment 8 hours, no cost saving) shows "Business class" with "Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving." and the section "Air Travel". | UAT helper (did not build it) |
| 18 | AC-04.2 (PF-03) | Submit a trip that fires only PF-03 (Business class, longest segment 11 hours, no cost saving, government official No, start date more than 14 days out): from the Traveler and the Manager seat it shows "No policy flags". | UAT helper (did not build it) |
| 19 | AC-04.3 | From the Traveler seat submit a flagged trip (London, Business class, 8-hour segment, government official Yes), then approve it from the Manager seat: the approval is accepted, and the history entry for the decision lists the flags that were shown at the time. | UAT helper (did not build it) |
| 20 | AC-04.4 | Not a screen step: this is a build check with no screen. The tester reads in the CI test report that the test named AC-04.4 passes (a rule with no SAMPLE label and no source quoted word for word fails the build, and the failure names that rule). | UAT helper (did not build it) |
| 21 | AC-02.1 (NL-01) | With Team trips open on the Manager's phone, submit a trip from the Traveler seat on the laptop: it shows "Waiting for manager" and appears in the Manager's list within 2 seconds (NL-01), without a reload. | UAT helper (did not build it) |
| 22 | AC-02.2 (NL-01) | Not reachable on screen in MVP 1: every room starts as "approval required" and switching to "notice only" waits with ST-08. The tester reads in the CI test report that the test named AC-02.2 passes ("Cleared to book" at once, "Notice sent to manager" with the time, and the notice in the manager's list within 2 seconds, NL-01). | UAT helper (did not build it) |
| 23 | AC-02.3 | From the Traveler seat open your trip that is "Waiting for manager": see "Waiting for your manager" and no hand-off summary and no "Copy summary". | UAT helper (did not build it) |
| 24 | AC-02.4 | After the Manager declines your trip, tap "Revise and submit again", move the dates a week later and submit: the status is "Waiting for manager", and the history shows "Resubmitted" with the new time after the declined submission. The M-01 clock is not on screen, so the tester also reads in the CI test report that the test named AC-02.4 passes. | UAT helper (did not build it) |
| 25 | AC-02.5 (RF-01 to RF-12) | On a declined trip tap "Revise and submit again" and run each row RF-01 to RF-12 as its own case by breaking that field: the field shows the row's message, nothing is submitted and the trip stays "Declined". For example RF-03, a start date that has passed, shows "Start date has passed". | UAT helper (did not build it) |
| 26 | AC-03.1 | From the Manager seat open a waiting trip, type "Within budget" as the reason and approve: the status is "Cleared to book", the history shows "Approved" with your persona, the time and "Within budget", and the trip stays in Team trips with that decision. | UAT helper (did not build it) |
| 27 | AC-03.2 | From the Manager seat decline a waiting trip with the reason "Combine it with the January visit", once on a first submission and once on a resubmitted one: each shows "Declined", and the Traveler's window shows that reason on the trip. | UAT helper (did not build it) |
| 28 | AC-03.3 | From the Manager seat open a waiting trip, leave the reason empty and tap "Decline": see "Add a reason for declining" and the trip stays "Waiting for manager". | UAT helper (did not build it) |
| 29 | AC-03.4 | Open the same waiting trip from two Manager seats (the phone and a second laptop window), approve it on one, then tap Approve or Decline on the other: see "Already decided" with the first manager's persona and time, and the first decision stands. If the second screen has already updated live and offers no buttons, the by-hand case cannot be set up: read in the CI test report that the test named AC-03.4 passes. | UAT helper (did not build it) |
| 30 | AC-03.5 | From the Manager seat open a "Cleared to book", a "Booked" and a "Declined" trip: none offers Approve or Decline, and no new decision appears in its history. The refusal of a decision sent straight to the server, and the "Cancelled" case MVP 1 cannot reach (ST-19 waits), are checked by running `npx vitest run app/tests/security` and reading that the case named AC-03.5 passes. | UAT helper (did not build it) |
| 31 | AC-03.6 | Read in the CI test report that the test named AC-03.6 passes. If UAT spans two days, also by hand: from the Traveler seat submit a trip whose start date is today and leave it waiting; the next day (Central time) open it from the Manager seat: see "Start date has passed", Decline works with a reason, and an attempt to approve it is refused. | UAT helper (did not build it) |
| 32 | AC-03.7 | Not reachable on screen in MVP 1: a trip changes or is cancelled only through ST-13 and ST-19, which wait. The tester reads in the CI test report that the test named AC-03.7 passes (a decision made on values that are no longer current is refused with "This trip changed. Review it again." and no decision is recorded). | UAT helper (did not build it) |
| 33 | AC-09.1 | In a new room, from the Org leader seat open "Org report": M-01, M-02 and M-03 equal the expected values recorded with the seed (the hand-checked sheet next to the seed file, DEP-12), and the number of decisions behind M-01, the requests waiting (0) and the trips by status are each labeled "Demo data". | UAT helper (did not build it) |
| 34 | AC-09.2 (NL-01) | With the org report open in the Org leader window, approve a waiting trip from the Manager seat: within 2 seconds (NL-01), without a reload, the number of decisions is one higher and M-01 changes in place. The exact new median (seeded waits plus the new one) is not something a tester can work out on screen, so the tester also reads in the CI test report that the test named AC-09.2 passes. | UAT helper (did not build it) |
| 35 | AC-09.3 (WE-01 to WE-11) | Not a screen step: a room's data cannot be set to each row's case. The tester reads in the CI test report that each row WE-01 to WE-11 passes as its own case, for example WE-07 (eight Booked trips, one "Booked before it was cleared") gives 88%. | UAT helper (did not build it) |
| 36 | AC-09.4 | From the Org leader seat scroll the whole org report: it shows totals only, with no trip's destination, business reason or cost (no "Toronto", "Supplier review" or "$1,200" from your own trip). | UAT helper (did not build it) |
| 37 | AC-09.5 | From the Manager seat open Team trips, tap "Show the demo history", and then open one seeded trip: each seeded trip carries the label "Demo data" in the list and on the trip. | UAT helper (did not build it) |
| 38 | AC-09.6 | Not a screen step: this is a release check with no screen. The tester reads in the CI test report that the test named AC-09.6 passes (the check fails and names the measure when a computed M-01, M-02 or M-03 differs from the recorded value). | UAT helper (did not build it) |
| 39 | AC-06.1 | From the Traveler seat open your approved trip (London, $4,200): the hand-off summary shows your persona, destination, dates, business reason, travel class, estimated cost, "Approved by" with the manager's persona and the time, each flag's exact words, and "Booking happens at the approved agency or booking tool, not here"; open it again once Booked and see the same. The "Notice sent to manager" form waits with ST-08 (see AC-02.2). | UAT helper (did not build it) |
| 40 | AC-06.2 (PF-04) | On a cleared trip where you answered Yes to the government-official question (PF-04), open the hand-off summary: it carries the line "Additional approvals may be required. This app does not give them." | UAT helper (did not build it) |
| 41 | AC-06.3 | On a cleared trip tap "Copy summary": see "Copied", paste into a notes app, and the text matches the summary on screen line for line; repeat on a Booked trip. | UAT helper (did not build it) |
| 42 | AC-06.4 | An ordinary browser cannot be made to refuse a copy on demand, so the tester reads in the CI test report that the test named AC-06.4 passes (copy refused, "Couldn't copy. Select the text and copy it by hand." shown, summary still on screen). If any browser refuses the copy during UAT, the tester checks those same words on screen. | UAT helper (did not build it) |
| 43 | AC-06.5 | From the Traveler seat open a trip that is "Waiting for manager" and one that is "Declined": neither offers a hand-off summary. "Cancelled" cannot be reached in MVP 1 (ST-19 waits), so the tester reads in the CI test report that the test named AC-06.5 passes for it. | UAT helper (did not build it) |
| 44 | AC-07.1 (CF-01 to CF-04) | On your cleared trip tap "Record the agency's confirmation", enter the reference "ABC123", today's date and a total of $1,180, and save: the status is "Booked" and the history shows "Booked" with the reference, the date, the total and your persona. Run each row CF-01 to CF-04 as its own case with a value that meets it, for example CF-03 with today's date as the booked date. | UAT helper (did not build it) |
| 45 | AC-07.2 (CF-01 to CF-04) | On a cleared trip run each row CF-01 to CF-04 as its own case by breaking that field and saving: the field shows the row's message and the trip stays "Cleared to book". For example CF-03, tomorrow's date, shows "The booked date can't be in the future". | UAT helper (did not build it) |
| 46 | AC-07.3 | On a trip cleared today, record a confirmation with yesterday as the booked date: the trip becomes "Booked" with the label "Booked before it was cleared", and in the Org leader window the org report's M-02 falls below its seeded value. | UAT helper (did not build it) |
| 47 | AC-07.4 | From the Traveler seat open your own trips that are "Waiting for manager", "Declined" and "Booked": none offers "Record the agency's confirmation". The refusal of a confirmation sent straight to the server is checked by running `npx vitest run app/tests/security` and reading that the case named AC-07.4 passes. | UAT helper (did not build it) |
| 48 | AC-07.5 | On your cleared trip tap "Record the agency's confirmation", then "Get the demo agency reply": see "Demo data: not a real booking" with a reference, today's date as the booked date and the trip's estimated cost as the total; record it and the trip is "Booked". | UAT helper (did not build it) |
| 49 | AC-20.1 (PM-01 to PM-20) | Run each "no" cell of rows PM-01 to PM-20 as its own case: that seat's screens do not offer the action, and pasting that screen's address (copied from a seat that may use it) shows "Your seat can't do this" and none of the data. For example PM-12, the org report's address pasted into a Traveler window; a seeded trip opened from a Traveler seat shows "You can't open this trip" instead. Rows PM-03, PM-07, PM-08, PM-10, PM-11, PM-14, PM-15, PM-16 and PM-18 have no screen in MVP 1 (their stories wait, or the row is "no" for every seat: PM-14, PM-15, PM-16): for those the tester runs `npx vitest run app/tests/security` and reads that each case named for them passes. | UAT helper (did not build it) |
| 50 | AC-20.2 | Copy a trip's address from a Traveler window and open it in a Traveler window of another browser (a different persona): see "You can't open this trip" and none of its details. Writes on another traveler's trip have no screen, so the tester also runs `npx vitest run app/tests/security` and reads that the case named AC-20.2 passes. | UAT helper (did not build it) |
| 51 | AC-20.3 | Do one allowed action per reach and see it go through: a Manager approves another persona's waiting trip (team), a Traveler records a confirmation on their own cleared trip (own), and the Org leader opens the org report (yes). Where one is refused for another reason, the message is that story's own (for example "Already decided"), never "Your seat can't do this". | UAT helper (did not build it) |
| 52 | AC-20.4 (PM-01 to PM-20) | Not a screen step: these are requests sent straight to the server. The tester runs the provided security test command `npx vitest run app/tests/security` and reads that every case it names for a "no" cell of PM-01 to PM-20 passes (for example PM-04, a Traveler's approve sent straight to the server); PM-17 for a Manager and PM-20 send no request and are covered by AC-20.1. | UAT helper (did not build it) |
| 53 | AC-05.1 (NL-01) | Keep your waiting trip open in the Traveler window while the Manager on the phone declines it with "Combine it with the January visit": within 2 seconds (NL-01), without a reload, the Traveler sees "Declined" and the reason. | UAT helper (did not build it) |
| 54 | AC-05.2 | Take one trip through submit, decline, resubmit, approve and record the confirmation, then open it from the Traveler and the Manager seat: the history lists Submitted, Declined, Resubmitted, Approved and Booked in order, each with a persona and a time. The other event kinds (notice sent, commented, changed, change declined, cancelled, confirmation replaced) cannot be made in MVP 1, so the tester reads in the CI test report that the test named AC-05.2 passes. | UAT helper (did not build it) |
| 55 | AC-18.1 | In a Traveler window that holds two trips, reload the page: the same seat, the same persona and both trips are still there. | UAT helper (did not build it) |
| 56 | AC-18.2 | Close the Traveler window, then open the room link again in the same browser: "Continue as" is offered with your persona; tap it and the same seat and trips come back. | UAT helper (did not build it) |
| 57 | AC-18.3 | As the room's opener, close the Org leader window and open eugenetarasov.com/ai-sdlc/app/ with no room link in the same browser: you are offered your room and its Org leader seat before any new room is created. | UAT helper (did not build it) |
| 58 | AC-18.4 | After joining a room on an Android phone in Chrome and on an iPhone in Safari, tap "Add to Home Screen": Android opens the browser's own install prompt and the iPhone shows the written steps; decline on each and the app keeps working in the browser. | UAT helper (did not build it) |
| 59 | AC-18.5 | Add the app to the home screen from a room on an iPhone and on an Android phone (Q-13), close the browser and open the icon: the same room opens with "Continue as" and your persona, and no new room is created. | UAT helper (did not build it) |
| 60 | AC-18.6 | Open the room link on a device that has never joined, or after clearing the site's data: no "Continue as" is offered; pick Traveler and get a new persona. The old persona's trips still show in the Manager's Team trips but not in your My trips, and their address shows "You can't open this trip". | UAT helper (did not build it) |
| 61 | AC-18.7 (NL-18) | In one browser take a Traveler and a Manager seat in two windows, close both, and open the room link in a new window: "Continue as" lists both with role and persona, newest first, plus "Take a new seat" (fewer than 3, NL-18). Take a third seat, keep all 3 windows open, open the link in a fourth window, and see "This browser already holds 3 seats in this room. Use one of its windows." | UAT helper (did not build it) |

End-to-end pass: ST-11, ST-10, ST-01, ST-04, ST-02, ST-03, ST-06, ST-07, then ST-09 (the new decision moves M-01 in the org report) on one phone and one laptop · run by the UAT helper (did not build it)

## Change control
After G4, a new requirement is not added to this slice. It becomes a change request `CR-nn` in `program/plan.yaml`;
`run-program` computes its critical-path impact; the owner decides (accept and move a date, swap it for a story of the
same size, or defer it). Engineers are never asked to absorb it silently.

| Id | Change | Critical-path impact | Decision |
|---|---|---|---|
| CR-01 | Fix the declined-change defect (G2 condition C6) and build ST-13 in MVP 1 as MS-23, after ST-07 and before UAT | Computed by `change_impact.py` on 2026-11-30: go-live stays 2026-12-03 (no change), and 1 milestone moves (MS-23, new). UAT has 0 planned days, so ST-13's criteria join the same evening (G4 record, C4) | Proposed; the owner decides after the forecast at MS-14 (G4 condition C1) |

## Open questions
| Question | Owner | Answer by |
|---|---|---|
| Who is the UAT helper, a person who did not build the app? | Eugene Tarasov | 2026-12-01 |
| Does the seat survive into the installed app on an iPhone and one Android phone? (PRD Q-13) | Eugene Tarasov | 2026-12-02 |
| How many panelists join, on how many devices? (PRD Q-20) | Eugene Tarasov | 2026-12-04 |
| Where does the presenter sit on panel day, with solid internet? | Eugene Tarasov | 2026-12-04 |
