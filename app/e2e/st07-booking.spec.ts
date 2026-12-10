import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-07 on screen: a Traveler window and a Manager window of one room, per width (serial). The manager approves through
// the app; the traveler records the agency's confirmation through the form.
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
let code = '', tPersona = '';
async function seat(ctx: BrowserContext, base: string, role: 'Traveler' | 'Manager') {
  const p = await ctx.newPage();
  await p.goto(`${base}?r=${code}`);
  await p.getByRole('button', { name: role }).click();
  const line = (await p.getByText(new RegExp(`^${role} seat · `)).textContent())!;
  return { p, persona: line.replace(`${role} seat · `, '') };
}
test.beforeAll(async ({ browser }, info) => {
  const base = info.project.use.baseURL!;
  const vp = { viewport: info.project.use.viewport ?? undefined };
  ctxT = await browser.newContext(vp);
  const o = await ctxT.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  ({ p: trav, persona: tPersona } = await seat(ctxT, base, 'Traveler'));
  ctxM = await browser.newContext(vp);
  mgr = (await seat(ctxM, base, 'Manager')).p;
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); });

async function submitted(name: string, extra = {}): Promise<string> {
  await trav.goto(trav.url().split('#')[0] + '#');
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(trav, { ...validTrip(), ...extra, destination: name });
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: name })).toBeVisible({ timeout: 15000 });
  return (await sql('select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, name]))[0].id;
}
async function open(page: Page, id: string, info: TestInfo) {
  await page.goto(`${info.project.use.baseURL}#trip/${id}`);
  await page.reload();
  await expect(page.getByTestId('history')).toBeVisible({ timeout: 15000 });
}
async function approved(name: string, info: TestInfo, extra = {}): Promise<string> {
  const id = await submitted(name, extra);
  await open(mgr, id, info);
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: new RegExp(`^${name}`) })).toContainText('Cleared to book', { timeout: 15000 });
  await open(trav, id, info);
  return id;
}

async function form(b: { ref?: string; date?: string; total?: string }) {
  await trav.getByRole('button', { name: "Record the agency's confirmation" }).click();
  if (b.ref !== undefined) await trav.getByLabel('Booking reference').fill(b.ref);
  if (b.date !== undefined) await trav.getByLabel('Booked date').fill(b.date);
  if (b.total !== undefined) await trav.getByLabel('Total, in US dollars').fill(b.total);
}
const status = async (id: string) => (await sql('select status from public.trips where id = $1', [id]))[0].status;

test('AC-07.1 recording a valid confirmation makes the trip "Booked" and the history shows "Booked" with the reference, the date, the total and my persona', async ({}, info) => {
  const id = await approved('Book A', info);
  await form({ ref: 'AG-55821', date: orgDay(0), total: '1150.25' });
  await expect(trav.getByRole('button', { name: 'Hand-off summary' })).toBeVisible();          // review J2: as on #st07-form
  await shot(trav, info, 'st07-form');
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByRole('heading', { name: /^Book A/ })).toContainText('Booked', { timeout: 15000 });
  await expect(trav.getByTestId('history').getByRole('listitem').last())
    .toHaveText(new RegExp(`^Booked · ${esc(tPersona)} · ${T}\\s*· Reference AG-55821 · booked date ${orgDay(0)} · total \\$1,150\\.25$`));
  expect(await status(id)).toBe('booked');
  await shot(trav, info, 'st07-booked'); await checkA11y(trav);
});

test('AC-07.2 a broken field shows its rule\'s message on screen and the status stays "Cleared to book"', async ({}, info) => {
  const id = await approved('Book B', info);
  await form({ ref: '', date: orgDay(1), total: '0' });
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByTestId('err-reference')).toHaveText('Add the booking reference');
  await expect(trav.getByTestId('err-booked_date')).toHaveText("The booked date can't be in the future");
  await expect(trav.getByTestId('err-total')).toHaveText('Enter a total above 0');
  await shot(trav, info, 'st07-errors'); await checkA11y(trav);
  await trav.getByLabel('Booked date').fill('');
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByTestId('err-booked_date')).toHaveText('Add the booked date');
  expect(await status(id)).toBe('cleared');
});

test('AC-07.3 a booked date before the cleared date books the trip with the label "Booked before it was cleared"', async ({}, info) => {
  await approved('Book C', info);
  await form({ ref: 'AG-EARLY1', date: orgDay(-2), total: '700' });
  await expect(trav.getByTestId('agency-note')).toHaveText("The agency sends these three after it books your trip. This app doesn't book.");
  // CR-04: the form says it before the save, with the day the trip was cleared, and still lets the traveler record it.
  await expect(trav.getByTestId('early-warning')).toContainText(`before the day the trip was cleared (${orgDay(0)})`);
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByRole('heading', { name: /^Book C/ })).toContainText('Booked', { timeout: 15000 });
  await expect(trav.getByTestId('booked-early')).toHaveText('Booked before it was cleared');
  // CR-04: the label gives both dates and what it affects, and the booked trip opens with its booking.
  await expect(trav.getByTestId('booked-early-why')).toHaveText(`Booked date ${orgDay(-2)}, cleared ${orgDay(0)}. This trip counts against "Cleared before booking" in the org report.`);
  await expect(trav.getByTestId('booking')).toContainText('AG-EARLY1');
  await expect(trav.getByTestId('booking')).toContainText(orgDay(-2));
  await expect(trav.getByTestId('booking')).toContainText('$700');
  await shot(trav, info, 'st07-early'); await checkA11y(trav);
});

test('AC-07.4 no "Record the agency\'s confirmation" on a trip that is not "Cleared to book"', async ({}, info) => {
  const id = await submitted('Book D');
  await open(trav, id, info);
  await expect(trav.getByRole('button', { name: "Record the agency's confirmation" })).toHaveCount(0);
});

test('AC-07.5 the demo agency reply is labeled "Demo data: not a real booking", fills a reference, today and the estimated cost, and can be recorded', async ({}, info) => {
  await approved('Book E', info);
  await trav.getByRole('button', { name: "Record the agency's confirmation" }).click();
  await trav.getByRole('button', { name: 'Get the demo agency reply' }).click();
  const d = trav.getByTestId('demo-reply');
  await expect(d).toContainText('Demo data: not a real booking');
  await expect(trav.getByLabel('Booking reference')).toHaveValue(/^DEMO-[A-Z0-9]{6}$/);
  await expect(trav.getByLabel('Booked date')).toHaveValue(orgDay(0));
  await expect(trav.getByLabel('Total, in US dollars')).toHaveValue('1200');
  await shot(trav, info, 'st07-demo'); await checkA11y(trav);
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByRole('heading', { name: /^Book E/ })).toContainText('Booked', { timeout: 15000 });
});
