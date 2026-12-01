/**
 * check-seed: the release check of G1 condition C1 / AC-09.6. Opens a scratch room in the database the variable names
 * (default: the TEST project, ADR-010), seeds it with seed_room(), computes M-01, M-02 and M-03 with the same functions
 * the org report uses, compares them with supabase/seed/expected.json (worked out by hand, DEP-12), and deletes the room.
 *
 *   npx tsx scripts/check-seed.ts [expected.json] [--env SUPABASE_TEST_DB_URL]
 *
 * Exit code: 0 every measure equals its recorded value · 1 a measure differs (each named) · 2 setup problem.
 */
import { readFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import pg from 'pg';

type Expected = { 'M-01': { shown: string; decisions: number }; 'M-02': { shown: string; booked: number; cleared_first: number };
  'M-03': { shown: string; finished: number; recorded: number }; waiting: number; by_status: Record<string, number> };

const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const scratchCode = () => Array.from(randomBytes(16), (b) => ALPHABET[b % 32]).join('');

export async function checkSeed(expectedPath = 'supabase/seed/expected.json', envName = 'SUPABASE_TEST_DB_URL'): Promise<{ code: number; out: string }> {
  const url = process.env[envName];
  if (!url) return { code: 2, out: `check-seed: ${envName} is not set` };
  let want: Expected;
  try { want = JSON.parse(readFileSync(expectedPath, 'utf8')); } catch (e) { return { code: 2, out: `check-seed: ${expectedPath} can't be read (${(e as Error).message})` }; }
  const db = new pg.Client({ connectionString: url.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  const code = scratchCode();
  try {
    const room = (await db.query(`insert into public.rooms (code, opened_by) values ($1, gen_random_uuid()) returning id, org_time_zone`, [code])).rows[0];
    await db.query('select public.seed_room($1)', [room.id]);
    await db.query('select public.flag_seeded($1)', [room.id]);
    const got = (await db.query(
      `select public.m01_events(h, $2) m01, public.m02_events(h, $2) m02,
              public.m03_events(h, (now() at time zone $2)::date, $2) m03,
              (select count(*) from public.trips where room_id = $1 and status = 'waiting')::int waiting,
              (select jsonb_object_agg(s, (select count(*) from public.trips t where t.room_id = $1 and t.status = s))
                 from unnest(array['waiting','cleared','declined','booked','cancelled']) s) by_status
         from (select public.room_trip_history($1) h) x`, [room.id, room.org_time_zone])).rows[0];
    const fails: string[] = [];
    const cmp = (measure: string, what: string, a: unknown, b: unknown) => {
      if (String(a) !== String(b)) fails.push(`FAIL ${measure}: ${what} computed ${a}, recorded ${b}`);
    };
    cmp('M-01', 'shown', got.m01.shown, want['M-01'].shown);
    cmp('M-01', 'decisions', got.m01.decisions, want['M-01'].decisions);
    cmp('M-02', 'shown', got.m02.shown, want['M-02'].shown);
    cmp('M-02', 'booked', got.m02.booked, want['M-02'].booked);
    cmp('M-02', 'cleared first', got.m02.cleared_first, want['M-02'].cleared_first);
    cmp('M-03', 'shown', got.m03.shown, want['M-03'].shown);
    cmp('M-03', 'finished', got.m03.finished, want['M-03'].finished);
    cmp('M-03', 'recorded', got.m03.recorded, want['M-03'].recorded);
    cmp('waiting', 'count', got.waiting, want.waiting);
    for (const [k, v] of Object.entries(want.by_status)) cmp('by status', k, got.by_status[k], v);
    const head = `check-seed: M-01 ${got.m01.shown} · M-02 ${got.m02.shown} · M-03 ${got.m03.shown}`;
    return fails.length ? { code: 1, out: [head, ...fails].join('\n') } : { code: 0, out: `${head} · equal to ${expectedPath}` };
  } finally {
    await db.query('delete from public.rooms where code = $1', [code]);
    await db.end();
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  const i = args.indexOf('--env');
  const envName = i >= 0 ? args[i + 1] : 'SUPABASE_TEST_DB_URL';
  const path = args.find((a, j) => !a.startsWith('--') && (i < 0 || j !== i + 1)) ?? 'supabase/seed/expected.json';
  checkSeed(path, envName).then(({ code, out }) => { (code ? console.error : console.log)(out); process.exit(code); },
    (e) => { console.error(`check-seed: ${(e as Error).message}`); process.exit(2); });
}
