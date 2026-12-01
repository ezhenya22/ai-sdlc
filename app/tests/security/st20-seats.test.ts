import { afterAll, beforeAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import type { SupabaseClient } from '@supabase/supabase-js';
import { admin, env, guest } from '../helpers/supabase';
import { orgDay, validTrip } from '../helpers/trips';

// ST-20, the row-level-security attack test (DEP-04): every "no" cell of "Who may do what" (PM-01 to PM-20) sent
// straight to the server is refused, nothing changes and no data comes back (AC-20.4); another traveler's trip is
// refused to an "own" seat (AC-20.2); an allowed action is never refused on account of the seat (AC-20.3).
// Each guest is a separate anonymous sign-in, as a separate browser would be. The admin connection only sets up and
// reads back. Rows with no screen or no function in MVP 1 (comments, the rule log, change, cancel, the assistant) are
// proven here on the tables and the function list themselves.

type Seat = { seat_id: string; persona: string };
type Room = { code: string; room_id: string; org: Seat; orgC: SupabaseClient; t: Seat; tC: SupabaseClient; t2: Seat; t2C: SupabaseClient; m: Seat; mC: SupabaseClient };
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});

async function seatIn(code: string, role: 'traveler' | 'manager') {
  const c = await guest();
  const s = (await c.rpc('take_seat', { p_code: code, p_role: role, p_request: randomUUID() })).data as Seat;
  return { c, s };
}
async function room(): Promise<Room> {
  const orgC = await guest();
  const r = (await orgC.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(r.code);
  const room_id = await admin(async (db) => (await db.query('select id from public.rooms where code = $1', [r.code])).rows[0].id as string);
  const a = await seatIn(r.code, 'traveler'); const b = await seatIn(r.code, 'traveler'); const m = await seatIn(r.code, 'manager');
  return { code: r.code, room_id, org: r, orgC, t: a.s, tC: a.c, t2: b.s, t2C: b.c, m: m.s, mC: m.c };
}

let A: Room, B: Room;
beforeAll(async () => { [A, B] = await Promise.all([room(), room()]); }, 60000);

const version = (id: string) => admin(async (db) => (await db.query('select version from public.trips where id = $1', [id])).rows[0].version as number);
async function waiting(r: Room, c = r.tC, s = r.t) {
  const res = await c.rpc('submit_trip', { p_seat: s.seat_id, p_request: randomUUID(), p_trip: validTrip() });
  expect(res.error).toBeNull();
  return res.data.trip_id as string;
}
async function cleared(r: Room, c = r.tC, s = r.t) {
  const id = await waiting(r, c, s);
  expect((await r.mC.rpc('decide_trip', { p_seat: r.m.seat_id, p_trip: id, p_decision: 'approve', p_reason: null, p_version: await version(id), p_request: randomUUID() })).error).toBeNull();
  return id;
}
async function booked(r: Room) {
  const id = await cleared(r);
  expect((await book(r.tC, r.t, id)).error).toBeNull();
  return id;
}
const decide = (c: SupabaseClient, s: Seat, id: string, v: number, d = 'approve') =>
  c.rpc('decide_trip', { p_seat: s.seat_id, p_trip: id, p_decision: d, p_reason: d === 'decline' ? 'Not this quarter' : null, p_version: v, p_request: randomUUID() });
const book = (c: SupabaseClient, s: Seat, id: string) =>
  c.rpc('record_booking', { p_seat: s.seat_id, p_trip: id, p_request: randomUUID(), p_values: { reference: 'DEMO-AB12CD', booked_date: orgDay(0), total: 950 } });
const resubmit = (c: SupabaseClient, s: Seat, id: string) =>
  c.rpc('resubmit_trip', { p_seat: s.seat_id, p_trip: id, p_request: randomUUID(), p_values: validTrip() });
const declinedTrip = async (r: Room) => { const id = await waiting(r); expect((await decide(r.mC, r.m, id, await version(id), 'decline')).error).toBeNull(); return id; };

/** Everything the server holds about a trip, read by the admin: "nothing changes" compares two of these. */
const state = (id: string) => admin(async (db) => (await db.query(
  `select to_jsonb(t) as trip, (select coalesce(jsonb_agg(to_jsonb(e) order by e.at, e.id), '[]') from public.trip_events e where e.trip_id = t.id) as events
     from public.trips t where t.id = $1`, [id])).rows[0]);
const tripCount = (roomId: string) => admin(async (db) => (await db.query('select count(*)::int as n from public.trips where room_id = $1', [roomId])).rows[0].n as number);
const seededTrip = (r: Room) => admin(async (db) => (await db.query('select id from public.trips where room_id = $1 and seeded order by id limit 1', [r.room_id])).rows[0].id as string);
// Every read and direct write names the acting seat in the x-seat header, as the app does (acting_seat()); without it
// nothing is readable at all, and a "reads nothing" test would pass for the wrong reason.
const from = (c: SupabaseClient, s: Seat, table: string) => ({
  select: (cols = '*') => c.from(table).select(cols).setHeader('x-seat', s.seat_id),
  update: (v: Record<string, unknown>) => c.from(table).update(v).setHeader('x-seat', s.seat_id),
  delete: () => c.from(table).delete().setHeader('x-seat', s.seat_id),
  insert: (v: Record<string, unknown>) => c.from(table).insert(v).setHeader('x-seat', s.seat_id),
});
const readTrip = async (c: SupabaseClient, s: Seat, id: string) => (await from(c, s, 'trips').select().eq('id', id)).data ?? [];
const readEvents = async (c: SupabaseClient, s: Seat, id: string) => (await from(c, s, 'trip_events').select().eq('trip_id', id)).data ?? [];
const refusedWith = (r: { error: { message: string } | null; data: unknown }, code = 'seat_refused') => {
  expect(r.error?.message).toBe(code);
  expect(r.data).toBeNull();
};
/** A direct table write is refused: either an error or no row touched; the caller then checks nothing changed. */
async function tryWrites(c: SupabaseClient, s: Seat, id: string) {
  await from(c, s, 'trips').update({ status: 'cancelled', destination: 'Changed' }).eq('id', id);
  await from(c, s, 'trips').delete().eq('id', id);
  await from(c, s, 'trip_events').update({ reason: 'edited' }).eq('trip_id', id);
  await from(c, s, 'trip_events').delete().eq('trip_id', id);
}
const functionNames = () => admin(async (db) => (await db.query(
  `select p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')`)).rows.map((x) => x.proname as string));
const callExtract = async (c: SupabaseClient) => {
  const token = (await c.auth.getSession()).data.session!.access_token;
  const res = await fetch(`${env('SUPABASE_TEST_URL')}/functions/v1/extract`, {
    method: 'POST', headers: { authorization: `Bearer ${token}`, apikey: env('SUPABASE_TEST_PUBLISHABLE_KEY'), 'content-type': 'application/json' },
    body: JSON.stringify({ kind: 'trip', text: 'London 8 to 11 December, business class' }),
  });
  return { ok: res.ok, body: await res.text() };
};

describe('ST-20 a "no" cell sent straight to the server is refused (AC-20.4)', () => {
  test('AC-20.4 PM-01 the Org leader reads no trip, no history and no decision', async () => {
    const id = await cleared(A);
    expect(await readTrip(A.orgC, A.org, id)).toEqual([]);
    expect(await readEvents(A.orgC, A.org, id)).toEqual([]);
    expect((await from(A.orgC, A.org, 'trips').select('id').eq('room_id', A.room_id)).data).toEqual([]);
    expect((await readTrip(A.tC, A.t, id)).length).toBe(1);                                    // control: the query works
    expect((await readEvents(A.mC, A.m, id)).length).toBeGreaterThan(0);
  });
  test('AC-20.4 PM-02 a Manager or the Org leader cannot submit or resubmit a trip', async () => {
    const before = await tripCount(A.room_id);
    refusedWith(await A.mC.rpc('submit_trip', { p_seat: A.m.seat_id, p_request: randomUUID(), p_trip: validTrip() }));
    refusedWith(await A.orgC.rpc('submit_trip', { p_seat: A.org.seat_id, p_request: randomUUID(), p_trip: validTrip() }));
    expect(await tripCount(A.room_id)).toBe(before);
    const id = await declinedTrip(A); const s = await state(id);
    refusedWith(await resubmit(A.mC, A.m, id));
    refusedWith(await resubmit(A.orgC, A.org, id));
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-03 a Manager or the Org leader cannot change or cancel a trip: no function offers it and a direct write changes nothing', async () => {
    const fns = await functionNames();
    expect(fns.filter((f) => /change|cancel/.test(f))).toEqual([]);                          // ST-13 and ST-19 wait
    const id = await cleared(A); const s = await state(id);
    await tryWrites(A.mC, A.m, id); await tryWrites(A.orgC, A.org, id);
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-04 a Traveler or the Org leader cannot approve or decline a waiting trip', async () => {
    const id = await waiting(A); const s = await state(id); const v = await version(id);
    refusedWith(await decide(A.tC, A.t, id, v));
    refusedWith(await decide(A.tC, A.t, id, v, 'decline'));
    refusedWith(await decide(A.orgC, A.org, id, v));
    refusedWith(await decide(A.orgC, A.org, id, v, 'decline'));
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-05 a Manager or the Org leader cannot record a booking confirmation', async () => {
    const id = await cleared(A); const s = await state(id);
    refusedWith(await book(A.mC, A.m, id));
    refusedWith(await book(A.orgC, A.org, id));
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-06 the Org leader reads no booking confirmation', async () => {
    const id = await booked(A);
    expect((await from(A.orgC, A.org, 'trip_events').select('details').eq('trip_id', id).eq('kind', 'booked')).data).toEqual([]);
    expect((await from(A.orgC, A.org, 'trip_events').select('id').eq('room_id', A.room_id)).data).toEqual([]);
    expect((await from(A.tC, A.t, 'trip_events').select('details').eq('trip_id', id).eq('kind', 'booked')).data).toHaveLength(1);   // control
  });
  test('AC-20.4 PM-07 a Traveler or the Org leader cannot write a comment: no function offers it and a direct insert is refused', async () => {
    expect((await functionNames()).filter((f) => /comment/.test(f))).toEqual([]);              // ST-08 waits
    const id = await cleared(A); const s = await state(id);
    // Review J1 (round 1): a row the table itself accepts (a valid kind, every not-null column), so the only thing
    // that can stop it is the missing write grant: permission denied (42501), not a check constraint.
    for (const [c, seat] of [[A.tC, A.t], [A.orgC, A.org]] as const) {
      const r = await from(c, seat, 'trip_events').insert({ trip_id: id, room_id: A.room_id, kind: 'submitted', persona: seat.persona, at: new Date().toISOString(), reason: 'A comment' });
      expect(r.error?.code).toBe('42501');
    }
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-08 the Org leader reads no comment: no history entry of any trip reaches that seat', async () => {
    const id = await cleared(A);
    expect(await readEvents(A.orgC, A.org, id)).toEqual([]);
    expect((await readEvents(A.tC, A.t, id)).length).toBeGreaterThan(0);                      // control
  });
  test('AC-20.4 PM-09 no seat is refused the org\'s rule (every cell says yes)', async () => {
    for (const [c, seat] of [[A.tC, A.t], [A.mC, A.m], [A.orgC, A.org]] as const) {
      const r = await from(c, seat, 'rooms').select('org_rule').eq('id', A.room_id);
      expect(r.error).toBeNull();
      expect(r.data).toEqual([{ org_rule: 'approval_required' }]);
    }
  });
  test('AC-20.4 PM-10 a Traveler or a Manager cannot set the org\'s rule: no function offers it and a direct write changes nothing', async () => {
    expect((await functionNames()).filter((f) => /rule/.test(f))).toEqual([]);                  // the rule-setting story waits
    for (const [c, seat] of [[A.tC, A.t], [A.mC, A.m]] as const) await from(c, seat, 'rooms').update({ org_rule: 'notice_only' }).eq('id', A.room_id);
    const rule = await admin(async (db) => (await db.query('select org_rule from public.rooms where id = $1', [A.room_id])).rows[0].org_rule);
    expect(rule).toBe('approval_required');
  });
  test('AC-20.4 PM-11 a Traveler reads no rule log: no rule-log table or function is reachable from a seat', async () => {
    const r = await from(A.tC, A.t, 'rule_log').select('*');
    expect(r.data ?? []).toEqual([]);
    expect(r.error).not.toBeNull();
    expect((await functionNames()).filter((f) => /log/.test(f))).toEqual([]);
  });
  test('AC-20.4 PM-12 a Traveler or a Manager cannot read the org report', async () => {
    refusedWith(await A.tC.rpc('org_report', { p_seat: A.t.seat_id }));
    refusedWith(await A.mC.rpc('org_report', { p_seat: A.m.seat_id }));
    refusedWith(await A.tC.rpc('org_report', { p_seat: A.org.seat_id }));                     // someone else's seat id
  });
  test('AC-20.4 PM-13 a Traveler reads no seeded "Demo data" trip and none of its history', async () => {
    const id = await seededTrip(A);
    expect(await readTrip(A.tC, A.t, id)).toEqual([]);
    expect(await readEvents(A.tC, A.t, id)).toEqual([]);
    expect((await from(A.tC, A.t, 'trips').select('id').eq('seeded', true)).data).toEqual([]);
    expect((await readTrip(A.mC, A.m, id)).length).toBe(1);                                        // team: the Manager reads it
  });
  test('AC-20.4 PM-14 no seat can decide, change, cancel or book a seeded trip', async () => {
    const id = await seededTrip(A); const s = await state(id); const v = await version(id);
    for (const d of ['approve', 'decline']) expect((await decide(A.mC, A.m, id, v, d)).error).not.toBeNull();
    for (const [c, seat] of [[A.tC, A.t], [A.mC, A.m], [A.orgC, A.org]] as const) {
      expect((await book(c, seat, id)).error).not.toBeNull();
      expect((await c.rpc('demo_agency_reply', { p_seat: seat.seat_id, p_trip: id })).data).toBeNull();
      expect((await resubmit(c, seat, id)).error).not.toBeNull();
      await tryWrites(c, seat, id);
    }
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-15 no seat can edit or delete a decision, a history entry or a trip record', async () => {
    const id = await booked(A); const s = await state(id);
    for (const [c, seat] of [[A.tC, A.t], [A.t2C, A.t2], [A.mC, A.m], [A.orgC, A.org]] as const) {
      await tryWrites(c, seat, id);
      await from(c, seat, 'rooms').delete().eq('id', A.room_id);
      await from(c, seat, 'seats').delete().eq('room_id', A.room_id);
      await from(c, seat, 'seats').update({ role: seat === A.org ? 'traveler' : 'manager' }).eq('id', seat.seat_id);   // review J1: a role the index allows
    }
    const roles = await admin(async (db) => (await db.query('select id, role from public.seats where room_id = $1', [A.room_id])).rows);
    expect(Object.fromEntries(roles.map((x) => [x.id, x.role]))).toEqual({ [A.t.seat_id]: 'traveler', [A.t2.seat_id]: 'traveler', [A.m.seat_id]: 'manager', [A.org.seat_id]: 'org_leader' });
    expect(await state(id)).toEqual(s);
    expect(await admin(async (db) => (await db.query('select count(*)::int as n from public.seats where room_id = $1', [A.room_id])).rows[0].n)).toBe(4);
  });
  test('AC-20.4 PM-16 a seat in another room sees nothing of this room and changes nothing in it', async () => {
    const w = await waiting(A); const c = await cleared(A);
    const sw = await state(w); const sc = await state(c);
    // Each seat of room B, with its own seat in the header and then with room A's Manager seat (not its own sign-in).
    for (const [cl, seat] of [[B.tC, B.t], [B.mC, B.m], [B.orgC, B.org], [B.mC, A.m]] as const) {
      expect((await from(cl, seat, 'trips').select('id').eq('room_id', A.room_id)).data).toEqual([]);
      expect((await from(cl, seat, 'trip_events').select('id').eq('room_id', A.room_id)).data).toEqual([]);
      expect((await from(cl, seat, 'seats').select('id').eq('room_id', A.room_id)).data).toEqual([]);
      expect((await from(cl, seat, 'rooms').select('id').eq('id', A.room_id)).data).toEqual([]);
    }
    expect((await from(A.mC, A.m, 'trips').select('id').eq('room_id', A.room_id)).data!.length).toBeGreaterThan(0);   // control
    refusedWith(await decide(B.mC, B.m, w, await version(w)));
    refusedWith(await book(B.tC, B.t, c));
    refusedWith(await B.tC.rpc('demo_agency_reply', { p_seat: B.t.seat_id, p_trip: c }));
    refusedWith(await B.orgC.rpc('org_report', { p_seat: A.org.seat_id }));
    refusedWith(await decide(B.mC, A.m, w, await version(w)));                               // this room's seat id, another guest
    expect(await state(w)).toEqual(sw); expect(await state(c)).toEqual(sc);
  });
  test('AC-20.4 PM-17 the hand-off summary sends no request: no function returns one, and the Org leader cannot read the trip it is made from', async () => {
    expect((await functionNames()).filter((f) => /hand/.test(f))).toEqual([]);                 // built in the browser (ST-06)
    const id = await cleared(A);
    expect(await readTrip(A.orgC, A.org, id)).toEqual([]);
    expect((await readTrip(A.tC, A.t, id)).length).toBe(1);                                    // control: its own traveler reads it
  });
  test('AC-20.4 PM-18 a Manager or the Org leader gets no model reading: the extract function answers no request with fields', async () => {
    for (const c of [A.mC, A.orgC]) {
      const r = await callExtract(c);
      expect(r.ok).toBe(false);
      expect(r.body).not.toMatch(/"destination"|"start_date"|"reference"/);
    }
  });
  test('AC-20.4 PM-19 a Manager or the Org leader cannot ask for the demo agency reply', async () => {
    const id = await cleared(A); const s = await state(id);
    refusedWith(await A.mC.rpc('demo_agency_reply', { p_seat: A.m.seat_id, p_trip: id }));
    refusedWith(await A.orgC.rpc('demo_agency_reply', { p_seat: A.org.seat_id, p_trip: id }));
    expect(await state(id)).toEqual(s);
  });
  test('AC-20.4 PM-20 the invite screen sends no request: no function serves it, and the room code it shows is the one in the seat\'s own link', async () => {
    expect((await functionNames()).filter((f) => /invite|qr/.test(f))).toEqual([]);
    for (const [c, seat] of [[A.tC, A.t], [A.mC, A.m]] as const) expect((await from(c, seat, 'rooms').select('code').eq('id', A.room_id)).data).toEqual([{ code: A.code }]);
  });
});

describe('ST-20 another traveler\'s trip (AC-20.2)', () => {
  test('AC-20.2 an "own" seat is refused another traveler\'s trip: no read, no booking, no demo reply, no resubmit, and nothing changes', async () => {
    const c = await cleared(A); const d = await declinedTrip(A);
    const sc = await state(c); const sd = await state(d);
    expect(await readTrip(A.t2C, A.t2, c)).toEqual([]);
    expect(await readEvents(A.t2C, A.t2, c)).toEqual([]);
    refusedWith(await book(A.t2C, A.t2, c));
    refusedWith(await A.t2C.rpc('demo_agency_reply', { p_seat: A.t2.seat_id, p_trip: c }));
    refusedWith(await resubmit(A.t2C, A.t2, d));
    await tryWrites(A.t2C, A.t2, c);
    expect(await state(c)).toEqual(sc); expect(await state(d)).toEqual(sd);
  });
});

describe('ST-20 allowed actions (AC-20.3)', () => {
  test('AC-20.3 an allowed action is not refused for the seat; a refusal for another reason carries that story\'s own code', async () => {
    const w = await waiting(A, A.t2C, A.t2);                                                     // team: another persona's trip
    const v = await version(w);
    expect((await decide(A.mC, A.m, w, v)).error).toBeNull();
    expect((await decide(A.mC, A.m, w, v)).error?.message).not.toBe('seat_refused');           // AC-03.4 / AC-03.5, not the seat
    expect((await A.t2C.rpc('record_booking', { p_seat: A.t2.seat_id, p_trip: w, p_request: randomUUID(), p_values: { reference: 'DEMO-OWN001', booked_date: orgDay(0), total: 10 } })).error).toBeNull();   // own
    const w2 = await waiting(A);
    expect((await book(A.tC, A.t, w2)).error?.message).toBe('not_cleared');                     // AC-07.4, not the seat
    expect((await A.tC.rpc('demo_agency_reply', { p_seat: A.t.seat_id, p_trip: w2 })).error?.message).toBe('not_cleared');
    const report = await A.orgC.rpc('org_report', { p_seat: A.org.seat_id });                   // yes
    expect(report.error).toBeNull();
    expect(report.data).not.toBeNull();
    expect((await readTrip(A.tC, A.t, w2)).length).toBe(1);                                          // own
    expect((await readTrip(A.mC, A.m, w2)).length).toBe(1);                                          // team
  });
});
