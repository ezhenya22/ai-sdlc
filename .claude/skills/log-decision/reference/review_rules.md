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

| Id | Grade | Rule | How it is computed |
|---|---|---|---|
| D00 | Note | An ADR written before the template is listed, not checked | Folder mode only: a file with no front-matter header. In file mode it is refused (exit 2) |
| D01 | Fix | Id, title and file name agree | Header `id` matches `ADR-nnn`; file name matches `ADR-nnn-<lowercase-slug>.md` with the same number; header `title` present |
| D02 | Fix | The kind is known | Header `kind` is `decision`, `tool-choice` or `architecture` |
| D03 | Fix | At least two real options in a tradeoff table | First table under Options: ≥2 rows labeled `A.`, `B.`…, unique letters, ≥2 criteria columns, no blank cell |
| D04 | Fix | The decision chooses exactly one option from the table | Exactly one `Chosen: <letter>` under Decision, and the letter is a row in the table |
| D05 | Fix | The door type is stated | `Door: one-way` or `Door: two-way` under Door and cost to reverse |
| D06 | Fix | The cost to reverse has a size | `Cost to reverse:` line with a number and a unit (hours, days, weeks, months, sprints, dollars) or a `confirm —` placeholder |
| D07 | Fix | It serves real requirements | ≥1 `REQ-nn` under Requirements served, each present in the Requirements table of the PRD named by header `prd:`; or a `Lifecycle:` line for a process-level decision |
| D08 | Check | Consequences cut both ways and say when to revisit | ≥2 bullets, and a `Revisit when:` line |
| D09 | Fix | A tool-choice ADR says why this tool | `kind: tool-choice` needs "## Why this tool" with non-blank rows Job · Needs · Runner-up · Lock-in and exit · Cost |
| D10 | Fix / Check | An architecture ADR carries a complete infra-readiness checklist | `kind: architecture` needs "## Infra readiness" with columns Area · Item · Plan · Status · Evidence · Owner · By, and exactly the 13 items below. `done` → the evidence path exists in the repo. `planned` → evidence path named, owner named, `By` is a date. `n/a` → Plan gives the reason. A planned line past its `By` date is a Check |
| D11 | Fix | The status is honest | Status is draft, in-review, approved or superseded. `approved` needs `approved_on: YYYY-MM-DD` (the owner's words are in the session). `superseded` needs `superseded_by: ADR-nnn` that exists in the folder |
| D12 | Fix | The folder is consistent | No two ADR files share an id; `README.md` equals what `tools/index_adr.py` would write (never edited by hand) |

The 13 readiness items (`release-gate` runs `tools/readiness.py --gate` on them at G5):

| Area | Items |
|---|---|
| CloudOps | `hosting` · `region` · `cost-caps` · `keep-alive` |
| DevOps | `ci` · `tests` · `preview-deploys` · `release-freeze` |
| SecOps | `row-level-security` · `secrets` · `abuse-caps` (including model-call caps) · `threat-model` · `dependency-scan` |

A line passes the G5 gate when it is `done` with evidence that exists, or `n/a` with a reason. `planned` never passes.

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
