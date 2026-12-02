import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest, seatCount } from '../helpers/supabase';
import { chars, TOO_LONG, validTrip } from '../helpers/trips';

// DEP-05 and ADR-009's abuse-caps line: the caps run at the room's maximum, 24 seats (NL-17), the way the panel will
// fill a room: every guest is its own sign-in and they arrive at once. Sent straight to the test project (ADR-010).
// The guest limit per network address (NL-10) is the live project's setting, read back in AC-10.6 (st10-join.test.ts);
// the model caps return with ST-12 (Release 2): MVP 1 makes no model calls.
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});

type Guest = Awaited<ReturnType<typeof guest>>;
type Seated = { g: Guest; seat_id: string; persona: string; role: 'traveler' | 'manager' };

let code = '';
let seated: Seated[] = [];

async function fullRoomAtOnce(): Promise<void> {
  const opener = await guest();
  const room = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(room.code);
  code = room.code;
  const guests = await Promise.all(Array.from({ length: 23 }, () => guest()));               // 23 + the opener = 24
  const results = await Promise.all(guests.map((g, i) => {
    const role = i % 2 ? 'manager' : 'traveler';
    return g.rpc('take_seat', { p_code: code, p_role: role, p_request: randomUUID() })
      .then((r) => ({ g, role, r }));
  }));
  seated = results.map(({ g, role, r }) => {
    expect(r.error).toBeNull();
    return { g, role: role as Seated['role'], seat_id: r.data.seat_id, persona: r.data.persona };
  });
}

describe('Caps at the room\'s maximum, 24 seats (DEP-05, ADR-009 abuse-caps)', () => {
  test('AC-10.7 NL-17 23 guests who arrive at once all get a seat, each with its own persona, and the room then reads full', async () => {
    await fullRoomAtOnce();
    expect(seated).toHaveLength(23);
    expect(new Set(seated.map((s) => s.persona)).size).toBe(23);
    expect(await seatCount(code)).toBe(24);
    expect((await (await guest()).rpc('room_status', { p_code: code })).data).toBe('full');
  }, 60000);

  test('AC-10.7 NL-17 a 25th guest and a seated guest\'s second seat are refused in the full room, and nothing is created', async () => {
    const late = await guest();
    expect((await late.rpc('take_seat', { p_code: code, p_role: 'traveler', p_request: randomUUID() })).error?.message).toBe('room_full');
    const one = seated[0];
    expect((await one.g.rpc('take_seat', { p_code: code, p_role: 'manager', p_request: randomUUID() })).error?.message).toBe('room_full');
    expect(await seatCount(code)).toBe(24);
  });

  test('AC-01.3 NL-16 in the full room every traveler submits at once: 500 characters are accepted, 501 refused with the same words, and every other trip is saved', async () => {
    const travelers = seated.filter((s) => s.role === 'traveler');
    expect(travelers.length).toBe(12);
    const results = await Promise.all(travelers.map((t, i) => {
      const reason = i === 0 ? chars(501) : i === 1 ? chars(500) : 'Supplier review';
      return t.g.rpc('submit_trip', { p_seat: t.seat_id, p_request: randomUUID(), p_trip: { ...validTrip(), business_reason: reason } });
    }));
    expect(results[0].error?.message).toBe('invalid_fields');
    expect(JSON.parse(results[0].error?.details ?? '{}').business_reason).toBe(TOO_LONG);
    expect(results.slice(1).map((r) => r.error)).toEqual(Array(travelers.length - 1).fill(null));
    const saved = await admin(async (db) => (await db.query(
      'select count(*)::int as n from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and not t.seeded', [code])).rows[0].n);
    expect(saved).toBe(travelers.length - 1);
  }, 60000);
});
