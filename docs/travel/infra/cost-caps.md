# Cost caps (ADR-009 CloudOps cost-caps, DEP-07)

Read back by the owner, Eugene Tarasov, on 2026-12-03 ~1:18 PM PT, from the Claude Console
"Spend limits" page (his screenshot, Desktop/Screenshot 2026-12-03 at 13.18.20.png, not committed).

| Item | Read back |
|---|---|
| Organization monthly spend limit | **$20** |
| Organization email notification | all admins at $10 monthly spend |
| Workspace "Default" (holds the app's API key) | no own limit: "Not set. The organization's limit of $20 applies." |
| Spent this month | $0.00, resets Jan 1, 2027 (UTC) |

Result: the model spend is capped at $20 a month or less, as ADR-009 requires. No change was made.

Supabase: both projects (TEST, LIVE) stay on the Free plan, which has no bill that can grow. This part is not
read back from the API: the Management API token here lacks `organizations_read` (checked 2026-12-03).
