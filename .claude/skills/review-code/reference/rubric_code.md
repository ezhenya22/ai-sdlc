# Judgment criteria: one built story (`review-code`)

The rule pass (`tools/check_code.py`, rules K01–K28 in `review_rules.md`) already decides what code can decide: the
build record's shape, a fresh pack, a reviewer who is not the author, a test named for every criterion and row, the
tests passing in the reports, commits that cite the story, no secret in an added line, each screen in the prototype or
an ADR with its 360 CSS pixel screenshot, and no direct table write. These criteria cover what code can't judge.

## What to read

The story pack (`docs/<app>/packs/ST-nn.pack.md`) in full, the build record (`docs/<app>/build/ST-nn.build.json`), the
whole diff (`git diff <base>..<head>`, both named in the record), the test reports, and the rule record
`docs/<app>/reviews/code/ST-nn.rules.md`. Read the code, not the builder's summary of it. Do not read the builder's
chat or run report.

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the code meets the criterion. Quote the line the pass rests on. If the criterion does not apply (a story
  with no screen, say), it is still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the merge. Quote it, say in one sentence what is wrong and why it matters
  (`finding`), and give the change to make (`suggested`).
- **fix**: the story goes back to build-story. Same three fields as a check.

Every quote is copied word for word and is at least 12 characters and 2 words long. A **J1–J7 pass** quotes the head
side of the diff (an added or unchanged line, without the `+` or space the diff puts in front): a pass on the code
rests on the code. A **J8 pass** may also quote the pack or the build record. A **check** or a **fix** may also quote
the pack or a removed line. Only **J8** may quote the build record. A quote can't span a removed and an
added line. The script rejects a quote it can't find in the sources its verdict allows. A rejected judgment leaves its
criterion unanswered, and an unanswered criterion is never Ready: fix the quote or change the verdict, then merge
again. Judge the code against the pack, never the product idea.

## Criteria

Two fresh reviewers given the same diff must land on the same grade. Where a grade turns on how much is missing,
the calibration lines under a criterion decide; a new disagreement is a checker bug, logged and settled here.

### J1 · Each test proves its criterion's Then
A test named `AC-nn.m …` must assert what that criterion's **Then** says, with the row's values when it names a row:
the status, the message, the record written, the thing that must not happen. A test that only renders a screen, or
asserts something easier than the Then, is named for a criterion it does not prove. Fix when any criterion's test
does not assert its Then; quote the test line.
A Then with several parts needs an assertion for each part. An assertion that compares the code's output with a value
the code under test takes from the same place (an attribute the component copies from its own variable, a stub the
test itself set up) proves nothing about that part: grade it as not asserted, so Fix. (Calibration, 2026-11-30: two
fresh reviewers graded ST-11's self-compared QR assertion Check and Fix.)

### J2 · The words on screen are the pack's words
Every message, label and status the story shows matches the pack word for word (the criterion, or the row's
"Message when the rule is broken"). A paraphrase is a defect: UAT steps and the next story look for the exact words.
Fix for a changed message; Check for a label the pack does not fix.
J2 also owns the match with the prototype screen each record entry names: an action or element that prototype screen
shows for this story and the built screen lacks, with no ADR, is a Check (a Fix when a criterion's Then needs it). An
element the prototype screen shows for another story is not a defect when `not_done` names it. (Calibration,
2026-11-30: a refused screen without the prototype's way back was graded Check by one reviewer and not judged by the
other.)

### J3 · Every refusal is decided on the server
Each "no" the story touches (a seat that may not act, a status that does not allow the action, a value that breaks a
rule, a limit) is refused by the database function, not only hidden on screen, and the server returns the pack's
message and no data. A check that lives only in the app is a Fix: anyone with the link reaches the server.
One exception, decided per row: a "no" cell whose action only opens a screen, where every value that screen shows is
one the seat already reads through row-level security, writes nothing and returns nothing new from the server. Then
the screen's refusal is the rule: pass, quote the refusal, and say in `finding` that the row is a screen rule; K23's
Check stays until a test proves the screen refuses it. Any other "no" checked only in the app is a Fix. (Calibration,
2026-11-30: PM-20, the invite screen, which shows the room link every seated guest already holds, was graded pass by
one reviewer and Check by the other.)

### J4 · Writes are atomic and safe to repeat
Each write is one database function that checks the seat, the status and the version the screen saw in one
transaction, locks the row it decides on, and writes once per request key (ADR-009). A race the pack names (first
decision stands, stale screen refused) is settled in the function, not by timing. Fix when two requests could both
pass, or a retry could write twice.

### J5 · Errors and edge paths are handled
The code handles what the pack's rules and limits imply: empty and too-long input, a value at the edge of a limit, a
missing row, a dropped connection, a failed call. Nothing fails silently (an empty `catch`, an ignored error). Check
for a missing edge the pack does not name; Fix for one it does.

### J6 · Nothing beyond the pack
The diff builds this story and only this story: no screen, field, rule, message or table the pack does not ask for,
no criterion of a story that waits, no "while I was there" refactor of another story's code. Scope added after G4 is
a change request, not a commit. Check for a small extra; Fix for a behavior a person would notice.

### J7 · A reviewer can read it
Names say what things are, one function does one job, no dead code or commented-out blocks, no copied block that
should be one function, comments say why rather than what. A reviewer who has never seen the code can follow one
criterion from its test to the line that does it. Check, never Fix, unless the code hides a defect.

### J8 · The record is honest
The build record's `not_done` names what the builder really left undone (a criterion closed by a later story, a case
only CI can run, a screen not matched), and the record claims nothing the diff does not show (functions, screens,
tests). An empty or boilerplate `not_done` on a story with open edges is a Fix: the next person assumes coverage that
is not there.
