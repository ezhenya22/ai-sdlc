import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-05 on screen: a Traveler window and a Manager window of one room, per width (serial). The traveler keeps the
// trip open; the manager decides in the app; nothing reloads the Traveler window (a marker on its window proves it).
test.describe.configure({ mode: 'serial' });
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function sql(q: string, args: unknown[] = []) {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { return (await db.query(q, args)).rows; } finally { await db.end(); }
}
const T = '\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2} CT';
const esc = (p: string) => p.replace(/[()]/g, '\\$&');

let ctxT: BrowserContext, ctxM: BrowserContext, trav: Page, mgr: Page;
let base = '', code = '', tPersona = '', mPersona = '';
async function seat(ctx: BrowserContext, role: 'Traveler' | 'Manager') {
  const p = await ctx.newPage();
  await p.goto(`${base}?r=${code}`);
  await p.getByRole('button', { name: role }).click();
  const line = (await p.getByText(new RegExp(`^${role} seat · `)).textContent())!;
  return { p, persona: line.replace(`${role} seat · `, '') };
}
test.beforeAll(async ({ browser }, info) => {
  base = info.project.use.baseURL!;
  const vp = { viewport: info.project.use.viewport ?? undefined };
  ctxT = await browser.newContext(vp);
  const o = await ctxT.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  ({ p: trav, persona: tPersona } = await seat(ctxT, 'Traveler'));
  ctxM = await browser.newContext(vp);
  ({ p: mgr, persona: mPersona } = await seat(ctxM, 'Manager'));
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); });

async function submitted(name: string): Promise<string> {
  await trav.goto(`${base}?r=${code}#`);
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(trav, { ...validTrip(), destination: name });
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: name })).toBeVisible({ timeout: 15000 });
  return (await sql('select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, name]))[0].id;
}
async function open(page: Page, id: string) {
  await page.goto(`${base}?r=${code}#trip/${id}`);
  await page.reload();
  await expect(page.getByTestId('history')).toBeVisible({ timeout: 15000 });
}
const markNoReload = (p: Page) => p.evaluate(() => { (window as unknown as { kept: boolean }).kept = true; });
const notReloaded = (p: Page) => p.evaluate(() => (window as unknown as { kept?: boolean }).kept === true);
async function declineFromManager(id: string, reason: string): Promise<number> {
  await open(mgr, id);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill(reason);
  const clicked = Date.now();
  await mgr.getByRole('button', { name: 'Decline' }).click();
  return clicked;
}

test('AC-05.1 with my waiting trip open, the manager\'s decision shows its new status and the reason without a reload', async ({}, info) => {
  const id = await submitted('Follow A');
  await open(trav, id);
  await expect(trav.getByRole('heading', { name: /^Follow A/ })).toContainText('Waiting for manager');
  await markNoReload(trav);
  await declineFromManager(id, 'Combine it with the January visit');
  await expect(trav.getByRole('heading', { name: /^Follow A/ })).toContainText('Declined', { timeout: 15000 });
  await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toContainText('Reason: Combine it with the January visit');
  await expect(trav.getByTestId('history').getByRole('listitem').last()).toHaveText(new RegExp(`^Declined · ${esc(mPersona)} · ${T} · Reason: Combine it with the January visit$`));
  expect(await notReloaded(trav)).toBe(true);
  await shot(trav, info, 'st05-live'); await checkA11y(trav);
});

test('AC-05.1 NL-01 the new status and the reason show on my open trip within 2 seconds of the manager\'s click, no reload', async ({}, info) => {
  const id = await submitted('Follow B');
  await open(trav, id);
  await markNoReload(trav);
  const clicked = await declineFromManager(id, 'Not this quarter');
  await expect(trav.getByRole('heading', { name: /^Follow B/ })).toContainText('Declined', { timeout: Math.max(1, 2000 - (Date.now() - clicked)) });
  await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toContainText('Reason: Not this quarter', { timeout: Math.max(1, 2000 - (Date.now() - clicked)) });
  const ms = Date.now() - clicked;
  info.annotations.push({ type: 'NL-01 ms', description: String(ms) });
  expect(ms).toBeLessThanOrEqual(2000);
  expect(await notReloaded(trav)).toBe(true);
});

test('AC-05.2 a trip taken through submit, decline, resubmit, approve and booked lists those events in order, each with a persona and a time, for its traveler and for the manager', async ({}, info) => {
  test.setTimeout(90000);
  const id = await submitted('Follow C');
  await declineFromManager(id, 'Add the supplier names');
  await expect(mgr.getByRole('heading', { name: /^Follow C/ })).toContainText('Declined', { timeout: 15000 });
  await open(trav, id);
  await trav.getByRole('button', { name: 'Revise and submit again' }).click();
  await trav.getByLabel('Start date').fill(orgDay(40));
  await trav.getByLabel('End date').fill(orgDay(42));
  await trav.getByRole('button', { name: 'Submit again' }).click();
  await expect(trav.getByRole('heading', { name: /^Follow C/ })).toContainText('Waiting for manager', { timeout: 15000 });
  await open(mgr, id);
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: /^Follow C/ })).toContainText('Cleared to book', { timeout: 15000 });
  await open(trav, id);
  await trav.getByRole('button', { name: "Record the agency's confirmation" }).click();
  await trav.getByLabel('Booking reference').fill('AG-50521');
  await trav.getByLabel('Booked date').fill(orgDay(0));
  await trav.getByLabel('Total, in US dollars').fill('1180');
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByRole('heading', { name: /^Follow C/ })).toContainText('Booked', { timeout: 15000 });
  const t = esc(tPersona), m = esc(mPersona);
  const expected = [
    new RegExp(`^Submitted · ${t} · ${T}$`),
    new RegExp(`^Declined · ${m} · ${T} · Reason: Add the supplier names$`),
    new RegExp(`^Resubmitted · ${t} · ${T}$`),
    new RegExp(`^Approved · ${m} · ${T}$`),
    new RegExp(`^Booked · ${t} · ${T} · Reference AG-50521 · booked date ${orgDay(0)} · total \\$1,180$`),
  ];
  for (const p of [trav, mgr]) {
    await open(p, id);
    await expect(p.getByTestId('history').getByRole('listitem')).toHaveText(expected);
  }
  await shot(trav, info, 'st05-history'); await checkA11y(trav);
});

test('AC-05.2 a seeded booked trip, opened by the manager, lists its events oldest first and shows no missing value', async () => {
  const seeded = await sql(`select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.seeded and t.status = 'booked' order by t.destination`, [code]);
  expect(seeded.length).toBeGreaterThan(0);
  for (const { id } of seeded) {
    await open(mgr, id);
    const lines = await mgr.getByTestId('history').getByRole('listitem').allTextContents();
    expect(lines.length).toBeGreaterThan(1);
    for (const l of lines) expect(l).not.toMatch(/undefined|null|NaN/);
    const times = lines.map((l) => l.match(/\d{4}-\d{2}-\d{2} \d{2}:\d{2}/)![0]);
    expect(times).toEqual([...times].sort());                                                  // oldest first
  }
});
