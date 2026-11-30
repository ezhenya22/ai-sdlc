import { afterAll, describe, expect, test } from 'vitest';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { admin, fillRoom, guest, seatCount } from '../helpers/supabase';

// ST-10 server cases, sent straight to the test project (ADR-010). Names start with their AC id and row (sdlc/ids.md).
const opened: string[] = [];
afterAll(async () => {
  if (opened.length) await admin((db) => db.query('delete from public.rooms where code = any($1)', [opened]));
});
async function openRoom() {
  const g = await guest();
  const { data, error } = await g.rpc('open_room', { p_request: randomUUID() });
  expect(error).toBeNull();
  opened.push(data.code);
  return data.code as string;
}
const take = (g: Awaited<ReturnType<typeof guest>>, code: string, role: string) =>
  g.rpc('take_seat', { p_code: code, p_role: role, p_request: randomUUID() });

describe('ST-10 Join from my own device (server)', () => {
  test('AC-10.3 each guest gets an invented persona no other guest in the room holds, and gives nothing about themselves', async () => {
    const code = await openRoom();
    const personas = new Set<string>();
    for (const role of ['traveler', 'manager', 'traveler']) {
      const r = await take(await guest(), code, role);
      expect(r.error).toBeNull();
      expect(r.data.persona).toMatch(/^[A-Z][a-z]+ \(demo\)$/);
      personas.add(r.data.persona);
    }
    expect(personas.size).toBe(3);
    const cols = await admin(async (db) => (await db.query(
      `select column_name from information_schema.columns where table_schema = 'public' and table_name = 'seats'`)).rows.map((r) => r.column_name));
    expect(cols.filter((c: string) => /name|mail|phone/.test(c) && c !== 'persona')).toEqual([]);
  });

  test('AC-10.4 NL-18 one browser takes a second and a third seat in the room, each with its own persona', async () => {
    const code = await openRoom();
    const g = await guest();
    const a = await take(g, code, 'traveler');
    const b = await take(g, code, 'manager');
    const c = await take(g, code, 'traveler');
    expect([a.error, b.error, c.error]).toEqual([null, null, null]);
    expect(new Set([a.data.persona, b.data.persona, c.data.persona]).size).toBe(3);
    const { data: mine } = await g.from('seats').select('id');
    expect(mine).toHaveLength(3);
    const fourth = await take(g, code, 'manager');                      // NL-18: 3 per browser
    expect(fourth.error?.message).toBe('seat_limit');
    expect(await seatCount(code)).toBe(4);                              // the opener's and these 3
  });

  test('AC-10.4 NL-17 the 24th seat is still offered and taken when 23 are taken', async () => {
    const code = await openRoom();
    await fillRoom(code, 23);
    expect((await (await guest()).rpc('room_status', { p_code: code })).data).toBe('open');
    const r = await take(await guest(), code, 'manager');
    expect(r.error).toBeNull();
    expect(await seatCount(code)).toBe(24);
  });

  test('AC-10.5 a link to a room that never existed reads closed and shows nothing', async () => {
    const g = await guest();
    expect((await g.rpc('room_status', { p_code: 'ZZZZZZZZZZZZZZZZ' })).data).toBe('closed');
    expect((await take(g, 'ZZZZZZZZZZZZZZZZ', 'traveler')).error?.message).toBe('room_closed');
    const { data } = await g.from('seats').select('id');
    expect(data).toEqual([]);
  });

  test('AC-10.6 NL-10 the live project allows 30 new guests per hour per network address (settings read back)', () => {
    // The limit is Supabase's own setting on the live project (ADR-009, NL-10); the screen's answer to a refusal is
    // tested in app/e2e/st10-join.spec.ts. This reads the settings read back from the live project on 2026-11-29.
    const s = JSON.parse(readFileSync('docs/travel/infra/supabase-settings.json', 'utf8'));
    expect(s.auth.rate_limit_anonymous_users).toBe(30);
    expect(s.auth.external_anonymous_users_enabled).toBe(true);
  });

  test('AC-10.7 NL-17 a full room (24 seats) takes no seat and creates nothing, and says it is full', async () => {
    const code = await openRoom();
    await fillRoom(code, 24);
    const g = await guest();
    expect((await g.rpc('room_status', { p_code: code })).data).toBe('full');
    expect((await take(g, code, 'traveler')).error?.message).toBe('room_full');
    expect(await seatCount(code)).toBe(24);
  });

  test('AC-10.7 NL-18 a browser that holds a seat in a full room keeps it, and takes no new one', async () => {
    const code = await openRoom();
    const g = await guest();
    const mine = await take(g, code, 'traveler');
    await fillRoom(code, 24);
    expect((await take(g, code, 'manager')).error?.message).toBe('room_full');
    const { data } = await g.from('seats').select('id, persona');
    expect(data).toEqual([{ id: mine.data.seat_id, persona: mine.data.persona }]);
  });
});
