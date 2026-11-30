---
name: draw-wireframes
description: Stage 3 of the AI-SDLC. From an approved PRD, draws one lo-fi wireframe per user story (ST id) on a phone viewport, grayscale and system font only, with every state the acceptance criteria of the story need. Each frame is a static HTML file tagged with the ST and AC ids it shows, so tools/coverage.py computes coverage N of M and fails on a story with no frame or an id the PRD does not have. Produces docs/APP/02-wireframes.md (coverage table written by the script, frame notes, design notes, open questions) and docs/APP/wireframes/ST-nn-slug.html. Use when asked for wireframes, screens, mockups or a lo-fi layout per story, or before build-prototype. Refuses to start until the PRD is approved at G2. Only drafts; review-doc checks it and the owner decides at G3.
---

# draw-wireframes — one lo-fi frame per story, traced to its acceptance criteria

**Why it exists.** A prototype built straight from a PRD skips the cheapest place to find a missing state: a
drawing. A frame per story shows the owner, in minutes, whether every acceptance criterion has a screen and whether
the error states exist at all. Lo-fi on purpose: gray boxes and the system font keep the review on flow and content,
not on color and type. And because each frame is tagged with its ids, coverage is counted by a script, not claimed.

## Inputs

- `docs/<app>/01-prd.md` with `status: approved`. **If it isn't approved, stop** and say that G2 comes first.
- ADRs in `docs/<app>/adr/` that change what a screen must show (for example, how a viewer joins).
- `assets/frame_template.html` and `assets/wireframes_template.md`.

## What it produces

| File | Contents |
|---|---|
| `docs/<app>/wireframes/ST-nn-<slug>.html` | One frame per story: one phone state (390 x 844) per acceptance criterion it shows, tagged `data-story`, `data-viewport`, `data-ac` (one id per tag, on the element that shows it), and `data-not-shown` (one id, with the reason) for a criterion a screen can't show |
| `docs/<app>/02-wireframes.md` | Header per `sdlc/ids.md` (`doc_type: wireframes`, `prd:`, `frames:`, `status: draft`), summary, the coverage table (**written by `tools/coverage.py --write`, never by hand**), one note per frame, design notes, open questions |

## The flow

1. **Read the PRD and the ADRs.** List every story with its acceptance criteria. For each criterion, decide: does it
   need a screen state, or is it a rule a test proves (a timing, a server constraint)? Summarize in one paragraph.
2. **Interview in short rounds of at most 3 questions**, proposing answers the owner accepts or edits:

   | Round | Covers | Push back when |
   |---|---|---|
   | 1 | Where each role starts, how they reach each story, what "signed in as" looks like | A screen exists for no story; a role sees another role's data |
   | 2 | Per batch of up to 3 stories: the proposed states, one per AC, and the not-shown list with reasons | An AC names a message and the state invents different words; a refusal AC has no state |
   | 3 | Empty, loading and error states the PRD leaves open; the order of lists | A gap is filled silently instead of listed under Design notes |

   A choice the PRD doesn't make goes under **Design notes** for the owner. A fact nobody has becomes
   `confirm — <who>, by <YYYY-MM-DD>` in Open questions.
3. **Draw the frames** from `assets/frame_template.html`: one file per story named `ST-nn-<slug>.html`, gray tokens
   only (written as hex), the system font stack, no images, no scripts or handlers, no links out, nothing loaded from
   the web, the repo's footer. Copy every message and value an AC's Then names **word for word**. Demo names only
   (`Dana Example`, `Lead A`). Tag each criterion on the element that shows it: one id per `data-ac`, and the element
   needs real screen text (3 words or more) or a labeled control, or the script does not count it as shown.
   - **One demo world, written first** (added 2026-11-29 after the travel Stage 3b reviews: 18 of 48 defects were one
     trip drawn with different data in different frames). Before the first frame, write a demo-data registry: each
     record's owner, its values, its timeline (and any rule in force at each time), and the rows every list shows.
     Every frame uses it; parallel makers get the same file.
   - **Notes are not screen text.** A note about a frame uses the template's `.anno` class and sits outside `.phone`.
   - **A control an ADR proposes is not scope.** It is an open question until the PRD carries it; draw it after.
4. **Write the doc** from `assets/wireframes_template.md`, then let the script write the table:
   `python3 -I .claude/skills/draw-wireframes/tools/coverage.py docs/<app>/02-wireframes.md --write`.
5. **Self-check the structure**: `python3 -I .claude/skills/draw-wireframes/tools/check_wireframes.py
   docs/<app>/02-wireframes.md` and fix every **rule** finding until it reads `Rules pass` and coverage is N of N.
   Open each frame in a browser once to look at it. Do not answer the judgment criteria in
   `reference/review_rules.md`: that is `review-doc`'s job, run separately.
6. **Hand off** to `review-doc`, then `build-prototype`; close with `_shared/run_report.py` (minutes, questions asked,
   stories, frames, AC shown / not shown, design notes, open `confirm —` items).

## What it enforces

| Rule | How |
|---|---|
| Every story has a frame, and only one | `coverage.py` exits 1 on a story with no frame or two frames (W03) |
| Ids are real and in the right place | One id per tag, and it opens a criterion of the frame's own story in the PRD (W04) |
| Every criterion is accounted for | Shown on an element with visible content, or not shown with a reason; never silently skipped, never an empty tag (W05) |
| The denominator is the PRD's | A story or AC id the script cannot read is a Fix on the PRD, not a smaller N of M (W03, W05) |
| Coverage is counted, not claimed | The table is script-written from the tags (W06) |
| Lo-fi stays lo-fi | Grayscale, system font, phone viewport, static and self-contained, no links out (W07–W10) |
| Nothing is left as the template wrote it | `<...>` placeholders, empty list items, labels and table cells are blanks (C03) |
| Nothing starts before G2 | The PRD must be approved (W01) |

## Honesty rules

- **Never guess.** No invented limits, names or policy values on a screen; a value the PRD lacks is an open question.
- Screen text an AC names is copied exactly. A better wording is a design note for the owner, not a silent change.
- "Not shown" is for what a screen can't show. A criterion that names a message or a value is drawn.
- If a story can't be drawn without a decision the PRD doesn't make, say so and list it; don't pick for the owner.

## Anti-patterns

- ⛔ Polishing: brand colors, logos, web fonts, icon sets, real photos. That is `build-prototype`'s job, later.
- ⛔ One frame per screen instead of per story, so coverage can't be traced. States of a story live in its frame.
- ⛔ Editing the coverage table by hand, or tagging an AC on a state that doesn't show it (one tag for a whole
  story, a tag on an empty or hidden element).
- ⛔ A not-shown note with no reason ("AC-02.2 is not drawn"). Say why a screen can't show it.
- ⛔ Adding a feature in a frame (a control for a non-goal). Scope goes back to `write-prd`.
- ⛔ Reviewing or approving your own frames. Only `review-doc` judges; only the owner decides at G3.

## Files

`assets/frame_template.html` · `assets/wireframes_template.md` · `tools/coverage.py` (story and AC coverage, writes
the table) · `tools/check_wireframes.py` (rules W01–W12 + common C01–C05) · `tools/test_draw_wireframes.py`
(fixtures self-test) · `reference/review_rules.md` (what `review-doc` checks: rules W01–W12, criteria J1–J8) ·
`examples/perfect/`, `examples/broken/`, `examples/expected.json` (fixtures: the meeting-room booking app, invented
for testing) · `HOWTO.md`.
