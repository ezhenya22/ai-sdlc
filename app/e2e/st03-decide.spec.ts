import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-03 on screen: a Traveler window and two Manager windows of one room, per width (serial). The second manager's
// live channel is blocked, so its screen keeps the values it read: that is how a stale screen meets a decided or
// changed trip (AC-03.4, AC-03.7) without racing the clock.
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

let ctxT: BrowserContext, ctxM: BrowserContext, ctxM2: BrowserContext, trav: Page, mgr: Page, mgr2: Page;
let code = '', mPersona = '';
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
  trav = (await seat(ctxT, base, 'Traveler')).p;
  ctxM = await browser.newContext(vp);
  ({ p: mgr, persona: mPersona } = await seat(ctxM, base, 'Manager'));
  ctxM2 = await browser.newContext(vp);
  await ctxM2.routeWebSocket(/realtime/, () => { /* never connects: this window sees no live change */ });
  mgr2 = (await seat(ctxM2, base, 'Manager')).p;
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); await ctxM2?.close(); });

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

test('AC-03.1 approving a waiting trip makes it "Cleared to book", the history shows "Approved" with the persona, the time and the reason, and it stays in Team trips', async ({}, info) => {
  const id = await submitted('Approve A');
  await open(mgr, id, info);
  await shot(mgr, info, 'st03-trip'); await checkA11y(mgr);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill('Within budget');
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: /^Approve A/ })).toContainText('Cleared to book', { timeout: 15000 });
  await expect(mgr.getByTestId('history').getByRole('listitem').last()).toHaveText(new RegExp(`^Approved · ${esc(mPersona)} · ${T} · Reason: Within budget$`));
  await expect(mgr.getByRole('button', { name: 'Approve' })).toHaveCount(0);
  await shot(mgr, info, 'st03-approved');
  await mgr.getByRole('link', { name: '‹ Team trips' }).click();
  await expect(mgr.getByTestId('decided').getByTestId('team-row').filter({ hasText: 'Approve A' }))
    .toHaveText(new RegExp(`· Approve A · Approved by ${esc(mPersona)} · ${T}\\s*Cleared to book$`));
  await shot(mgr, info, 'st03-list');
});

test('AC-03.2 declining with a reason makes it "Declined", and the traveler sees the reason on the trip', async ({}, info) => {
  const id = await submitted('Decline B');
  await trav.getByTestId('trip-row').filter({ hasText: 'Decline B' }).click();
  await open(mgr, id, info);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill('Combine it with the January visit');
  await mgr.getByRole('button', { name: 'Decline' }).click();
  await expect(mgr.getByRole('heading', { name: /^Decline B/ })).toContainText('Declined', { timeout: 15000 });
  await expect(trav.getByRole('heading', { name: /^Decline B/ })).toContainText('Declined', { timeout: 2000 });   // live, NL-01
  await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toHaveText(new RegExp(`^Declined by ${esc(mPersona)} · ${T}Reason: Combine it with the January visit$`));
  await shot(trav, info, 'st03-declined-t'); await checkA11y(trav);
});

test('AC-03.3 declining with no reason shows "Add a reason for declining" and the status does not change', async ({}, info) => {
  const id = await submitted('No reason C');
  await open(mgr, id, info);
  await mgr.getByRole('button', { name: 'Decline' }).click();
  await expect(mgr.getByTestId('err-reason')).toHaveText('Add a reason for declining');
  await expect(mgr.getByRole('heading', { name: /^No reason C/ })).toContainText('Waiting for manager');
  await shot(mgr, info, 'st03-noreason'); await checkA11y(mgr);
  expect((await sql('select status from public.trips where id = $1', [id]))[0].status).toBe('waiting');
});

test('AC-03.4 a manager whose screen still offers the decision sees "Already decided" with the first manager\'s persona and time, and the first decision stands', async ({}, info) => {
  const id = await submitted('Race D');
  await open(mgr2, id, info);                      // the second manager reads the waiting trip; no live updates reach it
  await open(mgr, id, info);
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: /^Race D/ })).toContainText('Cleared to book', { timeout: 15000 });
  await mgr2.getByLabel('Reason (needed to decline, optional to approve)').fill('Not now');
  await mgr2.getByRole('button', { name: 'Decline' }).click();
  await expect(mgr2.getByRole('alert').filter({ hasText: 'Already decided' })).toHaveText(new RegExp(`^Already decided · Approved by ${esc(mPersona)} · ${T}$`), { timeout: 15000 });
  await shot(mgr2, info, 'st03-already'); await checkA11y(mgr2);
  expect((await sql('select status from public.trips where id = $1', [id]))[0].status).toBe('cleared');
  expect((await sql(`select count(*)::int n from public.trip_events where trip_id = $1 and kind in ('approved','declined')`, [id]))[0].n).toBe(1);
});

test('AC-03.5 a cleared, booked, declined or cancelled trip offers no Approve or Decline, and no decision is recorded', async ({}, info) => {
  for (const status of ['cleared', 'booked', 'declined', 'cancelled']) {
    const id = await submitted(`Done ${status}`);
    await sql('update public.trips set status = $2 where id = $1', [id, status]);
    await open(mgr, id, info);
    await expect(mgr.getByRole('button', { name: 'Approve' })).toHaveCount(0);
    await expect(mgr.getByRole('button', { name: 'Decline' })).toHaveCount(0);
    if (status === 'booked') await shot(mgr, info, 'st03-booked');
    expect((await sql(`select count(*)::int n from public.trip_events where trip_id = $1 and kind in ('approved','declined')`, [id]))[0].n).toBe(0);
  }
});

test('AC-03.6 a waiting trip whose start date has passed says so, can be declined, and its approval is refused', async ({}, info) => {
  const id = await submitted('Passed E', { start_date: orgDay(1), end_date: orgDay(2) });
  await sql('update public.trips set start_date = $2, end_date = $3 where id = $1', [id, orgDay(-1), orgDay(0)]);
  await open(mgr, id, info);
  await expect(mgr.getByRole('alert').filter({ hasText: 'Start date has passed' })).toHaveText('Start date has passed');
  await expect(mgr.getByRole('button', { name: 'Approve' })).toHaveAttribute('aria-disabled', 'true');
  await mgr.getByRole('button', { name: 'Approve' }).click({ force: true });   // a person can still tap it; nothing happens
  expect((await sql('select status from public.trips where id = $1', [id]))[0].status).toBe('waiting');
  await shot(mgr, info, 'st03-passed'); await checkA11y(mgr);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill('Trip date passed before review');
  await mgr.getByRole('button', { name: 'Decline' }).click();
  await expect(mgr.getByRole('heading', { name: /^Passed E/ })).toContainText('Declined', { timeout: 15000 });
  await shot(mgr, info, 'st03-passed-declined');
});

test('AC-03.7 a decision on values that changed since the screen read them shows "This trip changed. Review it again." with the current values, and nothing is recorded', async ({}, info) => {
  const id = await submitted('Changed F');
  await open(mgr2, id, info);                      // stale screen: no live updates
  await sql(`update public.trips set destination = 'Changed F Montreal' where id = $1`, [id]);   // a change (ST-13 waits)
  await mgr2.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr2.getByRole('alert').filter({ hasText: 'This trip changed' })).toHaveText('This trip changed. Review it again.', { timeout: 15000 });
  await expect(mgr2.getByRole('heading', { name: /^Changed F Montreal/ })).toBeVisible();      // the current values
  await shot(mgr2, info, 'st03-changed'); await checkA11y(mgr2);
  expect((await sql(`select count(*)::int n from public.trip_events where trip_id = $1 and kind in ('approved','declined')`, [id]))[0].n).toBe(0);
});
