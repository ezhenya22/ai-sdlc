---
doc_type: mvp-slice
app: rooms
version: 1
status: approved
owner: Facilities lead (demo role)
prd: docs/rooms/01-prd.md
---

# Room booking: MVP 1 slice (fixture)

## Build order
| Order | ST | Title | Depends on |
|---|---|---|---|
| 1 | ST-01 | Book a free room | — |
| 2 | ST-02 | Keep my booking | ST-01 |

AC-01.3 needs the limit NL-02, which ST-02's refusal path settles, so AC-01.3's test is written with ST-01 and passes
when ST-02 merges: ST-01's trace reads 2 of 3 with AC-01.3 marked "closes with ST-02" until then.
