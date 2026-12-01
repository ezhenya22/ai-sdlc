import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest } from '../helpers/supabase';
import { chars, rowCases, TOO_LONG, validTrip, type TripInput } from '../helpers/trips';

// ST-01 server cases, sent straight to the test project (ADR-010): every rule is decided by submit_trip, whatever the
// screen does. Names start with their AC id and row (sdlc/ids.md).
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});

async function travelerInRoom(rule: 'approval_required' | 'notice_only' = 'approval_required') {
  const opener = await guest();
  const room = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(room.code);
  if (rule !== 'approval_required') await admin((db) => db.query('update public.rooms set org_rule = $2 where code = $1', [room.code, rule]));
  const g = await guest();
  const seat = (await g.rpc('take_seat', { p_code: room.code, p_role: 'traveler', p_request: randomUUID() })).data;
  return { g, seat, room, opener };
}
const submit = (g: Awaited<ReturnType<typeof guest>>, seat: string, trip: Partial<TripInput>) =>
  g.rpc('submit_trip', { p_seat: seat, p_request: randomUUID(), p_trip: trip });
const fieldErrors = (e: { message: string; details?: string } | null) =>
  e?.message === 'invalid_fields' ? JSON.parse(e.details ?? '{}') as Record<string, string> : null;
const trips = (seat: string) => admin(async (db) => (await db.query(
  'select status from public.trips where seat_id = $1', [seat])).rows.map((r) => r.status));

const caseOf = (row: string) => rowCases().find((c) => c.row === row)!;
async function meets(row: string) {
  const c = caseOf(row);
  const { g, seat } = await travelerInRoom();
  const before = Date.now();
  const r = await submit(g, seat.seat_id, { ...validTrip(), ...c.meets });
  expect(r.error).toBeNull();
  expect(r.data.status).toBe('waiting');
  const ev = await admin(async (db) => (await db.query(
    `select e.kind, e.persona, e.at from public.trip_events e where e.trip_id = $1 order by e.id`, [r.data.trip_id])).rows);
  expect(ev.map((e) => [e.kind, e.persona])).toEqual([['submitted', seat.persona]]);
  expect(new Date(ev[0].at).getTime()).toBeGreaterThanOrEqual(before - 5000);
  const { data: mine } = await g.from('trips').select('id, status').setHeader('x-seat', seat.seat_id);
  expect(mine).toEqual([{ id: r.data.trip_id, status: 'waiting' }]);
}
async function breaks(row: string) {
  const c = caseOf(row);
  const { g, seat } = await travelerInRoom();
  const r = await submit(g, seat.seat_id, { ...validTrip(), ...c.breaks });
  expect(r.data).toBeNull();
  expect(fieldErrors(r.error)).toEqual({ [c.field]: c.message });
  expect(await trips(seat.seat_id)).toEqual([]);
}

describe('ST-01 Request a trip (server)', () => {
  // One test per row, each with its own literal name (the trace reads names, not loops).
  test('AC-01.1 RF-01 a trip whose destination meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-01'));
  test('AC-01.1 RF-02 a trip whose start_date meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-02'));
  test('AC-01.1 RF-03 a trip whose start_date meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-03'));
  test('AC-01.1 RF-04 a trip whose end_date meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-04'));
  test('AC-01.1 RF-05 a trip whose end_date meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-05'));
  test('AC-01.1 RF-06 a trip whose business_reason meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-06'));
  test('AC-01.1 RF-07 a trip whose estimated_cost meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-07'));
  test('AC-01.1 RF-08 a trip whose travel_class meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-08'));
  test('AC-01.1 RF-09 a trip whose longest_segment_hours meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-09'));
  test('AC-01.1 RF-10 a trip whose longest_segment_hours meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-10'));
  test('AC-01.1 RF-11 a trip whose cost_saving meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-11'));
  test('AC-01.1 RF-12 a trip whose gov_official meets the row is created, waiting for the manager, with "Submitted", the persona and the time', () => meets('RF-12'));
  test('AC-01.2 RF-01 a destination that breaks the row is refused with "Needed to submit" on that field only, and no trip is created', () => breaks('RF-01'));
  test('AC-01.2 RF-02 a start_date that breaks the row is refused with "Needed to submit" on that field only, and no trip is created', () => breaks('RF-02'));
  test('AC-01.2 RF-03 a start_date that breaks the row is refused with "Start date has passed" on that field only, and no trip is created', () => breaks('RF-03'));
  test('AC-01.2 RF-04 a end_date that breaks the row is refused with "Needed to submit" on that field only, and no trip is created', () => breaks('RF-04'));
  test('AC-01.2 RF-05 a end_date that breaks the row is refused with "End date is before the start date" on that field only, and no trip is created', () => breaks('RF-05'));
  test('AC-01.2 RF-06 a business_reason that breaks the row is refused with "Add the business reason" on that field only, and no trip is created', () => breaks('RF-06'));
  test('AC-01.2 RF-07 a estimated_cost that breaks the row is refused with "Enter a cost above 0" on that field only, and no trip is created', () => breaks('RF-07'));
  test('AC-01.2 RF-08 a travel_class that breaks the row is refused with "Needed to submit" on that field only, and no trip is created', () => breaks('RF-08'));
  test('AC-01.2 RF-09 a longest_segment_hours that breaks the row is refused with "Needed for Business class" on that field only, and no trip is created', () => breaks('RF-09'));
  test('AC-01.2 RF-10 a longest_segment_hours that breaks the row is refused with "Enter hours above 0" on that field only, and no trip is created', () => breaks('RF-10'));
  test('AC-01.2 RF-11 a cost_saving that breaks the row is refused with "Needed for Business class" on that field only, and no trip is created', () => breaks('RF-11'));
  test('AC-01.2 RF-12 a gov_official that breaks the row is refused with "Needed to submit" on that field only, and no trip is created', () => breaks('RF-12'));

  test('AC-01.1 in a notice-only org the trip is cleared to book at once, with "Submitted" and the notice in its history', async () => {
    const { g, seat } = await travelerInRoom('notice_only');
    const r = await submit(g, seat.seat_id, validTrip());
    expect(r.data.status).toBe('cleared');
    const kinds = await admin(async (db) => (await db.query('select kind from public.trip_events where trip_id = $1 order by id', [r.data.trip_id])).rows.map((e) => e.kind));
    expect(kinds).toEqual(['submitted', 'notice_sent']);
  });

  test('AC-01.2 several broken fields are each flagged with their own message, and fields that meet their rules are not', async () => {
    const { g, seat } = await travelerInRoom();
    const r = await submit(g, seat.seat_id, { ...validTrip(), destination: '', estimated_cost: 0, gov_official: null });
    expect(fieldErrors(r.error)).toEqual({ destination: 'Needed to submit', estimated_cost: 'Enter a cost above 0', gov_official: 'Needed to submit' });
    expect(await trips(seat.seat_id)).toEqual([]);
  });

  test('AC-01.3 NL-16 a destination or business reason over 500 characters is refused by the server with the same words, 500 is accepted', async () => {
    const { g, seat } = await travelerInRoom();
    for (const field of ['destination', 'business_reason'] as const) {
      const r = await submit(g, seat.seat_id, { ...validTrip(), [field]: chars(501) });
      expect(fieldErrors(r.error)).toEqual({ [field]: TOO_LONG });
    }
    expect(await trips(seat.seat_id)).toEqual([]);
    const ok = await submit(g, seat.seat_id, { ...validTrip(), destination: chars(500), business_reason: chars(500) });
    expect(ok.error).toBeNull();
  });

  test('AC-01.1 the same submit sent twice makes one trip and one history entry', async () => {
    const { g, seat } = await travelerInRoom();
    const key = randomUUID();
    const a = await g.rpc('submit_trip', { p_seat: seat.seat_id, p_request: key, p_trip: validTrip() });
    const b = await g.rpc('submit_trip', { p_seat: seat.seat_id, p_request: key, p_trip: validTrip() });
    expect(b.data).toEqual(a.data);
    expect(await trips(seat.seat_id)).toEqual(['waiting']);
  });

  test('AC-01.1 only the Traveler seat that holds it submits: a Manager seat, the org leader and a seat this sign-in does not hold are refused', async () => {
    const { g, seat, room, opener } = await travelerInRoom();
    const mgr = (await g.rpc('take_seat', { p_code: room.code, p_role: 'manager', p_request: randomUUID() })).data;
    expect((await submit(g, mgr.seat_id, validTrip())).error?.message).toBe('seat_refused');
    const { data: org } = await opener.from('seats').select('id');
    expect((await submit(opener, org![0].id, validTrip())).error?.message).toBe('seat_refused');
    expect((await submit(opener, seat.seat_id, validTrip())).error?.message).toBe('seat_refused');   // another guest's seat
    expect(await admin(async (db) => (await db.query('select count(*)::int as n from public.trips where room_id = (select id from public.rooms where code = $1) and not seeded', [room.code])).rows[0].n)).toBe(0);
  });

  test('AC-01.1 a trip is read through the seat that submitted it and the room\'s Manager seats; the org leader, other travelers and no seat read nothing', async () => {
    const { g, seat, room, opener } = await travelerInRoom();
    const r = await submit(g, seat.seat_id, validTrip());
    const mgr = (await g.rpc('take_seat', { p_code: room.code, p_role: 'manager', p_request: randomUUID() })).data;
    const read = async (c: typeof g, s?: string) => {
      let q = c.from('trips').select('id');
      if (s) q = q.setHeader('x-seat', s);
      return (await q).data;
    };
    expect(await read(g, seat.seat_id)).toEqual([{ id: r.data.trip_id }]);
    expect(await read(g)).toEqual([]);                                  // no seat named
    expect(await read(g, mgr.seat_id)).toContainEqual({ id: r.data.trip_id }); // a Manager window reads the team's trips (PM "team", since ST-04), seeded ones too (PM-13)
    const { data: org } = await opener.from('seats').select('id');
    expect(await read(opener, org![0].id)).toEqual([]);                 // the org leader reads no trip (PM-01, PM-12)
    expect(await read(opener, seat.seat_id)).toEqual([]);               // naming someone else's seat gets nothing
    const { data: hist } = await g.from('trip_events').select('kind').setHeader('x-seat', seat.seat_id);
    expect(hist).toEqual([{ kind: 'submitted' }]);
  });

  // Review round 1 (J3, J5): values only a request sent straight to the server can carry, or that round to 0.
  test('AC-01.2 RF-07 a cost of NaN, Infinity or one that rounds to 0.00 is refused with "Enter a cost above 0"', async () => {
    const { g, seat } = await travelerInRoom();
    for (const cost of ['NaN', 'Infinity', '-Infinity', 0.004]) {
      const r = await submit(g, seat.seat_id, { ...validTrip(), estimated_cost: cost as unknown as number });
      expect(fieldErrors(r.error), String(cost)).toEqual({ estimated_cost: 'Enter a cost above 0' });
    }
    expect(await trips(seat.seat_id)).toEqual([]);
  });

  test('AC-01.2 RF-10 flight hours of NaN or that round to 0.00 are refused with "Enter hours above 0"', async () => {
    const { g, seat } = await travelerInRoom();
    for (const h of ['NaN', 0.001]) {
      const r = await submit(g, seat.seat_id, { ...validTrip(), travel_class: 'Business', longest_segment_hours: h as unknown as number, cost_saving: false });
      expect(fieldErrors(r.error), String(h)).toEqual({ longest_segment_hours: 'Enter hours above 0' });
    }
    expect(await trips(seat.seat_id)).toEqual([]);
  });

  test('AC-01.2 RF-02 a start or end date of "infinity" is not a date: "Needed to submit"', async () => {
    const { g, seat } = await travelerInRoom();
    const r = await submit(g, seat.seat_id, { ...validTrip(), start_date: 'infinity', end_date: 'infinity' });
    expect(fieldErrors(r.error)).toEqual({ start_date: 'Needed to submit', end_date: 'Needed to submit' });
  });

  test('AC-01.1 RF-07 a large cost and long flight hours, which no rule forbids, are stored as entered, rounded to cents', async () => {
    const { g, seat } = await travelerInRoom();
    const r = await submit(g, seat.seat_id, { ...validTrip(), estimated_cost: 12345678901.239, travel_class: 'Business', longest_segment_hours: 1000, cost_saving: true });
    expect(r.error).toBeNull();
    const row = await admin(async (db) => (await db.query('select estimated_cost::text c, longest_segment_hours::text h from public.trips where id = $1', [r.data.trip_id])).rows[0]);
    expect(row).toEqual({ c: '12345678901.24', h: '1000.00' });
  });

  // Review round 2 (J3): blank means the same on the server as in the form (JavaScript's trim: every Unicode space).
  test('AC-01.2 RF-01 a destination of only tabs, line breaks or no-break spaces is refused with "Needed to submit"', async () => {
    const { g, seat } = await travelerInRoom();
    for (const blank of ['\t', '\n\r', '\u00a0', '\u2003\u3000', '\ufeff']) {
      const r = await submit(g, seat.seat_id, { ...validTrip(), destination: blank });
      expect(fieldErrors(r.error), JSON.stringify(blank)).toEqual({ destination: 'Needed to submit' });
    }
    expect(await trips(seat.seat_id)).toEqual([]);
  });

  test('AC-01.2 RF-06 a business reason of only tabs, line breaks or no-break spaces is refused with "Add the business reason"', async () => {
    const { g, seat } = await travelerInRoom();
    for (const blank of ['\t', '\n\r', '\u00a0', '\u2003\u3000', '\ufeff']) {
      const r = await submit(g, seat.seat_id, { ...validTrip(), business_reason: blank });
      expect(fieldErrors(r.error), JSON.stringify(blank)).toEqual({ business_reason: 'Add the business reason' });
    }
    const ok = await submit(g, seat.seat_id, { ...validTrip(), destination: '\u00a0 Toronto \t' });
    expect(ok.error).toBeNull();
    const stored = await admin(async (db) => (await db.query('select destination from public.trips where id = $1', [ok.data.trip_id])).rows[0].destination);
    expect(stored).toBe('Toronto');                                    // stored trimmed the same way
  });
});
