---
doc_type: adr
app: room-booking
id: ADR-002
title: Use Vitest and Playwright
kind: tool-choice
version: 1
status: approved
owner: Dana Example
prd: perfect/01-prd.md
sources:
  - perfect/01-prd.md
---

# ADR-002 — Use Vitest and Playwright (broken on purpose)

## Context
We need tests.

## Options
| Option | Names carry the AC id | Phone viewport |
|---|---|---|
| A. Vitest + Playwright | Yes | Yes |
| B. Jest + Cypress | Yes | Yes |

## Decision
**Chosen: A.** Vitest and Playwright.

## Door and cost to reverse
- Door: two-way
- Cost to reverse: about 2 days — port the tests.

## Consequences
- Tests have AC ids.
- Two tools to update.
- Revisit when: a browser is unsupported.

## Requirements served
- All of them.

## Why this tool
| Question | Answer |
|---|---|
| Job | Prove the acceptance criteria |
| Needs | Phone viewport |
| Runner-up | Jest + Cypress |
| Cost |  |
