# Review rules: wireframes (doc_type: wireframes)

What `review-doc` must check for `02-wireframes.md` and its frames. Two layers, as for every document: **rule checks**
a script decides, then **judgment criteria** the model answers with a word-for-word quote the script verifies. The
rule layer is `tools/check_wireframes.py` (coverage from `tools/coverage.py`); `review-doc` runs it as its rule pass
for this type and reads the JSON it prints. The criteria below are in the shape `review-doc`'s `criteria()` reads
(`### Jn · title`).

A judgment quote may come from the doc or from a frame's visible text; the merge step must search both (the frames
folder named in the header), or the reviewer quotes the doc's Frames section, which restates each state.

## Rule checks (computed)

The common rules apply as to every lifecycle document: **C01** header fields, **C02** required sections, **C03**
blanks, **C04** `confirm — <who>, by <YYYY-MM-DD>` format and expiry, **C05** sources exist.
Required sections: Summary · Coverage · Frames · Design notes · Open questions. The header also carries
`prd: docs/<app>/01-prd.md` and `frames: docs/<app>/wireframes`.

For this type, **C03** also counts as blank what the doc template leaves behind: a `<...>` placeholder anywhere
(header, headings, code spans; an HTML tag name or a link in angle brackets is not one), a list item with nothing in
it, a label such as `- States:` with nothing after it and no sub-list, and a table row with an empty cell. HTML
comments are not read. **C04** also fails any `YYYY-MM-DD` that is not a calendar date (`2026-02-30`), in a
`confirm —` line or an "Answer by" cell: it is a finding, not a crash.

Frame tags (machine-readable, read by `coverage.py`): `data-story="ST-nn"` once on the frame root;
`data-viewport="WxH"` once on the root; `data-ac="AC-nn.m"` on the element that shows that criterion;
`data-not-shown="AC-nn.m"` on an element whose text says why that criterion is not drawn. **One tag names one
criterion.**

**What "shown" means (the rule behind "AC shown N of M").** A criterion counts as shown only when its `data-ac` tag
sits on an element that is rendered and has visible content: at least 3 different words of text that are not ids
(`AC-`, `ST-`, `REQ-`), or a labeled control (`<input>`, `<select>`, `<textarea>`, `<button>` with an `aria-label`,
`placeholder` or `value`). Hidden means the element or an ancestor has `hidden`, `aria-hidden="true"`, an inline or
class style of `display: none` / `visibility: hidden`, or sits in `<template>`. A tag on an empty or hidden element
counts for nothing, and a tag that lists two ids counts for neither. This is the smallest rule that stops one empty
element from accounting for a whole story; whether the content is the right content is judgment (J2, J3).

**What the script reads from the PRD.** The PRD is read through the one shared reader, `_shared/prd.py` (since
2026-11-30, G2 owed item 1: this skill had its own reader, so it could pass a PRD the build tools refuse). Every problem
that reader lists is a Fix: a story problem W03, a criterion problem W05, any other W01. Stories are the `### ST-nn`
blocks under `## User stories`. A story's own
criteria are the ids that open its bullets (`- **AC-nn.m** …`); an AC id mentioned inside another criterion's text
("…gets the AC-01.2 message") is a cross-reference and is not owed a state in this frame. An id the script cannot
count is a Fix on the PRD, never a smaller denominator: a story heading without a valid `ST-nn` (`### ST-3`), a story
in the index table with no block, a duplicate story block (W03); a bullet that opens with a malformed, duplicate or
wrong-story AC id, a story with no AC bullets (W05).

| Id | Grade | Rule | How it is computed |
|---|---|---|---|
| W01 | Fix | The frames follow an approved PRD | Header `prd:` exists, is `doc_type: prd`, and is `status: approved` (G2 passed) |
| W02 | Fix | The frames folder exists | Header `frames:` is a folder holding at least one `.html` or `.svg` frame |
| W03 | Fix | One frame per story | Every `ST-nn` in the PRD has exactly one frame; states of a story live inside its frame. Coverage prints `Stories with a frame: N of M`. A PRD story id the script cannot count (see above) is a W03 Fix, and `coverage.py --check-table` exits 1 while any coverage error stands |
| W04 | Fix | Every tag cites a real id, on the right frame | Exactly one `data-story` per frame and it is a PRD story; the file is named `ST-nn-<slug>.html` after it; every `data-ac` / `data-not-shown` attribute names exactly one id, and that id opens a criterion of that story in the PRD |
| W05 | Fix | Every acceptance criterion is accounted for | Each `AC-nn.m` of a story is shown (see "What shown means") or not shown with a reason, never both. A reason is at least 3 words left after the opener "AC-nn.m is not drawn": the opener alone, "to be decided" and "later" are not reasons |
| W06 | Fix | The coverage table is the script's | The block between the coverage markers equals what `coverage.py --write` produces from the frames |
| W07 | Fix | Grayscale only | Every color in a declaration (the text inside `{ }` and in `style` attributes; selectors are not read) and in SVG paint is gray: hex and `rgb()` with equal channels, `hsl()` with 0 saturation, or an achromatic name. Refused whatever their value: `oklch()`, `lab()`, `hwb()`, `color()` and the other color functions, system colors (AccentColor, Highlight…), a coloring `filter`, and any image (`<img>`, `<picture>`, `<image>`, `<video>`, `<canvas>`, CSS `url()`), because a script cannot prove an image is gray |
| W08 | Fix | System font only | No `@font-face`; every `font-family`, every family in a `font:` shorthand (size as a length or a keyword such as `medium`), every SVG `font-family` attribute and `<font face>` is from the system stack: system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif, the ui-* and monospace families. `var(--x)` is replaced by the custom property's value before the check; a shorthand the parser cannot read fails |
| W09 | Fix | Phone viewport | `<meta name="viewport">` present (not asked of an `.svg` frame); one `data-viewport` with width 320–430 and height 568–932 CSS pixels (default 390x844); no `width` or `min-width` declared above 430px, whatever the tag says |
| W10 | Fix | Self-contained and static | No `<script>`, no `on…` handler, no `javascript:` URL, no `<meta http-equiv="refresh">`; no `<iframe>`, `<object>` or `<embed>`; no stylesheet link; no remote address in any attribute (`src`, `href`, `srcset`, `data`…); no CSS `@import` or remote `url()`. **A frame may not link out:** `<a href="https://…">` fails too. A frame draws a link, it does not follow one; a source belongs in `02-wireframes.md` (`sources:` or Design notes) |
| W11 | Check | The footer is there | The `<footer>` (in an `.svg` frame: the visible text) holds the exact sentence "Independent work, not affiliated with Walmart." |
| W12 | Check | Every frame is described | Each story with a frame has a `### ST-nn` entry under Frames |

# Judgment criteria: wireframes

The rule checks above already cover ids, one frame per story, AC accounting, the coverage table, grayscale, fonts,
viewport and self-containment. These criteria cover what code can't judge. Verdicts and quoting rules are the same as
for the brief and the PRD: a check or fix must quote word for word and give paste-ready replacement text. Judge the
frames against the PRD, never the product idea or the visual taste.

### J1 · Each frame shows its story, and only its story
Fix when a frame adds a capability the PRD does not have, or one its Non-goals exclude (a "repeat weekly" control
when recurring bookings are a non-goal). Check when a frame carries elements no acceptance criterion needs.

### J2 · The Then is visible on the screen
Fix when the screen text contradicts what an AC's Then names ("Booked by Dana" in the PRD, "Slot taken" in the
frame). Every message and value an AC names must appear in its state, word for word.

### J3 · The unhappy paths are drawn, not just tagged
Check when a refusal or error AC is tagged on a state that shows only the happy screen, or when what the user can do
next (retry, pick another slot) is missing from an error state.

### J4 · A "not shown" reason is a fact, not a shortcut
Check when an AC marked not shown could be drawn (it names a message, a value or a screen). Not-shown is for server
rules, timings and other things a test proves and a screen can't.

### J5 · Roles and data are right for the viewer
Fix when a frame shows a role data the PRD's permissions or privacy requirement don't allow (another person's
details, a field the PRD says is not stored). Check when the frame doesn't make clear who is signed in.

### J6 · Accessible by construction
Check when an input has no visible label, a tap target is visibly smaller than about 44 px, meaning depends on
position or shading alone, or the reading order would confuse a screen reader.

### J7 · Demo data and no invented numbers
Fix when a frame shows a real person's name or personal data, or a limit or policy value the PRD does not state.
Check when demo data could be mistaken for real records.

### J8 · Design notes surface the choices the frames make
Check when a frame decides something the PRD leaves open (navigation, order, an empty state) and Design notes don't
list it for the owner. Fix when a design note changes scope: that goes back to `write-prd`.
