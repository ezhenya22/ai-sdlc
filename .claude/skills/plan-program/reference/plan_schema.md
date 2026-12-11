# `program/plan.yaml` — schema `plan-program/1`

One file is the program's source of record. `plan-program` drafts it, the owner approves it at G4, and
`run-program` computes everything else from it (critical path, slip, needs-attention, dashboard, nudges, change
impact). Nothing computed is ever written back into this file by hand.

**Owners are roles, never people's names** ("Cloud operations lead", not a name). People change; roles stay, and the
repo stays publishable. A fact nobody has yet is `confirm — <who>, by <YYYY-MM-DD>`, never a guess, a blank or TBD.
Dates are `YYYY-MM-DD`, unquoted or quoted.

## Top level

| Key | Required | Meaning |
|---|---|---|
| `schema` | yes | `plan-program/1` |
| `program` | yes (PR01) | The program's name, e.g. "Travel requests, MVP 1" |
| `product` | yes (PR01) | The product the program delivers |
| `app` | no | Folder under `docs/` whose records are read (gates, confirms). Defaults to `product` |
| `go_live` | yes (PR01) | The `MS-nn` id of the go-live milestone; the critical path ends here |
| `label` | no | Banner text, e.g. `DEMO DATA — roles, not people` for seeds and fixtures |
| `as_of` | no | Pins "today" for a seed or fixture (PR17 Note). Never in a live plan |
| `workstreams` | yes (PR01) | List, below |
| `milestones` | yes (PR01) | List, below |
| `dependencies` | no | List, below |
| `change_requests` | no | List, below (only after G4) |

## Workstreams `WS-nn` — one owner role, one time zone

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | `WS-nn`, never reused (PR02) |
| `name` | yes | Team name as people say it: "Product", "Requests team", "CloudOps", "SecOps", "QA / UAT", "GTM / enablement" |
| `owner` | yes (PR03) | One role (PR13 checks it reads like a role) |
| `time_zone` | yes (PR05) | IANA name: `America/Chicago`, `America/Los_Angeles`, `Asia/Kolkata`. Never CST or IST |
| `working_hours` | yes (PR05) | Local `HH:MM-HH:MM`; nudges are timed to the start of it |
| `working_days` | no | Default `[Mon, Tue, Wed, Thu, Fri]` |
| `people` | no | Names that answer for this workstream in the documents' `confirm — <who>` lines, so the dashboard's Owner filter can file those confirms under it |
| `holidays` | no | List of dates with no nudges |

Typical workstreams: product, app engineering (one per team), platform / CloudOps, DevOps, SecOps, QA / UAT,
GTM / enablement. One workstream spanning two time zones is two workstreams.

## Milestones `MS-nn` — one owner, one committed date or an open question

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | `MS-nn` |
| `title` | yes | An outcome, true when done: "Delegated approval accepted", "UAT pass", "G5 go / no-go" |
| `workstream` | yes (PR07) | `WS-nn` |
| `owner` | yes (PR03, PR04) | Exactly one role |
| `date` | one of | Committed date (`YYYY-MM-DD`). Only a date someone committed to |
| `open` | one of | `"confirm — <who>, by <YYYY-MM-DD>"` when nobody has committed. Never drawn as a date (PR06) |
| `after` | no | Milestones this one waits on (`MS-nn` list) |
| `gate` | no | `G1`…`G5` when the milestone is a gate; the dashboard reads `docs/<app>/gates/Gn.md` |
| `stories` | no | `ST-nn` list; they count as accepted when the milestone is done (burndown) |
| `done` | no | Date it was done. Set only when the outcome is accepted or the gate passed, with the owner's words |

A milestone's bar runs from its last predecessor's date (left edge) to its own date (right edge). That span is its
duration for the forecast.

## Dependencies `DEP-nn` — "owed to <team>, needed <date>"

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | `DEP-nn` |
| `from` | yes (PR10) | `WS-nn` that owes it |
| `owed_to` | yes (PR10) | `WS-nn` that waits for it (never the same as `from`) |
| `what` | yes (PR10) | The thing handed over, checkable on the need date |
| `need` | yes (PR10) | Date the waiting team needs it |
| `promise` | no | Date the owing team committed to, or `"confirm — <who>, by <date>"`. Missing = PR12 Check |
| `status` | no | `open` (default), `promised`, `blocked`, `resolved` |
| `resolved` | no | Date it was delivered (with `status: resolved`) |
| `blocks` | yes (PR15) | Milestones that wait on it |

**Slip** = days a promise sits after its need (`promise − need`). A slip on an unresolved dependency is a Fix (PR09)
until someone decides: pull the promise in, move the need (and what moves with it), or raise a change request.

## Change requests `CR-nn` — after G4, every new requirement

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | `CR-nn` |
| `title` | yes (PR18) | The request in the requester's words |
| `raised_by` | yes (PR18) | Role |
| `raised` | yes (PR18) | Date |
| `status` | yes (PR18) | `proposed`, `approved`, `applied`, `rejected`, `withdrawn` |
| `decided_by`, `decided` | when decided (PR19) | Deciding role and date; the owner's words live in the gate or CR record |
| `changes` | yes (PR18) | What the change does to the plan, below |

Change types (the impact is computed by `run-program/tools/change_impact.py`, never written here):

```yaml
changes:
  - milestone: MS-07        # more work on an existing milestone
    add_days: 2
  - dependency: DEP-05      # a new promise or need date
    promise: 2027-03-04
  - new_milestone:          # new scope: a new milestone with a duration
      id: MS-12             # the next unused id, reserved now (PR02)
      title: Second-approver rule accepted
      workstream: WS-03
      owner: Approvals team engineering lead
      days: 6
      after: [MS-03]
      stories: [ST-27]
    before: [MS-06]         # milestones that must now wait on it
```

When the owner approves a CR, `plan-program` folds it into the milestones, sets `status: applied` with `decided_by`
and `decided`, and the dashboard's "what changed" shows the move.

## How run-program computes (so nobody has to trust a hand-made chart)

- **Forecast.** Milestone: the later of its date and (its latest predecessor's forecast + its duration). Dependency:
  resolved date, else promise, else need ("no promise"). Nothing unfinished is forecast before today.
- **Float** (dates-based): latest allowed finish, back from the go-live date, minus forecast, in calendar days.
- **Critical path:** from go-live back through the predecessor with the latest forecast.
- **Status:** Off track when go-live is forecast after its date; At risk when on date but something on the way to
  go-live is overdue, unpromised or uncommitted; otherwise On track.
- **Needs attention:** overdue · no delivery promise · due in 14 days, each item once, in that order.
