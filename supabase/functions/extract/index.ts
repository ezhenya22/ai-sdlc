// Edge Function `extract` (ADR-003, ADR-009): the one place the app reaches the model, for extraction only.
// STUB (DEP-02 scaffolding): it answers 501 and makes no model call. The story that needs extraction fills it in, and
// must keep these four conditions the build enforces (ADR-003):
//   1. the model id is pinned to MODEL below;
//   2. max_tokens is MAX_TOKENS;
//   3. the instructions stay under 1,500 tokens;
//   4. a call is counted against the caps in the database BEFORE it is sent (10 per guest, 200 a day), with the
//      client's automatic retries turned off, so a timeout or a retry never makes more calls than the cap.
// The key is read from the project's secrets (ANTHROPIC_API_KEY), never from the request, never logged.
// The function returns fields only; code in the app validates them and the person confirms them.

export const MODEL = 'claude-haiku-5-5';
export const MAX_TOKENS = 400;

Deno.serve((req: Request) => {
  if (req.method === 'OPTIONS') return new Response(null, { status: 204 });
  return new Response(JSON.stringify({ error: 'not built yet', model: MODEL }), {
    status: 501,
    headers: { 'content-type': 'application/json' },
  });
});
