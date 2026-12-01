import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { admin, guest } from '../helpers/supabase';
import { orgDay, validTrip, type TripInput } from '../helpers/trips';
import { SHOWN } from '../helpers/flags';

// ST-04 server cases (ADR-006): the flags are computed in the database at submit, kept with the submission, and read
// back word for word by the traveler and by a manager. Names start with their AC id and row (sdlc/ids.md).
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});

async function roomWithTravelerAndManager() {
  const opener = await guest();
  const room = (await opener.rpc('open_room', { p_request: randomUUID() })).data;
  opened.push(room.code);
  const t = await guest();
  const traveler = (await t.rpc('take_seat', { p_code: room.code, p_role: 'traveler', p_request: randomUUID() })).data;
  const m = await guest();
  const manager = (await m.rpc('take_seat', { p_code: room.code, p_role: 'manager', p_request: randomUUID() })).data;
  return { t, traveler, m, manager, opener, room };
}
const far = { start_date: orgDay(30), end_date: orgDay(32) };   // PF-05 does not fire 30 days out
async function flagsFor(trip: Partial<TripInput>) {
  const s = await roomWithTravelerAndManager();
  const r = await s.t.rpc('submit_trip', { p_seat: s.traveler.seat_id, p_request: randomUUID(), p_trip: { ...validTrip(), ...trip } });
  expect(r.error).toBeNull();
  const mine = await s.t.from('trips').select('flags').eq('id', r.data.trip_id).setHeader('x-seat', s.traveler.seat_id).single();
  const team = await s.m.from('trips').select('flags').eq('id', r.data.trip_id).setHeader('x-seat', s.manager.seat_id).single();
  return { ...s, travelerFlags: mine.data?.flags, managerFlags: team.data?.flags, trip_id: r.data.trip_id };
}

describe('ST-04 See policy flags with their source (server)', () => {
  test('AC-04.1 PF-01 Business class, 9 hours or less, no cost saving: the traveler and the manager read the Business class flag word for word', async () => {
    const f = await flagsFor({ ...far, travel_class: 'Business', longest_segment_hours: 9, cost_saving: false });
    expect(f.travelerFlags).toEqual([SHOWN['PF-01']]);
    expect(f.managerFlags).toEqual([SHOWN['PF-01']]);
  });
  test('AC-04.1 PF-02 Business class, 9 hours or less, cost saving stated: the flag says the traveler states a cost saving', async () => {
    const f = await flagsFor({ ...far, travel_class: 'Business', longest_segment_hours: 8, cost_saving: true });
    expect(f.travelerFlags).toEqual([SHOWN['PF-02']]);
    expect(f.managerFlags).toEqual([SHOWN['PF-02']]);
  });
  test('AC-04.1 PF-04 a non-US government official: the exact words and "This app flags it and does not decide it"', async () => {
    const f = await flagsFor({ ...far, gov_official: true });
    expect(f.travelerFlags).toEqual([SHOWN['PF-04']]);
    expect(f.managerFlags).toEqual([SHOWN['PF-04']]);
  });
  test('AC-04.1 PF-05 a start fewer than 14 days after the submission: the SAMPLE threshold lines and the exact words', async () => {
    const f = await flagsFor({ start_date: orgDay(13), end_date: orgDay(14) });
    expect(f.travelerFlags).toEqual([SHOWN['PF-05']]);
    expect(f.managerFlags).toEqual([SHOWN['PF-05']]);
    const at14 = await flagsFor({ start_date: orgDay(14), end_date: orgDay(15) });   // 14 days is not fewer than 14
    expect(at14.travelerFlags).toEqual([]);
  });
  test('AC-04.1 PF-01 several rows fire together, each with its own words, in the order of the table', async () => {
    const f = await flagsFor({ start_date: orgDay(9), end_date: orgDay(12), travel_class: 'Business', longest_segment_hours: 8, cost_saving: false, gov_official: true });
    expect(f.travelerFlags).toEqual([SHOWN['PF-01'], SHOWN['PF-04'], SHOWN['PF-05']]);
  });
  test('AC-04.2 PF-03 Business class over 9 hours, and nothing else: no flag, for the traveler and the manager', async () => {
    const f = await flagsFor({ ...far, travel_class: 'Business', longest_segment_hours: 9.01, cost_saving: false });
    expect(f.travelerFlags).toEqual([]);
    expect(f.managerFlags).toEqual([]);
  });
  test('AC-04.1 PF-01 the flags are kept with the submission in its history, and a seat cannot change them', async () => {
    const f = await flagsFor({ ...far, travel_class: 'Business', longest_segment_hours: 5, cost_saving: false });
    const ev = await f.t.from('trip_events').select('kind, details').eq('trip_id', f.trip_id).setHeader('x-seat', f.traveler.seat_id);
    expect(ev.data).toEqual([{ kind: 'submitted', details: { flags: [SHOWN['PF-01']] } }]);
    const forged = await f.t.from('trips').update({ flags: [] }).eq('id', f.trip_id).setHeader('x-seat', f.traveler.seat_id).select();
    expect(forged.data ?? []).toEqual([]);
    const still = await admin(async (db) => (await db.query('select flags from public.trips where id = $1', [f.trip_id])).rows[0].flags);
    expect(still).toEqual([SHOWN['PF-01']]);
  });
  test('AC-04.1 the org leader reads no trip and no flag (PM-01, PM-12), whatever seat it names', async () => {
    const f = await flagsFor({ ...far, gov_official: true });
    const { data: org } = await f.opener.from('seats').select('id');
    const read = await f.opener.from('trips').select('flags').setHeader('x-seat', org![0].id);
    expect(read.data).toEqual([]);
  });
  // AC-04.3 was written with ST-04 and closes with ST-03 (docs/travel/03-mvp-slice.md, Build order note): unskipped by ST-03.
  test('AC-04.3 the manager approves a flagged trip: the approval is accepted and the history keeps the flags shown at the time', async () => {
    const f = await flagsFor({ ...far, gov_official: true });
    const version = await admin(async (db) => (await db.query('select version from public.trips where id = $1', [f.trip_id])).rows[0].version);
    const r = await f.m.rpc('decide_trip', { p_seat: f.manager.seat_id, p_trip: f.trip_id, p_decision: 'approve', p_reason: null, p_version: version, p_request: randomUUID() });
    expect(r.error).toBeNull();
    const ev = await f.m.from('trip_events').select('kind, details').eq('trip_id', f.trip_id).setHeader('x-seat', f.manager.seat_id);
    expect(ev.data?.find((e) => e.kind === 'approved')?.details).toEqual({ flags: [SHOWN['PF-04']] });
  });
});
