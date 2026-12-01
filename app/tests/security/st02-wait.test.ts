import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, decline, guest, roomSignals } from '../helpers/supabase';
import { orgDay, rowCases, validTrip, type TripInput } from '../helpers/trips';

// ST-02 server cases (ADR-011 live signal; resubmit_trip). Names start with their AC id and row (sdlc/ids.md).
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});
async function room(rule: 'approval_required' | 'notice_only' = 'approval_required') {
  const opener = await guest();
  const r = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(r.code);
  if (rule !== 'approval_required') await admin((db) => db.query('update public.rooms set org_rule = $2 where code = $1', [r.code, rule]));
  const roomId = await admin(async (db) => (await db.query('select id from public.rooms where code = $1', [r.code])).rows[0].id as string);
  const t = await guest();
  const traveler = (await t.rpc('take_seat', { p_code: r.code, p_role: 'traveler', p_request: randomUUID() })).data;
  const m = await guest();
  const manager = (await m.rpc('take_seat', { p_code: r.code, p_role: 'manager', p_request: randomUUID() })).data;
  return { opener, code: r.code, roomId, t, traveler, m, manager };
}
const submit = (s: Awaited<ReturnType<typeof room>>, trip: Partial<TripInput> = {}) =>
  s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: { ...validTrip(), ...trip } });
const resubmit = (s: Awaited<ReturnType<typeof room>>, tripId: string, trip: Partial<TripInput>, key = randomUUID()) =>
  s.t.rpc('resubmit_trip', { p_seat: s.traveler.seat_id, p_trip: tripId, p_request: key, p_values: { ...validTrip(), ...trip } });
const fieldErrors = (e: { message: string; details?: string } | null) =>
  e?.message === 'invalid_fields' ? JSON.parse(e.details ?? '{}') as Record<string, string> : null;
const events = (tripId: string) => admin(async (db) => (await db.query(
  'select kind, persona, at, details from public.trip_events where trip_id = $1 order by at, id', [tripId])).rows);
const statusOf = (tripId: string) => admin(async (db) => (await db.query('select status, submitted_at from public.trips where id = $1', [tripId])).rows[0]);

async function declinedTrip(rule: 'approval_required' | 'notice_only' = 'approval_required') {
  const s = await room(rule);
  const r = await submit(s);
  await decline(r.data.trip_id);
  return { ...s, tripId: r.data.trip_id as string };
}
async function breaks(row: string) {
  const c = rowCases().find((x) => x.row === row)!;
  const s = await declinedTrip();
  const r = await resubmit(s, s.tripId, c.breaks);
  expect(r.data).toBeNull();
  expect(fieldErrors(r.error)).toEqual({ [c.field]: c.message });
  expect((await statusOf(s.tripId)).status).toBe('declined');
  expect((await events(s.tripId)).map((e) => e.kind)).toEqual(['submitted', 'declined']);
}

describe('ST-02 Know whether I wait or can book (server)', () => {
  test('AC-02.1 NL-01 a submit in an approval-required org waits for the manager, and the manager\'s window is told within 2 seconds', async () => {
    const s = await room();
    const sig = await roomSignals(s.m, s.roomId);
    expect(sig.status).toBe('SUBSCRIBED');
    const sent = Date.now();
    const r = await submit(s);
    expect(r.data.status).toBe('waiting');
    await expect.poll(() => sig.got.length, { timeout: 2000 }).toBeGreaterThan(0);
    expect(sig.got[0].at - sent).toBeLessThanOrEqual(2000);
    const { data } = await s.m.from('trips').select('id, status').eq('id', r.data.trip_id).setHeader('x-seat', s.manager.seat_id);
    expect(data).toEqual([{ id: r.data.trip_id, status: 'waiting' }]);
    await sig.close();
  });

  test('AC-02.2 NL-01 in a notice-only org the trip is cleared at once, "Notice sent to manager" with the time, and the manager is told within 2 seconds', async () => {
    const s = await room('notice_only');
    const sig = await roomSignals(s.m, s.roomId);
    const sent = Date.now();
    const r = await submit(s);
    expect(r.data.status).toBe('cleared');
    await expect.poll(() => sig.got.length, { timeout: 2000 }).toBeGreaterThan(0);
    expect(sig.got[0].at - sent).toBeLessThanOrEqual(2000);
    const ev = await events(r.data.trip_id);
    expect(ev.map((e) => [e.kind, e.persona])).toEqual([['submitted', s.traveler.persona], ['notice_sent', s.traveler.persona]]);
    expect(new Date(ev[1].at).getTime()).toBeGreaterThanOrEqual(sent - 5000);
    const { data } = await s.m.from('trip_events').select('kind').eq('trip_id', r.data.trip_id).eq('kind', 'notice_sent').setHeader('x-seat', s.manager.seat_id);
    expect(data).toEqual([{ kind: 'notice_sent' }]);
    await sig.close();
  });

  test('AC-02.1 NL-01 the live signal carries no trip data, and a sign-in with no seat in the room cannot listen', async () => {
    const s = await room();
    const sig = await roomSignals(s.m, s.roomId);
    await submit(s, { destination: 'Secret City' });
    await expect.poll(() => sig.got.length, { timeout: 2000 }).toBeGreaterThan(0);
    const trips = await admin(async (db) => (await db.query('select id from public.trips where room_id = $1', [s.roomId])).rows.map((r) => r.id));
    for (const g of sig.got) {
      expect(Object.keys(g.payload).filter((k) => k !== 'id').sort()).toEqual(['at', 'kind']);   // Realtime adds its own message id
      expect(trips).not.toContain(g.payload.id);
      expect(JSON.stringify(g.payload)).not.toContain('Secret City');
    }
    const stranger = await roomSignals(await guest(), s.roomId);
    expect(stranger.status).not.toBe('SUBSCRIBED');
    await sig.close(); await stranger.close();
  });

  test('AC-02.4 a declined trip, revised and submitted again, starts a new submission: waiting, the clock at the new submit, "Resubmitted" after the decline', async () => {
    const s = await declinedTrip();
    const before = (await statusOf(s.tripId)).submitted_at as Date;
    await new Promise((r) => setTimeout(r, 1100));
    const r = await resubmit(s, s.tripId, { start_date: orgDay(37), end_date: orgDay(39) });
    expect(r.error).toBeNull();
    expect(r.data.status).toBe('waiting');
    const now = await statusOf(s.tripId);
    expect(now.status).toBe('waiting');
    expect(new Date(now.submitted_at).getTime()).toBeGreaterThan(new Date(before).getTime() + 1000);
    expect((await events(s.tripId)).map((e) => [e.kind, e.persona === 'Marlowe (demo)' ? 'manager' : e.persona]))
      .toEqual([['submitted', s.traveler.persona], ['declined', 'manager'], ['resubmitted', s.traveler.persona]]);
    const again = await resubmit(s, s.tripId, { start_date: orgDay(37), end_date: orgDay(39) });   // not declined any more
    expect(again.error?.message).toBe('not_declined');
  });

  test('AC-02.4 a resubmission in a notice-only org is cleared at once with the notice; a retry of the same resubmit makes one entry', async () => {
    const s = await declinedTrip('notice_only');
    const key = randomUUID();
    const a = await resubmit(s, s.tripId, {}, key);
    const b = await resubmit(s, s.tripId, {}, key);
    expect(a.data.status).toBe('cleared');
    expect(b.data).toEqual(a.data);
    expect((await events(s.tripId)).map((e) => e.kind)).toEqual(['submitted', 'notice_sent', 'declined', 'resubmitted', 'notice_sent']);
  });

  test('AC-02.4 only the traveler who submitted it resubmits: another traveler, a manager and the org leader are refused', async () => {
    const s = await declinedTrip();
    const other = await guest();
    const o = (await other.rpc('take_seat', { p_code: s.code, p_role: 'traveler', p_request: randomUUID() })).data;
    const asOther = await other.rpc('resubmit_trip', { p_seat: o.seat_id, p_trip: s.tripId, p_request: randomUUID(), p_values: validTrip() });
    const asManager = await s.m.rpc('resubmit_trip', { p_seat: s.manager.seat_id, p_trip: s.tripId, p_request: randomUUID(), p_values: validTrip() });
    const { data: org } = await s.opener.from('seats').select('id');
    const asOrg = await s.opener.rpc('resubmit_trip', { p_seat: org![0].id, p_trip: s.tripId, p_request: randomUUID(), p_values: validTrip() });
    expect([asOther.error?.message, asManager.error?.message, asOrg.error?.message]).toEqual(['seat_refused', 'seat_refused', 'seat_refused']);
    expect((await statusOf(s.tripId)).status).toBe('declined');
  });

  test('AC-02.4 the flags are computed again for the new submission and kept in its history', async () => {
    const s = await declinedTrip();
    await resubmit(s, s.tripId, { gov_official: true });
    const ev = await events(s.tripId);
    expect(ev.at(-1)?.details?.flags?.map((f: { id: string }) => f.id)).toEqual(['PF-04']);
  });

  test('AC-02.5 RF-01 a revised destination that breaks the row is refused with "Needed to submit", nothing is submitted, the trip stays Declined', () => breaks('RF-01'));
  test('AC-02.5 RF-02 a revised start_date that breaks the row is refused with "Needed to submit", nothing is submitted, the trip stays Declined', () => breaks('RF-02'));
  test('AC-02.5 RF-03 a revised start_date that breaks the row is refused with "Start date has passed", nothing is submitted, the trip stays Declined', () => breaks('RF-03'));
  test('AC-02.5 RF-04 a revised end_date that breaks the row is refused with "Needed to submit", nothing is submitted, the trip stays Declined', () => breaks('RF-04'));
  test('AC-02.5 RF-05 a revised end_date that breaks the row is refused with "End date is before the start date", nothing is submitted, the trip stays Declined', () => breaks('RF-05'));
  test('AC-02.5 RF-06 a revised business_reason that breaks the row is refused with "Add the business reason", nothing is submitted, the trip stays Declined', () => breaks('RF-06'));
  test('AC-02.5 RF-07 a revised estimated_cost that breaks the row is refused with "Enter a cost above 0", nothing is submitted, the trip stays Declined', () => breaks('RF-07'));
  test('AC-02.5 RF-08 a revised travel_class that breaks the row is refused with "Needed to submit", nothing is submitted, the trip stays Declined', () => breaks('RF-08'));
  test('AC-02.5 RF-09 a revised longest_segment_hours that breaks the row is refused with "Needed for Business class", nothing is submitted, the trip stays Declined', () => breaks('RF-09'));
  test('AC-02.5 RF-10 a revised longest_segment_hours that breaks the row is refused with "Enter hours above 0", nothing is submitted, the trip stays Declined', () => breaks('RF-10'));
  test('AC-02.5 RF-11 a revised cost_saving that breaks the row is refused with "Needed for Business class", nothing is submitted, the trip stays Declined', () => breaks('RF-11'));
  test('AC-02.5 RF-12 a revised gov_official that breaks the row is refused with "Needed to submit", nothing is submitted, the trip stays Declined', () => breaks('RF-12'));

  test('AC-02.4 a seeded trip\'s submission time is its own seeded submit time, not the moment the room opened (the M-01 clock)', async () => {
    const s = await room();
    const rows = await admin(async (db) => (await db.query(
      'select submitted_at, created_at from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.seeded', [s.code])).rows);
    expect(rows.length).toBeGreaterThan(0);
    for (const r of rows) expect(new Date(r.submitted_at).toISOString()).toBe(new Date(r.created_at).toISOString());
  });

  // Carried from ST-02's review (J5), fixed with ST-03's decide_trip: a resubmit whose reply was lost keeps its key in
  // the window; after a second decline, the same values resubmitted with that key are a new submission, not a retry.
  test('AC-02.4 after a second decline, a resubmit that reuses the earlier resubmit\'s key starts a new submission', async () => {
    const s = await declinedTrip();
    const key = randomUUID();
    expect((await resubmit(s, s.tripId, {}, key)).data.status).toBe('waiting');
    await decline(s.tripId, 'Not yet');
    const again = await resubmit(s, s.tripId, {}, key);
    expect(again.error).toBeNull();
    expect(again.data.status).toBe('waiting');
    expect((await events(s.tripId)).map((e) => e.kind)).toEqual(['submitted', 'declined', 'resubmitted', 'declined', 'resubmitted']);
  });
});
