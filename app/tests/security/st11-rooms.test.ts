import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest, ROOM_CODE } from '../helpers/supabase';

// ST-11 server cases, sent straight to the test project (ADR-010). Names start with their AC id (sdlc/ids.md).
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});

async function openRoom() {
  const g = await guest();
  const { data, error } = await g.rpc('open_room', { p_request: randomUUID() });
  expect(error).toBeNull();
  opened.push(data.code);
  return { g, room: data as { code: string; seat_id: string; role: string; persona: string; org_rule: string } };
}

describe('ST-11 Open a room and invite others (server)', () => {
  test('AC-11.1 a new room gets its own seeded history, the opener holds the org-leader seat, rule is approval required', async () => {
    const { g, room } = await openRoom();
    expect(room.code).toMatch(ROOM_CODE);
    expect(room.role).toBe('org_leader');
    expect(room.persona).toMatch(/^[A-Z][a-z]+ \(demo\)$/);
    expect(room.org_rule).toBe('approval_required');

    const { data: user } = await g.auth.getUser();
    const facts = await admin(async (db) => (await db.query(
      `select r.org_rule, r.opened_by,
              (select count(*) from public.trips t where t.room_id = r.id)::int as trips,
              (select count(*) from public.trips t where t.room_id = r.id and not t.seeded)::int as not_seeded,
              (select count(*) from public.trips t where t.room_id = r.id and t.status = 'waiting')::int as undecided,
              (select count(*) from public.trips t where t.room_id = r.id and t.start_date >= current_date)::int as not_passed,
              (select count(*) from public.trip_events e where e.room_id = r.id)::int as events,
              (select count(*) from public.seats s where s.room_id = r.id and s.role = 'org_leader')::int as leaders
         from public.rooms r where r.code = $1`, [room.code])).rows[0]);
    expect(facts.org_rule).toBe('approval_required');
    expect(facts.opened_by).toBe(user.user!.id);
    expect(facts.trips).toBeGreaterThan(0);
    expect(facts).toMatchObject({ not_seeded: 0, undecided: 0, not_passed: 0, leaders: 1 });
    expect(facts.events).toBeGreaterThanOrEqual(facts.trips * 2);   // each seeded trip: submitted + a decision

    // the same request sent twice (a retry after a lost reply) opens one room, not two (PRD Reliability, ADR-009)
    const key = randomUUID();
    const first = await g.rpc('open_room', { p_request: key });
    const again = await g.rpc('open_room', { p_request: key });
    opened.push(first.data.code);
    expect(again.data).toEqual(first.data);
    const rooms = await admin(async (db) => (await db.query('select count(*)::int as n from public.rooms where opened_by = $1', [user.user!.id])).rows[0].n);
    expect(rooms).toBe(2);

    // its OWN history: a second room gets a second copy, and neither room sees the other's rows
    const other = await openRoom();
    expect(other.room.code).not.toBe(room.code);
    const { data: mine } = await g.from('rooms').select('code');
    expect(mine!.map((r) => r.code).sort()).toEqual([room.code, first.data.code].sort());
  });

  test('AC-11.3 the org-leader seat is never given to a guest who joined by link, and a direct request is refused', async () => {
    const { room } = await openRoom();
    const joiner = await guest();
    const asked = await joiner.rpc('take_seat', { p_code: room.code, p_role: 'org_leader', p_request: randomUUID() });
    expect(asked.data).toBeNull();
    expect(asked.error?.message).toBe('seat_not_offered');

    const direct = await joiner.from('seats').insert({ role: 'org_leader', persona: 'Mallory (demo)' });
    expect(direct.error).not.toBeNull();

    const key = randomUUID();
    const took = await joiner.rpc('take_seat', { p_code: room.code, p_role: 'traveler', p_request: key });
    expect(took.error).toBeNull();
    expect(took.data.role).toBe('traveler');
    const retried = await joiner.rpc('take_seat', { p_code: room.code, p_role: 'traveler', p_request: key });
    expect(retried.data).toEqual(took.data);                          // a retry takes no second seat
    const leaders = await admin(async (db) => (await db.query(
      `select count(*)::int as n from public.seats s join public.rooms r on r.id = s.room_id where r.code = $1 and s.role = 'org_leader'`,
      [room.code])).rows[0].n);
    expect(leaders).toBe(1);
    const seats = await admin(async (db) => (await db.query(
      `select count(*)::int as n from public.seats s join public.rooms r on r.id = s.room_id where r.code = $1`, [room.code])).rows[0].n);
    expect(seats).toBe(2);                                             // the opener's and one Traveler seat
  });

  test('AC-11.4 NL-09 a room opened 30 days ago reads closed and its trips, personas and history are deleted', async () => {
    const { room } = await openRoom();
    const joiner = await guest();
    expect((await joiner.rpc('take_seat', { p_code: room.code, p_role: 'manager', p_request: randomUUID() })).error).toBeNull();

    await admin((db) => db.query(`update public.rooms set opened_at = now() - interval '30 days' + interval '1 minute' where code = $1`, [room.code]));
    expect((await joiner.rpc('room_status', { p_code: room.code })).data).toBe('open');   // a minute short of 30 days

    await admin((db) => db.query(`update public.rooms set opened_at = now() - interval '30 days' where code = $1`, [room.code]));
    const status = await joiner.rpc('room_status', { p_code: room.code });
    expect(status.data).toBe('expired');
    const left = await admin(async (db) => (await db.query(
      `select (select count(*) from public.rooms where code = $1)::int as rooms,
              (select count(*) from public.trips t where not exists (select 1 from public.rooms r where r.id = t.room_id))::int as orphan_trips,
              (select count(*) from public.seats s where not exists (select 1 from public.rooms r where r.id = s.room_id))::int as orphan_seats,
              (select count(*) from public.trip_events e where not exists (select 1 from public.rooms r where r.id = e.room_id))::int as orphan_events`,
      [room.code])).rows[0]);
    expect(left).toEqual({ rooms: 0, orphan_trips: 0, orphan_seats: 0, orphan_events: 0 });
    expect((await joiner.rpc('take_seat', { p_code: room.code, p_role: 'traveler', p_request: randomUUID() })).error?.message).toBe('room_closed');
  });

  test('AC-11.4 NL-09 the guest who opens the closed link keeps their own sign-in, so the opener can open a new room and keep it', async () => {
    const { g, room } = await openRoom();
    const { data: user } = await g.auth.getUser();
    await admin((db) => db.query(`update public.rooms set opened_at = now() - interval '30 days' where code = $1`, [room.code]));
    const status = await g.rpc('room_status', { p_code: room.code });
    expect(status.data).toBe('expired');                               // closed by this very call: the st11-closed screen
    expect((await g.rpc('room_status', { p_code: room.code })).data).toBe('closed');   // later, closed or never existed
    const alive = await admin(async (db) => (await db.query('select count(*)::int as n from auth.users where id = $1', [user.user!.id])).rows[0].n);
    expect(alive).toBe(1);
    const again = await g.rpc('open_room', { p_request: randomUUID() });
    expect(again.error).toBeNull();
    opened.push(again.data.code);
    const { data: mine } = await g.from('rooms').select('code');
    expect(mine!.map((r) => r.code)).toEqual([again.data.code]);
  });

  test('AC-11.2 PM-20 the invite screen is a screen rule: a Traveler or Manager seat already reads everything it would show, and no server call serves it', async () => {
    // PM-20 refuses a screen, not data (rubric J3, screen-rule exception): the invite screen shows the room link, built
    // from the room code, which every seat in the room reads through row-level security. The refusal itself is proved on
    // screen (app/e2e/st11-room.spec.ts, the PM-20 case); this proves the premise on the server.
    const { room } = await openRoom();
    for (const role of ['traveler', 'manager']) {
      const g = await guest();
      expect((await g.rpc('take_seat', { p_code: room.code, p_role: role, p_request: randomUUID() })).error).toBeNull();
      const { data } = await g.from('rooms').select('code');
      expect(data!.map((r) => r.code)).toEqual([room.code]);
    }
    const invite = await admin(async (db) => (await db.query(
      `select count(*)::int as n from pg_proc p join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.proname ilike '%invite%'`)).rows[0].n);
    expect(invite).toBe(0);
  });
});
