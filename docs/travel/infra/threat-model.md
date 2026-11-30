# Threat model: travel app, MVP 1

Written 2026-11-29 in Stage 3a, for the SecOps line `threat-model` of ADR-009. Scope: the demo app as the PRD
describes it: guests with no account, rooms, seats, demo data only. Each threat names the requirement or limit that
answers it and the test that will prove it. A test listed here as "planned" does not exist yet; `release-gate`
checks for it at G5.

## What is worth protecting

| Asset | Why it matters |
|---|---|
| The trip record and its history | The product's promise is "one trusted record of a trip" (PRD, Summary). A forged or edited entry breaks it |
| The seat boundary | "Nobody decides their own request" and "Who may do what" (REQ-17) only hold if the server knows the seat |
| The model key and the model spend | The key is a secret; spend is capped at $20 a month (NL-12) |
| The free back end | 500 MB database, 50,000 monthly users, 200 live connections (Supabase Free plan); exhausting it takes the walkthrough down |
| The room's privacy | Nothing in a room is visible outside it (PRD, Terms: Room) |

## Who might attack, and how

| Id | Threat | Answered by | Proof (planned unless marked) |
|---|---|---|---|
| T-01 | A guest guesses another room's code and reads its trips | Room codes of 16 characters from a 32-letter alphabet, about 80 bits, made in the database (ADR-007): at that size a code can't be guessed at any rate a script can reach. The sign-in limit (NL-10) does not bound guesses, since one sign-in can try many codes | A test that a code is 16 characters from the alphabet and that a wrong code shows "This room has closed" (AC-10.5) |
| T-02 | A guest sends a request straight to the server to do what their seat may not do | Every write is a database function that checks the seat against "Who may do what" and the trip's status; tables accept no direct writes (ADR-009) | `rls-attack` test: every "no" cell (PM-01 to PM-20) sent straight to the server is refused and returns no data (AC-20.4) |
| T-03 | A guest claims another guest's seat | A seat is bound to the guest's sign-in id; a request names a seat the sign-in does not hold → refused | Same test, with a second guest's seat id |
| T-04 | A traveler forges or hides a policy flag | Flags are computed by the database at submit and kept with the submission; the browser never sends them (ADR-006) | A test that a submit carrying a flag field is ignored, and the stored flags equal PF-01 to PF-05 for the values |
| T-05 | Someone edits or deletes a decision, a history entry, a rule-log entry or a comment | No update or delete is granted on those tables to any seat; a trigger refuses them as well (PM-15) | `rls-attack` test for PM-15 |
| T-06 | A script runs up the model bill | Caps counted on the server before the call (NL-02, NL-03), automatic retries off, `max_tokens` 400, instructions under 1,500 tokens (ADR-003); worst month $4.65 | Cap tests AC-12.1 to AC-12.6, including a request sent straight to the function |
| T-07 | A script floods sign-ins or rooms to fill the free database | 30 new guests per hour per network address (NL-10); 24 seats per room (ADR-007); rooms and their guests deleted after 30 days (NL-09). Residual risk: many network addresses at once; accepted for a demo, CAPTCHA kept as the next step | Settings read back in `supabase-settings.json` (done, 2026-11-29); the room-close job's test |
| T-08 | Free text carries a script into another person's screen | React escapes text by default; no field is rendered as HTML; free text is limited to 500 characters on the server (NL-16) | A test that a reason containing `<script>` shows as text; a test that 501 characters are refused |
| T-09 | The model key reaches the browser or the repo | The key lives only in the Supabase project's secrets; `.env` is gitignored; the built app is scanned for key patterns before deploy | `check-secrets` script in CI (planned) |
| T-10 | A dependency with a known hole ships | `npm audit --audit-level=high` in CI and Dependabot alerts on the repo | CI log (planned) |
| T-11 | The model is told by pasted text to do something else | The model's only output is JSON fields that the app validates against RF and CF rules, and the traveler confirms each field; the model has no tools and sees no room data (AC-14.6) | A recorded answer with injected text, still validated field by field |

## Out of scope for MVP 1

Real personal data (none is collected), company sign-in (a non-goal), denial of service beyond the provider's own
limits, and attacks on GitHub, Supabase or the model provider themselves.
