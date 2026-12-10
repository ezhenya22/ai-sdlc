import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-09 on screen: the org leader's report, a Traveler and a Manager window of the same room, per width (serial).
test.describe.configure({ mode: 'serial' });
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
const expected = JSON.parse(readFileSync('supabase/seed/expected.json', 'utf8'));
const SEEDED = ['Chicago', 'Denver', 'Toronto', 'Atlanta', 'Dallas', 'Seattle', 'London', 'Phoenix', 'Boston', 'New York'];

let ctxO: BrowserContext, ctxT: BrowserContext, ctxM: BrowserContext, org: Page, trav: Page, mgr: Page;
test.beforeAll(async ({ browser }, info) => {
  const base = info.project.use.baseURL!;
  const vp = { viewport: info.project.use.viewport ?? undefined };
  ctxO = await browser.newContext(vp);
  org = await ctxO.newPage();
  await org.goto(base);
  await expect(org.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  const code = (await org.getByTestId('room-code').getAttribute('data-code'))!;
  ctxT = await browser.newContext(vp);
  trav = await ctxT.newPage();
  await trav.goto(`${base}?r=${code}`);
  await trav.getByRole('button', { name: 'Traveler' }).click();
  await expect(trav.getByRole('heading', { name: 'My trips' })).toBeVisible({ timeout: 15000 });
  ctxM = await browser.newContext(vp);
  mgr = await ctxM.newPage();
  await mgr.goto(`${base}?r=${code}`);
  await mgr.getByRole('button', { name: 'Manager' }).click();
  await expect(mgr.getByRole('heading', { name: 'Team trips' })).toBeVisible({ timeout: 15000 });
});
test.afterAll(async () => { await ctxO?.close(); await ctxT?.close(); await ctxM?.close(); });

test('AC-09.1 a new room\'s org report shows M-01, M-02 and M-03 as recorded with the seed, the decisions, the waiting count and the trips by status, each "Demo data"', async ({}, info) => {
  await org.getByRole('button', { name: 'Org report' }).click();
  await expect(org.getByRole('heading', { name: 'Org report' })).toBeVisible({ timeout: 15000 });
  await expect(org.getByTestId('m01-value')).toHaveText(`${expected['M-01'].shown} business days`);
  await expect(org.getByTestId('m01-from')).toHaveText(`Target: 1 business day or less · from ${expected['M-01'].decisions} decisions`);
  await expect(org.getByTestId('m02-value')).toHaveText(expected['M-02'].shown);
  await expect(org.getByTestId('m03-value')).toHaveText(expected['M-03'].shown);
  await expect(org.getByTestId('waiting')).toHaveText(`Requests waiting ${expected.waiting} · Demo data`);
  for (const id of ['m01', 'm02', 'm03']) await expect(org.getByTestId(`${id}-label`)).toHaveText('Demo data');
  // CR-04: each number has a plain name, one line that says what it counts, and says whether it meets its target.
  await expect(org.getByTestId('m01')).toContainText('Time to a decision');
  await expect(org.getByTestId('m02')).toContainText('Cleared before booking');
  await expect(org.getByTestId('m03')).toContainText('Finished trips with an outcome');
  await expect(org.getByTestId('m01-what')).toContainText('median wait');
  await expect(org.getByTestId('m01-met')).toHaveText('Meets the target');
  await expect(org.getByTestId('m02-from')).toHaveText(`Target: 100% · ${expected['M-02'].cleared_first} of ${expected['M-02'].booked} booked trips`);
  await expect(org.getByTestId('m02-met')).toHaveText('Misses the target');
  await expect(org.getByTestId('m03-from')).toHaveText(`Target: 90% · ${expected['M-03'].recorded} of ${expected['M-03'].finished} finished trips`);
  await expect(org.getByTestId('m03-met')).toHaveText('Misses the target');
  await expect(org.getByTestId('targets-note')).toContainText('M-01, M-02 and M-03');
  for (const [k, label] of [['waiting', 'Waiting for manager'], ['cleared', 'Cleared to book'], ['declined', 'Declined'], ['booked', 'Booked'], ['cancelled', 'Cancelled']]) {
    await expect(org.getByTestId(`status-${k}`)).toHaveText(`${label} ${expected.by_status[k]} · Demo data`);
  }
  await shot(org, info, 'st09-report'); await checkA11y(org);
});

test('AC-09.2 NL-01 when a manager decides a live request, the open report shows one decision more within 2 seconds, without a reload', async ({}, info) => {
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(trav, { ...validTrip(), destination: 'Report live A' });
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: 'Report live A' })).toBeVisible({ timeout: 15000 });
  await expect(org.getByTestId('waiting')).toHaveText('Requests waiting 1 · Demo data + 1 live', { timeout: 2000 });
  await mgr.getByTestId('team-row').filter({ hasText: 'Report live A' }).click();
  const clicked = Date.now();
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(org.getByTestId('m01-from')).toHaveText(`Target: 1 business day or less · from ${expected['M-01'].decisions + 1} decisions`, { timeout: 2000 });
  info.annotations.push({ type: 'NL-01 ms', description: String(Date.now() - clicked) });
  expect(Date.now() - clicked).toBeLessThanOrEqual(2000);
  await expect(org.getByTestId('m01-label')).toHaveText('Demo data + 1 live');
  await expect(org.getByTestId('status-cleared')).toHaveText(`Cleared to book ${expected.by_status.cleared + 1} · Demo data + 1 live`);
  await expect(org.getByTestId('status-booked')).toHaveText(`Booked ${expected.by_status.booked} · Demo data`);   // no live trip there
  await shot(org, info, 'st09-live');
});

test('AC-09.4 the report shows totals only: no trip, destination, business reason or cost', async ({}, info) => {
  const text = (await org.locator('main').textContent()) ?? '';
  for (const leak of [...SEEDED, 'Report live A', 'Supplier review', '$']) expect(text).not.toContain(leak);
  await org.getByTestId('status-cancelled').scrollIntoViewIfNeeded();
  if (process.env.SHOTS && info.project.name === 'phone-360') await org.screenshot({ path: `${process.env.SHOTS}/st09-end-360.png` });   // the end, as it fills the screen
});

test('AC-09.5 a seeded trip carries "Demo data" in the manager\'s list and when opened', async ({}, info) => {
  await mgr.getByRole('link', { name: '‹ Team trips' }).click();
  // CR-03: the seeded demo trips start folded under one button, and the live trip stays in view above them.
  const seeded = mgr.getByTestId('team-row').filter({ hasText: 'Ellis (demo) · London' });
  await expect(mgr.getByTestId('decided').getByTestId('team-row').filter({ hasText: 'Report live A' })).toBeVisible();
  await expect(seeded).toHaveCount(0);                                              // folded: read after the list is drawn
  await expect(mgr.getByTestId('decided').getByText('Demo data')).toHaveCount(0);   // "Decided" holds the room's own trips only
  await expect(mgr.getByTestId('none-waiting')).toHaveText('No requests waiting. New requests appear here by themselves.');
  await mgr.getByRole('button', { name: /^Show the demo history \(\d+ trips\)$/ }).click();
  await expect(mgr.getByRole('button', { name: 'Hide the demo history' })).toHaveAttribute('aria-expanded', 'true');
  await expect(mgr.getByTestId('seeded').getByTestId('team-row')).toHaveCount(10);
  await checkA11y(mgr);                                                             // the opened list, scanned
  await expect(seeded).toContainText('Demo data');
  await expect(mgr.getByTestId('team-row').filter({ hasText: 'Report live A' })).not.toContainText('Demo data');
  await shot(mgr, info, 'st09-seeded');
  await seeded.click();
  await expect(mgr.getByText('Demo data', { exact: true })).toBeVisible({ timeout: 15000 });
  await checkA11y(mgr);
});
