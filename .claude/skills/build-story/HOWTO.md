# HOWTO — reuse build-story

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/03-mvp-slice.md` | read | The Build order table: which story is next and its `ST` dependencies (B08) |
| `docs/<app>/packs/ST-nn.pack.json` / `.md` | written by `_shared/story_pack.py`, then read | The story's whole context; must be fresh (B01) |
| `docs/<app>/01-prd.md` | read by the tools only | Parsed by `_shared/prd.py` to rebuild the pack and count the criteria; the builder reads the pack |
| `docs/<app>/reviews/code/ST-nn.review.json` | read | Each dependency's review-code record must read `"status": "Ready"` (B08) |
| `docs/<app>/prototype/*.html` | read | The screen each new screen matches, by element id |
| `app/`, `supabase/` | write | Tests, code, migrations (one database function per write) |
| `docs/<app>/build/ST-nn/` | write | Test reports (`vitest.json`, `playwright.json`, JUnit `.xml`) and `<screen>-360.png` |
| `docs/<app>/build/ST-nn.build.json` / `.md` | written by `write_record.py` only | The build record, `build-story/1` |
| `docs/<app>/run-reports/<date>-ST-nn-build-story.md`, `metrics/run_metrics.json` | written by `_shared/run_report.py`, on `main` **after the merge**, then committed there alone (`ST-nn: run report`) | The run report, one per story; never on the story branch (B10, K20), never left uncommitted on `main` (it would ride onto the next story branch and trip K20) |
| git | read | The trees of `head` and `base` (`git archive`): every file the checks read. base..head: commit order (B03), subjects and merges (B07), each commit's added lines and message (B09), changed paths (B12), the record's commits. The working tree is never read |

## 2. Point it at a new app
Pass G4 for that app (an approved slice with a Build order), generate the packs (`story_pack.py <prd> --all`), and
build each story on a branch from `main` and run `check_story.py docs/<app>/01-prd.md ST-nn` (`--main` names another
trunk; the base is always the merge-base with it, and no option overrides it). The app's name comes from the PRD header.

## 3. Values hard-coded today
In `check_story.py`, at the top: where code lives (`CODE_DIRS`: `app/`, `supabase/`), which files B04 reads for
direct writes (`SCAN_RX`: every changed `.js/.ts/.jsx/.tsx/.mjs/.cjs/.html` file anywhere; a test file only when other
code imports it, by `IMPORT_RXS` and `IMPORT_EXTS`), what B12 guards outside `docs/<app>/` (`GUARDED_PREFIXES`:
`.claude/`, `.github/`, `sdlc/`, `program/`; `GUARDED_NAMES`: `CLAUDE.md`, `.gitattributes`), what a test file is (`TEST_RX`: a `tests/`, `test/` or
`__tests__/` folder, `.test.`/`.spec.`, `test_*.py`, `*_test.py|sql`; a folder named `e2e` is not enough), what
code is (`CODE_RX`), what a migration is (`supabase/migrations/*.sql`), the trunk (`--main`, default `main`), the
slice's deferral words (`DEFERRAL_RX`: an AC id and "closes with ST-nn" in one sentence), the screenshot widths
(360, 720, 1080). In `_shared/db_rules.py`: the direct-write patterns, the guest roles (`anon`, `authenticated`,
`public`), the write privileges, what a new table must revoke. the record schema `build-story/1` and its only status
`ready for review`, report names (`*.json`, `*.xml` under `docs/<app>/build/ST-nn/`), the screenshot name
(`<name>-360.png`), the prototype reference (`docs/<app>/prototype/<page>.html#<id>`), a Ready dependency
(`"status": "Ready"` in its review-code record). Test naming comes from `sdlc/ids.md` through `_shared/ac_tests.py`.

## 4. Files that make it run
`tools/check_story.py` · `tools/write_record.py` · `assets/build_record_template.md` · `tools/test_build_story.py`
+ `examples/` (each fixture: `base/`, `commits/<n>-…/`, `commits.json`, `record.json`) · `reference/review_rules.md` ·
and the shared tools: `_shared/prd.py`, `story_pack.py`, `ac_tests.py`, `test_report.py`, `secret_scan.py`,
`db_rules.py`, `run_report.py`. Git must be on the path.

## 5. Reuse it with another stack
Keep the record schema and the test-naming rule: review-code and release-gate read them. For another database or
client library, change the patterns in `_shared/db_rules.py` (review-code reads the same file) and `MIGRATION_RX`,
add a mutant to the self-test for each new pattern, and rerun `python3 -I tools/test_build_story.py`. For another test runner, teach
`_shared/test_report.py` its report format (one reader) and `_shared/ac_tests.py` its test syntax (one row in
`LANGUAGES`).

## 6. How review-code and release-gate use what it writes
review-code reads the record (`author.session` must differ from its own; `functions` are what it attacks; `screens`
are what it compares to the prototype; `base`/`head` is the diff it judges) and writes the record B08 reads.
release-gate reads every in-story's record and review to compute the trace and the measured build time.
