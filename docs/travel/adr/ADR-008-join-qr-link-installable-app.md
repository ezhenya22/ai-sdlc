---
doc_type: adr
app: travel
id: ADR-008
title: Guests join by a QR code on the shared screen or a link in the chat, both carrying the room, into an installable web app
kind: decision
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-000-risk-spike-before-framing.md
  - docs/travel/00-brief.md
---

# ADR-008 — Guests join by a QR code on the shared screen or a link in the chat, both carrying the room, into an installable web app

## Context
REQ-10: a person joins a room "from their own phone or laptop in one step, both from a shared screen and from a chat
message, with no account and no app store". The walkthrough is on a video call with screen sharing (brief v6). The
PRD's note under Requirements records the owner's choice of 2026-11-23 (QR code on the shared screen, short link in
the chat, add to home screen) and says "The Stage 3 decision record lists the options considered": this is that
record. The risk spike found that a room code was lost when the address was retyped on a phone, so the two screens sat
in different rooms; its conclusion was "nobody types a room code".

## Options
| Option | One step from a shared screen, on a phone | One step from a chat message, on a laptop | Nothing typed by the guest | No account, no app store |
|---|---|---|---|---|
| A. A QR code on the shared screen and the same link pasted in the chat, both carrying the room; the app is an installable web app | Yes: the camera opens the link | Yes: a click | Yes | Yes |
| B. One address for everyone plus a short room code typed on a join screen (the common quiz-game pattern) | No: open the address, then type the code | No: open, then type | No: the spike lost a code exactly this way | Yes |
| C. A link in the chat only | No: a phone guest must retype a link they see on the shared screen, or get the chat on the phone | Yes | No, on a phone | Yes |

## Decision
**Chosen: A.** The room travels in the link, shown as a QR code for phones and pasted as text for laptops, because it
is the only option where no guest types anything, which is where the spike failed.

## Door and cost to reverse
- Door: two-way. Both ways in open the same link; dropping one costs nothing to the other.
- Cost to reverse: about 30 minutes — about 15 minutes of agent time to add or remove a join screen and its test,
  and about 15 minutes for the owner to rehearse the change. Claude's estimate; basis: the size of the change.

## Consequences
- Easier: the presenter board shows one QR code and the chat gets one link; both land in the same room (AC-11.2).
- Easier: an installed app opens straight into the last room with "Continue as" (AC-18.5), so a panelist can come back
  in one tap.
- Harder: the QR code must be readable from a shared video screen; that is a measured test before the walkthrough (the
  scan test under Dependencies, planned for the dry run of 2026-12-06), not an assumption.
- Harder: the link is long (the address plus a 16-character code, ADR-007), so it is pasted, never read aloud.
- Harder: the QR code is drawn in the browser by an open-source library, one more dependency to scan (ADR-009).
- Revisit when: the scan test fails at the size the presenter board can give it, or the call tool blocks links in its
  chat.

## Requirements served
- REQ-10 — one step from a shared screen or a chat message, nothing typed, no account and no app store.

## How it is built (for Stage 5)
- The link: `https://eugenetarasov.com/ai-sdlc/app/?r=<room code>`. Static hosting serves the same page for any
  query, so no server route is needed (ADR-004).
- The QR code encodes the same link; the invite screen shows the QR code and the short link, as AC-11.2 says. Anything
  more on that screen (a copy button, a room label) is proposed in the Stage 3 wireframe for ST-11 and goes into the
  PRD before it is built.
- The app ships a web app manifest and a service worker, so a phone browser offers "Add to Home Screen" (AC-18.4); the
  installed app starts at `/ai-sdlc/app/` and restores the last room from storage (ADR-007).
