# HOWTO — reuse review-code

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/build/ST-nn.build.json` at HEAD | read | build-story's hand-over (schema `build-story/1`), committed after head; without it the run exits 2 |
| snapshots of head and base (`git archive`, build-story's `snapshot()`) | read | head: code, tests, PRD, pack, reports, screenshots; base: slice, prototype, ADRs. The working tree is never read |
| `docs/<app>/packs/ST-nn.pack.json` / `.md` | read | the story pack; checked fresh against the PRD with `story_pack.check_pack` |
| `docs/<app>/01-prd.md` | read | through `_shared/prd.py`; the record's `prd_sha256` must equal its sha256 |
| git: `diff base..head`, `log -p base..head`, `status`, `rev-parse HEAD` | read | the code under review (read as text, fixed prefixes, no textconv), every commit's added lines for secrets, the commits for the trace, and that the checked-out tree is head |
| test reports | read | the union of `--reports`, the record's `reports` and the default files; vitest JSON, playwright JSON, JUnit XML, through `_shared/test_report.py` |
| `docs/<app>/03-mvp-slice.md` | read | at base; one sentence names the criterion and "closes with ST-nn" (`deferrals_in_slice`): a deferral of this story counts only then, and a criterion that closes with this story must pass now |
| test files under `app/`, `supabase/`, `tests/` | read | names only, through `_shared/ac_tests.py` (the same reader as the trace) |
| `docs/<app>/prototype/*.html`, `docs/<app>/adr/ADR-*.md` | read | a screen's element id, or the ADR that covers the difference |
| `docs/<app>/reviews/code/ST-nn.rules.*` | write | every rule-only run |
| `docs/<app>/reviews/code/ST-nn.review.*` | write | judged runs only; the previous `.review.json` is the base for "since last run". Untracked on the story branch (K20 lets `reviews/code/` differ); after the final verdict and the merge, `ST-nn.review.json` and `.review.md` are committed on `main` alone (`ST-nn: review-code record`), because build-story's B08 reads them from git at the next story's base and release-gate reads them at G5. The `.rules.*` files are not committed |
| `docs/<app>/run-reports/<date>-ST-nn-review-code.md`, `metrics/run_metrics.json` | write (`_shared/run_report.py`, `"story": "ST-nn"`) | after the final verdict only, on `main` after the merge, committed there alone (`ST-nn: review-code run report`) right after the review record; never on the story branch (K20) |

## 2. Point it at a new app
Pass `--app <name>`. The app needs the layout above: a PRD that `_shared/prd.py` reads, story packs, build records,
and test reports written with a JSON or JUnit reporter. Nothing in the tool names the travel app.

## 3. Values hard-coded today
The record's required fields and types (`RECORD_FIELDS`) · status `ready for review` · a session id is at least 8 letters, digits, `-` or `_` (`SESSION_ID`), compared ignoring case · only `docs/<app>/build/ST-nn…` may follow head, and only it and `docs/<app>/reviews/code/` may differ in the tree (git-ignored files count when they are tests or code under `app/` or `supabase/`, outside `node_modules/`, `dist/` and the other `IGNORED_OK` folders) · approved inputs (`approved_input()`): `docs/<app>/0n-*`, `prototype/`, `wireframes/`, `adr/`, `gates/`, `reviews/` (not `reviews/code/`), and build-story's B12 `GUARDED_PREFIXES` (`.claude/`, `.github/`, `sdlc/`, `program/`) and `GUARDED_NAMES` (`CLAUDE.md`, `.gitattributes`, in any folder), compared without case · the base is `merge-base(--main, head)` (`--main` default `main`) · only J8 may quote the record (`RECORD_ONLY_CRITERION`) · an ADR covers a screen when accepted or approved · a quote is at least 12
characters and 2 words · 3 passes on one quote give an R03 Note · screenshot widths 360, 720 or 1080 pixels (360 CSS
pixels at a device pixel ratio of 1, 2 or 3) · direct writes, write grants, policies and the revoke a new table needs come from `_shared/db_rules.py` · the default
report paths (`default_reports()`, always read when committed at head) `docs/<app>/build/ST-nn/vitest.json`,
`playwright.json`, `junit.xml`, and `docs/<app>/build/ST-nn.vitest.json`, `ST-nn.playwright.json` · security tests under `app/tests/security/` · default test folders `app`,
`supabase`, `tests`.

## 4. Files that make it run
`tools/check_code.py` · `reference/rubric_code.md` (the script reads its `### Jn · title` lines) ·
`reference/review_rules.md` · from `_shared/`: `prd.py`, `story_pack.py`, `ac_tests.py`, `test_report.py`,
`secret_scan.py` and `db_rules.py` (the direct-write, grant, policy, function and table patterns, shared with
build-story: change them there, never copy them here) · build-story's `tools/check_story.py` (`compute_base`,
`snapshot`, `deferrals_in_slice`, `build_order`, and B12's `GUARDED_PREFIXES` / `GUARDED_NAMES`: the checker reads
the same facts the maker reads; change them there). Git must be on the path.

## 5. Add a rule
1. Add the check in `rule_pass()` with `F.add('K18', grade, where, message, suggested)`.
2. Add its row to `reference/review_rules.md` (the self-test fails when the code and the table disagree).
3. Make `examples/broken/` break it, add the id to `examples/expected.json`, and run
   `python3 -I tools/test_check_code.py` until it passes.

## 6. Add a criterion
Add `### J9 · title` and its text to `reference/rubric_code.md`, a judgment for it to
`examples/perfect/judgments.json`, and update the count in the self-test and in `SKILL.md`.
