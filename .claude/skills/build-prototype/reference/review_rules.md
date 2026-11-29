# What review-doc must check: prototype

A prototype is a folder, not one document: `docs/<app>/prototype/` holds `index.html` (the screens) and
`WALKTHROUGH.md` (the header and the G3 script). Its header is the walkthrough's: `doc_type: prototype`, `app`,
`version`, `status`, `owner`, `prd`, `wireframes`, `sources`.

## Rule checks (computed by `tools/check_prototype.py`)

Ids are `PT01`–`PT10`, because `P01`–`P08` already belong to review-doc's PRD rules. The common rules `C03` (blanks and
leftover template placeholders) and `C04` (`confirm — <who>, by <YYYY-MM-DD>` format and expiry) apply to
`WALKTHROUGH.md` with the same meaning as in review-doc.

| Id | Grade | What it checks |
|---|---|---|
| PT01 | Fix | The walkthrough exists and its header has `doc_type: prototype`, `app`, `version`, `status`, `owner`, `prd`, `wireframes`; the PRD it names is `status: approved` (G2 passed); the wireframes doc exists. Check when `status: approved` (only G3 sets it) |
| PT02 | Fix | Every `.screen` has a unique `id` and a `data-st` that lists only ST ids found in the PRD |
| PT03 | Fix | Every PRD story has at least one screen (coverage N of M) |
| PT04 | Fix | Every in-prototype target resolves: `href="#id"`, `data-goto`/`data-next`/`data-fail`/`data-target` to a screen, local `href`/`src`/`action`/`poster`/`data-frame` to an existing file inside `docs/<app>/`, CSS `url()`, manifest icons and `start_url`. `href="#"` and `javascript:` fail |
| PT05 | Fix | No network: no remote URL in any attribute, CSS `url()`/`@import` or SVG link; no `mailto:`/`tel:`; no `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, `importScripts` or remote string URL in any script |
| PT06 | Fix | No real-looking personal data in any text file: emails outside `example.com/.org/.net` and `.example/.test/.invalid/.localhost`; US or international phone numbers outside the fictional 555-0100 to 555-0199 range |
| PT07 | Fix | Brand: `#0053e2`, `#001e60`, `#ffc220` (or their `rgb()`) only inside a custom-property declaration; every font stack starts with "DM Sans" and includes system-ui; "Everyday Sans" nowhere; no file name or attribute naming walmart, spark or wordmark; every HTML page has a `<footer>` with "Independent work, not affiliated with Walmart." Check when "Walmart" appears in visible text outside the footer |
| PT08 | Fix | Phone and installable look: `index.html` exists with a `width=device-width` viewport, a `theme-color` meta and a `rel="manifest"` link; the manifest parses and has `name`, `short_name`, `start_url`, `display` (standalone, fullscreen or minimal-ui) and local `icons` |
| PT09 | Fix | The walkthrough has "How to run it" and "Paths"; every PRD story has a path; at least one path is `Kind: failure`; every path names its story, a valid kind, `Shows:` ACs that belong to that story and numbered steps whose backticked `#screen-id` exists. Check when a step names no screen, when no step lands on a screen tagged with the path's story, and for each AC no path shows |
| PT10 | Check | Built from the wireframes: every file in `docs/<app>/wireframes/` is some screen's `data-frame`, and every story the wireframes doc mentions has a screen |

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

## How review-doc adopts this

Not done yet, and not done by this skill (it may not edit review-doc). To adopt it:
1. Add `prototype` to the `doc_type` list in `sdlc/ids.md`.
2. In `check_doc.py`, route `doc_type: prototype` (read from `WALKTHROUGH.md`) to `check_prototype.check(<folder>, today)`
   and merge its findings, so the rule ids above appear in `reviews/prototype.rules.*` and `.review.*`.
3. Copy the judgment criteria above into `review-doc/reference/rubric_prototype.md` (the `### Jn · title` headings are
   already in the format `criteria()` reads).
4. Add the two fixtures here to `review-doc/examples/expected.json`, then run its self-test.
