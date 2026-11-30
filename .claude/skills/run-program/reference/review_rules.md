# Review rules: program plan and rollout

Two layers, the same split as `review-doc`. **Rules** are decided by code (`tools/check_plan.py` for
`program/plan.yaml`, `tools/check_rollout.py` for `docs/<app>/05-rollout.md`); the same file and date always give the
same findings. **Judgment criteria** (J1…J10) cover what code can't decide; the model answers them, and every verdict,
a pass included, must quote the plan or the rollout word for word, which `check_plan.py --judgments` verifies.

Grades: **Fix** = the gate sends it back · **Check** = worth a look before the gate · **Note** = for information.
G4 needs 0 Fix on the plan; G5 needs 0 Fix on the rollout.

## Plan rules (PR) — `check_plan.py`

| Id | Grade | Fires when | Why it matters |
|---|---|---|---|
| PR01 | Fix | `program`, `product`, `go_live`, `workstreams` or `milestones` is missing | The tools have nothing to compute from |
| PR02 | Fix | An id is not `WS-nn`, `MS-nn`, `DEP-nn`, `CR-nn` (stories `ST-nn`), is used twice, or a CR reuses one | Ids are never reused; traces break otherwise |
| PR03 | Fix | A workstream or milestone has no owner (blank, TBD or `<placeholder>`) | Nobody is accountable for the date |
| PR04 | Fix | A milestone has more than one owner (a list, or "and", "&", "/", "+", ";") | Two owners means no owner. A comma is allowed inside a role name |
| PR05 | Fix | A time zone is not an IANA name (CST, IST are refused) or working hours are not `HH:MM-HH:MM` | Nudges go out at the owner's local morning; abbreviations are ambiguous |
| PR06 | Fix | An uncommitted date is shown as a date: a date that is not `YYYY-MM-DD` ("late June"), a date and an `open:` together, neither, an `open:` not in confirm form, or a promise that is neither a date nor a confirm | An uncommitted date is never drawn as a date |
| PR07 | Fix | A reference names an id that does not exist (workstream, `after`, `blocks`, `from`, `owed_to`, `go_live`, a CR change) | Unknown ids silently drop out of the critical path |
| PR08 | Fix | Milestones wait on each other in a loop | No schedule exists; the tools stop |
| PR09 | Fix | An unresolved dependency's promise sits after its need date; slip = promise minus need, in days | The waiting team will be late unless someone decides |
| PR10 | Fix | A dependency has no `from`, `owed_to`, `what` or `need` date, an unknown status, or a team owes itself | It can't be worded "owed to <team>, needed <date>" |
| PR11 | Fix | A milestone's date is earlier than a predecessor's date (milestone date or need date) | The plan contradicts itself |
| PR12 | Check | An unresolved dependency has no promise at all (not even `confirm — who, by when`) | The owing team hasn't been asked |
| PR13 | Check | An owner or `raised_by` contains no role word, or an @ (reads like a person) | Roles, not people: the plan outlives reorganizations and stays publishable |
| PR14 | Check | A `confirm — who, by <date>` in the plan is past its date | An unanswered question is now late |
| PR15 | Check | A dependency blocks no milestone | It can never show on the critical path |
| PR16 | Check | The go-live milestone, or anything it waits on, has no committed date | The go-live forecast is a floor, not a date |
| PR17 | Note | `as_of` is set | Fine in a seed or fixture; a live plan uses the real date |
| PR18 | Fix | A change request lacks title, `raised_by`, `raised` date, a known status or a valid `changes` list | Its impact can't be computed |
| PR19 | Check | A CR is approved, applied or rejected with no `decided_by` and `decided` date | A decision with no decider can't be traced to the owner's words |
| PR20 | Fix | A done, resolved, decided or gate date sits after today (the plan or a gate record under `docs/<app>/gates/`) | Nothing is finished in the future; a date like that is a typo or a wish |
| PR21 | Check | A milestone that go-live does not wait on and that does not come after go-live | It has no float and can never show on the critical path |
| PR22 | Fix | A field has the wrong shape (a list where one value belongs, a mapping where a date belongs) | The tools ignored the value; the plan says less than it seems to |
| PR23 | Check | A dated, unfinished milestone that go-live waits on, that is not a gate and lists no stories, has 0 planned days (its date minus its latest predecessor's date, a dependency's need date included). Story milestones are not counted: at agent pace several stories share a day on purpose | Work added before it moves nothing, so a change request reads "no change". Added 2026-11-30 after CR-01: "CR-01 adds a 1-day story before UAT and change_impact prints no go-live change, because the plan gives UAT 0 days" |

## Rollout rules (RO) — `check_rollout.py`

| Id | Grade | Fires when |
|---|---|---|
| RO01 | Fix | No header, or the header lacks `doc_type: rollout`, `app`, `version`, `status` or `owner` |
| RO02 | Fix | A section from the template is missing: Pilot org, Comms, Training, Metric baseline and target, Feedback loop, Go / no-go for the next wave, Rollback, Open questions |
| RO03 | Fix | A section is empty, a table cell is blank, or a blank marker appears (TBD, TODO, TBC, XXX, ???, `<placeholder>`) |
| RO04 | Fix | A `confirm —` placeholder lacks its owner or its `YYYY-MM-DD` date |
| RO05 | Fix | The metric table has no row, or a row lacks an `M-nn` id, a baseline or a target |
| RO06 | Fix | A Comms or Training row has no When (a date or a confirm) or no Owner |
| RO07 | Check | A go / no-go threshold has no number and cites no `M-nn` |
| RO08 | Check | A confirm-by date in the rollout has passed |

## Judgment criteria

Verdicts: **pass**, **check** or **fix**. Every verdict needs a `quote` copied word for word from the plan or the
rollout (case, line breaks and curly quotes aside), at least 12 characters and 2 words so it points at one place: for
a pass, the passage it rests on. A check or fix also needs a one-sentence `finding` and paste-ready `suggested` text.
Each criterion is answered once. Judge the plan, never the product bet.

*Rule since 2026-11-30, the same as review-doc's.* Before, a pass needed no quote here and an exact match, while
review-doc's program type asked a quote on every verdict: "The same reviewer JSON was accepted by one and 7 of 10
rejected by the other" (sdlc/corrections.jsonl, Stage 4). One rule now, so one judgment file passes both or neither.

### J1 · Every team that owes work has a workstream
Fix when a team the plan relies on appears only inside a dependency's text or not at all (for example, the ADRs need
hosting or a security review, but there is no CloudOps or SecOps workstream). Check when one workstream covers two teams
in different time zones.

### J2 · Owners are roles that can actually deliver the date
Check when an owner role can't control the outcome it owns (a QA lead owning "stories built"). Fix when an owner is a
named person; PR13 only catches the obvious cases.

### J3 · Milestones are outcomes someone can see, not activities
Check when a milestone title is an activity ("work on approvals", "continue testing"). A milestone says what is true
when it is done: "Delegated approval accepted", "UAT pass".

### J4 · Dependencies are specific enough to deliver and to check
Check when `what` can't be verified on the need date ("support from platform"). It should name the thing handed over.

### J5 · Need dates leave room
Check when a need date equals the date of the milestone that uses it, with no time for the waiting team to use what it
receives.

### J6 · Every date has a source
Fix when a date reads as guessed (no team promised it and the plan has no `open:` for it). Dates come from the owning
team's promise or the owner's words; anything else is `confirm — <who>, by <date>`.

### J7 · Change requests carry the owner's decision, and nothing new is hidden in milestones
Fix when scope appears in milestones after G4 without a `CR-nn`. Check when an approved CR has no quote of the owner's
words in its gate or CR record.

### J8 · The pilot is small, reversible and dated
Check when the pilot has no end date, covers everyone at once, or has no rollback that names who decides and how fast.

### J9 · Comms and training reach the people who change how they work, in their time zones
Check when a role that changes behavior (for travel: travelers and managers) gets no message or no training, or when a
live session is offered in one time zone only for a multi-zone audience.

### J10 · Feedback has an owner, a cadence and a destination
Check when feedback has no reader role or cadence, or does not say where it lands (a bug, a correction in
`sdlc/corrections.jsonl`, or a change request).
