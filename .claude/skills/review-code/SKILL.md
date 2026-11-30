---
name: review-code
description: Checks one built story before it is merged and grades every finding Fix, Check or Note. Runs in a fresh context, never the session that wrote the code. Rule pass in code (K01–K28), read from git snapshots the same way build-story's self-check reads them - the build record's shape, a computed base, a fresh story pack, a reviewer who is not the author, approved inputs left unchanged, a test named for every acceptance criterion and row, those tests passing in the test reports, commits that cite the story, no secret in an added line, each screen in the prototype or an ADR with its 360 CSS pixel screenshot, no direct table write. Then eight judgment criteria (J1–J8) a fresh reviewer answers with quotes the script finds in the diff or the pack. Writes docs/<app>/reviews/code/ST-nn.review.md and .json with a computed status. Use when asked to review a story, review code, check a build, or before merging a story in Stage 5. Never edits the code; the fix goes back to build-story.
---

# review-code — the checker for each built story

**Why it exists.** A generator never grades its own work. The session that built a story believes its tests, its
names and its summary, so a different session decides whether the story is ready to merge. Whatever a script can
decide, the script decides: are there tests named for every criterion, did they pass in a report, does a commit cite
the story, is there a key in the diff. The model judges only what code can't (does this test really prove its
criterion?) and proves each judgment with a quote the script finds.

## Commands

```bash
C=.claude/skills/review-code/tools/check_code.py
python3 -I $C ST-04 --app travel --reviewer-session <id>                       # rule pass → reviews/code/ST-04.rules.*
python3 -I $C ST-04 --app travel --reviewer-session <id> --stub > /tmp/j.json  # the 8 criteria to answer
python3 -I $C ST-04 --app travel --reviewer-session <id> --judgments /tmp/j.json   # → reviews/code/ST-04.review.*
python3 -I .claude/skills/review-code/tools/test_check_code.py                 # self-test on fixtures
```

Options: `--main BRANCH` (default `main`) and `--base REF`: the base is `git merge-base <main> <head>` (or `--base`),
computed by build-story's `compute_base()`, never read from the record (K27) · `--reports FILE …` (vitest JSON,
playwright JSON or JUnit XML, read from disk as given; the run also reads, at head, the record's `reports` and
whichever of `docs/<app>/build/ST-nn/vitest.json`, `playwright.json`, `junit.xml`, `docs/<app>/build/ST-nn.vitest.json`
and `ST-nn.playwright.json` are committed) · `--tests PATH …` (in the head tree; default `app/`, `supabase/`, `tests/`
and the record's test files) · `--prd PATH` (in the head tree) · `--repo DIR` · `--json` · `--today`.
`<id>` is the reviewing session's own id (the Claude Code session id). It must look like a session id and differ
from the record's `author.session`, ignoring case. **Both ids are self-declared**: the check stops an honest mistake
(reviewing in the builder's session), not someone who passes a made-up id. Run the review from a fresh session.

**What is read from where: git, never the working tree.** The build record at `HEAD` (build-story commits it after
the code: "ST-nn: build record"). The code, the tests, the PRD, the pack, the reports and the screenshots from a
snapshot of the record's `head` (build-story's `snapshot()`). The slice, the prototype and the ADRs from a snapshot of
the base: what the gates approved. The diff and every commit's added lines with `git diff` / `git log -p` as text,
with no rename detection. **Check out the story branch as build-story left it**: `HEAD` is `head`, or only this
story's hand-over files `docs/<app>/build/ST-nn…` follow it, and nothing else in the tree differs, including git-ignored
tests or code under `app/` and `supabase/` (K20). The tree check matters because tests run from it must be the commit's.

## Inputs

| Input | Written by | What the reviewer uses it for |
|---|---|---|
| `docs/<app>/build/ST-nn.build.json` at HEAD | build-story (schema `build-story/1`) | head commit (the base is computed and must match), tests, functions, migrations, screens, author session, `not_done`, `deferred`, status |
| `docs/<app>/packs/ST-nn.pack.json` / `.md` | `_shared/story_pack.py` | the story, its criteria with full table rows, limits, non-functional requirements: what the code must do |
| `git diff base..head`, `git log -p base..head` (and `head..HEAD`) | git | the code under review; the commits for the trace; every added line for secrets |
| `docs/<app>/03-mvp-slice.md` at base | slice-mvp, approved at G4 | the build order, and which criteria close with a later story (build-story's `deferrals_in_slice()`, one sentence each) |
| test reports | the test runners, in CI or locally | the evidence that each criterion's tests passed (`_shared/test_report.py`) |
| `docs/<app>/01-prd.md` | write-prd, approved at G2 | the source the pack must still match |
| `docs/<app>/prototype/`, `docs/<app>/adr/` at base | build-prototype, log-decision | each screen's match or the approved ADR that covers the difference |

## What it produces

| File | Contents |
|---|---|
| `docs/<app>/reviews/code/ST-nn.rules.md` / `.json` | Rule pass only. Status `Rules pass` or `Needs work`, never `Ready`. Never touches the judged review |
| `docs/<app>/reviews/code/ST-nn.review.md` / `.json` | Judged run only (`--judgments`). Untracked on the story branch; committed on `main` after the merge (step 6), where the next story's B08 and release-gate read it. Schema `review-code/1`: `story`, `status` (Ready / Needs work, computed), `counts` {fix, check, note}, `findings` [id, rule, grade, where, message, quote, suggested], `judgments` {answered, total, rejected, missing}, `reviewer` {session}, `author` {session}, `base`, `head`, `reports`, `trace`, `since_last_run` {new, resolved}, and every pass with the passage it rests on |

release-gate reads `status` and `counts.fix` from `ST-nn.review.json` for every story in the slice; build-story's B08
reads the same file from git at a dependent story's base. Both need it committed on `main` (step 6).

## What "Ready" means

`Ready` is computed, never stated, and only a judged run can print it. All of these hold:

1. **The rule pass has 0 Fix**: K01–K28 (`reference/review_rules.md`).
2. **All eight criteria of `reference/rubric_code.md` have an accepted judgment**: 0 missing, 0 rejected.
3. **Every quote is found**, word for word (case and line breaks aside), at least **12 characters and 2 words**:
   a J1–J7 pass in the head side of the diff (added and unchanged lines), because a pass on the code rests on the
   code; a J8 pass also in the pack or the build record; a check or a fix also in the pack or the removed lines. No
   quote may come from a diff marker line or span two files. A check or a fix also needs `finding` and `suggested`.

`Ready` is not "merged". A person merges.

## The flow — do not reorder, do not skip

1. **Start a fresh session.** Never the one that built the story. Its id is the `--reviewer-session`.
2. **Rule pass.** Run `check_code.py ST-nn --app <app> --reviewer-session <id>`. Exit 2 means an input can't be read
   (no build record, a base or head that is not a commit, an unreadable report or PRD): stop and say which. Read
   `ST-nn.rules.md`. A Fix here goes straight back to build-story; judging code that fails its own tests wastes the
   review.
3. **Judge.** Read the pack in full, the whole diff, the reports, the record. Run `--stub`, answer all eight criteria
   with a verdict and a quote, and for check and fix also `finding` (one sentence: what is wrong, why it matters) and
   `suggested` (the change to make). The brief to use when the judging is handed to a subagent is
   `assets/reviewer_brief.md`.
4. **Merge.** Write the answers to a temp file with a script (never by hand-editing a review file) and run
   `--judgments <file>`. **A rejected judgment is re-asked, never dropped**: fix the quote or the verdict, merge again
   until rejected is 0 and all eight are answered.
5. **Report.** To the person who merges, in this order: the status, the Fix count, the top three findings in one
   line each, the trace line, the path to `ST-nn.review.md`. **Write no run report now:** a file written on the
   story branch breaks the clean tree that K20 requires, so a second review round on the same branch would read a
   Fix.
6. **After the final verdict**, on `main`: once the review reads Ready and the person merged the story, make two
   commits on `main`, in this order.
   1. **The review record**, alone: `ST-nn: review-code record`, with `docs/<app>/reviews/code/ST-nn.review.json` and
      `ST-nn.review.md`. They were written untracked on the story branch (K20 lets `reviews/code/` differ) and stay in
      the tree when `main` is checked out. The `.rules.*` files are not committed. Uncommitted, the record does not
      exist for the next story: build-story's B08 reads it from git at that story's base (a dependency without it is
      a Fix), and release-gate reads it at G5.
   2. **The run report**: close with `_shared/run_report.py` and `"story": "ST-nn"` in its spec, so the report is
      `docs/<app>/run-reports/<date>-ST-nn-review-code.md` (one per story, never overwritten by the next story
      reviewed the same day). Commit the run report's two files on `main` at once, alone: `ST-nn: review-code run
      report` (the report and `metrics/run_metrics.json`).

   A Needs-work round writes no run report and commits no review record: the story goes back to build-story, and the
   report after the final verdict counts the minutes and tokens of every round. If the owner drops the story
   instead of merging it, write and commit the report on `main` the same way when the owner says so.

## What it enforces

| Rule | How |
|---|---|
| A generator never grades its own work | K04: the reviewer session is given, has a session id's shape, and differs from `author.session` (self-declared ids: an honest-mistake guard) |
| Tests are written from the criteria | K05: a test name starts with every criterion and every cited row (`AC-01.2 RF-05 …`), through `_shared/ac_tests.py`, the same reader as the trace |
| "The tests pass" is evidence, not a claim | K06–K08, K22: every report found is read (a short list in the record can't hide one); a criterion passes only when a result passed and none failed; skipped proves nothing; any other failure in the run is a Fix; a result whose test is not at head is a Check |
| A criterion moves to a later story only as the slice says | K07 Check, K25: a deferral one sentence of the slice at base names ("closes with ST-nn", a later story in the build order, not the story itself) is a Check; any other is a Fix; when the slice says a criterion closes with this story, it must pass here (K07 Fix) |
| The review reads the code under review | K18–K20, K27, K28: the diff is read as text, no renames, whatever `.gitattributes` says; the range leaves the lifecycle documents, prototype, wireframes, ADRs, gates, document reviews and program plan alone, and what build-story's B12 guards (CLAUDE.md, `.claude/`, `sdlc/`, `.github/`, `.gitattributes`); the base is computed; everything is read from git snapshots; no symlink into hand-over files or out of the repo |
| The trace reads N of N | K09: requirement → story → criterion → test → a commit between base and head that cites the story |
| The code was built from the approved text | K03: the pack is fresh against the PRD, and the record's `prd_sha256` is the PRD's |
| One database function per write (ADR-009) | K13 through `_shared/db_rules.py` (the patterns build-story uses): no direct table write in app code, no write grant, default privilege, role membership or write policy for a guest role; K21: each new table revokes insert, update and delete from anon and authenticated (Fix) and enables row level security (Check); K23: each cited "Who may do what" row has a security test |
| The screen matches the prototype | K11, K12, K24: the prototype page at base has the screen's id, or an approved ADR at base names it; the screenshot committed at head is a PNG whose header says 360, 720 or 1080 pixels wide (the header only: the image is not decoded, so a person still looks at it); the review record shows it beside the prototype screen |
| No secret ships | K10: `_shared/secret_scan.py` on the lines every commit of the range adds, in topological order (a key added and removed is still leaked); K26: no merge commit, whose lines that scan would not see; the value is never printed |
| Every run says what it did NOT do | K14: the record's `not_done` is not empty; J8 judges whether it is honest |
| A self-check can't erase a review | A rule run writes `.rules.*`; only a judged run writes `.review.*` |
| A finding must be real | Every judgment quote is found in its allowed source, or it is rejected; a removed line never backs a pass |

## Honesty rules

- **Review the code against the pack, never the pack against your taste.** A criterion you disagree with goes to the
  product owner as a question, not into a Fix.
- Never soften a Fix to a Check to get a story merged. Never raise a Check to a Fix to look thorough.
- Never edit the code, the tests, the record or the reports. The fix goes back to build-story; a new build record and
  a new review follow.
- Never pass a criterion because its test is named for it. J1 asks whether the test asserts the Then.
- If a criterion doesn't apply (no screen, no write), say `pass`, quote the line that shows why, and say so in `finding`.
- Say what you did not read (a file too long, a report that was missing) in the run report's "What I did NOT do".

## Anti-patterns

- ⛔ Reviewing in the builder's session, or passing its id as the reviewer. The script refuses the same id; it can't
  catch a made-up one, so this rule is yours to keep.
- ⛔ "Tests pass" on the builder's word. No report, no pass.
- ⛔ Summarizing findings in chat instead of merging them. Chat is not the record.
- ⛔ Quoting the builder's summary instead of the code. Quotes come from the diff or the pack; only J8 quotes the record.
- ⛔ Fixing the code yourself "because it's quicker". Then nobody independent has checked the fix.
- ⛔ Declaring Ready before the merge reports 0 rejected and 8 of 8 answered.

## Files

`tools/check_code.py` (rules K01–K28, the merge, the record) · `tools/test_check_code.py` (self-test: builds a git
repo from the examples and runs every rule) · `reference/review_rules.md` (each rule, its grade, why, and what the
script can't see) · `reference/rubric_code.md` (J1–J8) · `assets/reviewer_brief.md` (the brief for a fresh reviewer) ·
`examples/perfect/` (base + head of an invented room-booking story, its judgments), `examples/broken/` (a head that
breaks every rule), `examples/expected.json`. Shared: `_shared/story_pack.py`, `ac_tests.py`, `test_report.py`,
`secret_scan.py`, `prd.py`, `run_report.py`.
