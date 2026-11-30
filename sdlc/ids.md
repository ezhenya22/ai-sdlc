# Ids, document headers and traceability

## Every lifecycle document starts with a header

```
---
doc_type: brief            # brief | prd | adr | wireframes | prototype | mvp-slice | rollout
app: travel                # folder under docs/
version: 1                 # bump on every gate resubmission
status: draft              # draft | in-review | approved (an ADR may also be superseded)
owner: <person who decides at the gate>
brief: docs/travel/00-brief.md   # prd only: the approved brief it builds on
sources:                   # every source the content relies on (URL or repo path)
  - https://example.com/policy
---
```

Keys a document type adds to the header:

| Type | Extra keys |
|---|---|
| `prd` | `brief`: the approved brief it builds on |
| `adr` | `id`, `title`, `kind` (decision, tool-choice or architecture), `prd`; `approved_on: YYYY-MM-DD` once approved; `superseded_by: ADR-nnn` once superseded |
| `wireframes` | `prd`, `frames`: the folder that holds one frame file per story |
| `prototype` | `prd`, `wireframes` |
| `mvp-slice` | `prd` |
| `rollout` | none |

The program plan is not a Markdown document: `program/plan.yaml` carries `schema`, `program`, `product`, `app` and
`go_live`, and `run-program` checks it.

`review-doc` refuses to review a document without this header, and picks the rules and the rubric by `doc_type`.

## Id formats

| Id | Meaning | Format | Example |
|---|---|---|---|
| `A-nn` | Assumption to confirm | two digits | `A-03` |
| `M-nn` | Success metric | two digits | `M-01` |
| `REQ-nn` | Requirement | two digits | `REQ-07` |
| `ST-nn` | User story | two digits | `ST-12` |
| `AC-nn.m` | Acceptance criterion `m` of story `nn` | story number + index | `AC-12.2` |
| `ADR-nnn` | Architecture decision record | three digits | `ADR-004` |
| `Q-nn` | Open question in a PRD, with an owner and an answer-by date | two digits | `Q-12` |
| `XX-nn` | A row of a rules table in a PRD. The two letters name the table and the PRD declares them (travel: `RF` request fields, `CF` confirmation fields, `PF` policy flags, `NL` numbers and limits, `CC` change or cancel, `PM` who may do what, `WE` worked examples) | two letters + two digits | `RF-05` |
| `WS-nn` | Program workstream (one owner role, one time zone) | two digits | `WS-03` |
| `MS-nn` | Milestone (one owner, one committed date or an open question) | two digits | `MS-14` |
| `DEP-nn` | Dependency: owed by one workstream to another, with a need date | two digits | `DEP-05` |
| `CR-nn` | Change request after G4, with computed critical-path impact | two digits | `CR-02` |

- Ids are never reused, even after an item is deleted.
- A story names its requirement on a line `Requirement: REQ-nn`.
- An acceptance criterion is written as **Given … When … Then …**.
- A test's name starts with the AC id it proves (`AC-12.2 manager sees the policy flag`). When the criterion points at
  a rules table, one test per row, and the name carries the row id too (`AC-01.2 RF-05 end date before start`).
- A story that can change with an open question says so on a line `Depends on: Q-nn`.
- A commit message cites the story (`ST-12: manager inbox`).

## Unknowns

A fact nobody has yet is written as `confirm — <who>, by <YYYY-MM-DD>`. It counts as answered for the gate, and becomes a
Check finding once its date has passed. `TBD`, `TODO`, `???` and empty cells count as blank and are Fix findings.
