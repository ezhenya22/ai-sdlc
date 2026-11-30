---
doc_type: adr
app: travel
id: ADR-007
title: Rooms carry an 80-bit code and hold 24 seats; a browser holds up to 3 seats, kept per window and offered back with "Continue as"
kind: decision
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/gates/G2.md
  - https://supabase.com/docs/guides/auth/auth-anonymous
---

# ADR-007 — Rooms carry an 80-bit code and hold 24 seats; a browser holds up to 3 seats, kept per window and offered back with "Continue as"

## Context
Q-13 asks four things: how long the random code in a room link is; how many seats a room holds and what the next guest
sees; whether a seat survives from the browser into the installed app on iPhone and Android; and which seats "Continue
as" offers when a device holds more than one. The G2 addendum adds that Terms allows "up to three seats in three
windows" while AC-10.4 sets no limit. The PRD fixes the rest: the room link is the only key and its code "cannot be
guessed"; a seat belongs to a window; reload keeps a seat (AC-18.1); a closed window gets it back with "Continue as"
(AC-18.2); a browser that holds none of my seats gets a new persona (AC-18.6). Supabase's anonymous user "can't access
their account if they sign out, clear browsing data, or use another device". The owner's own walkthrough runs the
org leader, a traveler and a manager in three windows of one browser.
The PRD hands these answers to this record (Q-13: "Eugene Tarasov, in the Stage 3 decision on rooms"); the values a
person sees (the messages, the limits) go back into the PRD as v6 and pass gate G2 there. This record says how.

## Options
| Option | Code can't be guessed, and nobody types it | Seats a panel needs, with a clear "full" | A seat per window, back after a closed window | Several seats on one device without confusion | Seat reaches the installed app (AC-18.5) |
|---|---|---|---|---|---|
| A. 16-character code from a 32-letter alphabet (80 bits); 24 seats a room; one guest sign-in per browser holding up to 3 seats; the window's seat in the tab's own storage; "Continue as" lists the browser's seats no open window is using | Yes: 2^80 codes, made in the database | Yes: up to 8 panelists (panel size: confirm — Eugene Tarasov, by 2026-12-04; PRD Q-20) on two devices each, plus the owner's 3 windows, is 19 seats, inside 24; a 25th guest sees "This room is full" | Yes: tab storage survives a reload; the browser's list survives a closed window | Yes: one line per seat, with role and persona, and only seats not open elsewhere | Yes where the phone shares the browser's storage with the installed app (measured, see the answers below) |
| B. 6-character code (about 30 bits), unlimited seats, one seat per browser | No: short enough to guess at scale | No limit, so no "full" message, and the invented persona pool runs out | No: a second window takes over the first one's seat | No: the owner's walkthrough needs separate browser profiles, which the owner overturned at G2 | As A |
| C. A sign-in per window (no shared browser identity), each holding one seat | Yes with the same code | Yes | Partly: a closed window's sign-in is lost, so its seat can't come back (AC-18.2 fails) | Yes, but each window counts as a new guest against the 30-per-hour limit and the model cap | No: a sign-in kept in one tab's storage is not seen by the installed app |
| D. The room's database UUID in the link (about 122 bits); seats as in A | Yes: 2^122, made by the database | As A | As A | As A | As A; but the link is about 77 characters and its QR code denser, which the shared-screen scan test (ADR-008) has to read |

## Decision
**Chosen: A.** A room code is 16 characters from the 32-letter alphabet `0-9 A-Z` without I, L, O and U, made in the
database (about 80 bits); a room holds 24 seats (one org-leader seat and 23 Traveler or Manager seats); one guest
sign-in per browser holds up to 3 seats in a room; and "Continue as" offers exactly the seats this browser holds in
this room that no open window is using. It is the only option that meets AC-18.1, AC-18.2 and AC-10.4 together
without a second browser profile. A over D: the same answers, with a shorter link and a sparser QR code for the scan
from a shared screen; at 80 bits a code can't be guessed at any rate a script can reach, so it needs no rate limit
of its own.

### The four answers to Q-13, and the two gaps
| Question | Answer |
|---|---|
| Code length | 16 characters, alphabet of 32 (about 80 bits), from the database's random generator. Shown as four groups of four on screen; nobody types it |
| Seats per room, and the next guest | 24: the org leader plus 23 Traveler or Manager seats, any mix; the invented persona pool has 24 names. The 25th guest sees "This room is full. Ask the person who invited you to open a new room.", takes no seat and creates nothing |
| Browser → installed app | The seat is kept in the browser's storage for the app's address; the installed app opens the last room from the same storage (AC-18.5). Whether iPhone and Android share that storage between the browser and the installed app is measured, not assumed: confirm — Eugene Tarasov, by 2026-12-02, on his iPhone and one Android phone. If a phone does not share it, AC-18.6 applies there (a new persona) and the gap comes back as a change |
| "Continue as" on a device with several seats | Every seat this browser holds in this room that no open window is using, newest first, each as role + persona. Below them "Take a new seat" while the browser holds fewer than 3 seats in the room. A seat open in another window is not offered (each window holds a lock named after its seat) |
| A room with no seat left | As above: "This room is full …", no seat, nothing created; guests who hold a seat keep working |
| A fourth window on a browser holding 3 seats | Offered only the seats not open elsewhere; if all 3 are open, "This browser already holds 3 seats in this room. Use one of its windows." |

### What the owner will see in his own walkthrough (one browser, three windows)
1. Window 1: he opens the app with no room link. A room is created with its seeded history; he holds the org-leader
   seat and sees "approval required" (AC-11.1). He opens "Invite" for the QR code and the short link.
2. Window 2: he opens the room link. The org-leader seat is not offered there (AC-11.3); he takes Traveler and gets a
   persona, for example "Avery (demo)", from the room's pool of invented names.
3. Window 3: he opens the link again. He is offered Traveler or Manager, takes Manager and gets a second persona.
   The browser now holds 3 seats; one sign-in counts once against the 30-per-hour limit and the model cap.
4. He reloads window 2: still Avery, same trips (AC-18.1).
5. He closes window 2 and opens the link in a new window: "Continue as Avery, Traveler", and no "Take a new seat",
   because the browser holds 3. The org-leader and Manager seats are open in windows 1 and 3, so they are not listed.
6. On his phone, he scans the QR: a different browser, so a new sign-in, a seat picker, a new persona (AC-18.6).

## Door and cost to reverse
- Door: one-way. Room codes are inside every link, QR code and room already handed out, so a new format means new
  links and new rooms. The seat limits (24 a room, 3 a browser) are only two values and cheap to change.
- Cost to reverse: about 30 minutes for the limits (two values and their tests); about 2 hours for the code format
  (about 1 hour of agent time to change the generator, the link parser and their tests, then rooms reopened and new QR
  codes printed for the dry runs, about 1 hour of the owner's time). Claude's estimate; basis: the size of the change.

## Consequences
- Easier: the owner's three-window walkthrough and a panelist's phone both work with no profile tricks, and one
  browser counts once against the sign-in limit and the model cap.
- Easier: a room's size is bounded, so a forgotten link can't fill the database and the persona pool never runs dry.
- Harder: "Continue as" depends on the browser's window locks (Web Locks). The PRD names no supported browsers, so
  this record does not decide what a browser without them does; whether MVP 1 states supported browsers goes back to
  the PRD as a change: confirm — Eugene Tarasov, by 2026-12-02.
- Harder: the installed-app question is answered only by a test on real phones; until then AC-18.5 is at risk on one
  platform.
- Harder: a 16-character code makes the short link about 55 characters, longer than a link shortener would give, but no
  third party sees a code.
- Revisit when: a panel larger than 10 people joins one room (24 seats at two devices each), the phone test shows the installed app loses the
  seat, or company sign-in replaces guests (A-02).

## Requirements served
- REQ-10 — a person joins in one step, takes a seat, keeps it on reload, and gets it back with "Continue as".
- REQ-17 — a seat is bound to its guest's sign-in on the server; a request for a seat the sign-in does not hold is
  refused.
