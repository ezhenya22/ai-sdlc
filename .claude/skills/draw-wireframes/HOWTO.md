# HOWTO — reuse draw-wireframes

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2 passed); its `### ST-nn` stories and `AC-nn.m` criteria are what coverage counts |
| `docs/<app>/adr/` | read | Decisions that change what a screen shows |
| The owner's answers | read (interview) | States per story, not-shown reasons, choices the PRD leaves open |
| `assets/frame_template.html`, `assets/wireframes_template.md` | read | Shape of a frame and of the doc |
| `docs/<app>/wireframes/ST-nn-<slug>.html` | write | One frame per story |
| `docs/<app>/02-wireframes.md` | write | The doc, `status: draft`; its coverage table is written only by `coverage.py --write` |

## 2. Point it at a new app
Approve that app's PRD first. Set the doc header's `prd:` and `frames:` to that app's paths; nothing else changes.
Frames work from the tags alone, so any story ids the PRD uses (`ST-nn`, `AC-nn.m`) are picked up.

## 3. Values hard-coded today
Phone viewport 390 x 844 (rule accepts width 320–430, height 568–932) · grayscale only · the system font stack ·
no scripts or remote resources · frame file name `ST-nn-<slug>.html` (or `.svg`) · tags `data-story`,
`data-viewport`, `data-ac`, `data-not-shown` · a not-shown reason of at least 3 words · the footer text
"Independent work, not affiliated with Walmart." in the template · coverage table markers
`<!-- coverage:start … -->` / `<!-- coverage:end -->` · interview rounds of at most 3 questions.

## 4. Files that make it run
`SKILL.md` · `assets/frame_template.html` · `assets/wireframes_template.md` · `tools/coverage.py` (standalone, no
imports beyond the standard library) · `tools/check_wireframes.py` (loads `../review-doc/tools/check_doc.py` by path,
read only, for the header parser and C01–C05) · `tools/test_draw_wireframes.py` + `examples/` (run
`python3 -I tools/test_draw_wireframes.py`).

## 5. Reuse it elsewhere
For a tablet or desktop product, change the viewport range in `lint_frame()` and the template together, then rerun
the self-test. To change a section, change `REQUIRED` in `check_wireframes.py`, the doc template and
`reference/review_rules.md` together. To hand the rule layer to `review-doc`: add `wireframes` to its `REQUIRED`,
call these W-rules from a `check_wireframes()` there, copy the judgment criteria to
`review-doc/reference/rubric_wireframes.md`, let its quote check also search the frames' text, and add these
fixtures to its `expected.json`. `build-prototype` can read the same tags to prove its screens cover the same ACs.
