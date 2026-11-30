---
doc_type: prd
app: travel
version: 7
status: approved
owner: Eugene Tarasov (product owner)
brief: docs/travel/00-brief.md
sources:
  - docs/travel/00-brief.md
  - docs/travel/gates/G1.md
  - docs/travel/gates/G3.md
  - docs/travel/adr/ADR-000-risk-spike-before-framing.md
  - docs/travel/adr/ADR-003-model-claude-haiku-extraction-only.md
  - docs/travel/adr/ADR-007-rooms-and-seats.md
  - docs/travel/adr/ADR-008-join-qr-link-installable-app.md
  - docs/travel/adr/ADR-009-architecture-and-infra-readiness.md
  - https://one.walmart.com/content/dam/gts-spark/home/company/policies/policies-documents/travel/Global-Travel-and-Expenses-Guidelines.pdf
  - https://www.w3.org/TR/WCAG22/
---

# Business travel requests: product requirements

**What binds the build:** Requirements, "Who may do what", "How each is computed" with its worked examples (WE),
"What a change or a cancel does" with its notes (CC), Rules and limits, User stories, Non-functional requirements,
Terms and Open questions. The other sections explain them. If two places disagree, the document has a defect: stop and ask.

**How to cite it:** every requirement, story, criterion, table row and open question has an id. A test's name starts
with the criterion it proves and, when that criterion points at a table, the row: `AC-01.2 RF-05 end date before start`.

## Summary

| | |
|---|---|
| **Problem** | A travel request waits in an inbox while fares rise, and nobody has one trusted record of a trip (brief, A-01). |
| **Who it serves** | The traveler first, then their manager, then the org leader. |
| **What it does** | Request, approve and book: the traveler requests a trip, the manager decides with the policy flags in view, the cleared trip is handed to the approved agency, and the agency's confirmation is recorded. |
| **What it never does** | Book or pay. Booking stays with the approved agency. |
| **Success** | M-01: a decision within 1 business day (median, per org). |
| **MVP 1** | 2026-12-03 (owner's decision, 2026-11-28; it answers the brief's open item), on demo data only, used by guests on their own devices in a demo room. |

## Goals and measures

1. **Shorten the wait.** A traveler gets a decision in a business day, not an email thread.
2. **Keep one record.** Every trip has one history, from request to Booked, that nobody can edit.
3. **Keep policy in view.** Flags show the guideline's own words. They inform; the manager decides.

| Id | Kind | Measure | Target |
|---|---|---|---|
| M-01 | Success metric | Median business days from request to the manager's decision, per org | 1 business day or less (the brief's target) |
| M-02 | Guardrail | Share of Booked trips that were cleared on or before the booked date | 100% (owner's target, 2026-11-28) |
| M-03 | Guardrail | Share of finished trips whose outcome is recorded in the app | 90% (owner's target, 2026-11-28) |

**How each is computed**

- **M-01** counts every submission that has received a decision. An approval and a decline both stop the clock.
    - Not counted: a submission still waiting, or cancelled before a decision. The report shows how many are waiting.
    - A new clock starts with every new submission (see "Submission" under Terms).
    - The clock keeps running through a change made while the trip is still waiting.
    - Each wait is kept unrounded. With an even number of decisions the median is the mean of the two middle waits.
      Only the number shown is rounded, to one decimal, half up.
    - The baseline is the brief's open item (Q-02).
- **A business day** is 24 hours of Monday-to-Friday time in the org's time zone. Saturday and Sunday hours are
  skipped. There is no holiday calendar in MVP 1 (owner's decision, 2026-11-28).
- **M-02** is the Booked trips whose latest cleared date is on or before their latest booked date, divided by all
  Booked trips. A cancelled trip is not counted. The booked date is what the traveler records, so M-02 is
  self-reported until agency data exists. Shown as a whole percent, rounded half up.
- **M-03** takes the trips whose latest submission was cleared and whose start date has passed, and gives the share
  that are Booked or Cancelled in the app. A trip whose latest submission is waiting or declined is not counted; a
  declined change is set aside first (see "What a change or a cancel does"). Shown as a whole percent, rounded half
  up. It is the measure the brief's Risks promised for the trusted record. In a room used on a single day it shows the
  seeded value only: a live trip enters it the day after its start date.

**Worked examples** (each row is a test)

| Id | Measure | Given | Expected |
|---|---|---|---|
| WE-01 | M-01 | Submitted Friday 15:00, decided Monday 15:00 | 1.0 business day |
| WE-02 | M-01 | Submitted Monday 09:00, decided the same Monday 17:00 | 8 of 24 hours; on its own it shows as 0.3 business days |
| WE-03 | M-01 | Submitted Saturday 10:00, decided Monday 12:00 | 0.5 business days |
| WE-04 | M-01 | Two decisions, with waits of 8 and 14 weekday hours | 0.5 business days (the mean, 11 of 24 hours, rounded) |
| WE-05 | M-01 | No submission has received a decision | "No wait to measure" and no number |
| WE-06 | M-02 | Four Booked trips, one of them "Booked before it was cleared" | 75% |
| WE-07 | M-02 | Eight Booked trips, one of them "Booked before it was cleared" | 88% (87.5 rounded half up) |
| WE-08 | M-02 | No Booked trip | "No booked trips yet" and no percentage |
| WE-09 | M-03 | Five cleared trips whose start date has passed: three Booked, one Cancelled, one still "Cleared to book" | 80% |
| WE-10 | M-03 | Every cleared trip starts in the future | "No finished trips yet" and no percentage |
| WE-11 | M-03 | One trip whose start date has passed. It was Booked, then changed, and the manager declined the change before the start date | 100% (the trip counts, as Booked) |

## Users and jobs

| Role | Job to be done | How often |
|---|---|---|
| Traveler | Request a trip with its business reason and see where it stands, up to Booked | confirm — the panel (asked by Eugene Tarasov in the walkthrough), by 2026-12-04 |
| Manager | Approve, or decline with a reason, with the policy flags in view. In a notice-only org: be told, with nothing required | confirm — the panel (asked by Eugene Tarasov in the walkthrough), by 2026-12-04 |
| Org leader | Choose the org's rule and see M-01, M-02 and M-03 for the org | confirm — the panel (asked by Eugene Tarasov in the walkthrough), by 2026-12-04 |

Not users: the approved agency (it receives a hand-off through its own channel, A-05), and admins (there is no admin
role).

**Who may do what**

Each cell is one of four words. **own:** only on trips this seat's persona submitted. **team:** on the trips of every
traveler in the room. **yes:** allowed. **no:** refused.

| Id | Action | Traveler | Manager | Org leader |
|---|---|---|---|---|
| PM-01 | Read a trip: fields, flags, history, decision | own | team | no |
| PM-02 | Submit or resubmit a trip | own | no | no |
| PM-03 | Change or cancel a trip | own | no | no |
| PM-04 | Approve or decline a waiting trip | no | team | no |
| PM-05 | Record a booking confirmation | own | no | no |
| PM-06 | Read a booking confirmation | own | team | no |
| PM-07 | Write a comment on a notice | no | team | no |
| PM-08 | Read a comment on a notice | own | team | no |
| PM-09 | See which rule the org applies | yes | yes | yes |
| PM-10 | Set the org's rule | no | no | yes |
| PM-11 | Read the rule log | no | yes | yes |
| PM-12 | Read the org report | no | no | yes |
| PM-13 | Read a seeded trip, labeled "Demo data" | no | team | no |
| PM-14 | Decide, change, cancel or book a seeded trip | no | no | no |
| PM-15 | Edit or delete a decision, a history entry, a rule-log entry or a comment | no | no | no |
| PM-16 | See or change anything in another room | no | no | no |
| PM-17 | Read or copy a trip's hand-off summary | own | no | no |
| PM-18 | Ask the assistant to read typed or pasted text | yes | no | no |
| PM-19 | Ask for the demo agency reply | own | no | no |
| PM-20 | Open the invite screen (QR code, short link and "Copy link") | no | no | yes |

- **Decided from a Manager seat, never from the seat that submitted.** Every Manager seat in a room manages every
  traveler in that room. With company sign-in the decider is the traveler's direct manager (A-02).
- **The org-leader seat belongs to the guest who opened the room.** That guest also gets the invite screen. Like any
  guest, they can open the room link in another window and take a Traveler or a Manager seat there.
- **A new room starts with the rule "approval required",** so the seeded history and a first request both show an
  approval.
- **Seeded trips belong to seeded personas, not to guests.** Every one is already decided and has a start date that
  has already passed, so the seeded part of each measure never moves.
- **Records are permanent.** The only deletion is the whole demo room when it closes.

## In scope

This release covers one trip from request to Booked, for one org in one demo room.

- **Request:** a trip with its business reason, cost estimate, travel class and the government-official question.
- **Approve:** the org's rule decides the path (approval required, or notice only); the manager approves or declines.
- **Policy flags:** three kinds (Business class, government official, short notice), computed in code, each with its
  source.
- **Book:** a hand-off summary for the approved agency, then the agency's confirmation recorded by the traveler.
- **Change and cancel:** with a business reason; a change goes back through the org's rule.
- **Org report:** M-01, M-02 and M-03, from a seeded demo history plus live requests.
- **Join from your own device:** a room link, a seat and an invented persona. No account, no app store.
- **A model that only extracts:** it turns a typed sentence into form fields the traveler confirms, under a hard cap.

Which of these stories are built for MVP 1 is decided at gate G4, with a reason for each one left out.

## Non-goals

Out of scope for this release. Each is something a stakeholder will ask for.

- **Booking and payment in the app,** expense reports, group and event travel, travel documents and traveler
  security tracking (all out of scope in the brief).
- **Company sign-in and a real org directory.** MVP 1 uses rooms, seats and invented personas.
- **Email, chat or push notifications.** MVP 1 notifies inside the app only. They are needed before any real pilot,
  because a manager who isn't told can't decide within a day; that belongs to the rollout plan.
- **A manager's own trips,** and approval by more than one person (A-02).
- **A trip-by-trip view, spend reporting or budget reporting** for org leaders. The org report shows totals only.
- **Any integration with the agency or the online booking tool.** The hand-off is a summary the traveler sends (A-05).
- **Country-specific approval rules** and appendices (not public), and holiday calendars.
- **Working offline.** The app says it is offline and saves nothing until the connection is back.
- **Coordinators, travel admins** and booking on someone else's behalf.

## How it works

1. **Join.** A guest opens the room link and takes a seat: Traveler or Manager.
2. **Request.** The traveler submits a trip. The app shows any policy flags, with the guideline's own words.
3. **The org's rule.** Approval required: the trip waits for the manager. Notice only: it is cleared at once and the
   manager is told.
4. **Decide.** The manager approves, or declines with a reason. The traveler sees it within 2 seconds.
5. **Hand off.** The traveler sends the hand-off summary to the approved agency. Booking happens there.
6. **Book.** The traveler records the agency's confirmation. The trip is Booked.
7. **Report.** The org leader sees M-01, M-02 and M-03 for the org.

**Trip statuses**

| Status | Means | Who moves it there |
|---|---|---|
| Waiting for manager | Submitted in an approval-required org | Traveler |
| Cleared to book | Approved, or notice sent in a notice-only org | Manager (approval), the app (notice) |
| Declined | The manager said no, with a reason | Manager |
| Booked | The agency's confirmation is recorded | Traveler |
| Cancelled | The traveler cancelled, with a reason | Traveler |

There is no draft status: nothing is saved until the traveler submits.

**What a change or a cancel does**

"Org rule" is the rule in force when the traveler makes the change. When CC-08 applies, it decides the change.

| Id | Trip status | Org rule | A change, with a reason | A cancel, with a reason |
|---|---|---|---|---|
| CC-01 | Waiting for manager | Either | Stays "Waiting for manager". The manager sees the new values within 2 seconds. The M-01 clock keeps running | "Cancelled". Not counted in M-01 |
| CC-02 | Cleared to book | Approval required | Back to "Waiting for manager". A new M-01 clock starts | "Cancelled" |
| CC-03 | Cleared to book | Notice only | Stays "Cleared to book". A new notice goes to the manager | "Cancelled" |
| CC-04 | Booked | Approval required | Message "Change the booking at the agency after your manager approves the change". Back to "Waiting for manager", and a new M-01 clock starts. The earlier confirmation stays in the history, marked "Replaced" | Message "Cancel the booking at the agency too". "Cancelled". Leaves the Booked trips that M-02 counts |
| CC-05 | Booked | Notice only | Message "Change the booking at the agency too". "Cleared to book", with a new notice. The earlier confirmation is marked "Replaced" | Message "Cancel the booking at the agency too". "Cancelled". Leaves the Booked trips that M-02 counts |
| CC-06 | Declined | Either | Refused. The trip offers "Revise and submit again" instead (ST-02) | Refused |
| CC-07 | Cancelled | Either | Refused | Refused |
| CC-08 | Any status, once the start date has passed | Either | Refused, with "This trip has started. It can't be changed here." | As the row for its status |
| CC-09 | A trip with a confirmation in its history, cancelled under CC-01 to CC-05 | Either | No effect on a change | Also shows "Cancel the booking at the agency too" |

- After every accepted change the history shows the old values, the new values and the reason.
- After every accepted cancel the manager sees the cancellation and its reason within 2 seconds, and the trip's
  record stays readable.
- **If the manager declines a change** to a trip that was "Cleared to book" or "Booked", the trip returns to the
  status and values of its last cleared submission (also when it was changed again while it waited), an earlier
  confirmation is no longer marked "Replaced", and the history shows "Change declined" with the manager's reason. The
  decline still counts in M-01. For M-02, M-03 and the short-notice flag (PF-05) a declined change is set aside: the
  trip's latest submission is again the one it was last cleared on.
- **A cancel of a trip that has a confirmation in its history** also shows "Cancel the booking at the agency too"
  (CC-09). It applies only to a cancel that is accepted; CC-06 and CC-07 still refuse.

## Requirements

| Id | Requirement | Priority | Traces to |
|---|---|---|---|
| REQ-01 | A traveler can submit a trip request: destination, dates, business reason, estimated cost in US dollars, travel class (for Business class: the longest flight segment in hours and whether there is a cost saving), and whether they will provide travel or lodging for a non-US government official | Must | M-01; How it works today, step 1 |
| REQ-02 | On submit, the request follows the org's rule: under "approval required" it waits for the manager's decision; under "notice only" the manager is notified and the trip is cleared | Must | M-01; Constraints (each org chooses its approval rule) |
| REQ-03 | A manager can approve, or decline with a reason; the record of who decided, when and why is kept and cannot be edited | Must | M-01; Constraints (decision records) |
| REQ-04 | Each request is checked against the policy rules in code; each flag shows the guideline's exact words and section, or the SAMPLE label; a flag never blocks and never decides | Must | Constraints (policy checks quote the guidelines; flags never decide); G1 condition C3 |
| REQ-05 | Traveler and manager see one record of each trip: its current status and its full history, updated without a reload, and they are told when the screen is not live | Must | Problem ("one trusted record of a trip") |
| REQ-06 | A cleared trip produces a hand-off summary for the approved agency, or for the approved online booking tool the guidelines also name, and says plainly that booking happens there and not in the app | Must | Constraints (booking stays with the approved agency); A-05 |
| REQ-07 | The traveler records the agency's confirmation (booking reference, booked date, total) and the trip becomes Booked | Must | How it works today, step 4; Problem ("one trusted record of a trip") |
| REQ-08 | An org leader chooses the org's rule; a new rule applies to whatever is submitted after it (new requests, resubmissions, and changes to cleared or Booked trips), never to trips already waiting, and every change of rule is logged | Must | Constraints (each org chooses its approval rule); A-07 |
| REQ-09 | An org report shows M-01, M-02 and M-03 for the org, computed from the trip records; in MVP 1 from a seeded demo history, every row labeled, plus live requests | Must | M-01; A-08; Risks (a second measure for the trusted record); G1 condition C1 |
| REQ-10 | A person joins a room from their own phone or laptop in one step, both from a shared screen and from a chat message, with no account and no app store, takes a seat, and keeps it | Must | Constraints (the walkthrough is remote, brief v6) |
| REQ-11 | Model calls are capped per guest and per day; the cap is checked on the server before every call; at the cap the app keeps working without the model. It applies whenever REQ-13 or REQ-14 is built | Must | Constraints (model spend is capped, plus a per-guest call limit) |
| REQ-12 | A traveler can change or cancel a trip with a business reason; a change goes back through the org's rule and the history is kept | Must | Constraints (trip changes and cancellations are in scope) |
| REQ-13 | A traveler can describe the trip in a sentence; the model extracts the fields and the traveler confirms each one before submitting; the model never approves, scores, flags or reads policy | Should | How it works today, step 1; A-11 (assumed, not in the brief; Q-07) |
| REQ-14 | The traveler can paste the agency's reply and the model extracts the confirmation fields for the traveler to confirm | Could | M-03 (a confirmation that is quick to record gets recorded); A-11 |
| REQ-15 | A booked total above the cleared estimate is flagged to the manager, as a SAMPLE rule | Could | Who it affects (managers own the "economical fare" discussion) |
| REQ-16 | In a notice-only org the manager can answer a notice with a comment; it never blocks | Could | Evidence ("the best practice is that associates inform their managers") |
| REQ-17 | Each seat can see and do only what "Who may do what" allows; everything else is refused on the server, and records are permanent | Must | Problem ("one trusted record of a trip"); Constraints (decision records cannot be edited) |

**Three notes on this table**

- **How REQ-10 is met in the walkthrough** is the owner's decision of 2026-11-23: the join link is shown as a QR code
  on the shared screen and as a short link in the chat, and the app can be added to the home screen. ADR-008 lists
  the options considered.
- **REQ-12 was a Should in the first draft.** The owner made it a Must on 2026-11-28: the Cancelled status and the
  trip history depend on it, and the brief puts changes and cancellations in scope.
- **A decline needs a reason; an approval does not.** A required reason on every approval would slow the decision
  M-01 measures. The "why" of an approval is the traveler's business reason plus the flags kept with the decision.

## Rules and limits

The stories point at these tables by row id. Each row is a test case. Prefixes: **RF** request fields, **CF**
confirmation fields, **PF** policy flags, **NL** numbers and limits. Three more tables with row ids sit where they
are read first: **WE** worked examples (Goals and measures), **PM** who may do what (Users and jobs), **CC** what a
change or a cancel does (How it works).

**Request fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| RF-01 | Destination | Required | "Needed to submit" |
| RF-02 | Start date | Required | "Needed to submit" |
| RF-03 | Start date | Today or later | "Start date has passed" |
| RF-04 | End date | Required | "Needed to submit" |
| RF-05 | End date | On or after the start date | "End date is before the start date" |
| RF-06 | Business reason | Required | "Add the business reason" |
| RF-07 | Estimated cost | A number above 0, in US dollars | "Enter a cost above 0" |
| RF-08 | Travel class | One of Economy, Premium economy, Business (a sample list; the guidelines name only Business class) | "Needed to submit" |
| RF-09 | Longest flight segment, in hours | Required when the class is Business | "Needed for Business class" |
| RF-10 | Longest flight segment, in hours | When given: a number above 0 | "Enter hours above 0" |
| RF-11 | Is there a cost saving? | Answered when the class is Business | "Needed for Business class" |
| RF-12 | Travel or lodging for a non-US government official? | Answered yes or no | "Needed to submit" |

**Confirmation fields**

| Id | Field | Rule | Message when the rule is broken |
|---|---|---|---|
| CF-01 | Booking reference | Required | "Add the booking reference" |
| CF-02 | Booked date | Required | "Add the booked date" |
| CF-03 | Booked date | Today or earlier | "The booked date can't be in the future" |
| CF-04 | Total | A number above 0, in US dollars | "Enter a total above 0" |

**Policy flags**

| Id | Flag | Fires when | The trip shows | Source |
|---|---|---|---|---|
| PF-01 | Business class | Class is Business, the longest segment is 9 hours or less, and no cost saving is stated | "Business class" with the exact words "Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving." | Guidelines, section "Air Travel" |
| PF-02 | Business class, cost saving stated | Class is Business, the longest segment is 9 hours or less, and the traveler states a cost saving | "Business class: the traveler states a cost saving" with the same exact words | Guidelines, section "Air Travel" |
| PF-03 | Business class, long flight | Class is Business and the longest segment is more than 9 hours | Nothing (no Business-class flag) | Guidelines, section "Air Travel" |
| PF-04 | Government official | The traveler answers yes to the government-official question | The exact words "If the associate plans to provide travel and/or lodging for a non-US government official, additional approvals may be required." and the line "This app flags it and does not decide it" | Guidelines, section "Travel Approval" |
| PF-05 | Short notice | The start date is fewer than 14 days after the date of the trip's latest submission | "14 days is a sample threshold. SAMPLE: configurable, not Walmart policy", then "The guidelines give no number here. They say:" and the exact words "Generally, airfare increases significantly closer to the travel date." | SAMPLE; the quote is from the Guidelines, section "Advance Booking Requirements" |

The org's rule is also a sample: wherever the app shows it, it carries the label "SAMPLE: configurable, not Walmart
policy".

**Numbers and limits**

A criterion that uses one of these numbers cites its row. If the number in a criterion and the number here differ,
this table is right and the criterion has a defect.

| Id | Limit | Value | Where the number comes from |
|---|---|---|---|
| NL-01 | A change shows on the other person's screen | Within 2 seconds, no reload | The pass bar of the risk spike in ADR-000, which measured 0.1 to 0.9 seconds |
| NL-02 | Model calls per guest per UTC day | 10 | Owner's number, 2026-11-28 |
| NL-03 | Model calls per UTC day, all rooms together | 200 | Owner's number, 2026-11-28 |
| NL-04 | Text sent to the model: a trip sentence | 1 to 500 characters | Owner's number, 2026-11-28 |
| NL-05 | Text sent to the model: a pasted agency reply | 1 to 4,000 characters | Owner's number, 2026-11-28 |
| NL-06 | A model call is abandoned | After 8 seconds | Owner's number, 2026-11-28, to be measured in the build (Q-14) |
| NL-07 | The "Not live" notice appears | After 30 seconds without a live connection | Owner's number, 2026-11-28, to be measured in the build (Q-14) |
| NL-08 | The first screen shows its first action | Within 3 seconds on a phone over cellular | Owner's number, 2026-11-28, to be measured in the build (Q-14) |
| NL-09 | A room closes | 30 days after it was opened | Owner's number, 2026-11-28 |
| NL-10 | New guests | 30 per hour per network address | Owner's setting, 2026-11-23, made during the risk spike; Supabase counts it per network address. Enough for a panel joining at once (ADR-009, answering Q-12) |
| NL-11 | Smallest screen | 360 CSS pixels wide | Owner's number, 2026-11-28 |
| NL-12 | Model spend | $20 a month | The brief, Constraints. At the caps NL-02 to NL-05 the worst month is $4.65 on Claude Haiku 5.5 (ADR-003, answering Q-11) |
| NL-13 | Short-notice threshold | 14 days | SAMPLE: configurable, not Walmart policy (Q-10) |
| NL-14 | Business-class threshold | Longest segment over 9 hours | Guidelines, section "Air Travel" |
| NL-15 | A save is abandoned when the server does not answer | confirm — Eugene Tarasov, by 2026-12-02 | To be set and measured in the build (Q-14) |
| NL-16 | Longest free-text entry (business reason, approval and decline reasons, change and cancel reasons, comment, destination, booking reference) | 500 characters, counted as Unicode characters the same way in the app and on the server | Stage 3 security checklist (ADR-009, answering Q-18) |
| NL-17 | Seats in a room | 24: the org-leader seat and 23 Traveler or Manager seats | Stage 3 decision on rooms (ADR-007, answering Q-13) |
| NL-18 | Seats one browser holds in a room | 3, one per window | Stage 3 decision on rooms (ADR-007, answering Q-13) |

## User stories

| Story | Title | Role | Requirement | Priority |
|---|---|---|---|---|
| ST-01 | Request a trip | Traveler | REQ-01 | Must |
| ST-02 | Know whether I wait or can book | Traveler | REQ-02 | Must |
| ST-03 | Decide a request | Manager | REQ-03 | Must |
| ST-04 | See policy flags with their source | Manager | REQ-04 | Must |
| ST-05 | Follow my trip without asking | Traveler | REQ-05 | Must |
| ST-06 | Hand the cleared trip to the agency | Traveler | REQ-06 | Must |
| ST-07 | Record the agency's confirmation | Traveler | REQ-07 | Must |
| ST-08 | Set my org's rule | Org leader | REQ-08 | Must |
| ST-09 | See my org's numbers | Org leader | REQ-09 | Must |
| ST-10 | Join from my own device | Guest | REQ-10 | Must |
| ST-11 | Open a room and invite others | Guest | REQ-10 | Must |
| ST-12 | Keep model spend capped | Product owner | REQ-11 | Must |
| ST-13 | Change a trip | Traveler | REQ-12 | Must |
| ST-14 | Describe my trip in a sentence | Traveler | REQ-13 | Should |
| ST-15 | Paste the agency's reply | Traveler | REQ-14 | Could |
| ST-16 | Know when a booking cost more | Manager | REQ-15 | Could |
| ST-17 | Comment on a notice | Manager | REQ-16 | Could |
| ST-18 | Come back to my seat | Guest | REQ-10 | Must |
| ST-19 | Cancel a trip | Traveler | REQ-12 | Must |
| ST-20 | Be refused what my seat may not do | Guest | REQ-17 | Must |
| ST-21 | Know when my screen is not live | Guest | REQ-05 | Must |

### ST-01 — Request a trip

**As a** traveler, **I want** to request a trip with its business reason, **so that** my manager has what they need to decide.

Requirement: REQ-01 · Must

Acceptance criteria:

- **AC-01.1** **Given** I hold a Traveler seat and every field meets its rules (RF-01 to RF-12), **When** I submit, **Then** the trip appears in my list with the status the org's rule gives it, and its history shows "Submitted" with my persona and the time.
- **AC-01.2** **Given** one or more fields break a rule (RF-01 to RF-12), **When** I submit, **Then** each such field shows the message of the rule it breaks, a field that meets its rules shows none, and no trip is created.
- **AC-01.3** **Given** any free-text field that NL-16 lists (destination and business reason here; the approval or decline reason in ST-03, the booking reference in ST-07, the change reason in ST-13, the comment in ST-17, the cancel reason in ST-19) holds more than 500 characters (NL-16), **When** I save, **Then** that field shows "Use 500 characters or fewer" and nothing is saved, and the same entry sent straight to the server is refused with the same words.

### ST-02 — Know whether I wait or can book

**As a** traveler, **I want** my request to follow my org's rule, **so that** I know at once whether I wait or can book.

Requirement: REQ-02 · Must

Acceptance criteria:

- **AC-02.1** **Given** my org's rule is "approval required", **When** I submit a trip, **Then** its status is "Waiting for manager" and it appears in the manager's list within 2 seconds (NL-01) without a reload.
- **AC-02.2** **Given** my org's rule is "notice only", **When** I submit a trip, **Then** its status is "Cleared to book" at once, its history shows "Notice sent to manager" with the time, and the notice appears in the manager's list within 2 seconds (NL-01).
- **AC-02.3** **Given** my trip is "Waiting for manager", **When** I open it, **Then** I see "Waiting for your manager" and no hand-off summary is offered.
- **AC-02.4** **Given** my trip was declined, **When** I revise it and submit again, **Then** a new submission starts with the status the org's rule gives it, its M-01 clock starts at the new submit time, and the history shows "Resubmitted" after the declined submission.
- **AC-02.5** **Given** my trip was declined, **When** I revise it and a value breaks a rule (RF-01 to RF-12), **Then** that field shows the rule's message, nothing is submitted and the trip stays "Declined".

### ST-03 — Decide a request

**As a** manager, **I want** to approve or decline a request with my reason on record, **so that** the traveler is not left waiting and the decision can be found later.

Requirement: REQ-03 · Must

Free text: the 500-character limit of NL-16 applies, as ST-01 states it.

Acceptance criteria:

- **AC-03.1** **Given** a trip is "Waiting for manager" and I hold a Manager seat, **When** I approve it, **Then** its status becomes "Cleared to book", its history shows "Approved" with my persona, the time and my reason if I gave one, and the trip stays in the manager's list with that decision.
- **AC-03.2** **Given** a first submission or a resubmission is "Waiting for manager" and I hold a Manager seat, **When** I decline it with a reason, **Then** its status becomes "Declined" and the traveler sees my reason on the trip.
- **AC-03.3** **Given** a trip is "Waiting for manager" and I hold a Manager seat, **When** I decline it with no reason, **Then** I see "Add a reason for declining" and the status does not change.
- **AC-03.4** **Given** another manager has already decided the trip, **When** I try to decide it, **Then** I see "Already decided" with that manager's persona and the time, and the first decision stands.
- **AC-03.5** **Given** a trip is "Cleared to book", "Booked", "Declined" or "Cancelled" and I hold a Manager seat, **When** I try to approve or decline it, **Then** the request is refused, the status does not change and no decision is recorded.
- **AC-03.6** **Given** a trip is "Waiting for manager" and its start date has passed, **When** I open it from a Manager seat, **Then** it shows "Start date has passed", I can decline it, and an attempt to approve it is refused.
- **AC-03.7** **Given** the traveler changed or cancelled a trip after I opened it, **When** I approve or decline it from the values I still see, **Then** the decision is refused, I see "This trip changed. Review it again." with the current values or status, and no decision is recorded.

### ST-04 — See policy flags with their source

**As a** manager, **I want** each policy flag to show the guideline's own words, **so that** I decide on the policy and not on the app's opinion.

Requirement: REQ-04 · Must

Depends on: Q-10

Acceptance criteria:

- **AC-04.1** **Given** a trip meets the "Fires when" of a row that shows a flag (PF-01, PF-02, PF-04, PF-05), **When** its traveler or the manager opens it, **Then** it shows what that row's "The trip shows" says, word for word, with the section name from the row's source.
- **AC-04.2** **Given** no row that shows a flag fires for a trip (PF-03 shows none), **When** its traveler or the manager opens it, **Then** it shows "No policy flags".
- **AC-04.3** **Given** a flagged trip is "Waiting for manager", **When** the manager approves it, **Then** the approval is accepted and the history keeps the flags that were shown at the time of the decision.
- **AC-04.4** **Given** a rule that has neither the SAMPLE label nor a source, a section and a quote found word for word in the guidelines text, **When** the product is built, **Then** the build fails and names the rule.

### ST-05 — Follow my trip without asking

**As a** traveler, **I want** to see where my request stands without asking anyone, **so that** I stop chasing by email.

Requirement: REQ-05 · Must

Acceptance criteria:

- **AC-05.1** **Given** my trip is "Waiting for manager" and I have it open, **When** the manager decides, **Then** I see the new status and the reason within 2 seconds (NL-01) without reloading.
- **AC-05.2** **Given** a trip with several events, **When** its traveler or the manager opens it, **Then** the history lists every event (submitted, resubmitted, notice sent, approved, declined, change declined, commented, changed, cancelled, booked, confirmation replaced) in order, each with a persona and a time.

### ST-06 — Hand the cleared trip to the agency

**As a** traveler, **I want** a summary I can send to the agency, **so that** I book the trip that was cleared and nothing else.

Requirement: REQ-06 · Must

Depends on: Q-08

Acceptance criteria:

- **AC-06.1** **Given** my trip is "Cleared to book" or "Booked", **When** I open it, **Then** I see a hand-off summary with my persona, destination, dates, business reason, travel class, estimated cost, how it was cleared and when ("Approved by" with the manager's persona and the time, or "Notice sent to manager" with the time), every policy flag on the trip with its exact words, and the line "Booking happens at the approved agency or booking tool, not here".
- **AC-06.2** **Given** my trip carries the government-official flag (PF-04), **When** I open the hand-off summary, **Then** the summary carries the line "Additional approvals may be required. This app does not give them."
- **AC-06.3** **Given** my trip is "Cleared to book" or "Booked", **When** I choose "Copy summary", **Then** the clipboard holds the same text as the summary on the screen and I see "Copied".
- **AC-06.4** **Given** the browser refuses the copy, **When** I choose "Copy summary", **Then** I see "Couldn't copy. Select the text and copy it by hand." and the summary stays on the screen.
- **AC-06.5** **Given** my trip is "Waiting for manager", "Declined" or "Cancelled", **When** I open it, **Then** no hand-off summary is offered.

### ST-07 — Record the agency's confirmation

**As a** traveler, **I want** to record what the agency confirmed, **so that** the trip's record ends with the booking and not with an email.

Requirement: REQ-07 · Must

Free text: the 500-character limit of NL-16 applies, as ST-01 states it.

Acceptance criteria:

- **AC-07.1** **Given** my trip is "Cleared to book" and every field meets its rules (CF-01 to CF-04), **When** I record the confirmation, **Then** the status becomes "Booked" and the history shows "Booked" with the reference, the date, the total and my persona.
- **AC-07.2** **Given** my trip is "Cleared to book" and a field breaks a rule (CF-01 to CF-04), **When** I record the confirmation, **Then** that field shows the rule's message and the status does not change.
- **AC-07.3** **Given** my trip is "Cleared to book", **When** I record a booked date earlier than the date it was cleared, **Then** the trip becomes "Booked", carries the label "Booked before it was cleared" and counts against M-02 in the org report.
- **AC-07.4** **Given** my own trip is in any status other than "Cleared to book", **When** I try to record a confirmation, **Then** the request is refused and the status does not change.
- **AC-07.5** **Given** my trip is "Cleared to book" in a demo room, **When** I ask for the demo agency reply, **Then** I get a sample confirmation labeled "Demo data: not a real booking" with a reference, today's date as the booked date and the trip's estimated cost as the total, which I can record.

### ST-08 — Set my org's rule

**As an** org leader, **I want** to choose whether my org needs approval or notice only, **so that** the app follows my org's rule and not one global rule.

Requirement: REQ-08 · Must

Acceptance criteria:

- **AC-08.1** **Given** I hold the org-leader seat and the rule is "approval required", **When** I change it to "notice only", **Then** the next trip submitted is "Cleared to book" at once and the rule log shows the change with my persona and the time.
- **AC-08.2** **Given** two trips are "Waiting for manager", **When** the rule changes to "notice only", **Then** both stay "Waiting for manager" until a manager decides them.
- **AC-08.3** **Given** I hold a Traveler seat or a Manager seat, **When** I open a trip I may read, **Then** I see the org's current rule, the one a new request or a change would follow, with the label "SAMPLE: configurable, not Walmart policy", and a trip still "Waiting for manager" after the rule became "notice only" also says "Submitted when approval was required".
- **AC-08.4** **Given** rule changes have been made, **When** a Manager seat or the org-leader seat opens the rule log, **Then** it lists every change in order with a persona and a time.

### ST-09 — See my org's numbers

**As an** org leader, **I want** my org's time-to-decision and its guardrails in one place, **so that** I don't assemble them from spreadsheets.

Requirement: REQ-09 · Must

Acceptance criteria:

- **AC-09.1** **Given** a new room with only its seeded history and I hold the org-leader seat, **When** I open the org report, **Then** M-01, M-02 and M-03 equal the expected values recorded with the seed, and I see the number of decisions behind M-01, the number of requests waiting and the count of trips by status, each labeled "Demo data".
- **AC-09.2** **Given** the org report is open, **When** a manager approves or declines a live request, **Then** within 2 seconds (NL-01) and without a reload the number of decisions is one higher and M-01 equals the median over the seeded decisions plus the new one.
- **AC-09.3** **Given** the data in a row of "Worked examples" (WE-01 to WE-11), **When** the measure in that row is computed, **Then** the result is that row's expected value.
- **AC-09.4** **Given** I hold the org-leader seat, **When** I open the org report, **Then** it shows totals only, with no single trip's destination, business reason or cost.
- **AC-09.5** **Given** a seeded trip, **When** a Manager seat sees it in the team's list or opens it, **Then** it carries the label "Demo data".
- **AC-09.6** **Given** the seed and the expected M-01, M-02 and M-03 recorded with it, **When** the release checks run, **Then** they fail and name the measure if a computed value differs from the recorded one.

### ST-10 — Join from my own device

**As a** guest, **I want** to get into the room from my own phone or laptop in one step, **so that** I can try the app myself during a remote walkthrough.

Requirement: REQ-10 · Must

Acceptance criteria:

- **AC-10.1** **Given** a room's QR code is on a shared screen, **When** I scan it with a phone camera, **Then** the app opens in the phone's browser in that room and asks me to pick a seat, with no sign-up and no app store.
- **AC-10.2** **Given** a room's short link, **When** I open it on a laptop, **Then** the app opens in that same room and asks me to pick a seat.
- **AC-10.3** **Given** I have opened a room, **When** I pick the Traveler or the Manager seat, **Then** I get an invented persona that no other guest in the room holds, I am not asked for a name, an email or a phone number, and I land on that seat's first screen.
- **AC-10.4** **Given** I hold a seat in one window, this browser holds fewer than 3 seats in the room (NL-18) and fewer than 24 of the room's seats are taken (NL-17), **When** I open the room link in a second window on the same device, **Then** I am offered the Traveler and Manager seats, and each window keeps its own seat and persona.
- **AC-10.5** **Given** a link to a room that has closed or never existed, **When** I open it, **Then** I see "This room has closed" and no trip, persona or other room.
- **AC-10.6** **Given** the limit of 30 new guests for this hour (NL-10) is used up, **When** I open a room link or the app with no room link, **Then** I see "Too many people joined in the last hour. Try again in a few minutes.", no seat is taken, no room is created, and guests who already hold a seat keep working.
- **AC-10.7** **Given** a room's 24 seats are all taken (NL-17), **When** I open its link in a browser that holds none of them, open it in a second window of a browser that holds one of them, or choose "Take a new seat" in a browser that holds fewer than 3 (NL-18), **Then** I see "This room is full. Ask the person who invited you to open a new room.", no seat is taken, nothing is created, and "Continue as" still lists what AC-18.2 and AC-18.7 give.

### ST-11 — Open a room and invite others

**As a** guest who opens a room, **I want** my own room and a way to bring others into it, **so that** everyone I invite sees the same trips and nobody else does.

Requirement: REQ-10 · Must

Acceptance criteria:

- **AC-11.1** **Given** I open the app with no room link and this device has opened no room that is still open, **When** it loads, **Then** a new room is created with its own seeded demo history, I hold its org-leader seat and the org's rule is "approval required".
- **AC-11.2** **Given** I opened a room and hold its org-leader seat in this window, **When** I choose to invite others, **Then** I see the room's QR code, its short link and "Copy link", and both the code and the link open this same room. From a Traveler or Manager seat, including the opener's own other windows, the invite screen is not offered (PM-20).
- **AC-11.3** **Given** a guest joined my room by link, **When** they pick a seat or ask for the org-leader seat directly, **Then** the org-leader seat is not offered and the direct request is refused.
- **AC-11.4** **Given** a room was opened 30 days ago (NL-09), **When** anyone opens its link, **Then** they see "This room has closed" and the room's trips, personas and history have been deleted.
- **AC-11.5** **Given** I see the room's short link on the invite screen, **When** I choose "Copy link", **Then** the clipboard holds that short link and I see "Copied".
- **AC-11.6** **Given** the browser refuses the copy, **When** I choose "Copy link", **Then** I see "Couldn't copy. Select the text and copy it by hand." and the short link stays on the screen.

### ST-12 — Keep model spend capped

**As the** product owner, **I want** every model call checked against a cap on the server first, **so that** open guest access can't run up the model bill.

Requirement: REQ-11 · Must

Acceptance criteria:

- **AC-12.1** **Given** I have made fewer than 10 model calls in the current UTC day (NL-02) and all guests together fewer than 200 (NL-03), **When** I ask the assistant to read my text, **Then** the call is made and both counts rise by one on the server.
- **AC-12.2** **Given** I have made 10 model calls in the current UTC day (NL-02), **When** I ask the assistant again, **Then** no model call is made, I see "The assistant is resting. Fill the form by hand." and the text I typed is still there.
- **AC-12.3** **Given** all guests together have made 200 model calls in the current UTC day (NL-03), **When** any guest, including a brand-new one, asks the assistant, **Then** no model call is made and they see the same message.
- **AC-12.4** **Given** a cap has been reached, **When** a request is sent straight to the server without the app's screens, **Then** no model call is made and the request is refused.
- **AC-12.5** **Given** a new day has started in UTC, **When** I ask the assistant, **Then** my count starts from 0 and the call is made.
- **AC-12.6** **Given** my text is empty or longer than its limit (NL-04 for a trip sentence, NL-05 for a pasted reply), **When** I ask the assistant, **Then** no model call is made, no count rises and I see "Use 1 to 500 characters" for a trip sentence or "Use 1 to 4,000 characters" for a pasted reply.

### ST-13 — Change a trip

**As a** traveler, **I want** to change a trip with the reason on record, **so that** the record stays true when plans move.

Requirement: REQ-12 · Must

Free text: the 500-character limit of NL-16 applies, as ST-01 states it.

Held until: CR-01 (see "Known defect, held on purpose" under Open questions). ST-13 is built only after CR-01 changes its criterion on a declined change.

Acceptance criteria:

- **AC-13.1** **Given** my trip matches a row where a change is accepted (CC-01 to CC-05), **When** I change it and give a business reason, **Then** the result is that row's "A change" cell, and the history shows the old values, the new values and the reason.
- **AC-13.2** **Given** my trip matches a row where a change is refused (CC-06 to CC-08), **When** I try to change it, **Then** the request is refused as that row says and nothing changes.
- **AC-13.3** **Given** I change a trip, **When** I give no business reason, **Then** I see "Add the business reason" and nothing changes.
- **AC-13.4** **Given** I change a trip, **When** a new value breaks a rule (RF-01 to RF-12), **Then** that field shows the rule's message and nothing changes.
- **AC-13.5** **Given** I changed any field of a trip, **When** its traveler or the manager opens it, **Then** its policy flags are the ones the new values give (PF-01 to PF-05).
- **AC-13.6** **Given** a Booked trip I changed is "Cleared to book" again, **When** I record a new confirmation, **Then** its status becomes "Booked", it carries the label "Booked before it was cleared" only when the new booked date is earlier than the date it was last cleared, and M-02 in the org report counts it by that same comparison.
- **AC-13.7** **Given** I changed a trip that was "Cleared to book" or "Booked" and it is "Waiting for manager", **When** the manager declines the change with a reason, **Then** the trip shows the status and values of its last cleared submission, the history shows "Change declined" with the reason, and an earlier confirmation is no longer marked "Replaced".

### ST-14 — Describe my trip in a sentence

**As a** traveler, **I want** to type the trip the way I would in an email, **so that** asking in the app costs me no more than asking by email.

Requirement: REQ-13 · Should

Depends on: Q-07, Q-14

Acceptance criteria:

- **AC-14.1** **Given** today is 2026-12-01 and I type "Bentonville, Dec 8 to 10, supplier review, about $900", **When** I ask the assistant to fill the form and the model returns the recorded answer for that sentence, **Then** the form shows destination "Bentonville", start date 2026-12-08, end date 2026-12-10, business reason "supplier review" and estimated cost 900, each marked "Check this", and nothing is submitted.
- **AC-14.2** **Given** the assistant filled a field I have not confirmed, **When** I submit, **Then** I see "Confirm the highlighted fields" and no trip is created.
- **AC-14.3** **Given** my sentence names no cost, **When** the assistant fills the form, **Then** the estimated-cost field stays empty and says "Not found in your sentence".
- **AC-14.4** **Given** the model returns an error or does not answer within 8 seconds (NL-06), **When** I am waiting, **Then** I see "The assistant couldn't read that. Fill the form by hand.", my sentence is still there and the form can be filled by hand.
- **AC-14.5** **Given** a trip whose fields were filled by the assistant and confirmed by me, **When** its policy flags are shown, **Then** they are the same flags the same fields give when typed by hand.
- **AC-14.6** **Given** I ask the assistant to fill the form, **When** the request reaches the model, **Then** it contains the sentence I typed and no persona, room or trip data.

### ST-15 — Paste the agency's reply

**As a** traveler, **I want** to paste the agency's reply and have the confirmation fields filled, **so that** I don't retype a booking reference.

Requirement: REQ-14 · Could

Depends on: Q-07, Q-14

Acceptance criteria:

- **AC-15.1** **Given** my trip is "Cleared to book" and I paste a reply that contains a booking reference, a booked date and a total, **When** I ask the assistant to read it and the model returns the recorded answer for that reply, **Then** the three fields are filled, each marked "Check this", and nothing is recorded until I confirm them.
- **AC-15.2** **Given** I paste a reply with no booking reference, **When** the assistant reads it, **Then** the reference field stays empty and says "Not found in the reply".
- **AC-15.3** **Given** the model returns an error or does not answer within 8 seconds (NL-06), **When** I am waiting, **Then** I see "The assistant couldn't read that. Fill the fields by hand.", my pasted text is still there and the fields can be filled by hand.
- **AC-15.4** **Given** the assistant filled a field I have not confirmed, **When** I record the confirmation, **Then** I see "Confirm the highlighted fields" and the status does not change.

### ST-16 — Know when a booking cost more

**As a** manager, **I want** to know when a booking cost more than the estimate I saw, **so that** the "economical fare" discussion happens on facts.

Requirement: REQ-15 · Could

Acceptance criteria:

- **AC-16.1** **Given** a trip was last cleared, by approval or by notice, with an estimated cost of $900, **When** the traveler records a total of $1,050, **Then** the manager sees the flag "Booked total is above the cleared estimate" labeled "SAMPLE: configurable, not Walmart policy" and the trip stays "Booked".
- **AC-16.2** **Given** a trip was last cleared with an estimated cost of $900, **When** the traveler records a total of $900 or less, **Then** no such flag is shown.

### ST-17 — Comment on a notice

**As a** manager in a notice-only org, **I want** to answer a notice with a comment, **so that** I can raise a concern without turning notice into approval.

Requirement: REQ-16 · Could

Free text: the 500-character limit of NL-16 applies, as ST-01 states it.

Acceptance criteria:

- **AC-17.1** **Given** a notice is in my list in a notice-only org, **When** I add a comment to it, **Then** the traveler sees the comment within 2 seconds (NL-01) and the trip stays "Cleared to book".
- **AC-17.2** **Given** a notice is in my list, **When** I send an empty comment, **Then** I see "Write a comment first" and nothing is sent.

### ST-18 — Come back to my seat

**As a** guest, **I want** to get my seat back after a reload or a closed window, **so that** a slip of the finger doesn't lose my trips.

Requirement: REQ-10 · Must

Depends on: Q-13

Acceptance criteria:

- **AC-18.1** **Given** I hold a seat, **When** I reload the page, **Then** I keep my seat, my persona and my trips.
- **AC-18.2** **Given** I closed the window that held my seat, **When** I open the room link again on the same device, **Then** I am offered "Continue as" with my persona and get the same seat and trips back.
- **AC-18.3** **Given** I opened a room and closed its window, **When** I open the app with no room link on the same device before the room closes, **Then** I am offered my room and its org-leader seat before any new room is created.
- **AC-18.4** **Given** a phone browser that can install web apps and I have joined a room, **When** I look for a way to install the app, **Then** I am offered "Add to Home Screen", which opens the browser's own prompt where it has one and shows the written steps where it does not, and if I decline the app keeps working in the browser.
- **AC-18.5** **Given** I added the app to my home screen from a room, **When** I open it from the home screen, **Then** it opens that same room and offers "Continue as" with my persona, and no new room is created.
- **AC-18.6** **Given** I open the room link in a browser that holds none of my seats (another device, or cleared site data), **When** the app opens, **Then** no "Continue as" is offered, I pick a seat and get a new persona, and my earlier persona's trips stay in the room and in the manager's list but I cannot open them.
- **AC-18.7** **Given** this browser holds more than one seat in the room, **When** I open the room link in a new window, **Then** "Continue as" lists each seat it holds that no open window is using, with its role and persona, newest first, and offers "Take a new seat" only while it holds fewer than 3 (NL-18); when all 3 are open in other windows I see "This browser already holds 3 seats in this room. Use one of its windows."

### ST-19 — Cancel a trip

**As a** traveler, **I want** to cancel a trip with the reason on record, **so that** nobody plans around a trip that isn't happening.

Requirement: REQ-12 · Must

Free text: the 500-character limit of NL-16 applies, as ST-01 states it.

Acceptance criteria:

- **AC-19.1** **Given** my trip is "Waiting for manager", "Cleared to book" or "Booked" (CC-01 to CC-05), **When** I cancel it and give a business reason, **Then** the result is that row's "A cancel" cell, plus CC-09 when the trip has a confirmation in its history, the manager sees the cancellation and the reason within 2 seconds (NL-01), and the trip's record stays readable.
- **AC-19.2** **Given** my trip is "Declined" or "Cancelled" (CC-06, CC-07), **When** I try to cancel it, **Then** the request is refused and nothing changes.
- **AC-19.3** **Given** I cancel a trip, **When** I give no business reason, **Then** I see "Add the business reason" and nothing changes.

### ST-20 — Be refused what my seat may not do

**As a** guest in any seat, **I want** the app to refuse what my seat may not see or do, **so that** every trip's record can be trusted.

Requirement: REQ-17 · Must

Acceptance criteria:

- **AC-20.1** **Given** my seat's cell in a row of "Who may do what" (PM-01 to PM-20) says "no", **When** I use the app's screens, **Then** that action is not offered, and a link opened directly to a screen for it shows "Your seat can't do this" and none of the data. A seeded trip opened from a Traveler seat is another traveler's trip: AC-20.2 applies and the message is "You can't open this trip".
- **AC-20.2** **Given** my seat's cell says "own" and the trip belongs to another traveler, **When** I try that action, **Then** the request is refused, nothing changes, and for a read I see "You can't open this trip" and none of its details.
- **AC-20.3** **Given** my seat's cell says "yes", "own" or "team" and the trip or record is within that reach, **When** I do that action, **Then** the request is not refused on account of my seat, and its result is the one the action's own story gives (a refusal for another reason still applies, for example: a decision already made in AC-03.4, the trip's status in AC-03.5, AC-03.6, AC-07.4, AC-13.2 or AC-19.2, a stale screen in AC-03.7, or a cap or a text limit in AC-12.2, AC-12.3 or AC-12.6).
- **AC-20.4** **Given** my seat's cell in a row of "Who may do what" (PM-01 to PM-20) says "no" and the action sends a request to the server, **When** that request is sent straight to the server, **Then** the request is refused, nothing changes and none of the data is returned. PM-17 for a Manager and PM-20 for a Traveler or a Manager send no request: they are screens built from data the seat may already read, so AC-20.1 alone covers them.

### ST-21 — Know when my screen is not live

**As a** guest in any seat, **I want** to be told when I am offline or my screen has stopped updating, **so that** I don't act on a stale status.

Requirement: REQ-05 · Must

Depends on: Q-14

Acceptance criteria:

- **AC-21.1** **Given** my connection drops, **When** I try to save anything, **Then** I see "You're offline. Nothing is saved until you're back.", nothing is recorded, what I typed stays on the screen and nothing is sent later without my action.
- **AC-21.2** **Given** I have a trip or a list open, **When** the live connection has been lost for 30 seconds (NL-07), **Then** I see "Not live. Reconnecting." and, once it is back, the current status without a reload and the notice is gone.
- **AC-21.3** **Given** I have a trip or a list open, **When** the live connection is lost and returns in under 30 seconds (NL-07), **Then** no notice is shown and the screen shows the current status without a reload.
- **AC-21.4** **Given** I am online and the server answers a save with an error or gives no answer within the time in NL-15, **When** I am waiting, **Then** I see "Couldn't save. Try again.", what I typed stays on the screen, the status shown is the last one the server confirmed, and trying again makes one record.

## Non-functional requirements

- **Accessibility:** WCAG 2.2 level AA.
    - Every action works by keyboard and with a screen reader.
    - A status or a flag is never shown by color alone.
    - At 200% zoom no text is cut off or overlaps and no screen scrolls sideways.
    - An automated accessibility scan reports 0 violations on every screen.
- **Privacy:** no real personal data.
    - Guests get invented personas and are never asked for a name, an email or a phone number.
    - Free-text fields say "Demo: don't enter real personal data".
    - Only the text the traveler typed or pasted for the assistant is sent to the model, within NL-04 and NL-05.
    - A room and everything in it is deleted when the room closes (NL-09).
    - How long decision records are kept in real use is the brief's open item (Q-16).
- **Security:** the server decides, never the screen.
    - Every read and write is checked on the server against the room and the seat ("Who may do what").
    - Nothing can be read without joining a room, and the room link is the only key: its code is 16 characters from
      a 32-letter alphabet, about 80 bits, made at random by the server, so it cannot be guessed (ADR-007).
    - No secret reaches the browser.
    - The model caps (NL-02, NL-03) are enforced on the server. "Per guest" means per guest sign-in; a new sign-in
      gets a new count, which is why the total exists. When the total is used up the assistant rests for every room
      until the next UTC day, and every form still works by hand.
    - New guests are rate-limited per network address (NL-10).
    - A free-text entry longer than NL-16 is refused on the server (AC-01.3).
- **Reliability:** the same request sent twice, by a double tap or a retry after a lost reply, makes one record and
  one history entry.
- **Brand:** Walmart palette colors as design tokens only. No Walmart logo, wordmark or Spark. DM Sans as the
  typeface. Every screen's footer says "Independent work, not affiliated with Walmart." (the brief's constraint).
- **Performance:** NL-01, NL-06, NL-07 and NL-08. At 360 CSS pixels wide (NL-11) and on a laptop no screen scrolls
  sideways and every action can be reached.

## Assumptions and risks

The brief holds assumptions A-01 to A-08. This document adds three, each an open question below.

| Id | Assumption | If it is wrong |
|---|---|---|
| A-09 | Managers record their decision in the app instead of replying by email | Two records again. M-03 does not show it, because a trip left waiting is not counted; the number of requests waiting in the org report does |
| A-10 | Today nothing checks a trip against policy before it is booked | The policy flags repeat what the agency or the booking tool already does |
| A-11 | Travelers keep asking by email, and skip recording the booking, unless doing it in the app is as quick | REQ-13 and REQ-14 have no reason to exist |

| Risk | What this document does about it |
|---|---|
| A flag is read as a decision | Flags never block; the hand-off summary says which approvals the app does not give (ST-06) |
| A guest can't join during the walkthrough because the new-guest limit is used up, or the room is full | A clear message (ST-10); the sign-in limit counts per network address, so a panel joining at once fits it (ADR-009); one room holds 10 panelists on two devices each (NL-17, Q-20) |
| A screen goes stale and nobody notices | The "Not live" notice (ST-21) |
| The model is slow, wrong or capped | Every form works by hand; the traveler confirms every field (ST-12, ST-14) |
| A closed window loses a seat | "Continue as" on the same device (ST-18) |
| The guest who opened the room loses the org-leader seat (new device, cleared data) | The room keeps its last rule and its report cannot be opened; the opener starts a new room. Accepted for MVP 1 |

## Open questions

The walkthrough date is set by the panel's coordinator and is not known yet. 2026-12-04 is the placeholder recorded at
gate G1; every panel-owned date below moves to the walkthrough date when it is known. The two dry runs under
Dependencies are on the owner's own schedule; if the walkthrough is set sooner, they move to the two days before it.

A story that says "Depends on: Q-nn" can change with that answer. Until the answer comes, the story is built exactly
as written here, and an answer that changes it comes in as a change to this document (after gate G4, as a change
request). Nobody fills a gap by guessing. Only a value that "Numbers and limits" still shows as an open confirm waits
for its answer: NL-15 in AC-21.4.

**Known defect, held on purpose (owner's decision, 2026-11-29).** One rare sequence reads wrong: a Booked trip is
changed and the change approved, then changed again and that change declined; AC-13.7 and the note under "What a
change or a cancel does" would un-mark the confirmation the approved change had replaced. It is condition C5 #1 of gate
G2 (carried as C6). It is fixed after gate G4 as the first change request, CR-01, with a test named for the sequence. ST-13 is built
after CR-01; no other story depends on it. A build agent does not stop on it: it is known and owned.

**For the panel**

| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-01 | When is the walkthrough? | The panel's coordinator, relayed by Eugene Tarasov | 2026-12-04, the day the owner checks again if no date has come |
| Q-02 | M-01 baseline: how many business days does a request wait today? An estimate, labeled as one (the brief's open item) | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-03 | A-01: is today's process really email and a team spreadsheet? | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-04 | A-03: is waiting before booking the main cost? If not, M-03 carries the case | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-05 | A-09: will managers decide in the app instead of replying by email? (G1 condition C2) | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-06 | A-10: does anything check a trip against policy before it is booked today? | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-07 | A-11: will travelers keep asking by email, and skip recording the booking, unless doing it in the app is as quick? | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-08 | The guidelines also name an "approved online booking tool (e.g., GetThere, KDS, etc.)". Does the team book through the agency or the tool, and does the tool already ask for approval? | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-09 | How often does each role do its job: trips per traveler, requests per manager? | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
| Q-10 | What is the real advance-booking number? The app uses a labeled sample of 14 days (NL-13) | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |

**For the product owner**

| Id | Question | Owner | Answer by |
|---|---|---|---|
| Q-13 | Does a seat survive from the browser into the installed app on iPhone and Android? Measured on the owner's iPhone and one Android phone; if a phone does not keep it, AC-18.5 comes back as a change. (Its other three parts are answered below.) | Eugene Tarasov, in the Stage 5 build | 2026-12-02 |
| Q-20 | How many panelists join, and on how many devices each? Up to 10 on two devices each fit one room (NL-17); more needs a second room or a higher NL-17 | Eugene Tarasov, relayed from the panel's coordinator | 2026-12-04 |
| Q-14 | Are 8, 30 and 3 seconds (NL-06, NL-07, NL-08) right once measured, what is the save time limit (NL-15), and on which phone and network are they measured? | Eugene Tarasov, in the Stage 5 build | 2026-12-02 |
| Q-15 | By when is M-01 judged: 30 days after MVP 1 is in use? (the brief's open item) | Eugene Tarasov | 2026-12-04 |
| Q-16 | How long are decision records kept in real use? (the brief's open item) | Eugene Tarasov | 2026-12-04 |
| Q-17 | May this public repo quote the scenario sentence, and in which wording? | Eugene Tarasov | 2026-12-04 |

**Answered in Stage 3 (2026-11-29)**

| Id | Question | Owner | Answered on | Answer |
|---|---|---|---|---|
| Q-11 | Do the model caps and text limits (NL-02 to NL-05) keep the worst month under $20 (NL-12) at the current price list? | Eugene Tarasov, in the Stage 3 tool decision | 2026-11-29 | Yes: $4.65 at the caps on Claude Haiku 5.5, if the model id is pinned, output is capped at 400 tokens, the instructions stay under 1,500 tokens and a call is counted before it is sent with retries off (ADR-003) |
| Q-12 | Is the limit of 30 new guests per hour (NL-10) counted per network address or for the whole app, and is it enough for a panel that joins at once? | Eugene Tarasov, in the Stage 3 security checklist | 2026-11-29 | Per network address; yes, enough: even with every panelist behind one address on a phone and a laptop, a panel of up to 15 fits the burst of 30 (ADR-009). The room is the tighter bound: its 24 seats (NL-17), less the owner's three windows, hold 10 panelists on two devices each (ADR-007). Panel size: Q-20 |
| Q-18 | What is the longest free-text entry the server accepts (NL-16)? | Eugene Tarasov, in the Stage 3 security checklist | 2026-11-29 | 500 characters; a longer entry shows "Use 500 characters or fewer" (NL-16, AC-01.3, ADR-009) |
| Q-19 | Q-13's other three parts: the room code, the seats in a room and the next guest, and "Continue as" on a device with several seats | Eugene Tarasov, in the Stage 3 decision on rooms | 2026-11-29 | 16 characters (about 80 bits); 24 seats, then "This room is full …" (NL-17, AC-10.7); a browser holds 3 seats and "Continue as" lists the ones no open window uses (NL-18, AC-18.7). ADR-007 |

## Dependencies

- **The policy rules file,** with every quote copied from the PDF text and not from the brief (G1 condition C3): owed
  by the builder, needed 2026-11-30.
- **The seeded demo history,** with fixed submit and decision times (calendar dates in the org's time zone, not
  offsets from the day the room opens), every seeded request already decided, and every seeded start date already
  passed. The M-01, M-02 and M-03 values it must produce are worked out by hand from the seed rows, recorded next to
  it with the working shown, and checked by someone other than the builder (G1 condition C1): owed by the builder,
  needed 2026-11-30.
- **The recorded model answers** that ST-14 and ST-15 replay, so those tests don't depend on a live model: owed by the
  builder, needed 2026-12-02.
- **The tool decision** that checks the model caps and text limits against the $20 monthly limit (Q-11): done
  2026-11-29 in ADR-003.
- **The guidelines PDF** stays public and unchanged, and its fingerprint is checked again at release: owed by the
  product owner, needed 2026-12-03.
- **A scan test,** in which the room's QR code is read from a video-call screen share by a second device: owed by the
  product owner, needed before the walkthrough; planned for the first dry run, 2026-12-06.
- **An offline snapshot of the org report and a recording of a full dry-run pass,** as fallbacks (G1 condition C1):
  owed by the product owner, needed before the walkthrough; planned for the second dry run, 2026-12-07.
- **The model account** with its $20 monthly limit, and a back end that stays awake until the walkthrough: owed by the
  product owner, in place since 2026-11-23.

## Trace to the brief and gate G1

| From | Where this document carries it |
|---|---|
| G1 condition C1: M-01 from a seeded demo history, a live request adds one point, a test checks a known value, offline fallbacks | REQ-09 and ST-09; the seed, the snapshot and the recording under Dependencies |
| G1 condition C2: A-09, managers decide in the app | Assumptions and risks; Q-05; ST-03 gives no way to decide outside the app |
| G1 condition C3: rules copy their quotes from the PDF text | REQ-04, ST-04 and "Policy flags"; the rules file under Dependencies |
| G1 addendum, 2026-11-28: the trusted-record measure, target 90% | M-03 in Goals and measures; REQ-09 and ST-09 |
| G1 addendum, 2026-11-28: the 4 Checks of the brief v6 review | Q-03, Q-05, Q-06 and Q-08; REQ-06 names the tool next to the agency |
| Brief v6, Constraints: the walkthrough is remote | REQ-10; ST-10, ST-11 and ST-18 |

## Terms

| Term | Meaning |
|---|---|
| Org rule | "Approval required" or "notice only", chosen by the org leader |
| Cleared | Approved by the manager, or, in a notice-only org, submitted with the notice sent |
| Submission | One pass of a trip through the org's rule: the first submit, a resubmit after a decline, or a change to a "Cleared to book" or "Booked" trip. Its date is the day the traveler made it, in the org's time zone. A change to a trip that is still "Waiting for manager" is not a new submission |
| Room | One demo space with its own org, team, seeded history and trips. Nothing in a room is visible outside it |
| Guest | A person using the app without an account |
| Seat | Traveler, Manager or Org leader. A seat belongs to a window; one browser holds up to 3 seats in a room (NL-18), one per window |
| Persona | The invented name that comes with a seat. No two guests in a room hold the same one |
| The org's time zone | Fixed per room by the seed. The demo org uses US Central time, a sample setting (owner's decision, 2026-11-28). "Today", "in the past" and "in the future" mean the date in that zone. The one exception is the model-call cap, whose day is the UTC day |
| Seeded history | Demo trips with fixed dates that exist when a room opens, every one labeled "Demo data" |
