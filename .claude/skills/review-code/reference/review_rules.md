# review-code rules: what the script decides

`tools/check_code.py` runs every rule below on every run. A rule never needs the model. Grades: **Fix** blocks the
merge; **Check** is worth a look before it; **Note** is for the record. A rule id with two grades has one row per grade.

| Id | Grade | What fails it | Why |
|---|---|---|---|
| K01 | Fix | The build record (read at HEAD) is not in build-story's shape: a test file it lists sits under `docs/<app>/build/`; `schema` is not `build-story/1`, `story` is another story, a required field is missing or of the wrong type (`prd_sha256`, `base`, `head`, `commits`, `tests`, `functions`, `migrations`, `screens`, `author`, `not_done`, `status`; `reports` and `deferred` are lists when present), a screen has no `screen` | The record is the hand-over; a reviewer who fills its gaps from chat is reviewing the builder's word |
| K02 | Fix | `status` is not `ready for review` | The builder hands over; the reviewer never pulls a story that is still being built |
| K03 | Fix | The pack at `docs/<app>/packs/ST-nn.pack.json` is missing, stale against the PRD (`story_pack.check_pack`) or another story's; the record names another pack path; the record's `prd_sha256` is not the PRD's | Code built from an old or a wrong pack can pass its own tests and still miss the criteria the gate approved |
| K04 | Fix | No reviewer session given; the reviewer id is not a session id (at least 8 letters, digits, `-` or `_`); no author session in the record; the two are the same after trimming and ignoring case | A generator never grades its own work. Both ids are self-declared: this stops an honest mistake, not a deliberate lie |
| K05 | Fix | A criterion of the story, or a row it cites, has no test whose name starts with it; a test of this story names an id the PRD does not have; a `.only` is left in a test file the range changes. Except a criterion the slice at base defers and the record lists under `deferred`: its test written now and skipped counts as existing (K07 Check, K16 Note), as build-story accepts (calibration 2026-11-30, ST-04's AC-04.3) | The trace counts names (sdlc/ids.md); a missing name is a missing proof |
| K06 | Fix | No test report was found, or the reports hold no result | "The tests pass" from the builder is not evidence; a report is |
| K06 | Check | A "passed" result of this story's criteria (or of one the slice says closes with it) belongs only to a source test marked expected to fail (`test.fails`, `it.failing`, `test.fail()`); it is dropped before K07 counts. Another story's such result is left to its own review | Vitest reports such a test as passed when its body fails, so the pass proves nothing about the criterion |
| K07 | Fix | A criterion or a cited row of the story is `failed`, `skipped only` or `no result` in the reports; or a criterion the slice at base says "closes with" this story does not pass | A skipped test proves nothing; a criterion passes only when a result passed and none failed |
| K07 | Check | The same, for a criterion the record defers and the approved slice names as "closes with ST-nn" (its test must still exist, K05) | The slice moved that proof to a later story on purpose; the closing story's review requires it |
| K08 | Fix | Any other test in the same reports failed | The story may have broken something that worked |
| K09 | Fix | No commit between base and head cites the story, or the story names no requirement the PRD has | The trace runs requirement → story → criterion → test → commit; a gap stops it |
| K09 | Check | A commit in the range cites no story or another story; the record lists a commit that is not in the range | One story per review; the record matches git |
| K10 | Fix | A line added by any commit of the range holds a secret pattern (`_shared/secret_scan.py`; the Supabase anon key is not one), even when a later commit removes it | A key in git history is leaked, even after the next commit removes it |
| K11 | Fix | A screen in the record is not in the prototype (the page is outside `docs/<app>/prototype/`, changes in the range, is missing, or has no element with that id) and no ADR covers it (an ADR covers a screen only when it exists, is accepted or approved, names the screen id, and is not added or changed in the range) | The definition of done: the screen matches the approved prototype, or an approved decision records the difference |
| K12 | Fix | A screen has no screenshot committed at head; the file is empty; its PNG header does not say 360, 720 or 1080 pixels wide (the header only: the image is not decoded) | The review record shows the built screen at 360 CSS pixels (device pixel ratio 1, 2 or 3) beside the prototype screen |
| K13 | Fix | On the lines the range adds, through `_shared/db_rules.py` (the same patterns build-story's self-check uses): app code (not a test) writes a table directly (`direct_writes`: `.from(…)`, `.from<T>(…)`, `'t' as const`, `?.`, `['insert']`, comments between the calls); a SQL file lets anon, authenticated or public write (`write_grants`: GRANT INSERT, UPDATE, DELETE, TRUNCATE or ALL on a table or all tables in a schema, ALTER DEFAULT PRIVILEGES … GRANT, or a role granted to a guest role); a policy lets a guest role write (`write_policies`: FOR defaults to ALL, TO to public). Commented-out SQL, nested comments included, is not a finding | ADR-009: writes go only through one database function per action; tables accept no direct writes |
| K13 | Check | A `.insert/update/upsert/delete(` call in a file that also calls `.from(`, not part of a direct write (`loose_write_calls`: a query builder kept in a variable, or a Map's `.delete(`) | It may be a table write the direct pattern can't see; a person tells which |
| K14 | Fix | The record's `not_done` is empty | Every run says what it did NOT do |
| K15 | Check | The diff creates a database function or adds a migration the record does not list, or the record lists one the diff does not create | The record is what the next story and the gate read |
| K16 | Check | A test of this story is skipped, runs under a condition, has a name built at run time, has its criterion id not at the start, names a row its criterion does not cite, or can't be read | Each makes the trace count something that may not run |
| K16 | Note | One test of this story proves several rows | A failure will not say which row broke |
| K17 | Fix | The range changes no file outside `docs/<app>/build/` and `docs/<app>/packs/` | Nothing to review |
| K18 | Fix | A code or SQL file shows only as "Binary files differ", or the range changes `.gitattributes` | The diff is read with `--text --no-textconv --no-ext-diff` and fixed prefixes; an attribute must not be able to hide lines from the checks |
| K19 | Fix | The range adds, changes, deletes or moves (renames are read as delete + add) a numbered lifecycle document `docs/<app>/0n-*` (PRD and its JSON, wireframes, slice, rollout …), anything under `docs/<app>/prototype/`, `docs/<app>/wireframes/`, `docs/<app>/adr/`, `docs/<app>/gates/` or `docs/<app>/reviews/` (except `reviews/code/`), or anything build-story's B12 guards outside `docs/<app>/` (its `GUARDED_PREFIXES` `.claude/`, `.github/`, `sdlc/`, `program/` and `GUARDED_NAMES` `CLAUDE.md`, `.gitattributes` in any folder, read from `check_story.py`); paths compared without letter case | A story builds against approved inputs and is judged by rules it must not rewrite; changing them belongs to their own maker skill and gate, or a change request. The checker guards what the maker's B12 guards |
| K20 | Fix | The checked-out commit is not the record's head, and what follows head is not only this story's hand-over files (`docs/<app>/build/ST-nn…`); or a file outside them and `docs/<app>/reviews/code/` is changed or untracked, or is a git-ignored test or code file under `app/` or `supabase/` | The review reads git snapshots, never the tree; a tree that differs means tests run here are not the commit's tests |
| K21 | Check | The diff creates a table and no `alter table … enable row level security` for it | Every read goes through row-level security (ADR-009) |
| K21 | Fix | The diff creates a table and does not revoke insert, update and delete on it from both anon and authenticated (`tables_without_revoke`; a revoke on all tables in the schema or in default privileges counts) | Supabase grants ALL on new tables in public to both guest roles by default; the same rule as build-story B05 |
| K22 | Check | A report has a result for one of this story's criteria whose test name is not among the tests at head | The report may come from another run or another commit |
| K23 | Check | The story's criteria cite a "Who may do what" row (`PM-nn`) and no test under `app/tests/security/` names it | The definition of done: the row-level-security test refuses each "no" cell the story touches |
| K24 | Check | The diff adds or changes screen code under `app/src/` and the record lists no screen | Nothing would be compared with the prototype |
| K25 | Fix | The record defers a criterion (`deferred`) that is not this story's, lacks `ac` or `closes_with`, closes with the story itself, is not named in one sentence of the slice at base ("AC-nn.m … closes with ST-nn", build-story's `deferrals_in_slice`), or closes with a story that does not come later in the slice's build order | Only the approved slice moves a criterion's proof to a later story |
| K26 | Fix | The range holds a merge commit (`git rev-list --merges base..head`) | The secret scan reads each commit's own added lines, and a merge shows none; build-story refuses merges too (B07). Commits are read in topological order |
| K27 | Fix | The record's `base` is not the story's branch point: `git merge-base <main> <head>` (or `--base`), computed by build-story's `compute_base()` | Commits between a later "base" and the real branch point would never be reviewed |
| K28 | Fix | A symbolic link the range adds or changes points under `docs/<app>/build/` or outside the repository | What a link points at is not reviewed code; a test or a module could live in an untracked hand-over file |
| R03 | Note | Three or more passes rest on one and the same quote | The person merging may ask how they were judged |

## Ready, and what it never means

`Ready` is computed only by a judged run (`--judgments`) and only when: the rule pass has 0 Fix, all eight criteria of
`rubric_code.md` have an accepted judgment, and no judgment was rejected. A rule-only run prints `Rules pass` at best
and writes `ST-nn.rules.*`, so a builder's self-check can never overwrite a judged review. `Ready` is not "merged":
the merge is a person's act.

## Where a quote may come from

| Verdict | Head side of the diff (added and unchanged lines) | The pack | Removed lines | The build record |
|---|---|---|---|---|
| J1–J7 pass | yes | no: a pass on the code rests on the code | no | no |
| J8 pass | yes | yes | no | yes |
| check, fix | yes | yes | yes | J8 only |

Each hunk of the head side is its own text: its added and unchanged lines in the order of their line numbers in the
head file, with no diff marker lines, so a quote reads lines that really follow each other and never joins two hunks.
The removed lines of a file are one text. The head side and the removed lines are separate texts, so a quote can't
span a removed and an added line, or two files. Files under `docs/<app>/build/` and
`docs/<app>/packs/` are not part of the diff text; they are quoted as the record and the pack.

## What the script cannot see

- Whether a test asserts its criterion's Then (it reads names, not assertions): J1.
- Whether the server refuses, or only the screen hides (it sees the diff, not the database): J3, and the
  row-level-security test the definition of done asks for (K23 checks the test exists and names the row, not what it
  does).
- Whether the screenshot shows the right screen: a person compares it with the prototype screen in the review record.
- Where the reports came from. The script reads the reports committed at head (and any given with `--reports`); it can't prove CI produced them from the head
  commit. K22 cross-checks their names against the tests at head, which catches a report from a different test set,
  not a doctored one.
- Who the sessions are. Both ids are self-declared.
- A direct write written another way (a raw `fetch` to the REST endpoint, a table name in a variable is only a K13
  Check): J4 and the security tests. The patterns are not a parser, and they read only the lines the range adds, so a
  write call split across an unchanged line can be missed.
- A secret in a form no pattern knows.
- An absolute path or a `..` path in the record's `reports` or a screen's `screenshot`. review-code reads such a path
  inside the head snapshot and does not refuse it; build-story's `write_record.py` refuses it when the record is
  written, which is why the record is never edited by hand (K01 asks for a rerun of the close step).
- Whether a policy moved to `authenticated` is really a write. `alter policy … to authenticated` is a K13 Fix even
  when the policy is a SELECT policy, because the statement does not repeat the command. With anonymous sign-in
  every visitor is `authenticated`, so this can be a false Fix: the reviewer reads the policy's `create policy` and
  confirms by hand.
