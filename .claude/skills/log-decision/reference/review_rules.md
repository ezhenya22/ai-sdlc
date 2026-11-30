# Review rules: architecture decision record (doc_type: adr)

What `review-doc` must check for an ADR. Two layers, as for every document: **rule checks** a script decides, then
**judgment criteria** the model answers with a word-for-word quote the script verifies. Until `review-doc` adopts this
type, the rule layer runs from `tools/check_adr.py`; adopting it means adding `adr` to `REQUIRED` in `check_doc.py`, a
`check_adr()` that calls the same rules, and the criteria below as `reference/rubric_adr.md` (the `### Jn · title`
lines are already in the shape `criteria()` reads).

## Rule checks (computed)

The common rules apply as to every lifecycle document: **C01** header fields, **C02** required sections, **C03**
blanks (`TBD` counts as blank), **C04** `confirm — <who>, by <YYYY-MM-DD>` format and expiry, **C05** sources exist.
Required sections for every kind: Context · Options · Decision · Door and cost to reverse · Consequences ·
Requirements served.

Two additions `check_adr.py` makes under the common ids, on its own side (it loads the common rules, it does not
change them):

- **C03** also covers template leftovers. Any `<…>` placeholder left in a header value, a heading or a section
  (`owner: <person who decides>`, `<the one job this tool does here>`) is a Fix. Not counted: HTML comments, fenced
  code, `code spans`, HTML tags, links in angle brackets.
- **C04** also covers a confirm-by date that fits `YYYY-MM-DD` and is not on the calendar (`2026-02-30`): a Fix.

Before any rule runs, the file is normalized: a byte-order mark is dropped, CRLF line ends become LF, and blank
lines before the header are ignored. `line N` in a finding is still line N of the file.

Order of operations: `index_adr.py <adr-dir>` first (it writes the index D12 compares against), then
`check_adr.py`, then `readiness.py`.

| Id | Grade | Rule | How it is computed |
|---|---|---|---|
| D00 | Fix / Note | A file named like an ADR carries the header, unless it is marked legacy on purpose | Fix: no front-matter header. The file is still checked, in folder mode and in file mode, by every rule that reads the body or the file name (C02–C04, D01 file name, D03–D08). Note: the first line is `<!-- legacy-adr: <reason> -->` with a reason that is a sentence (same test as an `n/a` reason, D10); the file is then listed, not rule-checked. Fix: a marker with no real reason, or a marker on a file that has the header |
| D01 | Fix | Id, title and file name agree | Header `id` matches `ADR-nnn`; file name matches `ADR-nnn-<lowercase-slug>.md` with the same number (a file named `adr-…` in any letter case is checked, and fails here); header `title` present; a title line `# ADR-nnn …` carries the header's id |
| D02 | Fix | The kind is known | Header `kind` is `decision`, `tool-choice` or `architecture` |
| D03 | Fix | At least two real options in a tradeoff table | First table under Options: ≥2 rows labeled `A.`, `B.`…, unique letters, ≥2 criteria columns, no blank cell |
| D04 | Fix | The decision chooses exactly one option from the table | Exactly one `Chosen: <letter>` under Decision, and the letter is a row in the table |
| D05 | Fix | The door type is stated | `Door: one-way` or `Door: two-way` under Door and cost to reverse; a line that names both has not chosen |
| D06 | Fix | The cost to reverse has a size | `Cost to reverse:` line with a number (digits, or a word from one to twelve, `a`, `an`, `half a`) and a unit (minutes, hours, days, weeks, months, sprints), or a dollar amount, or a `confirm —` placeholder |
| D07 | Fix | It serves real requirements | ≥1 `REQ-nn` under Requirements served, each present in the Requirements table of the PRD named by header `prd:`; that file is a `doc_type: prd` with `status: approved` (G2 passed); or a `Lifecycle:` line for a process-level decision, which cites no `REQ` id and so does not need an approved PRD The PRD is read through `_shared/prd.py`: a PRD it refuses is a D07 Fix that names its first problem, because its requirements cannot be trusted (2026-11-30, G2 owed item 1) |
| D08 | Check | Consequences cut both ways and say when to revisit | ≥2 bullets, and a `Revisit when:` line |
| D09 | Fix | A tool-choice ADR says why this tool | `kind: tool-choice` needs "## Why this tool" with non-blank rows Job · Needs · Runner-up · Lock-in and exit · Cost |
| D10 | Fix / Check | An architecture ADR carries a complete infra-readiness checklist | `kind: architecture` needs "## Infra readiness" with columns Area · Item · Plan · Status · Evidence · Owner · By, and exactly the 13 items below. `done` → the Evidence cell names evidence (defined below). `planned` → an evidence path inside the repo is named, owner named, `By` is a calendar date. `n/a` → Plan gives the reason as a sentence (defined below). A `By` that fits `YYYY-MM-DD` and is not on the calendar is a Fix. A planned line past its `By` date is a Check |
| D11 | Fix | The status is honest | Status is draft, in-review, approved or superseded. `approved` needs `approved_on`: a calendar date, not later than today (the owner's words are in the session). `superseded` needs `superseded_by: ADR-nnn` that exists in the folder and is not the ADR itself |
| D12 | Fix | The folder is consistent | No two ADR files share an id, where a file's ids are its header `id`, the number in its file name and, with no header, the id in its title line (so a legacy file cannot reuse a number); `README.md` equals what `tools/index_adr.py` would write (never edited by hand; run the index first) |

The 13 readiness items (`release-gate` runs `tools/readiness.py --gate` on them at G5):

| Area | Items |
|---|---|
| CloudOps | `hosting` · `region` · `cost-caps` · `keep-alive` |
| DevOps | `ci` · `tests` · `preview-deploys` · `release-freeze` |
| SecOps | `row-level-security` · `secrets` · `abuse-caps` (including model-call caps) · `threat-model` · `dependency-scan` |

**Evidence** is an existing, non-empty regular file inside the repo that is not the ADR itself. A folder, `.`, a
path outside the repo (absolute, or climbing out with `..`), a URL, a missing file and an empty file are not
evidence. A markdown link and a `#anchor` are fine; the path is what is checked.

**A reason** is a sentence: at least four words, at least two of them not stock words. `n/a`, `None`, `no`, `skip`,
`not applicable`, `not needed for this app` are answers, not reasons. Whether the reason is a fact or a preference
is J8.

**The G5 gate** (`readiness.py --gate`) is met only when both hold. Complete: each of the 13 items has a line in an
architecture ADR in the folder (a deleted line is a missing item; with no architecture ADR all 13 are missing).
Passing: every line is `done` with evidence, or `n/a` with a reason. `planned` never passes. The lines of an ADR
whose status is `superseded` are listed and not counted: the ADR that replaced it carries the checklist. D10 and
the gate use one judgment (`adrlib.judge_line`), so a line cannot pass one and fail the other.

# Judgment criteria: architecture decision record

The rule checks above already cover ids, the option table's shape, the chosen option, door, cost size, requirement
ids, the tool-choice rows and the readiness checklist. These criteria cover what code can't judge. Verdicts and
quoting rules are the same as for the brief and the PRD: a check or fix must quote the ADR word for word and give
paste-ready replacement text. Judge the record, never whether you would have chosen differently: the owner decides.

### J1 · Every option is one someone could defend
Fix when an option exists only to lose: nobody would pick it, or its weaknesses are invented. Check when the strongest
obvious alternative is missing (for a tool choice: the market's default; for an architecture: the no-build option).

### J2 · The criteria are the ones that decide it
Check when a table column traces to no requirement, constraint or non-functional line, or when a constraint the
context names (cost cap, policy, a team's lead time) has no column.

### J3 · The decision follows from the table
Fix when the chosen option loses on the criteria the context calls most important and the Decision does not say why
it wins anyway. The one reason that tips it must be visible in the table.

### J4 · The door type and the cost to reverse are honest
Fix when a decision that locks in stored data, a public address, a contract or other teams' work is called two-way.
Check when the cost to reverse has no basis (whose estimate, what would be redone).

### J5 · The consequences name the downside
Check when every consequence is a benefit. A real decision makes something harder or rules something out, and says
what would reopen it.

### J6 · Numbers have a source or an owner
Check when a price, limit, latency or count appears with no source and no `confirm —` placeholder. Fix when a number
is presented as a vendor's or a policy's figure without a source.

### J7 · A tool is chosen for a job, not a fashion
For `kind: tool-choice` only; otherwise pass and say it does not apply. Check when "Job" names the tool's category
instead of the work it does here, when "Runner-up" has no concrete reason, or when "Lock-in and exit" says "none"
for a tool that holds data or code.

### J8 · Readiness evidence would convince a stranger
For `kind: architecture` only; otherwise pass and say it does not apply. Fix when a `done` line's evidence does not
show the item (row-level security "done" pointing at a design note instead of a test that tries the attack). Check
when a `planned` line's plan could not be verified at G5 (no command, test or config named), or when an `n/a`
reason is a preference rather than a fact.

### J9 · It decides how, not what
Fix when the ADR changes scope or a requirement (adds a capability, drops a story, sets a policy value). That goes
back to `write-prd` and its gate; an ADR only decides how a requirement is met.
