---
doc_type: adr
app: travel
id: ADR-003
title: Use Claude Haiku 5.5 for extraction only, pinned, with the worst month bounded in code
kind: tool-choice
version: 1
status: approved
approved_on: 2026-11-29
owner: Eugene Tarasov (product owner)
prd: docs/travel/01-prd.md
sources:
  - docs/travel/01-prd.md
  - https://platform.claude.com/docs/en/about-claude/pricing
  - https://platform.claude.com/docs/en/about-claude/model-deprecations
---

# ADR-003 — Use Claude Haiku 5.5 for extraction only, pinned, with the worst month bounded in code

## Context
REQ-13 (Should) and REQ-14 (Could) let a model turn a typed sentence or a pasted agency reply into form fields the
traveler confirms; the model "never approves, scores, flags or reads policy". REQ-11 caps the calls: 10 per guest and
200 for all rooms per UTC day (NL-02, NL-03), on text of 1 to 500 and 1 to 4,000 characters (NL-04, NL-05), and the
brief caps model spend at $20 a month (NL-12). Q-11 asks whether those caps keep the worst month under $20 at the
current price list. Prices were read on 2026-11-29 from the vendor's pricing page, not recalled.
Only Claude models are weighed: the owner chose a Claude model for the app on 2026-11-23 (plan approval), the model
account with its spend limit already exists (PRD, Dependencies), and one vendor keeps one key and one bill. Another
vendor's small model would be a new account, key and price check; it is a fair alternative this record does not price.

## Options
| Option | Worst month at the caps (NL-12: $20) | Fields as JSON the app validates | Retirement after the walkthrough | Shows "the model extracts, code decides" |
|---|---|---|---|---|
| A. Claude Haiku 5.5 (`claude-haiku-5-5`), pinned | $4.65 (working below) | Yes | "Not sooner than October 7, 2027" | Yes |
| B. Claude Haiku 4.5 | $46.50: over the limit unless the caps are cut to well under half | Yes | "Not sooner than October 15, 2026", a date already passed | Yes |
| C. No model: every form is filled by hand (the no-build option) | $0 | n/a: nothing to extract | n/a: no model | No: nothing for code to check |

**The worst month, worked out (Q-11).** Every number is a bound the code enforces, except the prices.

| Step | Value | Where it comes from |
|---|---|---|
| Calls in a month | 200 a day × 31 days = 6,200 | NL-03; the per-guest cap (NL-02) can only lower it |
| Input per call, at most | 4,000 tokens of pasted text + 1,500 tokens of instructions = 5,500 tokens | NL-05, counting one token per character (the safe bound; the vendor notes that newer models "produce approximately 30% more tokens for the same text"); the 1,500-token instructions limit is a test in the build |
| Output per call, at most | 400 tokens | `max_tokens` set in the Edge Function |
| Price | $0.10 per million input tokens, $0.50 per million output tokens (Haiku 5.5, prompts up to 100,000 tokens) | platform.claude.com/docs/en/about-claude/pricing, read 2026-11-29 |
| One call, at most | 5,500 × $0.10 / 1,000,000 + 400 × $0.50 / 1,000,000 = $0.00055 + $0.00020 = $0.00075 | computed |
| Worst month | 6,200 × $0.00075 = **$4.65**, 23% of the $20 limit | computed |
| Same month on Haiku 4.5 ($1 / $5 per million) | 6,200 × $0.0075 = **$46.50** | computed from the same page |

## Decision
**Chosen: A.** Claude Haiku 5.5, pinned by id: at the caps its worst month is $4.65, so the answer to Q-11 is yes,
on four conditions the build enforces: the id is pinned to `claude-haiku-5-5`; `max_tokens` is 400; the instructions
stay under 1,500 tokens; and a call is counted before it is sent, with the client's automatic retries turned off, so
a timeout or a retry can never make more calls than the cap.

## Door and cost to reverse
- Door: two-way. The model is one pinned id in one Edge Function, and the tests replay recorded answers instead of
  calling the model.
- Cost to reverse: about 45 minutes — change the id, re-record the answers ST-14 and ST-15 replay (about 30 minutes
  of agent time with live calls), rerun the tests, and the owner checks the new recorded answers (about 15 minutes).
  Claude's estimate; basis: the size of the change, no measured run yet.

## Consequences
- Easier: the spend is bounded by code, not by hope: the worst month is computed from the caps, and a test fails if
  the instructions grow past 1,500 tokens.
- Easier: tests never depend on a live model, so a slow or capped model cannot fail the build.
- Harder: how well Haiku 5.5 reads a real agency reply is not measured until the recorded answers are made in Stage 5
  (due 2026-12-02 under Dependencies).
- Harder: B is ruled out without lower caps, and a future price change can break the bound: the price is read again at
  release.
- Revisit when: the pricing page changes the Haiku 5.5 price, a cap in NL-02 to NL-05 changes, the recorded answers
  show the fields are read wrong, or the model's retirement date moves before the walkthrough.

## Requirements served
- REQ-11 — the four conditions above make the cap a hard bound on spend, not only on calls.
- REQ-13 — the model reads the traveler's sentence into fields the traveler confirms.
- REQ-14 — the model reads the pasted agency reply into the confirmation fields.

## Why this tool
| Question | Answer |
|---|---|
| Job | Turn one typed sentence into destination, dates, reason and cost, or one pasted agency reply into reference, booked date and total, as JSON the app validates field by field; nothing else |
| Needs | Returns the fields as JSON · answers within 8 seconds (NL-06, measured in Stage 5) · 6,200 calls of 5,500 tokens in and 400 out stay under $20 a month · not retired before the walkthrough · called only from the server, with the key there |
| Runner-up | C, no model: every form already works by hand, but REQ-13 tests assumption A-11 (asking in the app is as quick as an email), and without a model there is nothing for code to check |
| Lock-in and exit | Low: one id, one prompt, the recorded answers. Exit: change the id and re-record (about 45 minutes, above) |
| Cost | $0.10 per million input tokens and $0.50 per million output tokens for prompts up to 100,000 tokens (platform.claude.com/docs/en/about-claude/pricing, 2026-11-29); worst month at the caps $4.65 |
