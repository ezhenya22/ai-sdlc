# HOWTO — reuse build-prototype

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2 passed); stories and AC ids |
| `docs/<app>/02-wireframes.md`, `docs/<app>/wireframes/` | read | The frames to build; each should end up in a screen's `data-frame` |
| The owner's answers | read (one round) | Roles, demo data, failure states, device |
| `assets/` | read | Shell, tokens, router, manifest, icon, walkthrough template |
| `docs/<app>/prototype/` | write | `index.html` + copied assets + `WALKTHROUGH.md`, `status: draft` |

## 2. Point it at a new app
Pass G2 and run draw-wireframes for that app first. The walkthrough header's `prd:` and `wireframes:` lines point at
that app's files, and the checker takes the prototype folder:
`python3 .claude/skills/build-prototype/tools/check_prototype.py docs/<app>/prototype`.

## 3. Values hard-coded today
Palette tokens `#0053e2`, `#001e60`, `#ffc220` (allowed only as `--name: #hex;`) · font stack `"DM Sans", system-ui` ·
footer text "Independent work, not affiliated with Walmart." · safe demo emails `example.com/.org/.net` and
`.example/.test/.invalid/.localhost` · safe phones 555-0100 to 555-0199 · phone layout 420px wide · navigation
attributes `href`, `src`, `data-goto`, `data-next`, `data-fail`, `data-target`, `data-frame` · walkthrough line
`Story: ST-nn · Kind: happy|failure · Shows: AC-nn.m`.

## 4. Files that make it run
`SKILL.md` · `assets/` · `tools/check_prototype.py` · `tools/test_check_prototype.py` + `examples/` ·
`reference/review_rules.md` (what review-doc must check).

## 5. Reuse it elsewhere
For another brand, change the three palette values in `PALETTE_HEX`/`PALETTE_RGB`, `FOOTER` and the font rule in
`check_prototype.py` together with `assets/styles.css`, then rerun `python3 -I tools/test_check_prototype.py`. To let
review-doc check prototypes, follow "How review-doc adopts this" in `reference/review_rules.md`.
