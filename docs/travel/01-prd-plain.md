---
doc_type: prd-plain
app: travel
owner: Eugene Tarasov (product owner)
---

# The PRD in plain English: business travel requests

This is the short version of the product requirements document (PRD), written for people. The
[full PRD](01-prd.md) is written for the builders and the tests: every line has an ID, so a test can point at it.
If this page and the full PRD ever disagree, the full PRD is the one that counts. This page was written on
10 Dec 2026, after the first release, and changes nothing in it.

## The problem

A business trip that needs approval often waits in someone's inbox while fares rise. Nobody has one trusted record
of the trip from request to booking. In this demo scenario, requests start in email and spreadsheets.

## Who it is for

| Who | What they need |
|---|---|
| Traveler | Ask for a trip, give the business reason, and always see where it stands |
| Manager | Approve or decline, with the travel policy in view |
| Org leader | See how long requests wait for a decision, for the whole organization |

The approved travel agency is not a user. It gets a summary from the traveler through its own channel.

## What it does, step by step

1. **Join.** A guest opens the room link (or scans the QR code) and picks a seat: Traveler or Manager. There is no
   sign-up. Everyone gets an invented name.
2. **Request.** The traveler fills in one form: destination, dates, business reason, estimated cost, travel class,
   and one question about government officials.
3. **Check policy.** The app shows policy flags. Each flag quotes the travel guidelines word for word, with the
   section it comes from. A flag informs; it never decides.
4. **Decide.** The manager approves, or declines with a reason. The traveler sees the answer without reloading the
   page.
5. **Hand off.** The traveler copies a summary of the approved trip and sends it to the agency. The app never books
   or pays for anything.
6. **Record the booking.** The agency books the trip and sends back a booking reference, a date and a total. The
   traveler records them, and the trip is Booked.
7. **Measure.** The org leader's report shows the numbers below.

## The three numbers

| Number | What it measures | Target |
|---|---|---|
| Time to a decision (M-01) | The median wait from request to the manager's decision, in business days | 1 business day or less |
| Cleared before booking (M-02) | The share of booked trips that were cleared (approved) on or before the booking date | 100% |
| Finished trips with an outcome (M-03) | Of the cleared trips whose start date has passed, the share recorded as Booked or Cancelled in the app | 90% |

The first number is the one the product is judged on. The other two are guardrails: they show that people did not
book before approval, and that the app keeps a complete record.

A **business day** is 24 hours of Monday-to-Friday time in the organization's time zone. A request sent on Friday at
3 PM and decided on Monday at 3 PM waited 1.0 business day. The report uses the **median**, the middle wait, so one
very slow or very fast decision does not swing the number. The demo room starts with a short made-up history, so the
report has numbers from the first minute.

## The policy flags

The flags come from the public Walmart travel guidelines. The main example:

> "Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if
> there is a cost saving."

So a Business-class request with a flight of 9 hours or less, and no cost saving, shows a flag with that sentence.
A rule the guidelines do not give a number for, like "short notice" at 14 days, is labeled SAMPLE, so nobody mistakes
it for company policy. If a quoted sentence is not found word for word in the guidelines, the build fails.

## Who can see and do what

- A traveler sees and changes only their own trips.
- A manager sees the trips of every traveler in the room and decides them. Nobody decides their own request.
- The org leader sees the report and the invite screen, not individual trips.
- Nobody can edit or delete a decision or a history entry. The server checks every read and every write, so the
  screen can never allow what the rules do not.

## What shipped in the first release, and what waits

The full PRD has 21 stories. The first release (MVP 1) shipped 12 of them: open a room and invite others, join from
your own device, request a trip, see policy flags with their source, know whether you wait or can book, decide a
request, follow your trip, hand the trip to the agency, record the confirmation, see the org's numbers, be refused
what your seat may not do, and come back to your seat.

Nine wait, each with a written reason: setting the org's rule, changing or cancelling a trip, the AI assistant that
fills the form from a sentence or reads the agency's reply, the cap on AI spend, a notice when a booking cost more,
comments on a notice, and a warning when the screen is not live. The first release makes no AI calls at all.

## What it never does

- Book or pay for travel. Booking stays with the approved agency.
- Use real people's data. Everything is demo data, and a room is deleted 30 days after it opens.
- Send email or chat messages. Everything happens inside the app.
- Replace company sign-in. The demo uses rooms and seats instead.

## How the quality is checked

The app has to work by keyboard and with a screen reader, on a phone 360 pixels wide and on a laptop, and an
automated accessibility scan has to find nothing. A change on one screen has to show on the other person's screen
within 2 seconds, without reloading.

## How to read the full PRD

Start with its "Summary", "Goals and measures" and "How it works" sections. Then pick one story. ST-04, the policy
flags, is the best example: it has four acceptance criteria, and each one has a test with the same ID.
