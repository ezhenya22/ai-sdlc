---
doc_type: mvp-slice
app: travel-wave2
version: 1
status: approved
owner: Product owner (demo fixture)
---
<!-- DEMO DATA — fixture for plan-program/tools/slice_to_plan.py. Invented stories. -->
# Business travel requests, wave 2: MVP slice (fixture excerpt)

## Build order
| Order | ST | Title | Depends on | Workstream |
|---|---|---|---|---|
| 1 | ST-21 | Org leader sets the approval rule for a new org | — | WS-02 |
| 2 | ST-22 | Request follows the rule of the traveler's org | ST-21 | WS-02 |
| 3 | ST-23 | Manager names a delegate while away | — | WS-03 |
| 4 | ST-24 | Delegate decides with the same record | ST-23 | WS-03 |
| 5 | ST-25 | Org report per region | ST-22 | WS-04 |
| 6 | ST-26 | Agency handoff per region | ST-22 | Integrations team |
