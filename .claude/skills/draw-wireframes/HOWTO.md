# HOWTO — reuse draw-wireframes

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2 passed); its `### ST-nn` blocks under `## User stories` and the `AC-nn.m` ids that open their bullets are what coverage counts (an AC id mentioned inside a criterion's text is not counted) |
| `docs/<app>/adr/` | read | Decisions that change what a screen shows |
| The owner's answers | read (interview) | States per story, not-shown reasons, choices the PRD leaves open |
| `assets/frame_template.html`, `assets/wireframes_template.md` | read | Shape of a frame and of the doc |
| `docs/<app>/wireframes/ST-nn-<slug>.html` | write | One frame per story |
| `docs/<app>/02-wireframes.md` | write | The doc, `status: draft`; its coverage table is written only by `coverage.py --write` |

## 2. Point it at a new app
Approve that app's PRD first. Set the doc header's `prd:` and `frames:` to that app's paths; nothing else changes.
Frames work from the tags alone, so any story ids the PRD uses (`ST-nn`, `AC-nn.m`) are picked up.

## 3. Values hard-coded today
Phone viewport 390 x 844 (rule accepts width 320–430, height 568–932; no box wider than 430px) · grayscale only,
as hex, `rgb()` or `hsl()` · the system font stack · no scripts, handlers, embeds, images, links out or remote
resources · frame file name `ST-nn-<slug>.html` (or `.svg`) · tags `data-story`, `data-viewport`, `data-ac`,
`data-not-shown`, one id per tag · a shown state of at least 3 visible words or a labeled control (`MIN_WORDS` in
`coverage.py`) · a not-shown reason of at least 3 words after "AC-nn.m is not drawn" · the exact footer sentence
"Independent work, not affiliated with Walmart." (`FOOTER` in `check_wireframes.py`) · coverage table markers
`<!-- coverage:start … -->` / `<!-- coverage:end -->` · interview rounds of at most 3 questions.

## 4. Files that make it run
`SKILL.md` · `assets/frame_template.html` · `assets/wireframes_template.md` · `tools/coverage.py` (standalone, no
imports beyond the standard library) · `tools/check_wireframes.py` (loads `../review-doc/tools/check_doc.py` by path,
read only, for the header parser and C01–C05) · `tools/test_draw_wireframes.py` + `examples/` (run
`python3 -I tools/test_draw_wireframes.py`).

## 5. Reuse it elsewhere
For a tablet or desktop product, change `PHONE_W` and `PHONE_H` in `check_wireframes.py` and the template together,
then rerun the self-test. For another brand, change `FOOTER`. To change a section, change `REQUIRED` in
`check_wireframes.py`, the doc template and `reference/review_rules.md` together. `review-doc` runs
`check_wireframes.py <doc> --json` as its rule pass for `doc_type: wireframes` and reads `status`, `counts`,
`coverage` and `findings` from the JSON, so keep those keys. `build-prototype` points each screen at its frame with
`data-frame="../wireframes/ST-nn-<slug>.html"` and its fixtures are frames in this skill's form.
