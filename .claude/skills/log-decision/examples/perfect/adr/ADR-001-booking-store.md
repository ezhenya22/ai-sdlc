---
doc_type: adr
app: room-booking
id: ADR-001
title: Store bookings in a hosted Postgres database, one row per room and slot
kind: architecture
version: 1
status: in-review
owner: Dana Example (facilities lead)
prd: perfect/01-prd.md
sources:
  - perfect/01-prd.md
  - perfect/00-brief.md
---

# ADR-001 — Store bookings in a hosted Postgres database, one row per room and slot

## Context
The brief counts 17 room collisions in October 2026, caused by a shared spreadsheet where "Anyone can overwrite a
cell; nobody is told when it happens." REQ-02 says a booked slot cannot be taken by someone else, and the PRD's
security requirement says "leads change only their own bookings". The PRD also asks that a booking show for everyone
within 2 seconds. Rooms come from the facilities list, which facilities owns.

## Options
| Option | Stops a double booking (REQ-02) | Only the owner can change a booking | Shows for everyone within 2 s | Who has to act before we start |
|---|---|---|---|---|
| A. Keep the spreadsheet, protect booked cells | Partly: protection is per cell and set by hand | No: editors can lift protection | Yes, the sheet updates live | Nobody |
| B. Hosted Postgres: a unique rule on room + slot, row-level security per lead | Yes: the database refuses the second row | Yes: a policy ties each row to its lead | Yes, with a realtime channel | The team only |
| C. Rooms as resources in the company calendar | Yes: the calendar declines a clash | Yes: calendar permissions | Yes | IT must add 1 resource per room: confirm — IT calendar admin, by 2026-12-04 |

## Decision
**Chosen: B.** Store bookings in a hosted Postgres database with a unique rule on room and slot and a row-level
policy per lead, because it is the only option that enforces REQ-02 in one place without waiting on another team.

## Door and cost to reverse
- Door: one-way
- Cost to reverse: about 5 days — export the bookings, rebuild the day view on the new store, and re-announce the
  change to about 60 leads (the brief's count). Maker's estimate, accepted for review by Dana Example.

## Consequences
- A double booking becomes impossible by construction, not by etiquette: the second insert fails and the lead sees
  "Booked by Dana" (AC-02.1).
- The team now runs a database: backups, a spending cap and access rules are ours to keep (see Infra readiness).
- Option C stays the better long-term home if IT can add rooms as calendar resources; bookings then move once.
- Revisit when: the IT calendar admin answers the resource question, or the office grows past one building.

## Requirements served
- REQ-01 — a free slot is a missing row; booking inserts it.
- REQ-02 — the unique rule on room and slot refuses the second booking.
- REQ-03 — the day view is one query over a day's rows.

## Infra readiness
| Area | Item | Plan | Status | Evidence | Owner | By |
|---|---|---|---|---|---|---|
| CloudOps | hosting | Static app on the existing web host; database on a hosted Postgres project | done | perfect/evidence/hosting.md | Dana Example | 2026-11-26 |
| CloudOps | region | Database region: confirm — IT security lead, by 2026-12-04 | planned | perfect/evidence/region.md | IT security lead | 2026-12-04 |
| CloudOps | cost-caps | Hard spending cap on the database plan; amount: confirm — Dana Example, by 2026-12-04 | planned | perfect/evidence/cost-cap.md | Dana Example | 2026-12-04 |
| CloudOps | keep-alive | The chosen plan does not pause an idle project, so there is nothing to keep awake | n/a | — | Dana Example | — |
| DevOps | ci | Lint, type check and unit tests on every pull request | done | perfect/evidence/ci.yml | Dana Example | 2026-11-26 |
| DevOps | tests | One test per acceptance criterion, named by its AC id; phone-size end-to-end run | planned | perfect/evidence/test-report.md | Dana Example | 2026-12-11 |
| DevOps | preview-deploys | Every pull request gets its own preview address | planned | perfect/evidence/preview.md | Dana Example | 2026-12-11 |
| DevOps | release-freeze | No merges in the 2 working days before the pilot (owner's proposal); the owner can lift it | planned | perfect/evidence/freeze.md | Dana Example | 2026-12-11 |
| SecOps | row-level-security | A lead can insert, change and cancel only rows they own; tested by attack | done | perfect/evidence/rls_attack.sql | Dana Example | 2026-11-26 |
| SecOps | secrets | Keys only in the host's secret store; secret scan on every push | planned | perfect/evidence/secret-scan.md | Dana Example | 2026-12-11 |
| SecOps | abuse-caps | Bookings per lead per day capped in the database; cap: confirm — Dana Example, by 2026-12-04 | planned | perfect/evidence/abuse-cap.md | Dana Example | 2026-12-04 |
| SecOps | threat-model | One page: spoofed booking, mass booking, scraping names | planned | perfect/evidence/threat-model.md | IT security lead | 2026-12-11 |
| SecOps | dependency-scan | Automated dependency alerts on, high severity blocks merge | planned | perfect/evidence/dependency-scan.md | Dana Example | 2026-12-11 |
