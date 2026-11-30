# Judgment criteria: prototype (`doc_type: prototype`)

The criteria are build-prototype's (`build-prototype/reference/review_rules.md`: same ids, same words). This copy is
the one the fresh-context reviewer loads and the one `check_doc.py` reads. The rule pass
(`build-prototype/tools/check_prototype.py`, rules PT01–PT10 and the common C03, C04) already covers ids, story
coverage, links, network calls, demo data, brand and the walkthrough's shape. These criteria cover what code can't
judge.

## What to read

`WALKTHROUGH.md`, **every page of the prototype** (`index.html` and any other `.html` file in the folder), the PRD and
the wireframes the walkthrough's header names. Walk each path in the walkthrough against the screens it names.

## How to answer

One judgment per criterion. Every judgment has a verdict and a quote:

- **pass**: the prototype meets the criterion. Quote the passage the pass rests on. If the criterion does not apply,
  it is still a pass: quote the line that shows why, and say so in `finding`.
- **check**: worth a second look before the gate. Quote the passage, say in one sentence what is wrong and why it
  matters at the gate (`finding`), and give paste-ready replacement text (`suggested`).
- **fix**: the gate should send it back. Same three fields as a check.

Every quote is copied word for word from `WALKTHROUGH.md` or from a page of the prototype (its source, or the text a
person reads on the screen), and is at least 12 characters and 2 words long. The script rejects a quote it can't find
there. A rejected judgment leaves its criterion unanswered, and an unanswered criterion is never Ready: fix the quote
or change the verdict, then merge again. Judge the prototype, never the product idea.

## Criteria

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
