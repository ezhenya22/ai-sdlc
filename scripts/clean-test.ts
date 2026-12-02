/**
 * clean-test: empty the TEST project of what old test runs left behind (ADR-010, read back 2026-12-02).
 *
 *   npx tsx scripts/clean-test.ts [--older-than-minutes 120] [--dry-run]
 *
 * Tests never delete the rooms and guests they create. By 2026-12-02 the test project held 23,594 guests and 44,785
 * trips, and the 2-second live-update check (NL-01) began to miss. This deletes every room opened more than
 * --older-than-minutes ago (its seats, trips and events go with it, on delete cascade), then every guest sign-in that
 * is older than the cutoff and no longer holds a seat: the same rule close_expired_rooms() uses after 30 days.
 * The cutoff (default 2 hours, longer than any full run) protects a run that is still going, here or in CI.
 *
 * Target: SUPABASE_TEST_DB_URL only. It refuses a connection string that names the live project, and it has no
 * option to name another variable. The connection string is never printed.
 * Exit code: 0 cleaned (or nothing to clean) · 2 setup problem or refused target.
 */
import pg from 'pg';

export const LIVE_REF = 'nmbvqcwzulhdktzhcpbf';   // the live project `ai-sdlc` (public in keepalive.yml)

/** Why this connection string must not be cleaned, or null when it may be. */
export function refuseTarget(url: string | undefined): string | null {
  if (!url) return 'SUPABASE_TEST_DB_URL is not set';
  if (url.includes(LIVE_REF)) return 'SUPABASE_TEST_DB_URL names the live project';
  return null;
}

export function cutoffMinutes(argv: string[]): number {
  const i = argv.indexOf('--older-than-minutes');
  const n = i > 0 ? Number(argv[i + 1]) : 120;
  if (!Number.isInteger(n) || n < 30) throw new Error('--older-than-minutes must be a whole number, 30 or more');
  return n;
}

export const COUNT = `select (select count(*) from public.rooms where opened_at < now() - make_interval(mins => $1))::int as rooms,
  (select count(*) from auth.users u where u.is_anonymous and u.created_at < now() - make_interval(mins => $1)
     and not exists (select 1 from public.seats s where s.user_id = u.id
       and s.room_id in (select id from public.rooms where opened_at >= now() - make_interval(mins => $1))))::int as guests`;
export const DELETE_ROOMS = 'delete from public.rooms where opened_at < now() - make_interval(mins => $1)';
export const DELETE_GUESTS = `delete from auth.users u where u.is_anonymous and u.created_at < now() - make_interval(mins => $1)
  and not exists (select 1 from public.seats s where s.user_id = u.id)`;

async function main(): Promise<number> {
  const url = process.env.SUPABASE_TEST_DB_URL;
  const refused = refuseTarget(url);
  if (refused) { console.error(`clean-test: ${refused}; nothing deleted`); return 2; }
  const mins = cutoffMinutes(process.argv);
  const client = new pg.Client({ connectionString: url!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await client.connect();
  try {
    if (process.argv.includes('--dry-run')) {
      const { rows: [c] } = await client.query(COUNT, [mins]);
      console.log(`clean-test (dry run): would delete ${c.rooms} rooms and about ${c.guests} guests older than ${mins} min`);
      return 0;
    }
    await client.query('begin');
    const rooms = (await client.query(DELETE_ROOMS, [mins])).rowCount ?? 0;
    const guests = (await client.query(DELETE_GUESTS, [mins])).rowCount ?? 0;
    await client.query('commit');
    console.log(`clean-test: deleted ${rooms} rooms and ${guests} guests older than ${mins} min (TEST project)`);
    return 0;
  } catch (e) {
    await client.query('rollback').catch(() => undefined);
    throw e;
  } finally { await client.end(); }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().then((code) => process.exit(code), (e) => { console.error(`clean-test: ${(e as Error).message}`); process.exit(2); });
}
