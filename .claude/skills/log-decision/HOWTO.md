# HOWTO — reuse log-decision

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2 passed); its Requirements table is where cited REQ ids are checked |
| `docs/<app>/00-brief.md`, spike ADRs | read | Constraints and measurements the options are weighed against |
| The owner's answers | read (interview) | Options, the choice, door type, cost to reverse, readiness owners and dates |
| `assets/adr_template.md` | read | Shape of an ADR (base sections + the two kind-specific ones) |
| `docs/<app>/adr/ADR-nnn-<slug>.md` | write | One decision, `status: draft` |
| `docs/<app>/adr/README.md` | write (script only) | The index, from `tools/index_adr.py` |
| Evidence paths named in readiness lines | read (is it a real file) | `check_adr.py` and `readiness.py` check the path is an existing, non-empty regular file inside the repo and not the ADR itself; they never judge what it says (that is J8) |

## 2. Point it at a new app
Approve that app's PRD first; each ADR's `prd:` header points at it. ADRs go in `docs/<app>/adr/`, numbered from
the next free id. Run the tools in this order every time: `index_adr.py`, `check_adr.py`, `readiness.py`.

A file named like an ADR with no header is checked like any other and fails (D00 Fix, plus the body rules). Either
bring it up to the template, or, on the owner's words, keep it as it is by making its first line
`<!-- legacy-adr: <one sentence: why it stays in its old format> -->`; then the index lists it as legacy and the
check notes it (D00 Note) instead of failing it. No file name is special-cased: the travel app's ADR-000 has no
header and no marker, so it fails until Stage 3 rewrites it with the owner.

## 3. Values hard-coded today
Kinds `decision` / `tool-choice` / `architecture` · door `one-way` / `two-way` · status draft / in-review / approved /
superseded · file name `ADR-nnn-<lowercase-slug>.md` · the legacy marker `<!-- legacy-adr: … -->` · cost-to-reverse
units (minutes, hours, days, weeks, months, sprints, dollars) · the stock words that are not a reason (n/a, none,
no, skip, not applicable…) · Why-this-tool rows Job, Needs, Runner-up, Lock-in and exit, Cost · the 13 readiness items (CloudOps: hosting, region, cost-caps, keep-alive; DevOps: ci, tests, preview-deploys,
release-freeze; SecOps: row-level-security, secrets, abuse-caps, threat-model, dependency-scan) and statuses done /
planned / n/a · interview batches of at most 3 questions. All of these live in `tools/adrlib.py`.

## 4. Files that make it run
`SKILL.md` · `assets/adr_template.md` · `tools/adrlib.py`, `check_adr.py`, `index_adr.py`, `readiness.py` · the
common rules and header parser in `../review-doc/tools/check_doc.py` (loaded by path, read only) ·
`tools/test_log_decision.py` + `examples/` (run `python3 -I tools/test_log_decision.py`).

## 5. Reuse it elsewhere
To change a section, a row or a readiness item: change `tools/adrlib.py`, `assets/adr_template.md` and
`reference/review_rules.md` together, update the fixtures and `examples/expected.json`, then rerun the self-test.
To hand the rule layer to `review-doc`: add `adr` to its `REQUIRED`, call the D-rules from a `check_adr()` there,
copy the judgment criteria to `review-doc/reference/rubric_adr.md`, and add these fixtures to its `expected.json`.
`release-gate` needs only `tools/readiness.py <adr-dir> --gate`: exit 0 = all 13 checklist items have a line in the
folder's architecture ADRs, and every line is done with a real evidence file or n/a with a reason sentence. With
`--json`, `summary.gate_ok` is the verdict, `summary.missing` lists absent items, and each line carries `why` (what
keeps it from passing) and `adr_status` (the gate does not require the ADR to be approved; `release-gate` can).
