# Build record · {{story}} · {{title}}

{{status_line}}

| | |
|---|---|
| App | {{app}} |
| Story | {{story}} · {{title}} |
| Status | **{{status}}** (written by build-story; review-code and the owner decide the rest) |
| PRD | v{{prd_version}} · sha256 {{prd_sha12}}… (from the pack) |
| Pack | `{{pack}}` |
| Range | `{{base12}}..{{head12}}` · {{n_commits}} commits |
| Built by | {{author_agent}} · session `{{author_session}}` |
| Measured | {{minutes}} minutes · {{tokens}} tokens |

## Commits
{{commits}}

## Tests
{{tests}}

## Database functions (one per write)
{{functions}}

## Migrations
{{migrations}}

## Screens (each beside its prototype screen, at 360 CSS pixels)
{{screens}}

## Test reports
{{reports}}

## Deferred criteria (only those the slice names)
{{deferred}}

## What I did NOT do
{{not_done}}

---
Written by `.claude/skills/build-story/tools/write_record.py` from `{{json_name}}`. Do not edit by hand: change the
JSON spec and run the writer again.
