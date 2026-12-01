import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest } from '../helpers/supabase';
import { orgDay, validTrip, type TripInput } from '../helpers/trips';

// ST-03 server cases: decide_trip is the one write for Approve and Decline (ADR-009): seat, status, the version the
// screen saw and the start date are checked in one transaction, once per request key. Names start with their AC id.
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
  const m2 = await guest();
  const manager2 = (await m2.rpc('take_seat', { p_code: r.code, p_role: 'manager', p_request: randomUUID() })).data;
  return { opener, code: r.code, t, traveler, m, manager, m2, manager2 };
}
async function waitingTrip(s: Room, trip: Partial<TripInput> = {}) {
  const r = await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: { ...validTrip(), ...trip } });
  return r.data.trip_id as string;
}
const versionOf = (id: string) => admin(async (db) => (await db.query('select version from public.trips where id = $1', [id])).rows[0].version as number);
const decide = async (c: Room['m'], seat: string, trip: string, decision: 'approve' | 'decline', reason: string | null, version?: number, key = randomUUID()) =>
  c.rpc('decide_trip', { p_seat: seat, p_trip: trip, p_decision: decision, p_reason: reason, p_version: version ?? await versionOf(trip), p_request: key });
const row = (id: string) => admin(async (db) => (await db.query('select status from public.trips where id = $1', [id])).rows[0].status as string);
const events = (id: string) => admin(async (db) => (await db.query('select kind, persona, reason, details from public.trip_events where trip_id = $1 order by at, id', [id])).rows);
const details = (e: { message: string; details?: string } | null) => (e?.details ? JSON.parse(e.details) : null);

describe('ST-03 Decide a request (server)', () => {
  test('AC-03.1 approving a waiting trip clears it to book, with "Approved", the persona, the time and the reason, and it stays in the team list', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    const before = Date.now();
    const r = await decide(s.m, s.manager.seat_id, id, 'approve', 'Within budget');
    expect(r.error).toBeNull();
    expect(r.data.status).toBe('cleared');
    expect(await row(id)).toBe('cleared');
    const ev = await admin(async (db) => (await db.query(`select persona, reason, at from public.trip_events where trip_id = $1 and kind = 'approved'`, [id])).rows);
    expect(ev).toHaveLength(1);
    expect(ev[0]).toMatchObject({ persona: s.manager.persona, reason: 'Within budget' });
    expect(new Date(ev[0].at).getTime()).toBeGreaterThanOrEqual(before - 5000);
    const { data } = await s.m.from('trips').select('id, status').eq('id', id).setHeader('x-seat', s.manager.seat_id);
    expect(data).toEqual([{ id, status: 'cleared' }]);
    const noReason = await decide(s.m, s.manager.seat_id, await waitingTrip(s), 'approve', null);   // an approval needs none
    expect(noReason.error).toBeNull();
  });

  test('AC-03.2 declining a first submission or a resubmission with a reason declines it, and the traveler reads the reason', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    expect((await decide(s.m, s.manager.seat_id, id, 'decline', 'Combine it with the January visit')).data.status).toBe('declined');
    const re = await s.t.rpc('resubmit_trip', { p_seat: s.traveler.seat_id, p_trip: id, p_request: randomUUID(), p_values: { ...validTrip(), start_date: orgDay(40), end_date: orgDay(41) } });
    expect(re.data.status).toBe('waiting');
    expect((await decide(s.m, s.manager.seat_id, id, 'decline', 'Still too early')).data.status).toBe('declined');
    const { data } = await s.t.from('trip_events').select('kind, reason').eq('trip_id', id).eq('kind', 'declined').order('at').setHeader('x-seat', s.traveler.seat_id);
    expect(data).toEqual([{ kind: 'declined', reason: 'Combine it with the January visit' }, { kind: 'declined', reason: 'Still too early' }]);
  });

  test('AC-03.3 declining with no reason is refused with "Add a reason for declining" and the status does not change', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    for (const reason of [null, '', '   ', '\t ']) {
      const r = await decide(s.m, s.manager.seat_id, id, 'decline', reason);
      expect(r.error?.message).toBe('reason_required');
    }
    expect(await row(id)).toBe('waiting');
    expect((await events(id)).map((e) => e.kind)).toEqual(['submitted']);
  });

  test('AC-03.4 when another manager has already decided, the second decision is refused as "Already decided" with that persona and time, and the first stands', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    const v = await versionOf(id);
    const [a, b] = await Promise.all([
      decide(s.m, s.manager.seat_id, id, 'approve', null, v),
      decide(s.m2, s.manager2.seat_id, id, 'decline', 'No', v),
    ]);
    const won = a.error ? b : a;
    const lost = a.error ? a : b;
    expect(won.error).toBeNull();
    expect(lost.error?.message).toBe('already_decided');
    const d = details(lost.error);
    const first = (await events(id)).filter((e) => e.kind === 'approved' || e.kind === 'declined');
    expect(first).toHaveLength(1);
    expect(d).toMatchObject({ decision: first[0].kind, persona: first[0].persona });
    expect(typeof d.at).toBe('string');
    expect(await row(id)).toBe(won.data.status);
  });

  test('AC-03.5 a trip that is cleared, booked, declined or cancelled is refused, its status unchanged and no decision recorded', async () => {
    const s = await room();
    for (const status of ['cleared', 'booked', 'declined', 'cancelled']) {
      const id = await waitingTrip(s);
      await admin((db) => db.query('update public.trips set status = $2 where id = $1', [id, status]));
      for (const decision of ['approve', 'decline'] as const) {
        const r = await decide(s.m, s.manager.seat_id, id, decision, 'A reason');
        expect(r.error?.message, `${status} ${decision}`).toMatch(/^(not_waiting|already_decided)$/);
      }
      expect(await row(id)).toBe(status);
      expect((await events(id)).map((e) => e.kind)).toEqual(['submitted']);
    }
  }, 60000);

  test('AC-03.5 only a Manager seat decides: the traveler, the org leader and a seat this sign-in does not hold are refused', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    expect((await decide(s.t, s.traveler.seat_id, id, 'approve', null)).error?.message).toBe('seat_refused');
    const { data: org } = await s.opener.from('seats').select('id');
    expect((await decide(s.opener, org![0].id, id, 'approve', null)).error?.message).toBe('seat_refused');
    expect((await decide(s.t, s.manager.seat_id, id, 'approve', null)).error?.message).toBe('seat_refused');
    expect(await row(id)).toBe('waiting');
  });

  test('AC-03.6 a waiting trip whose start date has passed can be declined, and an approval is refused', async () => {
    const s = await room();
    const id = await waitingTrip(s, { start_date: orgDay(1), end_date: orgDay(2) });
    await admin((db) => db.query('update public.trips set start_date = $2, end_date = $3 where id = $1', [id, orgDay(-1), orgDay(0)]));
    expect((await decide(s.m, s.manager.seat_id, id, 'approve', null)).error?.message).toBe('start_passed');
    expect(await row(id)).toBe('waiting');
    expect((await decide(s.m, s.manager.seat_id, id, 'decline', 'Trip date passed before review')).data.status).toBe('declined');
  });

  test('AC-03.7 a decision made on values that changed since the screen read them is refused as "This trip changed", with the current values, and nothing is recorded', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    const seen = await versionOf(id);
    await admin((db) => db.query(`update public.trips set destination = 'Montreal' where id = $1`, [id]));   // a change (ST-13) or a cancel (ST-19)
    for (const decision of ['approve', 'decline'] as const) {
      const r = await decide(s.m, s.manager.seat_id, id, decision, 'Looks fine', seen);
      expect(r.error?.message).toBe('trip_changed');
      expect(details(r.error)).toMatchObject({ status: 'waiting', destination: 'Montreal' });
    }
    expect((await events(id)).map((e) => e.kind)).toEqual(['submitted']);
    await admin((db) => db.query(`update public.trips set status = 'cancelled' where id = $1`, [id]));
    const r = await decide(s.m, s.manager.seat_id, id, 'approve', null, seen);
    expect(r.error?.message).toMatch(/^(trip_changed|not_waiting)$/);
    expect(await row(id)).toBe('cancelled');
  });

  test('AC-03.1 the same decision sent twice records one decision', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    const v = await versionOf(id);
    const key = randomUUID();
    const a = await decide(s.m, s.manager.seat_id, id, 'approve', null, v, key);
    const b = await decide(s.m, s.manager.seat_id, id, 'approve', null, v, key);
    expect(b.data).toEqual(a.data);
    expect((await events(id)).filter((e) => e.kind === 'approved')).toHaveLength(1);
  });

  test('AC-03.2 a decline reason over 500 characters is refused with "Use 500 characters or fewer" (NL-16)', async () => {
    const s = await room();
    const id = await waitingTrip(s);
    const r = await decide(s.m, s.manager.seat_id, id, 'decline', 'é'.repeat(501));
    expect(r.error?.message).toBe('reason_too_long');
    expect(await row(id)).toBe('waiting');
  });
});
