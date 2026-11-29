---
doc_type: prototype
app: <app-folder>
version: 1
status: draft
owner: <person who decides at gate G3>
prd: docs/<app-folder>/01-prd.md
wireframes: docs/<app-folder>/02-wireframes.md
sources:
  - docs/<app-folder>/01-prd.md
  - docs/<app-folder>/02-wireframes.md
---

# <App name>: prototype walkthrough (G3)

## How to run it
<!-- Where to open it, at what width, and what it is not. -->
Open `docs/<app-folder>/prototype/index.html` in a browser at phone width, or on a phone. It is static: no sign-in, no
network, no backend, demo data only. Nothing you tap is saved.

## Paths
<!-- One path per story, at least one failure path in total. Each path:
     a heading "### Path n — ST-nn <what happens>", then the line
     Story: ST-nn · Kind: happy|failure · Shows: AC-nn.m, AC-nn.m
     then numbered steps, each starting with the screen id in backticks: `#screen-id` — what to tap, what you see. -->

### Path 1 — ST-01 <what happens>
Story: ST-01 · Kind: happy · Shows: AC-01.1
1. `#home` — Tap "<label>". You see <observable result>.

### Path 2 — ST-01 <what goes wrong>
Story: ST-01 · Kind: failure · Shows: AC-01.2
1. `#home` — Tap "<label>". You see "<the message from the AC>" and nothing changes.

## Questions for the owner at G3
<!-- What the walkthrough must settle. The owner's answers and decision go in docs/<app-folder>/gates/G3.md, not here. -->
- 

## Not in this prototype
<!-- What a viewer might expect to see and won't: real sign-in, saved data, notifications, the non-goals. -->
- 
