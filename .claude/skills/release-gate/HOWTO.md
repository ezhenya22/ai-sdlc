# HOWTO — reuse release-gate

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/03-mvp-slice.md` | read | "Stories in", "Release criteria" (bullets), "UAT plan" (table + the `End-to-end pass:` line), "Change control", the `**Roles.**` paragraph; header `prd` |
| the PRD the slice names (else `docs/<app>/01-prd.md`) | read | each story's criteria and cited rows, through `_shared/prd.py` (strict) |
| `program/plan.yaml` | read | change requests (id, title, status, `stories` of a new milestone) and the owner role of a workstream whose name says "build". No YAML library: only those keys are read |
| `docs/<app>/uat/uat-record.md` | read | sections `## Steps` and `## End-to-end pass` (template in `assets/`) |
| `docs/<app>/reviews/code/ST-nn.review.json` | read | `schema`, `status`, `counts.fix` |
| `docs/<app>/build/*.build.json` | read | `author` {`agent`, `session`} and `deferred` [{`ac`, `closes_with`}] (`build-story/1`) |
| `docs/<app>/gates/G5.md` | read | the "Waiver of the non-builder rule" section only (`reference/review_rules.md`, The waiver) |
| `docs/<app>/adr/` | read (subprocess) | `log-decision/tools/readiness.py --gate --json` |
| `docs/<app>/05-rollout.md`, `reviews/05-rollout.review.json` | read | the rollout's `version`; the review's `document`, `doc_type`, `version`, `status` |
| `app/`, `supabase/`, `tests/` | read | test names, through `_shared/ac_tests.py` |
| `<evidence>/` (default `docs/<app>/release/evidence/`) | read | `vitest*.json`, `playwright*.json`, `*junit*.xml`, `axe*.json`, `npm-audit.json` |
| `docs/<app>/release/G5-evidence.md` / `.json` | write | the record (not with `--no-write`) |

## 2. Point it at a new app
Nothing to change if the app follows the layout above: `--app <folder>`. Its slice needs a "Release criteria"
section whose bullets use the words in "How a release criterion is matched" (`reference/review_rules.md`). CI must
save its reports into the evidence folder under those file names, for example:

```bash
npx vitest run --reporter=json --outputFile=docs/<app>/release/evidence/vitest.json
npx playwright test --reporter=json > docs/<app>/release/evidence/playwright.json
npm audit --json > docs/<app>/release/evidence/npm-audit.json      # exits non-zero on findings; keep the file
```

**Playwright widths are read from each project's `metadata.viewportWidth`.** The JSON reporter does not write a
project's `use` settings, so `app/playwright.config.ts` must set it next to the viewport:

```ts
projects: [
  { name: 'phone-360', use: { viewport: { width: 360, height: 740 } }, metadata: { viewportWidth: 360 } },
  { name: 'laptop', use: { viewport: { width: 1280, height: 800 } }, metadata: { viewportWidth: 1280 } },
]
```

axe results are saved per page by the Playwright suite as `axe*.json`: an axe-core result (`violations` a list), a
list of them, or `{"results": [...]}` of them. Each file must hold at least one page.

## 3. Values hard-coded today
`KINDS` (the words that match a criterion to a check) · `RESULT_PASS` (`pass` / `passed`) · phone width 360 unless the
criterion names "NNN CSS pixels" · laptop = a Playwright project at least 1024 CSS pixels wide (`LAPTOP_MIN_WIDTH`) ·
the drop and add words (one clause each) and decisions (Accepted / Approved / Applied; CR status approved or applied) ·
`PHRASES` (the words each kind checks) and `UNCHECKED` (clauses listed as not checked) · the Roles paragraph is read up to `ROLES_MAX_CHARS` = 2,000 characters · the readiness run's `READINESS_TIMEOUT` = 60 seconds · the waiver's reason minimum (`MIN_REASON_WORDS` = 4) · `metadata.viewportWidth` · the owner line "The owner decides go or no-go at G5." · the five "not checked" lines.

**Reading.** Every file this script reads itself is read as `utf-8-sig` with CRLF folded. The slice-mvp helpers it
borrows (`check_slice.parse` is no longer used here; `table`, `col`, `plain`, `is_builder`) are slice-mvp's.

**Where the tools come from.** release-gate finds the tools it calls by path from its own folder (`../../slice-mvp`,
`../../_shared`, `../../log-decision`), so a copied skills folder runs its own copies, not the repo's.

## 4. Files that make it run
`tools/gate_evidence.py` · `assets/g5_evidence_template.md` (layout of the record; `{{fields}}` filled by the script) ·
and, read by path: `slice-mvp/tools/check_slice.py` (`parse`, `table`, `col`, `plain`, `is_builder`,
`NOT_BUILDER_RX`), `_shared/prd.py`, `_shared/ac_tests.py`, `_shared/test_report.py`,
`log-decision/tools/readiness.py`. If one of those renames a function, the self-test fails first.

## 5. Copy it to another repo
Copy `release-gate/`, `slice-mvp/tools/check_slice.py`, `_shared/` and `log-decision/tools/` (readiness needs
`adrlib.py`). Run `python3 -I tools/test_release_gate.py` until it passes.
