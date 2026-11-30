# Judgment criteria: wireframes (`doc_type: wireframes`)

The criteria are draw-wireframes' (`draw-wireframes/reference/review_rules.md`: same ids, same words). This copy is
the one the fresh-context reviewer loads and the one `check_doc.py` reads. The rule pass
(`draw-wireframes/tools/check_wireframes.py`, rules W01–W12 and the common C01–C05) already covers ids, one frame per
story, the accounting of every acceptance criterion, the coverage table, grayscale, fonts, the viewport and
self-containment. These criteria cover what code can't judge.

## What to read

`02-wireframes.md`, **every frame file** in the folder its header names (`frames:`), and the PRD (`prd:`) the frames
are judged against. Open the frames; the Frames section of the document only restates them.

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the set of frames meets the criterion. Quote the passage the pass rests on. If the criterion does not
  apply, it is still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from `02-wireframes.md` or from a frame file (its source, or the text a person
reads on the frame), and is at least 12 characters and 2 words long. The script rejects a quote it can't find there. A
rejected judgment leaves its criterion unanswered, and an unanswered criterion is never Ready: fix the quote or change
the verdict, then merge again. Judge the frames against the PRD, never the product idea or the visual taste.

## Criteria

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
