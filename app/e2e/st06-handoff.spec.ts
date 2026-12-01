import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-06 on screen: a Traveler window and a Manager window of one room, per width (serial). The manager approves through
// the app; "Booked" (ST-07, not built yet) and the notice-only rule are set straight in the test database.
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
const BOOK = 'Booking happens at the approved agency or booking tool, not here';
const GOV = 'Additional approvals may be required. This app does not give them.';

let ctxT: BrowserContext, ctxM: BrowserContext, trav: Page, mgr: Page;
let code = '', tPersona = '', mPersona = '';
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
  ctxT = await browser.newContext({ ...vp, permissions: ['clipboard-read', 'clipboard-write'] });
  const o = await ctxT.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  ({ p: trav, persona: tPersona } = await seat(ctxT, base, 'Traveler'));
  ctxM = await browser.newContext(vp);
  ({ p: mgr, persona: mPersona } = await seat(ctxM, base, 'Manager'));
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
const summary = () => trav.getByTestId('handoff');

test('AC-06.1 a cleared trip shows the hand-off summary: persona, destination, dates, reason, class, cost, "Approved by" with the time, every flag word for word, and the booking line', async ({}, info) => {
  const start = orgDay(9), end = orgDay(12);
  await approved('Handoff A', info, { start_date: start, end_date: end, travel_class: 'Business', longest_segment_hours: 8, cost_saving: false });
  const s = summary();
  await expect(s).toBeVisible();
  await expect(trav.getByText('Hand-off summary', { exact: true })).toBeVisible();
  for (const [k, v] of [['Traveler', tPersona], ['Destination', 'Handoff A'], ['Dates', `${start} to ${end}`], ['Business reason', 'Supplier review'],
    ['Travel class', 'Business'], ['Estimated cost, in US dollars', '$1,200']]) {
    await expect(s.getByTestId('handoff-row').filter({ hasText: new RegExp(`^${esc(k)}`) })).toHaveText(`${k}${v}`);
  }
  await expect(s.getByTestId('handoff-row').filter({ hasText: /^Cleared/ })).toHaveText(new RegExp(`^ClearedApproved by ${esc(mPersona)} · ${T}$`));
  const flags = (await sql('select flags from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, 'Handoff A']))[0].flags;
  expect(flags.length).toBeGreaterThan(0);
  for (const f of flags) await expect(s.getByTestId('flag').filter({ hasText: f.title })).toContainText(f.quote);
  await expect(s.getByText(BOOK, { exact: true })).toBeVisible();
  await shot(trav, info, 'st06-handoff'); await checkA11y(trav);
});

test('AC-06.1 a notice-only trip says "Notice sent to manager" with the time, and a Booked trip keeps its summary', async ({}, info) => {
  await sql('update public.rooms set org_rule = $2 where code = $1', [code, 'notice_only']);
  try {
    const id = await submitted('Handoff N');
    await open(trav, id, info);
    await expect(summary().getByTestId('handoff-row').filter({ hasText: /^Cleared/ })).toHaveText(new RegExp(`^ClearedNotice sent to manager · ${T}$`));
    await shot(trav, info, 'st06-notice');
    await sql("update public.trips set status = 'booked' where id = $1", [id]);
    await open(trav, id, info);
    await expect(trav.getByRole('heading', { name: /^Handoff N/ })).toContainText('Booked');
    await expect(summary()).toBeVisible();
    await expect(summary().getByText(BOOK, { exact: true })).toBeVisible();
  } finally {
    await sql('update public.rooms set org_rule = $2 where code = $1', [code, 'approval_required']);
  }
});

test('AC-06.2 PF-04 a trip with the government-official flag carries "Additional approvals may be required. This app does not give them."', async ({}, info) => {
  await approved('Handoff G', info, { gov_official: true });
  await expect(summary().getByText(GOV, { exact: true })).toBeVisible();
  await expect(summary().getByTestId('flag').filter({ hasText: 'Government official' })).toBeVisible();
  await shot(trav, info, 'st06-gov'); await checkA11y(trav);
});

test('AC-06.3 Copy summary puts the same text as the summary on the screen on the clipboard and shows "Copied"', async ({}, info) => {
  await approved('Handoff C', info, { gov_official: true });
  await trav.getByRole('button', { name: 'Copy summary' }).click();
  await expect(trav.getByRole('status').filter({ hasText: 'Copied' })).toHaveText('Copied');
  const onScreen = await summary().evaluate((el) => (el as HTMLElement).innerText);
  const clip = await trav.evaluate(() => navigator.clipboard.readText());
  expect(clip).toBe(onScreen);
  expect(clip).toContain('Handoff C');
  expect(clip).toContain(BOOK);
  await shot(trav, info, 'st06-copied'); await checkA11y(trav);
});

test('AC-06.4 when the browser refuses the copy, "Couldn\'t copy. Select the text and copy it by hand." shows and the summary stays', async ({}, info) => {
  await approved('Handoff F', info);
  await trav.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); });
  await trav.getByRole('button', { name: 'Copy summary' }).click();
  await expect(trav.getByRole('alert')).toHaveText("Couldn't copy. Select the text and copy it by hand.");
  await expect(summary()).toBeVisible();
  await expect(summary().getByText(BOOK, { exact: true })).toBeVisible();
  await shot(trav, info, 'st06-copyfail'); await checkA11y(trav);
});

test('AC-06.5 no hand-off summary while the trip is "Waiting for manager", "Declined" or "Cancelled"', async ({}, info) => {
  const id = await submitted('Handoff W');
  await open(trav, id, info);
  await expect(trav.getByRole('heading', { name: /^Handoff W/ })).toContainText('Waiting for manager');
  await expect(summary()).toHaveCount(0);
  await expect(trav.getByRole('button', { name: 'Copy summary' })).toHaveCount(0);
  await open(mgr, id, info);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill('Not this quarter');
  await mgr.getByRole('button', { name: 'Decline' }).click();
  await expect(trav.getByRole('heading', { name: /^Handoff W/ })).toContainText('Declined', { timeout: 15000 });
  await expect(summary()).toHaveCount(0);
  await sql("update public.trips set status = 'cancelled' where id = $1", [id]);
  await open(trav, id, info);
  await expect(trav.getByRole('heading', { name: /^Handoff W/ })).toContainText('Cancelled');
  await expect(summary()).toHaveCount(0);
  await expect(trav.getByRole('button', { name: 'Copy summary' })).toHaveCount(0);
});
