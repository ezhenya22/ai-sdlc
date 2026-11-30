# What review-doc must check: prototype

A prototype is a folder, not one document: `docs/<app>/prototype/` holds `index.html` (the screens) and
`WALKTHROUGH.md` (the header and the G3 script). Its header is the walkthrough's: `doc_type: prototype`, `app`,
`version`, `status`, `owner`, `prd`, `wireframes`, `sources`.

## Rule checks (computed by `tools/check_prototype.py`)

Ids are `PT01`–`PT10`, because `P01`–`P08` already belong to review-doc's PRD rules. The common rules `C03` (blanks and
leftover template placeholders) and `C04` (`confirm — <who>, by <YYYY-MM-DD>` format and expiry) apply to
`WALKTHROUGH.md` with the same meaning as in review-doc. Here `C03` also covers `{{…}}` left in any prototype file
(markup, attributes, the manifest) and `<…>` template text left in the walkthrough, headings and quoted labels
(`Tap "<label>"`) included; HTML comments are not read, so a kept template comment is not a finding. `C04` fails a
confirm-by date that is not on the calendar (`2026-02-30`).

**What the script reads from the PRD.** The PRD is read through the one shared reader, `_shared/prd.py` (since
2026-11-30, G2 owed item 1); a story or criterion problem it lists is a PT03 Fix, any other problem a PT01 Fix (the
prototype must follow a PRD the build tools can read). Stories are the `### ST-nn` blocks under `## User stories`; a story's own
criteria are the ids that open its bullets (`- **AC-nn.m** …`). An AC id mentioned inside another criterion's text is
a cross-reference: a path may not claim it. A story or AC id the script cannot count (`### ST-3`, a story in the
index table with no block, a duplicate, a malformed AC id) is a PT03 Fix on the PRD, never a smaller denominator.

**What counts as navigation.** The router in `assets/app.js` follows two things: `data-goto="<screen id>"` and
`href="#<screen id>"`. The checker reads the prototype's own scripts to see which `data-*` navigation attributes they
handle; an attribute no script reads (`data-next`, `data-fail`, `data-target` with the shipped router) is a PT04 Fix,
not navigation. From that it walks the graph: the start screen is the first `.screen` in `index.html`; a control
inside a screen leads from that screen; a control outside every screen (the tab bar) leads from all of them.

**Demo references.** A booking or confirmation number often has the shape of a phone number. PT06 lets it pass when
it is labeled (`Confirmation 482-915-3307`, `Booking reference: …`, `PNR`, `Ticket`, `Order`, `Cost center` directly
before the number) or written in the demo format `DEMO-` plus letters and digits (`DEMO-7Q4K2M`). A phone word before
the number (`call`, `phone`, `tel`, `mobile`…) keeps it a phone number.

| Id | Grade | What it checks |
|---|---|---|
| PT01 | Fix | The walkthrough exists, is UTF-8, and its header has `doc_type: prototype`, `app`, `version`, `status`, `owner`, `prd`, `wireframes`; the PRD it names is `status: approved` (G2 passed); the wireframes doc exists and can be read. Check when `status: approved` (only G3 sets it) |
| PT02 | Fix | Every `.screen` has a unique `id` and a `data-st` that lists only ST ids found in the PRD |
| PT03 | Fix | Every PRD story has at least one screen (coverage N of M), and every story and AC id in the PRD can be counted (see above) |
| PT04 | Fix | Every in-prototype target resolves: `href="#id"` and `data-goto` to a screen (a link to an id that is not a screen fails: the router would show the first screen), local `href`/`src`/`action`/`poster`/`data`/`data-frame` to an existing file inside `docs/<app>/`, CSS `url()`, manifest icons and `start_url`. `href="#"` and `javascript:` fail. A navigation attribute the router does not handle fails. **Every screen is reachable from the start screen** by the navigation the router handles |
| PT05 | Fix | Nothing leaves the device: no remote address in any attribute (`src`, `href`, `srcset`, `data`, `srcdoc`, a `<meta http-equiv="refresh">` content, an `on…` handler), in CSS (`url()`, `@import`, `image-set()`), in an SVG file or in any manifest field (`start_url`, `scope`, shortcuts); no `mailto:`/`tel:`; no `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, `importScripts`; and **no `http://` or `https://` literal in any script, whole or as a fragment** (`"https://" + host` fails). Script comments are not read. XML namespace names (`http://www.w3.org/2000/svg` in `createElementNS` or `xmlns`) are names, not requests, and pass. A text file that is not UTF-8 fails here: what cannot be read cannot be cleared |
| PT06 | Fix | No real-looking personal data in any text file: emails outside `example.com/.org/.net` and `.example/.test/.invalid/.localhost` (a file name such as `icon@2x.png` is not an email); US or international phone numbers outside the fictional 555-0100 to 555-0199 range, except demo references as described above |
| PT07 | Fix | Brand: `#0053e2`, `#001e60`, `#ffc220` (6 or 8 digits, or their `rgb()` with commas or spaces) only inside a custom-property declaration; every font stack starts with "DM Sans" and includes system-ui, read from `font-family`, the `font:` shorthand and `--font…` properties that hold a stack (`--font-size-sm: 13px` is a size, not a stack), with `var()` replaced by its value; "Everyday Sans" nowhere, a file name included; no file name or attribute naming walmart, wordmark or spark as a word of its own (`spark-logo` fails, `sparkline` passes); **no Walmart name in the app name** (manifest `name` and `short_name`, the page title, the app-title metas); every HTML page has a `<footer>` with "Independent work, not affiliated with Walmart." Check when "Walmart" appears in visible text outside the footer, and for any embedded font file (a script cannot tell which typeface it holds) |
| PT08 | Fix | Phone and installable look: `index.html` exists with a `width=device-width` viewport, a `theme-color` meta and a `rel="manifest"` link; the manifest parses as a JSON object and has text `name`, `short_name`, `start_url`, `display` (standalone, fullscreen or minimal-ui) and `icons` as a list of objects with a local `src` |
| PT09 | Fix | The walkthrough has "How to run it" and "Paths"; every PRD story has a path; at least one path is `Kind: failure`, and **a failure path leaves the start screen** (a failure with no screen of its own is not shown); every path names its story, a valid kind, `Shows:` ACs that are that story's own criteria and numbered steps whose backticked `#screen-id` exists. Check when a step names no screen, when a step's screen is not one tap from the step before, when no step lands on a screen tagged with the path's story, and for each AC no path shows |
| PT10 | Check | Built from the wireframes: every file in the frames folder (the `frames:` folder of the wireframes doc, else `docs/<app>/wireframes/`) is some screen's `data-frame`, and every story the wireframes doc mentions has a screen. Frames are `draw-wireframes` output: `ST-nn-<slug>.html`, one per story, so several screens may point at one frame |

Status is computed: `Rules pass` (no Fix) or `Needs work`. A rule-only run never says Ready.

## Judgment criteria

The rule checks cover ids, coverage, links, network, demo data, brand and the walkthrough's shape. These criteria cover
what code can't judge. Verdicts and quoting rules are the same as for the PRD: a check or fix must quote
`WALKTHROUGH.md` or `index.html` word for word and give paste-ready replacement text. Judge the prototype, never the
product idea.

### J1 · Each screen shows what its story's criteria say
Fix when a screen tagged with a story cannot show the observable result its AC promises (the AC says "the slot shows
my name" and the screen shows no name). Check when the wording on screen differs from the AC's quoted message.

### J2 · Failure paths are clickable, not described
Fix when a failure AC (a refusal, invalid input, a missing permission) exists only as a sentence in the walkthrough and
no screen shows it. A viewer must see the message the AC names.

### J3 · The prototype matches the wireframes and the PRD
Check when a screen adds a flow, field or action that neither a frame nor a story asks for. Fix when it drops a step a
story needs. A deliberate change names its ADR.

### J4 · Roles are kept apart as the PRD says
Fix when one screen shows a role data the PRD says it may not see or change (a traveler sees another traveler's
request, a lead edits someone else's booking). The role switch must be visible and labeled as a demo.

### J5 · Demo data is plainly fake and policy text is honest
Fix when a policy value or rule appears as official with no quoted source and no `SAMPLE: configurable, not Walmart
policy` label. Check when names, places or amounts look real enough to be mistaken for a real person or record.

### J6 · It works on a phone
Check when a path needs horizontal scrolling at 390px, a tap target looks smaller than 44px, text is low-contrast, or
an action is reachable only by hover. (The axe and mobile-viewport tests in Stage 5 measure this; here it is judged.)

### J7 · Someone who wasn't in the room can run the walkthrough
Check when a step does not say what to tap and what the viewer should see, or when a path depends on knowledge that is
not on the page.

### J8 · The prototype promises nothing the PRD excludes
Fix when a non-goal appears as a working action (for the travel app: a "Book" button that books instead of handing
off to the agency). Check when a screen implies a capability with no story.

## How review-doc uses this

`review-doc` routes a prototype folder (or its `WALKTHROUGH.md`) to `tools/check_prototype.py <folder> --json <file>`
as its rule pass and folds the findings in under the rule ids above. It reads `status`, `counts`, `coverage`
(`covered`, `stories`) and `findings` from the JSON, and treats exit 2 as "could not be read". Keep those keys and
exit codes. The judgment criteria above are in the format its `criteria()` reads (`### Jn · title`).
