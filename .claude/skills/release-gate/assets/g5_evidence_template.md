# G5 evidence · {{app}} · {{checked_on}}

**{{status}}** · release criteria met {{met}} of {{criteria}} · gap {{gap}} · waived {{waived}} · gap findings {{gap_findings}}

{{owner_line}} This record lists the evidence; it decides nothing.

| | |
|---|---|
| Slice | {{slice}} |
| PRD | {{prd}} |
| Stories | {{stories}} |
| Counted as builders | {{builders}} (roles: {{roles}}) |

## Release criteria, one by one
Each row quotes the slice word for word. Verdicts: met · met (checked parts) · gap · waived · not used · owner decides.
"Met (checked parts)" means every part a script can check has its evidence, and the last column lists the parts no
script checks: a person reads those at the gate. X1 is not a release criterion of the slice and is not counted in "met".

{{criteria_table}}

## Findings
Gaps first, then what the waiver covers, then checks (worth a look; they do not count as gaps).

{{findings}}

## Evidence read
{{evidence}}

## What this script did NOT check
{{not_checked}}

---
Written by `.claude/skills/release-gate/tools/gate_evidence.py`. Do not edit by hand: run it again.
{{owner_line}}
