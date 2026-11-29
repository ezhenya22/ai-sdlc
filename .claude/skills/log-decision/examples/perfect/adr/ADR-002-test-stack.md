---
doc_type: adr
app: room-booking
id: ADR-002
title: Test with Vitest for units and Playwright for phone-size end-to-end runs
kind: tool-choice
version: 1
status: approved
approved_on: 2026-11-27
owner: Dana Example (facilities lead)
prd: perfect/01-prd.md
sources:
  - perfect/01-prd.md
  - https://github.com/vitest-dev/vitest
  - https://github.com/microsoft/playwright
---

# ADR-002 — Test with Vitest for units and Playwright for phone-size end-to-end runs

## Context
Every acceptance criterion in the PRD becomes a test whose name starts with its AC id, so the trace can count them.
The PRD's accessibility requirement says "every action works by keyboard", and leads book from their phones, so the
end-to-end runs must use a phone-size viewport and keyboard input.

## Options
| Option | Test names carry the AC id | Phone viewport and keyboard | One runner for the team | Setup |
|---|---|---|---|---|
| A. Vitest + Playwright | Yes: free-form test titles | Yes: device presets, keyboard API | Two tools, one language | Small: both ship starter configs |
| B. Jest + Cypress | Yes: free-form test titles | Yes: viewport command, keyboard via plugin | Two tools, one language | Medium: build config for the bundler |

## Decision
**Chosen: A.** Vitest for unit tests and Playwright for end-to-end runs, because Playwright covers phone viewports and
keyboard input without a plugin, and Vitest reuses the app's build config.

## Door and cost to reverse
- Door: two-way
- Cost to reverse: about 2 days — port the test files to the other runner's syntax; the AC-id names carry over
  unchanged. Maker's estimate.

## Consequences
- Each AC is one named test, so the trace counts N of M from test titles alone.
- Two tools to keep current instead of one.
- Revisit when: a test needs a browser Playwright does not drive.

## Requirements served
- REQ-01 — AC-01.1 and AC-01.2 become named tests.
- REQ-02 — AC-02.1 becomes a named end-to-end test with two leads.
- REQ-03 — AC-03.1 becomes a named test on the day view.

## Why this tool
| Question | Answer |
|---|---|
| Job | Prove every acceptance criterion with a test named by its AC id |
| Needs | Free-form test names; phone-size viewport; keyboard input; runs in CI without a paid service |
| Runner-up | Jest + Cypress: keyboard input needs a plugin, and the bundler needs its own test config |
| Lock-in and exit | Low: tests are plain TypeScript; leaving means rewriting runner calls, not test logic |
| Cost | Free and open source: Vitest is MIT licensed, Playwright is Apache-2.0 (license files in the sources) |
