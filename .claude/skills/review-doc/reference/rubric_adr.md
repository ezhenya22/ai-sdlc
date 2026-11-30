# Judgment criteria: architecture decision record (`doc_type: adr`)

The criteria are log-decision's (`log-decision/reference/review_rules.md`: same ids, same words). This copy is the one
the fresh-context reviewer loads and the one `check_doc.py` reads. The rule pass (`log-decision/tools/check_adr.py`,
rules D00–D12 and the common C01–C05) already covers ids, the option table's shape, the chosen option, the door, the
size of the cost to reverse, the requirement ids, the tool-choice rows and the readiness checklist. These criteria
cover what code can't judge.

## What to read

Each ADR under review in full, then the PRD its header names (`prd:`) for the requirements it serves, and, for an
architecture ADR, every file its readiness lines point at. Read the ADR before you run the stub: you judge the record,
not the summary of it.

## How to answer

One judgment per criterion **for each ADR**: on a folder the stub lists every criterion once per ADR, and each
judgment names its ADR in `unit` (`"unit": "ADR-001"`). Every judgment has a verdict and a quote:

- **pass**: the ADR meets the criterion. Quote the passage the pass rests on. If the criterion does not apply, it is
  still a pass: quote the line that shows why (for J7 on an ADR that is not a tool choice: its header line, such as
  `kind: decision`), and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from that ADR, and is at least 12 characters and 2 words long. The script rejects
a quote it can't find there. A rejected judgment leaves its criterion unanswered, and an unanswered criterion is never
Ready: fix the quote or change the verdict, then merge again. Judge the record, never whether you would have chosen
differently: the owner decides.

## Criteria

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
