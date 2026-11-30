# supabase/

| Path | What |
|---|---|
| `migrations/` | SQL, applied in file-name order. Every write the app makes is one database function here (ADR-009); tables grant no insert, update or delete to `anon` or `authenticated`. |
| `functions/extract/` | The one Edge Function: calls Claude Haiku for extraction only (ADR-003). A stub until a story needs it. |
| `ops/` | Run-once operations on the live project, kept for the record. |

Where migrations run (ADR-010): CI applies them to the **test** project (`ai-sdlc-test`) with `npm run migrate:test`
(reads `SUPABASE_TEST_DB_URL`). They reach the **live** project only at the deploy step, on the owner's word.
Applied files are listed in `ops.applied_migrations`; an applied file whose content changed is refused.
