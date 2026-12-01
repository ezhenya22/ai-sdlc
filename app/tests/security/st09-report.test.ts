import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { admin, guest, roomSignals } from '../helpers/supabase';
import { validTrip } from '../helpers/trips';

// ST-09 server cases. The measures are computed in the database from the trips' history (PRD "How each is computed");
// each worked example (WE-01 to WE-11) feeds the same measure functions with its own data. Names cite AC and row ids.
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});
const TZ = 'America/Chicago';
const m01 = (trips: unknown) => admin(async (db) => (await db.query('select public.m01_events($1::jsonb, $2) r', [JSON.stringify(trips), TZ])).rows[0].r);
const m02 = (trips: unknown) => admin(async (db) => (await db.query('select public.m02_events($1::jsonb, $2) r', [JSON.stringify(trips), TZ])).rows[0].r);
const m03 = (trips: unknown) => admin(async (db) => (await db.query('select public.m03_events($1::jsonb, $2, $3) r', [JSON.stringify(trips), '2026-11-30', TZ])).rows[0].r);
/** n Booked trips; `early` of them booked the day before they were cleared. */
function booked(n: number, early: number) {
  return Array.from({ length: n }, (_, i) => ({ events: [
    { kind: 'submitted', at: '2026-10-05T09:00:00-05:00' }, { kind: 'approved', at: '2026-10-06T09:00:00-05:00' },
    { kind: 'booked', at: '2026-10-07T09:00:00-05:00', booked_date: i < early ? '2026-10-05' : '2026-10-07' }] }));
}
/** Cleared trips: [outcome, past|future]; outcome booked, cancelled or cleared (nothing recorded). */
function finished(rows: [string, string][]) {
  return rows.map(([outcome, when]) => ({ start_date: when === 'past' ? '2026-11-10' : '2027-01-10', events: [
    { kind: 'submitted', at: '2026-10-05T09:00:00-05:00' }, { kind: 'approved', at: '2026-10-05T10:00:00-05:00' },
    ...(outcome === 'booked' ? [{ kind: 'booked', at: '2026-10-06T10:00:00-05:00', booked_date: '2026-10-06' }] : []),
    ...(outcome === 'cancelled' ? [{ kind: 'cancelled', at: '2026-10-07T10:00:00-05:00' }] : [])] }));
}
async function room() {
  const opener = await guest();
  const r = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(r.code);
  const t = await guest();
  const traveler = (await t.rpc('take_seat', { p_code: r.code, p_role: 'traveler', p_request: randomUUID() })).data;
  const m = await guest();
  const manager = (await m.rpc('take_seat', { p_code: r.code, p_role: 'manager', p_request: randomUUID() })).data;
  const roomId = await admin(async (db) => (await db.query('select id from public.rooms where code = $1', [r.code])).rows[0].id as string);
  return { opener, org: r, t, traveler, m, manager, roomId, code: r.code };
}
const report = (s: Awaited<ReturnType<typeof room>>) => s.opener.rpc('org_report', { p_seat: s.org.seat_id });
const expected = JSON.parse(readFileSync('supabase/seed/expected.json', 'utf8'));

describe('ST-09 See my org\'s numbers (server)', () => {
  test('AC-09.1 a new room\'s report equals the values recorded with the seed, with the decisions, the waiting count and the trips by status, all Demo data', async () => {
    const s = await room();
    const r = await report(s);
    expect(r.error).toBeNull();
    expect(r.data.m01).toMatchObject({ shown: expected['M-01'].shown, decisions: expected['M-01'].decisions, live: 0 });
    expect(r.data.m02.shown).toBe(expected['M-02'].shown);
    expect(r.data.m03.shown).toBe(expected['M-03'].shown);
    expect(r.data.waiting).toEqual({ count: expected.waiting, live: 0 });
    expect(r.data.by_status).toEqual(expected.by_status);
    expect(r.data.seeded).toBe(true);
  });

  test('AC-09.2 NL-01 after a manager decides a live request, the open report is told within 2 seconds and counts one decision more, M-01 over seeded plus live', async () => {
    const s = await room();
    const sig = await roomSignals(s.opener, s.roomId);
    expect(sig.status).toBe('SUBSCRIBED');
    const sub = await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: validTrip() });
    const version = await admin(async (db) => (await db.query('select version from public.trips where id = $1', [sub.data.trip_id])).rows[0].version);
    const n = sig.got.length;
    const at = Date.now();
    await s.m.rpc('decide_trip', { p_seat: s.manager.seat_id, p_trip: sub.data.trip_id, p_decision: 'approve', p_reason: null, p_version: version, p_request: randomUUID() });
    await expect.poll(() => sig.got.length, { timeout: 2000 }).toBeGreaterThan(n);
    expect(sig.got.at(-1)!.at - at).toBeLessThanOrEqual(2000);
    const r = (await report(s)).data;
    expect(r.m01.decisions).toBe(expected['M-01'].decisions + 1);
    expect(r.m01.live).toBe(1);
    const waits = [3, 4, 5, 6, 24, 24, 24, 28, 33, 44];   // the seed's waits in hours (supabase/seed/expected.md)
    const live = await admin(async (db) => (await db.query(
      `select public.business_hours(t.submitted_at, (select max(at) from public.trip_events e where e.trip_id = t.id and e.kind = 'approved'), 'America/Chicago') h from public.trips t where t.id = $1`, [sub.data.trip_id])).rows[0].h);
    const all = [...waits, Number(live)].sort((a, b) => a - b);
    const median = all.length % 2 ? all[(all.length - 1) / 2] : (all[all.length / 2 - 1] + all[all.length / 2]) / 2;
    expect(Number(r.m01.value)).toBeCloseTo(median / 24, 6);
    await sig.close();
  });

  test('AC-09.3 WE-01 M-01 submitted Friday 15:00 and decided Monday 15:00 is 1.0 business day', async () => {
    const r = await m01(JSON.parse('[{"events":[{"kind":"submitted","at":"2026-10-09T15:00:00-05:00"},{"kind":"approved","at":"2026-10-12T15:00:00-05:00"}]}]'));
    expect(r.shown).toBe('1.0');
    expect(Number(r.value)).toBeCloseTo(24 / 24, 9);   // the wait is kept unrounded (PRD: only the number shown is rounded)
  });
  test('AC-09.3 WE-02 M-01 submitted Monday 09:00 and decided the same Monday 17:00 is 8 of 24 hours, shown as 0.3 business days', async () => {
    const r = await m01(JSON.parse('[{"events":[{"kind":"submitted","at":"2026-10-05T09:00:00-05:00"},{"kind":"declined","at":"2026-10-05T17:00:00-05:00"}]}]'));
    expect(r.shown).toBe('0.3');
    expect(Number(r.value)).toBeCloseTo(8 / 24, 9);   // the wait is kept unrounded (PRD: only the number shown is rounded)
  });
  test('AC-09.3 WE-03 M-01 submitted Saturday 10:00 and decided Monday 12:00 is 0.5 business days', async () => {
    const r = await m01(JSON.parse('[{"events":[{"kind":"submitted","at":"2026-10-10T10:00:00-05:00"},{"kind":"approved","at":"2026-10-12T12:00:00-05:00"}]}]'));
    expect(r.shown).toBe('0.5');
    expect(Number(r.value)).toBeCloseTo(12 / 24, 9);   // the wait is kept unrounded (PRD: only the number shown is rounded)
  });
  test('AC-09.3 WE-04 M-01 two decisions with waits of 8 and 14 weekday hours is the mean, 11 of 24 hours, shown as 0.5', async () => {
    const r = await m01(JSON.parse('[{"events":[{"kind":"submitted","at":"2026-10-05T09:00:00-05:00"},{"kind":"approved","at":"2026-10-05T17:00:00-05:00"}]},{"events":[{"kind":"submitted","at":"2026-10-06T09:00:00-05:00"},{"kind":"approved","at":"2026-10-06T23:00:00-05:00"}]}]'));
    expect(r.shown).toBe('0.5');
    expect(Number(r.value)).toBeCloseTo(11 / 24, 9);   // the wait is kept unrounded (PRD: only the number shown is rounded)
  });
  test('AC-09.3 WE-05 M-01 with no decided submission shows "No wait to measure" and no number', async () => {
    expect((await m01(JSON.parse('[{"events":[{"kind":"submitted","at":"2026-10-05T09:00:00-05:00"}]}]'))).shown).toBe('No wait to measure');
  });
  test('AC-09.3 WE-06 M-02 four Booked trips, one booked before it was cleared, is 75%', async () => {
    expect((await m02(booked(4, 1))).shown).toBe('75%');
  });
  test('AC-09.3 WE-07 M-02 eight Booked trips, one booked before it was cleared, is 88% (87.5 rounded half up)', async () => {
    expect((await m02(booked(8, 1))).shown).toBe('88%');
  });
  test('AC-09.3 WE-08 M-02 with no Booked trip shows "No booked trips yet" and no percentage', async () => {
    expect((await m02(JSON.parse('[]'))).shown).toBe('No booked trips yet');
  });
  test('AC-09.3 WE-09 M-03 five cleared trips past their start (three Booked, one Cancelled, one still cleared) is 80%', async () => {
    expect((await m03(finished([['booked','past'],['booked','past'],['booked','past'],['cancelled','past'],['cleared','past']]))).shown).toBe('80%');
  });
  test('AC-09.3 WE-10 M-03 when every cleared trip starts in the future shows "No finished trips yet" and no percentage', async () => {
    expect((await m03(finished([['booked','future'],['cleared','future']]))).shown).toBe('No finished trips yet');
  });
  test('AC-09.3 WE-11 M-03 a trip Booked, then changed, with the change declined before the start date, counts as Booked: 100%', async () => {
    expect((await m03(JSON.parse('[{"start_date":"2026-11-10","events":[{"kind":"submitted","at":"2026-10-05T09:00:00-05:00"},{"kind":"approved","at":"2026-10-05T10:00:00-05:00"},{"kind":"booked","at":"2026-10-06T10:00:00-05:00","booked_date":"2026-10-06"},{"kind":"changed","at":"2026-10-20T10:00:00-05:00"},{"kind":"change_declined","at":"2026-10-21T10:00:00-05:00"}]}]'))).shown).toBe('100%');
  });

  test('AC-09.4 the report holds totals only: no trip, destination, business reason or cost, and the org leader reads no trip', async () => {
    const s = await room();
    await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: { ...validTrip(), destination: 'Secret Lisbon', business_reason: 'Private pitch', estimated_cost: 4321 } });
    const text = JSON.stringify((await report(s)).data);
    for (const leak of ['Secret Lisbon', 'Private pitch', '4321', 'Chicago', 'Denver', 'destination', 'business_reason', 'estimated_cost', 'trip_id']) expect(text).not.toContain(leak);
    const { data } = await s.opener.from('trips').select('id').setHeader('x-seat', s.org.seat_id);
    expect(data).toEqual([]);
  });

  test('AC-09.4 only the org-leader seat opens the report (PM-12): a Traveler or Manager seat is refused', async () => {
    const s = await room();
    expect((await s.t.rpc('org_report', { p_seat: s.traveler.seat_id })).error?.message).toBe('seat_refused');
    expect((await s.m.rpc('org_report', { p_seat: s.manager.seat_id })).error?.message).toBe('seat_refused');
    expect((await s.m.rpc('org_report', { p_seat: s.org.seat_id })).error?.message).toBe('seat_refused');
  });

  test('AC-09.5 a Manager seat reads every seeded trip marked as seeded, so the screens can label it Demo data', async () => {
    const s = await room();
    const { data } = await s.m.from('trips').select('seeded').eq('seeded', true).setHeader('x-seat', s.manager.seat_id);
    expect(data).toHaveLength(10);
  });

  // Review round 1 (J5): the rules of "What a change or a cancel does" the measures depend on (CC-01, CC-02, CC-04),
  // with the event kinds ST-13 and ST-19 will write. Not worked examples: tests of the same functions.
  test('ST-09 measures: a trip cancelled while waiting is not a finished trip for M-03', async () => {
    const r = await m03([{ start_date: '2026-11-10', events: [{ kind: 'submitted', at: '2026-10-05T09:00:00-05:00' }, { kind: 'cancelled', at: '2026-10-06T09:00:00-05:00' }] },
      ...finished([['booked', 'past']])]);
    expect(r).toMatchObject({ shown: '100%', finished: 1, recorded: 1 });
  });
  test('ST-09 measures: a Booked trip changed back to waiting is not counted by M-03 until it is cleared again', async () => {
    const r = await m03([{ start_date: '2026-11-10', events: [{ kind: 'submitted', at: '2026-10-05T09:00:00-05:00' }, { kind: 'approved', at: '2026-10-05T10:00:00-05:00' },
      { kind: 'booked', at: '2026-10-06T10:00:00-05:00', booked_date: '2026-10-06' }, { kind: 'changed', at: '2026-10-20T10:00:00-05:00' }] }]);
    expect(r).toMatchObject({ shown: 'No finished trips yet', finished: 0 });
  });
  test('ST-09 measures: M-01 starts a new clock at a change to a cleared trip, and keeps running through a change while waiting', async () => {
    const r = await m01([
      { events: [{ kind: 'submitted', at: '2026-10-05T09:00:00-05:00' }, { kind: 'approved', at: '2026-10-05T10:00:00-05:00' },
                 { kind: 'changed', at: '2026-10-06T09:00:00-05:00' }, { kind: 'approved', at: '2026-10-06T13:00:00-05:00' }] },
      { events: [{ kind: 'submitted', at: '2026-10-07T09:00:00-05:00' }, { kind: 'changed', at: '2026-10-07T10:00:00-05:00' }, { kind: 'declined', at: '2026-10-07T15:00:00-05:00' }] }]);
    expect(r.decisions).toBe(3);                                       // 1 h, 4 h (new clock at the change), 6 h (clock kept)
    expect(Number(r.value)).toBeCloseTo(4 / 24, 9);
  });

  test('AC-09.1 each status row is labeled with the live trips of that status only', async () => {
    const s = await room();
    await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: validTrip() });
    const r = (await report(s)).data;
    expect(r.by_status_live).toEqual({ waiting: 1, cleared: 0, declined: 0, booked: 0, cancelled: 0 });
  });
});
