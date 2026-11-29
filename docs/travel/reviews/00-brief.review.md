# Review: docs/travel/00-brief.md (v6)

**Status: Ready** · Fix 0 · Check 4 · Note 0 · reviewed 2026-11-28

Judgment criteria answered: 6 of 6.
Since last run: 3 new, 0 resolved.

## Check (4)

- **J2 · The evidence supports the size of the problem** — This break point is the reason for the app's policy checks, but nothing backs it: no source, no `confirm —` placeholder and no assumption row (A-01 covers only the steps, A-03 the wait, A-08 the reporting), and the cited guidelines say the approved booking tool or agency "will note preferred suppliers when booking", so the gate would accept an unowned claim that some check already happens at booking could undo.
  > nobody checks the trip against policy before booking
  Suggested: In "Where it breaks": nobody checks the trip against policy before booking (assumed, A-10)

New row under Assumptions to confirm:
| A-10 | Today nobody checks a trip against policy before it is booked: the approved agency or booking tool does not stop or flag an out-of-policy trip | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
- **J3 · Today's process is concrete** — Steps 1 to 3 are assumed and could describe any company, and step 4, the only step taken from the source, leaves out the tool the same source names for booking ("The approved online booking tool (e.g., GetThere, KDS, etc.) or travel agency"), so today's process reads as email, a spreadsheet and an agency while the guidelines show a booking tool exists; the handoff (A-05) and the email-and-spreadsheets premise (A-01) both depend on what that tool already does.
  > 4. The traveler books through "the agency approved by Global Travel".
  Suggested: 4. The traveler books through "the agency approved by Global Travel" or the "approved online booking tool (e.g., GetThere, KDS, etc.)" the guidelines also name (Guidelines, Preferred Travel Suppliers). Which one the team uses, and whether it already asks for approval: confirm — the panel (asked by Eugene Tarasov in the walkthrough), by 2026-12-04.
- **J6 · The riskiest assumption is visible** — A-01 is the premise the whole problem and the "How it works today" steps rest on, yet it is the only assumption owned by the product owner, who can restate the scenario but cannot say how a Walmart team works today; the panel can, so as written nobody who knows the answer is asked.
  > | A-01 | Today requests and approvals run on email and a team spreadsheet, as in the steps above (scenario premise, not measured) | Eugene Tarasov | 2026-12-04 |
  Suggested: | A-01 | Today requests and approvals run on email and a team spreadsheet, as in the steps above (scenario premise, not measured) | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |
- **J6 · The riskiest assumption is visible** — That managers will decide in the app instead of replying by email is an assumption a request-and-approval tool cannot survive without, and in v6 it is still only a risk line with no assumption id, owner or confirm-by date (gate G1 carried it to the PRD as condition C2, but the amended brief does not list it).
  > If managers keep approving by email, there are two records again and the spreadsheet comes back.
  Suggested: | A-09 | Managers record their decision in the app instead of replying by email, so the app becomes the only record of a trip | The panel, asked by Eugene Tarasov in the walkthrough | 2026-12-04 |

