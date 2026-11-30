---
name: build-story
description: Stage 5 of the AI-SDLC, the only maker that writes app code. Builds ONE story at a time, in the MVP slice's build order, from its story pack (_shared/story_pack.py) - never from the PRD directly. Writes failing tests named by AC id (and table row id) first and commits them, then the code - every write is one database function (ADR-009), reads go through row-level security - runs the tests and saves the reports, takes a 360 CSS pixel screenshot of each new screen beside its prototype screen, self-checks with tools/check_story.py (rules B01-B14, read from git, never the working tree) until 0 Fix, and writes docs/APP/build/ST-nn.build.json + .md through tools/write_record.py with status "ready for review". Use when asked to build, implement or code a story, or to start the next story. Never reviews its own work and never marks a story done - review-code (fresh context) and the owner decide.
---

# build-story — one story, tests first, one database function per write

**Why it exists.** Code written by an agent is fast and confident, and nothing about it proves it does what the
criterion says. This skill makes the builder prove it in the only currency a checker can count: a test named for each
criterion and each table row it cites, written before the code, passing in a saved report, with every commit citing
the story. It builds one story at a time in the agreed order, so a slip shows up after the first story, not the last.
It never grades itself: its self-check says "Rules pass" at best, and `review-code` decides in a fresh context.

## Commands

```bash
PRD=docs/<app>/01-prd.md
python3 .claude/skills/_shared/story_pack.py $PRD ST-nn                 # the pack: everything the PRD says about the story
python3 .claude/skills/_shared/story_pack.py $PRD ST-nn --check         # exit 1 when the pack is missing or stale
python3 .claude/skills/_shared/ac_tests.py --prd $PRD --stories ST-nn --tests app supabase   # tests named N of N?
python3 .claude/skills/build-story/tools/check_story.py $PRD ST-nn     # the self-check, B01–B14 (base = merge-base with main, always)
python3 .claude/skills/build-story/tools/write_record.py spec.json      # the record (computes base, head, commits, tests, migrations; refuses a bad one)
python3 -I .claude/skills/build-story/tools/test_build_story.py         # self-test on the fixtures
```

## Inputs

- `docs/<app>/03-mvp-slice.md` approved at G4: the **Build order** table says which story is next and what it
  depends on. A story outside the build order is built only through a change request.
- The story pack `docs/<app>/packs/ST-nn.pack.json` / `.md`, fresh (`--check` exits 0). It holds the story, its
  criteria with the full cells of every table row they cite, limits, measures, open questions, the wireframe and the
  ADRs that cite it, and the exact test names the trace will look for. **The builder reads the pack, not the PRD.**
- The prototype screen each new screen must match (`docs/<app>/prototype/`), and the ADRs (ADR-009 above all).
- For every dependency in the build order: its review-code record `docs/<app>/reviews/code/ST-nn.review.json`
  reading `"status": "Ready"`. **If one is missing or not Ready, stop**: the order is never skipped.

## What it produces

| File | What |
|---|---|
| tests under `app/` and `supabase/` | One per criterion, one per cited row, named `AC-nn.m …` / `AC-nn.m RF-05 …` (`sdlc/ids.md`) |
| code under `app/`, migrations under `supabase/migrations/` | Reads through row-level security; every write is one database function |
| `docs/<app>/build/ST-nn/vitest.json`, `playwright.json` | The saved test reports: the evidence the tests pass |
| `docs/<app>/build/ST-nn/<screen>-360.png` | A screenshot of each new screen at 360 CSS pixels |
| `docs/<app>/build/ST-nn.build.json` + `.build.md` | The build record, schema `build-story/1`, written by `write_record.py`; status `ready for review` |
| commits on the story branch `story/ST-nn` | A straight line from `main` (no merge commit); every subject cites `ST-nn`; the tests land in their own commit before the code |

**What git must hold.** The checks read the commit, never the working tree: a file that is not committed does not
exist for them. Code, tests, migrations, the pack, the reports and the screenshots are committed at the record's
`head`. After `head` only this story's hand-over files under `docs/<app>/build/ST-nn…` may follow (the record's own
commit); everywhere else the tree is clean. review-code checks the same (its K20) before it reviews.

**The build record** (`build-story/1`): `story`, `app`, `prd_sha256` (from the pack), `pack`, `base` (the commit the
story branched from), `head`, `commits` [{`sha`, `subject`}], `tests`, `functions` (database functions added or
changed), `migrations`, `screens` [{`screen`, `prototype` (`docs/<app>/prototype/<page>.html#<id>`), `screenshot`,
`adr` (null or `ADR-nnn` when the screen differs from the prototype on purpose; it must exist at the story's base)}],
`reports`, `author` {`agent`: "build-story", `session`}, `measured` {`minutes`, `tokens`}, `not_done` (never
empty), `deferred` [{`ac`, `closes_with`}] (empty unless the slice defers a criterion, below), `status` (only ever
"ready for review"). `base` (always `git merge-base main HEAD`; there is no option to type another), `head`,
`commits`, `tests` and `migrations` (the test files and migrations the story's commits add or change) and
`prd_sha256` are computed by the writer from git and the pack, never typed; a spec that repeats one must give exactly
the computed value, and any other key is refused. A screenshot is a PNG 360, 720 or 1080 pixels
wide (360 CSS pixels at a device pixel ratio of 1, 2 or 3).

**A deferred criterion.** Only when the approved slice says so, in one sentence that names the criterion and the
story it closes with (the travel slice: `AC-04.3 marked "closes with ST-03"`). The story writes the test (it may be
skipped or failing until then) and lists `{"ac": "AC-04.3", "closes_with": "ST-03"}` under `deferred`; the check
grades it a Check (B13) and the trace reads it as open. When ST-03 is checked, its own reports must show AC-04.3
passing (B11). Any other deferral is a Fix: a criterion the builder can't close is a question for the owner.

## The flow — do not reorder, do not skip

1. **Pick the story.** The first story in the slice's build order without a Ready review-code record, whose
   dependencies all have one. Say which story and why in one line.
2. **Fresh pack.** Run `story_pack.py <prd> ST-nn`, then `--check`. Read the `.md` pack in full. From here on the pack
   is the source; open the PRD only to follow a reference the pack names.
3. **A gap is a stop, not a guess.** When the pack leaves a value open (an open question, a `confirm —` cell, a
   message with no words), build the story as written and record the gap in `not_done`; when the gap blocks a test,
   stop and ask the owner, writing it as `confirm — <who>, by <YYYY-MM-DD>`. Never invent a number, a message or a
   rule, and never edit the PRD, the slice or the pack.
4. **Tests first.** Playwright widths are read from each project's `metadata.viewportWidth`: the JSON reporter does
   not write a project's `use` settings, so `app/playwright.config.ts` must set it next to the viewport
   (`{ name: 'phone-360', use: { viewport: { width: 360, height: 740 } }, metadata: { viewportWidth: 360 } }` and a
   laptop project at 1024 or more, the same way; release-gate's G12 reads nothing else). Write one test per name in the pack's `test_names.required`, in the shape the pack gives
   (`AC-02.1 BF-01 …`). Run them and see them fail. Commit them alone: `ST-nn: tests for AC-nn.m to AC-nn.k`.
5. **Code.** Every write is one database function per action that checks the seat, the status and the version the
   screen saw in one transaction (ADR-009); the app calls it with `.rpc(…)`. Tables grant no insert, update or delete
   to `anon` or `authenticated`, and no policy allows one. Reads go through row-level security. Commit in small
   steps, each citing `ST-nn`.
6. **Run and save the evidence.** `npx vitest run --reporter=json --outputFile=docs/<app>/build/ST-nn/vitest.json`;
   Playwright with `--reporter=json` into `docs/<app>/build/ST-nn/playwright.json` (360 CSS pixels and laptop size).
   A report is evidence only when it is the run of the code at `head`: run it after the last code commit.
7. **Screens.** For each new screen, a screenshot at 360 CSS pixels saved as `docs/<app>/build/ST-nn/<name>-360.png`,
   and the prototype screen it matches (`index.html#<id>`). A screen that differs on purpose names an ADR that already
   exists at the story's base; the story never writes the decision that excuses it. Commit the reports and the
   screenshots: `ST-nn: test reports and screenshots`.
8. **Self-check.** `check_story.py <prd> ST-nn` until it reads 0 Fix. Its only Check before the record is B10 ("no
   build record committed yet"), plus B13 for a deferral the slice names. Fix the cause, never the check. A merge
   commit in the branch is a Fix: rebase onto the base instead.
9. **Record.** Print the spec as JSON (story, app, pack, functions, screens, reports, author with this session's id,
   measured minutes and tokens, not_done, deferred) and run `write_record.py`; it computes base, head, commits, tests,
   migrations and the PRD hash and refuses anything that does not validate, including a file the record lists that
   is not committed. Commit the record alone: `ST-nn: build record`. Run `check_story.py` once more: 0 Fix, 0 Check
   (or only B13). Leave the tree clean.
10. **Hand off** to `review-code` **in a fresh context** (a new session or agent that did not write this code), with
    the story id and the record path only. Report to the owner in this order: the story, Rules pass, criteria and rows
    tested N of N, minutes and tokens, what was not done. **Write nothing else now:** the run report writes files
    (`docs/<app>/run-reports/`, `metrics/run_metrics.json`), and a file written or committed on the story branch after
    the record breaks the clean tree that B10 and review-code's K20 require.
11. **After the merge** (review-code read Ready and the owner merged the story into `main`), on `main`: close with
    `_shared/run_report.py` and `"story": "ST-nn"` in its spec, so the report is
    `docs/<app>/run-reports/<date>-ST-nn-build-story.md` (one per story, never overwritten by the next story built the
    same day). Commit its two files on `main` at once, alone: `ST-nn: run report` (the report and
    `metrics/run_metrics.json`). Left uncommitted, they ride onto the next `story/ST-nn` branch and break the clean
    tree that review-code's K20 requires. The minutes and tokens of the first three stories forecast the rest at the
    checkpoint after story 3 (MS-14).

## What it enforces

| Rule | How (`tools/check_story.py`, details in `reference/review_rules.md`) |
|---|---|
| The pack is the PRD of today | B01: the pack committed at head is exactly what `story_pack.py` builds now (Fix when missing, stale or edited) |
| Every criterion is proven | B02: a committed test named for each criterion and each cited row (`_shared/ac_tests.py`); no `.only`; no id that does not exist; a test marked to fail (`test.fails`, `it.failing`, Playwright `test.fail`) is not counted, and its "passed" result is not proof (B11). Checks: a skipped, conditional or run-time-named test, a name that is not a string, an id not at the start of the name, several rows in one test |
| Tests before code | B03: the first commit that changes code comes after the first commit whose test file names one of the story's criteria (a `.keep` or a README is not a test); code with no such commit is a Fix; tests and code in one commit is a Check |
| One database function per write | B04: no direct `.from(…)` write in any JS/TS/HTML file the story changes (`app/`, `supabase/functions/`, `lib/`, anywhere; a test file only when other code imports it), in any of its forms (`_shared/db_rules.py`); a write call next to a stored builder is a Check. B05: no write grant, default privilege, guest role membership or write policy (FOR defaults to ALL) for `anon`, `authenticated` or `public`, and every new table revokes insert, update and delete from both |
| The record names what review-code attacks | B06: each function the record lists exists in a migration, any schema (Fix); a function the story's migrations add and the record leaves out is a Check |
| The trace reaches the commit | B07: every commit in base..head cites the story id; no merge commit; an empty range is a Fix |
| Built in the agreed order | B08: at the story's base, the slice's Build order has a "Depends on" column, the story is in it, every declared dependency has a valid review-code record (schema, story, 0 Fix, Ready); an earlier story that is not a declared dependency and is not Ready is a Check |
| No secret leaves the machine | B09: `_shared/secret_scan.py` on every commit's added lines and every commit message, so a key removed later is still found |
| The record is computed, honest and current | B10: the record committed at head validates (schema, computed base, status exactly "ready for review", files committed, screenshots 360/720/1080 px wide, an ADR or prototype screen that exists at base, the author's session, measured minutes, non-empty `not_done`); after its head only this story's `docs/<app>/build/` files change |
| "It passes" means a committed report says so | B11: a report under `docs/<app>/build/ST-nn/` at head, nothing failed, each criterion and row passed (a deferred one excepted); a criterion the slice says closes with this story must pass here |
| The builder never edits what binds or judges it | B12: no change to the lifecycle documents, gate records, reviews, ADRs, prototype, wireframes, other stories' packs or build files, `CLAUDE.md`, anything under `.claude/` or `.github/`, `.gitattributes`, `sdlc/`, `program/`, or a policy file that existed at base |
| Only the slice may defer a criterion | B13: a deferral the slice names is a Check; any other is a Fix |
| Release-gate can read the widths | B14 (Check): `app/playwright.config.*` at head, comments stripped (`_shared/db_rules.strip_js_comments`), has a project whose `metadata.viewportWidth` is 360 and one at 1024 or more |

## Honesty rules

- **Never "done".** The builder's last word is "ready for review". A story is merged when review-code reads Ready
  with 0 Fix and the owner merges it.
- `not_done` names what this run left out: a viewport not run, an open question built as written, a test that could
  only be read in CI. Never empty, never "nothing".
- Report measured minutes and tokens from this session, not an estimate. `null` tokens when the count is not known.
- A test written after the code is reported as such. Never rewrite history to make B03 pass.
- A failing test is fixed in the code, not deleted, skipped or renamed out of the trace.

## Anti-patterns

- ⛔ Reading the PRD instead of the pack, or "improving" a criterion while building it. A gap goes to the owner.
- ⛔ `test('works')`, or one test that names three rows. One test per criterion, one per row, named by id.
- ⛔ `supabase.from('trips').update(…)` from the app "just for this one screen". Every write is a database function.
- ⛔ Granting `insert` to `authenticated` to make a test pass.
- ⛔ Starting the next story while this one's review is open, or building out of order "because it's quick".
- ⛔ Merging `main` into the story branch. Rebase: a merge hides which change came first.
- ⛔ Leaving the tests, a report or a screenshot uncommitted: for the checks, it does not exist.
- ⛔ Reviewing your own diff and calling it reviewed, or writing anything under `docs/<app>/reviews/`.
- ⛔ Typing the commits, the head, the tests, the migrations or the PRD hash into the record. The writer reads them
  from git and the pack.
- ⛔ Writing the run report (or anything else) on the story branch after the record. It waits for the merge (step 11).
- ⛔ A symbolic link in the story that points outside the repository: the tools stop with exit 2 ("can't read").

## Files

`tools/check_story.py` (rules B01–B14; `validate_record()` is shared with the writer) · `tools/write_record.py` (the
record, from the builder's printed spec) · `tools/test_build_story.py` (self-test: builds each fixture as a git
repository) · `assets/build_record_template.md` (the `.build.md` shape) · `reference/review_rules.md` (B01–B14 with
grades and why) · `examples/perfect/`, `examples/broken/` (an invented room-booking app: `base/`, the story's commits,
`commits.json`, the record spec) and `examples/expected.json` · `HOWTO.md`. Shared: `_shared/story_pack.py`,
`_shared/ac_tests.py`, `_shared/db_rules.py` (the ADR-009 patterns, shared with review-code), `_shared/test_report.py`, `_shared/secret_scan.py`, `_shared/run_report.py`.
