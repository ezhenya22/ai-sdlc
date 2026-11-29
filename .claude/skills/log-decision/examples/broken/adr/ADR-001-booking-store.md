---
doc_type: adr
app: room-booking
id: ADR-001
title: Use a database
kind: architecture
version: 1
status: draft
owner: Dana Example
prd: perfect/01-prd.md
sources:
  - perfect/01-prd.md
---

# ADR-001 — Use a database (broken on purpose)

## Context
We need somewhere to put bookings. Volume is TBD. Region: confirm — IT.

## Options
| Option | Good |
|---|---|
| Postgres | Popular |

## Decision
**Chosen: D.** Postgres, because everyone uses it.

## Door and cost to reverse
- Door: maybe
- Cost to reverse: cheap

## Consequences
- It will be fast.

## Requirements served
- REQ-09 — bookings.

## Infra readiness
| Area | Item | Plan | Status | Evidence | Owner | By |
|---|---|---|---|---|---|---|
| CloudOps | hosting | A hosted database | done | broken/evidence/hosting.md | Dana Example | 2026-11-20 |
| CloudOps | region | Pick one | planned | broken/evidence/region.md |  | 2026-11-20 |
| DevOps | ci | Pipeline | planned |  | Dana Example | soon |
| SecOps | row-level-security | Policies | started | broken/evidence/rls.sql | Dana Example | 2026-12-11 |
| SecOps | firewall | Turn it on | planned | broken/evidence/fw.md | Dana Example | 2026-12-11 |
