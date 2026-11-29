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
| Evidence paths named in readiness lines | read (existence only) | `check_adr.py` and `readiness.py` check the file exists; they never open or judge it |

## 2. Point it at a new app
Approve that app's PRD first; each ADR's `prd:` header points at it. ADRs go in `docs/<app>/adr/`, numbered from
the next free id. An ADR written before the template (no header, like the travel app's ADR-000) stays as it is: the
index lists it as legacy and the folder check notes it (D00) instead of failing it.

## 3. Values hard-coded today
Kinds `decision` / `tool-choice` / `architecture` · door `one-way` / `two-way` · status draft / in-review / approved /
superseded · file name `ADR-nnn-<lowercase-slug>.md` · Why-this-tool rows Job, Needs, Runner-up, Lock-in and exit,
Cost · the 13 readiness items (CloudOps: hosting, region, cost-caps, keep-alive; DevOps: ci, tests, preview-deploys,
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
`release-gate` needs only `tools/readiness.py <adr-dir> --gate` (exit 0 = every line done with evidence or n/a with a
reason).
