---
doc_type: adr
app: travel
id: ADR-005
title: Test with Vitest for rules and the server, Playwright in real time on phone and laptop sizes, and axe for accessibility
kind: tool-choice
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - docs/travel/adr/ADR-000-risk-spike-before-framing.md
  - CLAUDE.md
---

# ADR-005 — Test with Vitest for rules and the server, Playwright in real time on phone and laptop sizes, and axe for accessibility

## Context
The PRD says every table row is a test case and a test's name starts with the criterion it proves
(`AC-01.2 RF-05 end date before start`), and the trace must report N of N. Four kinds of proof are needed: pure rules
(the measures' worked examples WE-01 to WE-11, the policy flags PF-01 to PF-05, the field rules); attacks sent straight
to the server (AC-20.4, AC-12.4); two screens updating each other within 2 seconds (NL-01) at 360 CSS pixels and on a
laptop (NL-11); and "an automated accessibility scan reports 0 violations on every screen" (WCAG 2.2 AA). The risk
spike found that a virtual-time headless browser can't hold the realtime connection, so realtime is tested in real
time. Docker is not installed on the build machine, so the back end is not run locally.

## Options
| Option | Two windows or devices in one test (NL-01, AC-10.4) | Pure rules and server attacks without a browser (WE-01 to WE-11, PF-01 to PF-05, AC-20.4, AC-12.4) | Phone and laptop sizes (NL-11) | Same build tool as the app (Vite) | Criterion id in every test name, read by the trace | Accessibility scan |
|---|---|---|---|---|---|---|
| A. Vitest + Playwright + axe (`@axe-core/playwright`) | Yes: several browser contexts in one test | Yes: Vitest calls the rule functions and sends requests straight to the hosted project | Yes: device profiles | Yes: Vitest runs on Vite's config | Yes: both report test names as JSON | Yes, inside the Playwright run |
| B. Jest + Cypress + axe (`cypress-axe`), the long-standing default | No: one browser tab per test is Cypress's documented trade-off, so two screens need two runs | Yes: Jest, with its own TypeScript transform | Yes: viewport settings | No: Jest needs its own transform for TypeScript and Vite code | Yes | Yes |
| C. Playwright alone, rules tested through the screens | Yes | No: every rule row is driven through a screen, so each rule case is a browser test | Yes | n/a: one tool | Yes | Yes |

## Decision
**Chosen: A.** Vitest for the rules and the server attacks, Playwright for two screens in real time at phone and
laptop sizes, axe inside Playwright. Against B it is the only option where one test holds both screens; against C it
is the only option that tests the WE and PF rows and the server attacks without driving a screen, and the rule tests
run on the app's own Vite config.

## Door and cost to reverse
- Door: two-way. Tests are named by criterion id; the ids and the cases move to any runner.
- Cost to reverse: about 3 hours — about 2 hours of agent time to port the test files to another runner's syntax,
  then a full run and the owner's check of the trace (about 1 hour). Claude's estimate; basis: the size of the change,
  no measured run yet.

## Consequences
- Easier: one Playwright test drives the traveler and the manager side by side, which is the walkthrough itself.
- Easier: the trace reads one JSON report per runner and matches test names to criterion and row ids.
- Harder: server attacks run against the hosted project (no Docker here), so every test creates its own room and the
  room is deleted after the run; tests can't run offline.
- Harder: realtime tests take real seconds (they wait up to NL-01's 2 seconds and NL-07's 30), so the full run is
  slower than a virtual-time one.
- Harder: axe finds only what a scan can find; keyboard and screen-reader checks stay a UAT step by a person.
- Revisit when: a local back end is available (Docker installed) or the full run takes longer than a story's build.

## Requirements served
- REQ-04 — the flag rules PF-01 to PF-05 are Vitest cases named by row id.
- REQ-05 — two-screen realtime tests in Playwright, in real time.
- REQ-09 — the worked examples WE-01 to WE-11 are Vitest cases.
- REQ-17 — attacks sent straight to the server for every "no" cell are Vitest cases.

## Why this tool
| Question | Answer |
|---|---|
| Job | Prove each acceptance criterion and each table row by a test named with its id: rules and server attacks in Vitest, two live screens and every screen's accessibility scan in Playwright |
| Needs | Several browser contexts in one test · device sizes from 360 CSS pixels up · runs on Vite's config · JSON reports with test names · an axe scan per screen · a real clock |
| Runner-up | B, Jest + Cypress: well known, but a test can't hold two screens at once, and Jest needs its own TypeScript setup next to Vite's |
| Lock-in and exit | Little: the test files use each runner's API, the ids are ours. Exit: port the syntax (about 3 hours, above) |
| Cost | Free: all three are open-source packages |
