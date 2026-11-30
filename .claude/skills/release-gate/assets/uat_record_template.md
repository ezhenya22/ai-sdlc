---
doc_type: uat-record
app: <app>
slice: docs/<app>/03-mvp-slice.md
slice_version: <the slice's version>
---

# UAT record · <app> MVP 1

One row per step of the slice's "UAT plan", same step number, same AC. Fill it while testing, not afterwards.

- **Result** is `pass` or `fail`. A step that could not be run is `fail`, with the reason in the note.
- **Run by** is the person who ran the step, by name and role. It must be someone who did not build the app.
  If the product owner runs steps under the waiver in the slice's release criteria, write his name; the waiver
  itself goes in `docs/<app>/gates/G5.md`, with the reason.
- **Date** is the day the step was run (YYYY-MM-DD).
- **Evidence or note**: what you saw, or the test name you read in the CI report when the step says so.

## Steps
| Step | AC | Result | Run by | Date | Evidence or note |
|---|---|---|---|---|---|
| 1 | AC-nn.m | pass | <name> (<role>, did not build it) | YYYY-MM-DD | <what you saw> |

## End-to-end pass
The stories in the order the slice's "End-to-end pass:" line gives, on the devices it names.

| Stories | Result | Run by | Date | Evidence or note |
|---|---|---|---|---|
| ST-nn, ST-nn, … | pass | <name> (<role>, did not build it) | YYYY-MM-DD | <devices; what you saw> |
