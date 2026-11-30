---
doc_type: adr
app: room-booking
id: ADR-001
title: A static app over a hosted Postgres database
kind: architecture
version: 1
status: approved
owner: Dana Example (facilities lead)
prd: docs/rooms/01-prd.md
---

# ADR-001 — A static app over a hosted Postgres database

## Context
Invented fixture for release-gate.

## Infra readiness
| Area | Item | Plan | Status | Evidence | Owner | By |
|---|---|---|---|---|---|---|
| CloudOps | hosting | Static host | done | evidence/hosting.md | Dana Example | 2026-11-26 |
| CloudOps | region | One region | done | evidence/region.md | Dana Example | 2026-11-26 |
| CloudOps | cost-caps | Free plan, hard cap | done | evidence/cost-caps.md | Dana Example | 2026-11-26 |
| CloudOps | keep-alive | Daily heartbeat | done | evidence/keep-alive.md | Dana Example | 2026-11-26 |
| DevOps | ci | Tests on every push | done | evidence/ci.yml | Dana Example | 2026-11-26 |
| DevOps | tests | One test per criterion | done | evidence/tests.md | Dana Example | 2026-11-26 |
| DevOps | preview-deploys | The host publishes one site and offers no preview address per change | n/a | — | Dana Example | — |
| DevOps | release-freeze | No merge in the day before the pilot | done | evidence/freeze.md | Dana Example | 2026-11-26 |
| SecOps | row-level-security | Attack tests on every no cell | done | evidence/rls.md | Dana Example | 2026-11-26 |
| SecOps | secrets | Secret scan in CI | done | evidence/secrets.md | Dana Example | 2026-11-26 |
| SecOps | abuse-caps | Bookings per lead capped | done | evidence/caps.md | Dana Example | 2026-11-26 |
| SecOps | threat-model | One page | done | evidence/threats.md | Dana Example | 2026-11-26 |
| SecOps | dependency-scan | Alerts on, high blocks merge | done | evidence/deps.md | Dana Example | 2026-11-26 |
