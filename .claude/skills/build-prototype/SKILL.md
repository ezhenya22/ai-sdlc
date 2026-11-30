---
name: build-prototype
description: Stage 3 of the AI-SDLC, after draw-wireframes. Turns the approved PRD and the wireframe frames into a clickable static prototype (HTML, CSS and JS only, no backend, no network, demo data only, phone viewport, installable-PWA look) in docs/APP/prototype/, where every screen carries machine-readable ST ids, plus a G3 walkthrough script (WALKTHROUGH.md) with one path per story and at least one failure path. Runs tools/check_prototype.py as its structure self-check (story coverage, links, no network, no real-looking personal data, brand tokens). Use when asked to build, click through or demo a prototype, or before gate G3. Refuses to start before G2 and before the wireframes exist. Only drafts; review-doc checks it and a person approves it at gate G3.
---

# build-prototype — the screens people click before anyone writes code

**Why it exists.** A PRD read aloud gets nods; a screen gets corrections. G3 is the cheapest place to find out that a
story is wrong, so the prototype has to show every story, including what happens when it goes wrong, and it has to
be traceable: a script can say which story each screen serves and which story has no screen. It is static on purpose,
so nobody mistakes it for the product and nothing in it can leak data.

## Inputs

- `docs/<app>/01-prd.md` with `status: approved`. **If it isn't approved, stop** and say that G2 comes first.
- `docs/<app>/02-wireframes.md` and the frames in `docs/<app>/wireframes/` from `draw-wireframes`. **If they don't
  exist, stop** and say that draw-wireframes comes first.
- Any Stage 3 ADRs that change a screen (`docs/<app>/adr/`).

## What it produces

| File | Contents |
|---|---|
| `docs/<app>/prototype/index.html` | One `<section class="screen">` per state of a frame, plus one per visible failure state. Each screen has a unique `id`, `data-st="ST-nn"` and, when it builds a frame, `data-frame="../wireframes/ST-nn-<slug>.html"` (the frame `draw-wireframes` wrote for that story; several screens may build one frame) |
| `styles.css`, `app.js`, `manifest.webmanifest`, `icon.svg` | Copied from `assets/`: tokens, phone layout, a hash router, the installable look. `app.js` makes no network calls |
| `docs/<app>/prototype/WALKTHROUGH.md` | Header (`doc_type: prototype`, `prd:`, `wireframes:`), how to run it, one path per story (at least one `Kind: failure`), questions for the owner at G3, what is not in the prototype |

## The flow

1. **Check the gates.** PRD approved (G2), wireframes present. Otherwise stop and say which stage comes first.
2. **Read the PRD and every frame.** List the screens you will build in one table: screen id, story, frame, which AC
   it makes visible. Every story needs at least one screen; every failure AC whose Then is a message or a refusal
   needs its own screen state.
3. **Ask one round of 3–5 questions**, and propose an answer for each that the owner can accept or edit:

   | Covers | Push back when |
   |---|---|
   | Which roles to show and how a viewer switches between them (a demo switch, not a sign-in) | One screen serves two roles the PRD keeps apart |
   | Demo data: names, places, amounts | A value looks real (a real company, a real email or phone): use `Example` names, `example.com`, 555-01xx |
   | Which failure states the gate must see | Only the happy path is clickable |
   | Which device the walkthrough runs on (phone, laptop, both) | Nobody has opened it at phone width |

4. **Build it.** Copy `assets/` into `docs/<app>/prototype/` and fill in the screens. Rules:
   - Static only: HTML, CSS, JS. No backend, no `fetch`, no CDN, no web fonts from a server. Demo data lives in the page.
   - One demo world: build from the demo-data registry the wireframes used (each record's owner, values and
     timeline; the same rows in every list), so a list row always opens the record it names (added 2026-11-29).
   - Navigation is `href="#screen-id"` or `data-goto="screen-id"`, the two things the router in `app.js` follows;
     every target must exist, and every screen must be reachable from the first screen by them. No other
     navigation attribute counts.
   - The app name (manifest `name` and `short_name`, the page title) says what the app does and never carries the
     Walmart name. Fill every `{{…}}` in the copied files.
   - A demo booking reference is labeled ("Confirmation 482-915-3307") or written as `DEMO-7Q4K2M`, so it is not
     taken for a phone number.
   - Brand: Walmart colors only through the tokens in `styles.css` (`--blue #0053e2`, `--navy #001e60`,
     `--yellow #ffc220`); never a Walmart logo, wordmark or Spark; font stack `"DM Sans", system-ui` (never Everyday
     Sans); every page footer says "Independent work, not affiliated with Walmart."
   - Show what the PRD says, no more. Policy text is quoted with its source or labeled `SAMPLE: configurable, not
     Walmart policy`. A non-goal never appears as a working button.
5. **Write the walkthrough** from `assets/walkthrough_template.md`: one path per story, each step starting with its
   screen id in backticks, `Shows:` naming the ACs a viewer will see, at least one failure path.
6. **Self-check the structure** (not the quality): run
   `python3 .claude/skills/build-prototype/tools/check_prototype.py docs/<app>/prototype` and fix every Fix finding
   until it reads `Rules pass` and coverage is N of N. Then **read it back**: open `index.html` at phone width and click
   every path in the walkthrough once. A passing script is not a working prototype.
7. **Hand off.** A fresh-context reviewer runs `review-doc` on it with the criteria in `reference/review_rules.md`
   (J1–J8). Then the owner walks it at G3; their words go in `docs/<app>/gates/G3.md`. Close with
   `_shared/run_report.py` (minutes, screens, stories covered N of M, paths, open `confirm —` items).

## What it enforces

| Rule | How |
|---|---|
| Every story has a screen | `data-st` on every screen; PT03 counts N of M from the PRD's own ids |
| Nothing is a dead end, nothing is an island | PT04 resolves every `href`, `src`, `data-goto`, `data-frame` and manifest path, and walks the screens as a graph: each one must be reachable from the start screen by navigation the router handles |
| No backend, no leak | PT05 fails any remote address in an attribute, a style, a script (even as a string fragment) or the manifest, and `fetch`, XHR, WebSocket |
| Demo data only | PT06 fails emails outside `example.com`/`.test` and phone numbers outside 555-01xx; labeled demo references pass |
| Brand | PT07: palette hexes only as custom-property tokens, DM Sans stack, no Everyday Sans, no logo/Spark names, no Walmart name in the app name, footer on every page |
| The gate sees what goes wrong | PT09 needs one path per story and at least one failure path that reaches a screen of its own |
| Nothing is left as the template wrote it | C03 fails `{{…}}` in any file and `<…>` placeholders in the walkthrough |

## Honesty rules

- **Never guess.** A label, a limit or a policy value the PRD does not give becomes `confirm — <who>, by <YYYY-MM-DD>`
  on the screen or in the walkthrough, never an invented number.
- The prototype is not the product: no screen says "saved" unless the walkthrough says it is a demo.
- If a frame and the PRD disagree, build the PRD, say so in the walkthrough's questions, and tell the owner.

## Anti-patterns

- ⛔ Adding a backend, a sign-in or a database "to make it real". That is Stage 5.
- ⛔ Building screens nobody drew and no story needs.
- ⛔ A walkthrough with only happy paths.
- ⛔ Real-looking people, emails or phone numbers, even as placeholders.
- ⛔ Grading the prototype yourself or writing `status: approved`. Only `review-doc` and the owner at G3 can.

## Files

`assets/` (index.html, styles.css, app.js, manifest.webmanifest, icon.svg, walkthrough_template.md) ·
`tools/check_prototype.py` · `tools/test_check_prototype.py` · `reference/review_rules.md` (rules PT01–PT10 and
judgment criteria J1–J8) · `examples/perfect/`, `examples/broken/`, `examples/expected.json` (fixtures: the meeting-room
booking app, invented for testing) · `HOWTO.md`.
