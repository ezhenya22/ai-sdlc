import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, rowCases, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-02 on screen: a Traveler window and a Manager window of one room, per width; the cases run in turn (serial).
test.describe.configure({ mode: 'serial' });
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function sql(q: string, args: unknown[] = []) {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { return (await db.query(q, args)).rows; } finally { await db.end(); }
}
async function declineByManager(tripId: string, reason = 'Combine it with the January visit') {
  await sql(`update public.trips set status = 'declined' where id = $1`, [tripId]);
  await sql(`insert into public.trip_events (trip_id, room_id, kind, persona, at, reason) select id, room_id, 'declined', 'Marlowe (demo)', now(), $2 from public.trips where id = $1`, [tripId, reason]);
}

let ctxT: BrowserContext, ctxM: BrowserContext, trav: Page, mgr: Page, code = '', persona = '';
test.beforeAll(async ({ browser }, info) => {
  const base = info.project.use.baseURL!;
  ctxT = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });
  const o = await ctxT.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  trav = await ctxT.newPage();
  await trav.goto(`${base}?r=${code}`);
  await trav.getByRole('button', { name: 'Traveler' }).click();
  persona = (await trav.getByText(/^Traveler seat · /).textContent())!.replace('Traveler seat · ', '');
  ctxM = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });
  mgr = await ctxM.newPage();
  await mgr.goto(`${base}?r=${code}`);
  await mgr.getByRole('button', { name: 'Manager' }).click();
  await expect(mgr.getByRole('heading', { name: 'Team trips' })).toBeVisible({ timeout: 15000 });
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); });

/** Submits a trip from the Traveler window; returns the moment the submit was clicked (NL-01's clock starts there). */
async function submitTrip(name: string, extra = {}): Promise<number> {
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(trav, { ...validTrip(), ...extra, destination: name });
  const clicked = Date.now();
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: name })).toBeVisible({ timeout: 15000 });
  return clicked;
}
const tripIdOf = async (name: string) => (await sql('select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, name]))[0].id as string;
let declinedId = '';

test('AC-02.1 NL-01 a submitted trip shows "Waiting for manager" and appears in the manager\'s open list within 2 seconds, no reload', async ({}, info) => {
  await expect(mgr.getByRole('heading', { name: 'Team trips' })).toBeVisible();
  const shown = await submitTrip('Live A');                          // NL-01 from the submit click (ST-02 review J1)
  await expect(trav.getByTestId('trip-row').filter({ hasText: 'Live A' })).toContainText('Waiting for manager');
  await expect(mgr.getByTestId('team-row').filter({ hasText: `${persona} · Live A` })).toBeVisible({ timeout: Math.max(1, 2000 - (Date.now() - shown)) });
  info.annotations.push({ type: 'NL-01 ms', description: String(Date.now() - shown) });
  expect(Date.now() - shown).toBeLessThanOrEqual(2000);
  await expect(mgr.getByTestId('waiting')).toContainText('Live A');
  await shot(mgr, info, 'm-home'); await checkA11y(mgr);
});

test('AC-02.3 a waiting trip says "Waiting for your manager" and offers no hand-off summary', async ({}, info) => {
  await trav.getByTestId('trip-row').filter({ hasText: 'Live A' }).click();
  await expect(trav.getByText('Waiting for your manager', { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(trav.getByText(/hand-off summary/i)).toHaveCount(0);
  await expect(trav.getByRole('button', { name: /summary/i })).toHaveCount(0);
  await shot(trav, info, 'st02-waiting'); await checkA11y(trav);
  await trav.getByRole('link', { name: '‹ My trips' }).click();
});

test('AC-02.4 a declined trip, revised and submitted again, waits for the manager and its history shows "Resubmitted" after the decline', async ({}, info) => {
  await submitTrip('Revise B');
  const id = await tripIdOf('Revise B');
  await trav.getByTestId('trip-row').filter({ hasText: 'Revise B' }).click();
  await declineByManager(id);
  await expect(trav.getByRole('heading', { name: /^Revise B/ })).toContainText('Declined', { timeout: 2000 });   // live
  await expect(trav.getByText(/^Declined by Marlowe \(demo\) · \d{4}-\d{2}-\d{2} \d{2}:\d{2} CT/)).toBeVisible();
  await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toContainText('Reason: Combine it with the January visit');
  await shot(trav, info, 'st02-declined');
  await trav.getByRole('button', { name: 'Revise and submit again' }).click();
  await expect(trav.getByRole('heading', { name: /^Revise Revise B/ })).toBeVisible();
  await shot(trav, info, 'st02-revise');
  await trav.getByLabel('Start date').fill(orgDay(37));
  await trav.getByLabel('End date').fill(orgDay(39));
  await trav.getByRole('button', { name: 'Submit again' }).click();
  await expect(trav.getByRole('heading', { name: /^Revise B/ })).toContainText('Waiting for manager', { timeout: 15000 });
  const t = '\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2} CT';
  const p = persona.replace(/[()]/g, '\\$&');
  await expect(trav.getByTestId('history').getByRole('listitem')).toHaveText([
    new RegExp(`^Submitted · ${p} · ${t}$`),
    new RegExp(`^Declined · Marlowe \\(demo\\) · ${t} · Reason: Combine it with the January visit$`),
    new RegExp(`^Resubmitted · ${p} · ${t}$`),
  ]);
  await shot(trav, info, 'st02-resubmitted'); await checkA11y(trav);
  await trav.getByRole('link', { name: '‹ My trips' }).click();
});

test.describe('AC-02.5 a revision that breaks a rule', () => {
  test.beforeAll(async () => {
    await submitTrip('Revise C');
    declinedId = await tripIdOf('Revise C');
    await declineByManager(declinedId);
  });
  async function breaksOnRevise(row: string, info: TestInfo) {
    const c = rowCases().find((x) => x.row === row)!;
    await trav.goto(`${info.project.use.baseURL}#revise/${declinedId}`);
    await trav.reload();                                            // each row starts from the saved trip, not the last row's form
    await expect(trav.getByRole('heading', { name: /^Revise Revise C/ })).toBeVisible({ timeout: 15000 });
    await fillTrip(trav, { ...validTrip(), ...c.breaks, destination: c.field === 'destination' ? (c.breaks.destination ?? '') : 'Revise C' });
    await trav.getByRole('button', { name: 'Submit again' }).click();
    await expect(trav.getByTestId(`err-${c.field}`)).toHaveText(c.message);
    await expect(trav.locator('[data-testid^="err-"]')).toHaveCount(1);
    if (row === 'RF-03') await shot(trav, info, 'st02-revise-error');
    expect((await sql('select status from public.trips where id = $1', [declinedId]))[0].status).toBe('declined');
  }
  test('AC-02.5 RF-01 a revised destination that breaks the row shows "Needed to submit", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-01', info));
  test('AC-02.5 RF-02 a revised start_date that breaks the row shows "Needed to submit", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-02', info));
  test('AC-02.5 RF-03 a revised start_date that breaks the row shows "Start date has passed", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-03', info));
  test('AC-02.5 RF-04 a revised end_date that breaks the row shows "Needed to submit", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-04', info));
  test('AC-02.5 RF-05 a revised end_date that breaks the row shows "End date is before the start date", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-05', info));
  test('AC-02.5 RF-06 a revised business_reason that breaks the row shows "Add the business reason", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-06', info));
  test('AC-02.5 RF-07 a revised estimated_cost that breaks the row shows "Enter a cost above 0", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-07', info));
  test('AC-02.5 RF-08 a revised travel_class that breaks the row shows "Needed to submit", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-08', info));
  test('AC-02.5 RF-09 a revised longest_segment_hours that breaks the row shows "Needed for Business class", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-09', info));
  test('AC-02.5 RF-10 a revised longest_segment_hours that breaks the row shows "Enter hours above 0", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-10', info));
  test('AC-02.5 RF-11 a revised cost_saving that breaks the row shows "Needed for Business class", nothing is submitted and the trip stays Declined', ({}, info) => breaksOnRevise('RF-11', info));
  // RF-12 can't be broken on this screen: the form opens with the trip's saved answer and a radio can't be un-answered
  // by a person. The server half (a blank answer refused with "Needed to submit") is the server test of the same name.
  test('AC-02.5 RF-12 the revise form keeps the government-official answer, so it can\'t be left blank on screen, and the trip stays Declined', async ({}, info) => {
    await trav.goto(`${info.project.use.baseURL}#revise/${declinedId}`);
    await trav.reload();
    await expect(trav.getByRole('heading', { name: /^Revise Revise C/ })).toBeVisible({ timeout: 15000 });
    const gov = trav.getByRole('group', { name: 'Travel or lodging for a non-US government official?' });
    await expect(gov.getByLabel('No')).toBeChecked();
    expect((await sql('select status from public.trips where id = $1', [declinedId]))[0].status).toBe('declined');
  });
});

test('AC-02.2 NL-01 in a notice-only org the trip is "Cleared to book" at once, its history shows "Notice sent to manager" with the time, and the notice reaches the manager within 2 seconds', async ({}, info) => {
  await sql('update public.rooms set org_rule = $2 where code = $1', [code, 'notice_only']);
  await trav.goto(info.project.use.baseURL!);
  await expect(trav.getByText('Org rule: notice only · SAMPLE: configurable, not Walmart policy')).toBeVisible({ timeout: 15000 });
  await mgr.reload();
  await expect(mgr.getByRole('heading', { name: 'Team trips' })).toBeVisible({ timeout: 15000 });
  const shown = await submitTrip('Notice D');                        // NL-01 from the submit click (ST-02 review J1)
  await expect(trav.getByTestId('trip-row').filter({ hasText: 'Notice D' })).toContainText('Cleared to book');
  await expect(mgr.getByTestId('notices').getByTestId('team-row').filter({ hasText: `${persona} · Notice D · Notice sent to manager` })).toBeVisible({ timeout: Math.max(1, 2000 - (Date.now() - shown)) });
  info.annotations.push({ type: 'NL-01 ms', description: String(Date.now() - shown) });
  expect(Date.now() - shown).toBeLessThanOrEqual(2000);
  await trav.getByTestId('trip-row').filter({ hasText: 'Notice D' }).click();
  const t = '\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2} CT';
  const p = persona.replace(/[()]/g, '\\$&');
  await expect(trav.getByTestId('history').getByRole('listitem')).toHaveText([new RegExp(`^Submitted · ${p} · ${t}$`), new RegExp(`^Notice sent to manager · ${p} · ${t}$`)]);
  await shot(trav, info, 'st02-notice'); await checkA11y(trav);
});
