# HOWTO — reuse build-prototype

## 1. Data it reads and writes
| Source | Read / write | What |
|---|---|---|
| `docs/<app>/01-prd.md` | read | Must be `status: approved` (G2 passed); the `### ST-nn` blocks under `## User stories` and the `AC-nn.m` ids that open their bullets |
| `docs/<app>/02-wireframes.md`, its `frames:` folder (`docs/<app>/wireframes/ST-nn-<slug>.html`) | read | The frames to build, as `draw-wireframes` writes them; each should end up in a screen's `data-frame` |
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
`.example/.test/.invalid/.localhost` · safe phones 555-0100 to 555-0199 · reference labels that keep a number from
being read as a phone (`REF_LABEL_RX`: confirmation, booking, reference, PNR, ticket, order, cost center…) and the
demo format `DEMO-…` · XML namespace names that are not requests (`XML_NS_RX`) · phone layout 420px wide ·
navigation: `href="#id"` and `data-goto` (what `assets/app.js` handles; `data-next`, `data-fail`, `data-target`
count only if the prototype's own script reads them) · the start screen is the first `.screen` in `index.html` ·
walkthrough line `Story: ST-nn · Kind: happy|failure · Shows: AC-nn.m`.

## 4. Files that make it run
`SKILL.md` · `assets/` · `tools/check_prototype.py` · `tools/test_check_prototype.py` + `examples/` ·
`reference/review_rules.md` (what review-doc must check).

## 5. Reuse it elsewhere
For another brand, change the three palette values in `PALETTE_HEX`/`PALETTE_RGB`, `FOOTER`, `WALMART_RX`,
`BRAND_NAME_RX` and the font rule in `check_prototype.py` together with `assets/styles.css`, then rerun
`python3 -I tools/test_check_prototype.py`. If you change the router in `assets/app.js`, the checker follows it: it
reads which `data-*` attributes the script handles. `review-doc` runs this checker as its rule pass for a prototype;
see "How review-doc uses this" in `reference/review_rules.md` for the JSON keys it reads.
