import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest } from '../helpers/supabase';
import { orgDay, validTrip } from '../helpers/trips';

// ST-07 server cases: record_booking is the one write for "Record the agency's confirmation" (ADR-009): the seat (the
// trip's own Traveler seat), the status ("Cleared to book" only) and the fields (CF-01 to CF-04) are checked in one
// transaction, once per request key. demo_agency_reply returns a sample confirmation and writes nothing.
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});
type Room = Awaited<ReturnType<typeof room>>;
async function room() {
  const opener = await guest();
  const r = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(r.code);
  const t = await guest();
  const traveler = (await t.rpc('take_seat', { p_code: r.code, p_role: 'traveler', p_request: randomUUID() })).data;
  const m = await guest();
  const manager = (await m.rpc('take_seat', { p_code: r.code, p_role: 'manager', p_request: randomUUID() })).data;
  return { opener, org: r, code: r.code, t, traveler, m, manager };
}
async function waiting(s: Room) {
  return (await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: validTrip() })).data.trip_id as string;
}
const version = (id: string) => admin(async (db) => (await db.query('select version from public.trips where id = $1', [id])).rows[0].version as number);
async function cleared(s: Room) {
  const id = await waiting(s);
  const r = await s.m.rpc('decide_trip', { p_seat: s.manager.seat_id, p_trip: id, p_decision: 'approve', p_reason: null, p_version: await version(id), p_request: randomUUID() });
  expect(r.error).toBeNull();
  return id;
}
const ok = { reference: 'DEMO-AB12CD', booked_date: orgDay(0), total: 1180.5 };
const book = (s: Room, trip: string, v: Partial<typeof ok> & Record<string, unknown> = {}, key = randomUUID()) =>
  s.t.rpc('record_booking', { p_seat: s.traveler.seat_id, p_trip: trip, p_request: key, p_values: { ...ok, ...v } });
const status = (id: string) => admin(async (db) => (await db.query('select status from public.trips where id = $1', [id])).rows[0].status as string);
const bookedEvents = (id: string) => admin(async (db) => (await db.query(`select persona, details from public.trip_events where trip_id = $1 and kind = 'booked'`, [id])).rows);
const errs = (e: { details?: string } | null) => (e?.details ? JSON.parse(e.details) : null);

describe('ST-07 Record the agency\'s confirmation (server)', () => {
  test('AC-07.1 CF-01 a booking reference is recorded on the "Booked" history entry with the persona', async () => {
    const s = await room(); const id = await cleared(s);
    const r = await book(s, id);
    expect(r.error).toBeNull();
    expect(r.data.status).toBe('booked');
    expect(await status(id)).toBe('booked');
    const ev = await bookedEvents(id);
    expect(ev).toHaveLength(1);
    expect(ev[0].persona).toBe(s.traveler.persona);
    expect(ev[0].details).toMatchObject({ reference: 'DEMO-AB12CD', booked_date: orgDay(0), total: 1180.5 });
  });
  test('AC-07.1 CF-02 the booked date is recorded', async () => {
    const s = await room(); const id = await cleared(s);
    expect((await book(s, id, { booked_date: orgDay(0) })).error).toBeNull();
    expect((await bookedEvents(id))[0].details.booked_date).toBe(orgDay(0));
  });
  test('AC-07.1 CF-03 a booked date of today or earlier is accepted', async () => {
    const s = await room(); const id = await cleared(s);
    expect((await book(s, id, { booked_date: orgDay(0) })).error).toBeNull();
    expect(await status(id)).toBe('booked');
  });
  test('AC-07.1 CF-04 a total above 0 in US dollars is recorded', async () => {
    const s = await room(); const id = await cleared(s);
    expect((await book(s, id, { total: 0.01 })).error).toBeNull();
    expect(Number((await bookedEvents(id))[0].details.total)).toBe(0.01);
  });

  async function refused(v: Record<string, unknown>, field: string, msg: string) {
    const s = await room(); const id = await cleared(s);
    const r = await book(s, id, v);
    expect(r.error?.message).toBe('invalid_fields');
    expect(errs(r.error)).toEqual({ [field]: msg });
    expect(await status(id)).toBe('cleared');
    expect(await bookedEvents(id)).toHaveLength(0);
  }
  test('AC-07.2 CF-01 a blank booking reference is refused with "Add the booking reference" and the status stays "Cleared to book"', () =>
    refused({ reference: '  ' }, 'reference', 'Add the booking reference'));
  test('AC-07.2 CF-02 a missing booked date is refused with "Add the booked date" and the status stays "Cleared to book"', () =>
    refused({ booked_date: null }, 'booked_date', 'Add the booked date'));
  test('AC-07.2 CF-03 a booked date in the future is refused with "The booked date can\'t be in the future" and the status stays "Cleared to book"', () =>
    refused({ booked_date: orgDay(1) }, 'booked_date', "The booked date can't be in the future"));
  test('AC-07.2 CF-04 a total of 0 is refused with "Enter a total above 0" and the status stays "Cleared to book"', () =>
    refused({ total: 0 }, 'total', 'Enter a total above 0'));
  // Carried ST-07 review J5: a direct call must not get past the form's checks.
  test('AC-07.2 CF-02 the date words "-infinity", "epoch" and "today" sent straight to record_booking are refused with "Add the booked date"', async () => {
    await refused({ booked_date: '-infinity' }, 'booked_date', 'Add the booked date');
    await refused({ booked_date: 'epoch' }, 'booked_date', 'Add the booked date');
    await refused({ booked_date: 'today' }, 'booked_date', 'Add the booked date');
  }, 30000);
  test('AC-07.2 CF-01 a booking reference that is not text (a JSON object) is refused with "Add the booking reference"', () =>
    refused({ reference: { ref: 'DEMO-AB12CD' } }, 'reference', 'Add the booking reference'));
  test('AC-01.3 NL-16 a 501-character booking reference sent straight to record_booking is refused with "Use 500 characters or fewer"', () =>
    refused({ reference: 'R'.repeat(501) }, 'reference', 'Use 500 characters or fewer'));

  test('AC-07.3 a booked date before the cleared date books the trip, labels it "Booked before it was cleared" and counts against M-02', async () => {
    const s = await room();
    const m02 = async () => (await s.opener.rpc('org_report', { p_seat: s.org.seat_id })).data.m02;
    const before = await m02();
    const id = await cleared(s);
    const r = await book(s, id, { booked_date: orgDay(-3) });
    expect(r.error).toBeNull();
    expect(await status(id)).toBe('booked');
    expect((await bookedEvents(id))[0].details.before_cleared).toBe(true);
    const after = await m02();
    expect(after.booked).toBe(before.booked + 1);
    expect(after.cleared_first).toBe(before.cleared_first);                                     // counts against M-02
    const id2 = await cleared(s);
    expect((await book(s, id2, { booked_date: orgDay(0) })).error).toBeNull();                  // booked after clearing
    expect((await bookedEvents(id2))[0].details.before_cleared).toBe(false);
    expect((await m02()).cleared_first).toBe(before.cleared_first + 1);
  });

  test('AC-07.4 recording a confirmation for a trip that is not "Cleared to book" is refused and the status does not change', async () => {
    const s = await room();
    const w = await waiting(s);
    expect((await book(s, w)).error?.message).toBe('not_cleared');
    expect(await status(w)).toBe('waiting');
    const b = await cleared(s);
    expect((await book(s, b)).error).toBeNull();
    expect((await book(s, b, { reference: 'DEMO-SECOND' })).error?.message).toBe('not_cleared');   // a second booking
    expect((await bookedEvents(b))).toHaveLength(1);
    const key = randomUUID(); const c = await cleared(s);
    expect((await book(s, c, {}, key)).error).toBeNull();
    expect((await book(s, c, {}, key)).error).toBeNull();                                      // a retry: one record
    expect(await bookedEvents(c)).toHaveLength(1);
    const other = await s.m.rpc('record_booking', { p_seat: s.manager.seat_id, p_trip: (await cleared(s)), p_request: randomUUID(), p_values: ok });
    expect(other.error?.message).toBe('seat_refused');                                        // not the trip's traveler
  }, 30000);

  test('AC-07.5 the demo agency reply is a sample labeled "Demo data: not a real booking", with a reference, today and the estimated cost, and it can be recorded', async () => {
    const s = await room(); const id = await cleared(s);
    const r = await s.t.rpc('demo_agency_reply', { p_seat: s.traveler.seat_id, p_trip: id });
    expect(r.error).toBeNull();
    expect(r.data.label).toBe('Demo data: not a real booking');
    expect(r.data.reference).toMatch(/^DEMO-[A-Z0-9]{6}$/);
    expect(r.data.booked_date).toBe(orgDay(0));
    expect(Number(r.data.total)).toBe(validTrip().estimated_cost);
    expect(await status(id)).toBe('cleared');                                                  // the reply writes nothing
    expect((await book(s, id, { reference: r.data.reference, booked_date: r.data.booked_date, total: r.data.total })).error).toBeNull();
    expect((await s.t.rpc('demo_agency_reply', { p_seat: s.traveler.seat_id, p_trip: await waiting(s) })).error?.message).toBe('not_cleared');
  });
});
