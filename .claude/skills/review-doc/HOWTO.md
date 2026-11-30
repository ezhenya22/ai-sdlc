# HOWTO — reuse review-doc

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| The target (a document, an ADR folder, a prototype folder, `plan.yaml`) | read | The artifact under review. Types and targets: the "Doc types" table in `SKILL.md` |
| Frame files (`frames:` in the wireframes header), prototype pages (`*.html`), each ADR file | read | Part of the artifact's text: a judgment quote may come from them (source, or the text a person reads on the page) |
| `reference/rubric_<doc_type>.md` | read | Judgment criteria (`### Jn · title`) |
| The maker skill's checker (`REGISTRY` in `check_doc.py`) | run, as a subprocess with `--json` | The rule pass of every type except brief and PRD; its findings are folded in under their own ids |
| `reviews/` next to the target (for an ADR folder, one ADR or a prototype: next to that folder) | write | `<name>.rules.*` on a rule-only run; `<name>.review.json` and `.review.md` only on a judged run (the previous judged json is the base for "since last run") |
| the brief named in a PRD header | read | Must exist and be `status: approved` |

## 2. Point it at a new app
Nothing to change: it follows the document header (`app`, `doc_type`) and, for a plan, the file name (`*.yaml`).
Documents need the header from `sdlc/ids.md`.

## 3. Values hard-coded today
Required sections for brief and PRD (`REQUIRED` in `check_doc.py`) · blank markers (TBD, TODO, TBC, XXX, ???,
[fill…]) · id formats (`A-nn`, `M-nn`, `REQ-nn`, `ST-nn`, `AC-nn.m`, `Q-nn`, table rows `XX-nn`; `ST`, `AC`, `WS`,
`MS`, `CR` are never read as table rows) · at most 7 criteria per story (`MAX_CRITERIA`, a Check) · the limits table is
found by its label "Numbers and limits" and its `Value` column · a quote is at least 12 characters and 2 words
(`MIN_QUOTE_CHARS`, `MIN_QUOTE_WORDS`) · 3 passes on one quote give a Note (`SAME_QUOTE_NOTE`) · the unit each type
must hold at least one of (ADRs, frames, screens, stories in, milestones) · Ready = rule pass ran with 0 Fix + at
least one unit + every criterion answered with 0 rejected.

## 4. Files that make it run
`tools/check_doc.py` · `reference/rubric_*.md` (eight) · `tools/test_check_doc.py` + `examples/` · and, for the six
registered types, the maker checkers it calls: `log-decision/tools/check_adr.py`,
`draw-wireframes/tools/check_wireframes.py`, `build-prototype/tools/check_prototype.py`,
`slice-mvp/tools/check_slice.py`, `run-program/tools/check_plan.py` and `check_rollout.py` (these two need PyYAML;
`uv` supplies it).

## 5. What it relies on in a maker's checker
`<checker> <target> [--today YYYY-MM-DD] --json` (printing the report) or `--json <file>` (writing it); exit 0 = no
Fix, 1 = Fix, 2 = can't read; a report with `findings` (each `rule`, `grade`, `where`, `message`, optional
`suggested`, `quote`, `id`), and optionally `coverage`, `status`, `schema`. For ADRs also `checked`: the file names
under review, which become the units to judge. Anything else in the report is ignored.

## 6. Reuse it for a new document type
1. Give the maker skill a checker with the interface in section 5. Do not copy its rules here.
2. Add one line to `REGISTRY` (checker path, how it hands over JSON, whether it needs PyYAML, the unit name), and in
   `artifact()` say which files hold the text and what a unit is.
3. Write `reference/rubric_<type>.md` with `### J1 · …` criteria (the maker's words, if it has them).
4. Add the type to `_registry` in `examples/expected.json`, pointing at the maker's perfect and broken examples.
5. Run `python3 -I tools/test_check_doc.py` until it passes.

For a type whose rules belong here (like the brief and the PRD): add it to `REQUIRED`, write a `check_<type>()`, a
rubric, and a perfect and a broken example with their expected rule ids.
