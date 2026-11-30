---
doc_type: mvp-slice
app: rooms
version: 1
status: approved
owner: Dana Example (facilities lead)
prd: docs/rooms/01-prd.md
---

# Room booking: MVP 1 slice (fixture: only the part build-story reads)

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-01 | See the rooms | ADR-001 | WS-01 App build |
| 2 | ST-02 | Book a free room | ST-01, DEP-01 | WS-01 App build |
