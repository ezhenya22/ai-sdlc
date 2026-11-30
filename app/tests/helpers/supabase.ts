import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import pg from 'pg';

// Test helpers for the TEST project only (ADR-010). The admin connection is the test database's owner and is used
// only to set up a case a guest can't (a room opened 30 days ago) and to read back what the server stored.
export function env(name: string): string {
  const v = process.env[name];
  if (!v) throw new Error(`${name} is not set: database tests run against the test project (ADR-010)`);
  return v;
}

/** A new guest: a fresh browser with its own anonymous sign-in. */
export async function guest(): Promise<SupabaseClient> {
  const c = createClient(env('SUPABASE_TEST_URL'), env('SUPABASE_TEST_PUBLISHABLE_KEY'), {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { error } = await c.auth.signInAnonymously();
  if (error) throw new Error(`anonymous sign-in failed: ${error.message}`);
  return c;
}

export async function admin<T>(fn: (db: pg.Client) => Promise<T>): Promise<T> {
  const db = new pg.Client({ connectionString: env('SUPABASE_TEST_DB_URL').replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try {
    return await fn(db);
  } finally {
    await db.end();
  }
}

export const ROOM_CODE = /^[0-9A-HJKMNP-TV-Z]{16}$/;   // ADR-007: 16 characters, 0-9 A-Z without I, L, O, U

/** Fills a room with invented seats held by made-up sign-ins until it holds `total` seats (test setup only). */
export async function fillRoom(code: string, total: number): Promise<void> {
  await admin((db) => db.query(
    `insert into public.seats (room_id, user_id, role, persona)
     select r.id, gen_random_uuid(), 'traveler', n || ' (demo)'
       from public.rooms r, unnest(public.guest_personas()) as n
      where r.code = $1 and n || ' (demo)' not in (select persona from public.seats s where s.room_id = r.id)
      limit greatest(0, $2 - (select count(*) from public.seats s join public.rooms r2 on r2.id = s.room_id where r2.code = $1))`,
    [code, total]));
}

export async function seatCount(code: string): Promise<number> {
  return admin(async (db) => (await db.query(
    'select count(*)::int as n from public.seats s join public.rooms r on r.id = s.room_id where r.code = $1', [code])).rows[0].n);
}
