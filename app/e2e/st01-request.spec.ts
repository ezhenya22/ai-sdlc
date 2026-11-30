import { test, expect, checkA11y } from './fixtures';
import type { Browser, BrowserContext, Page, TestInfo } from '@playwright/test';
import { chars, rowCases, TOO_LONG, validTrip, type TripInput } from '../tests/helpers/trips';

// ST-01 on screen, at 360 CSS pixels and laptop size. Names start with their AC id and row (sdlc/ids.md).
// One Traveler seat per width runs every row in turn (serial), so a run uses two guest sign-ins per width, not fifty.
test.describe.configure({ mode: 'serial' });

async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
const LABEL: Record<keyof TripInput, string> = {
  destination: 'Destination', start_date: 'Start date', end_date: 'End date', business_reason: 'Business reason',
  estimated_cost: 'Estimated cost, in US dollars', travel_class: 'Travel class', longest_segment_hours: 'Longest flight segment, in hours',
  cost_saving: 'Is there a cost saving?', gov_official: 'Travel or lodging for a non-US government official?',
};

async function fill(page: Page, t: TripInput) {
  await page.getByLabel('Destination').fill(t.destination ?? '');
  await page.getByLabel('Start date').fill(t.start_date ?? '');
  await page.getByLabel('End date').fill(t.end_date ?? '');
  await page.getByLabel('Business reason').fill(t.business_reason ?? '');
  await page.getByLabel('Estimated cost, in US dollars').fill(t.estimated_cost == null ? '' : String(t.estimated_cost));
  await page.getByLabel('Travel class').selectOption(t.travel_class ?? '');
  if (t.travel_class === 'Business') {
    await page.getByLabel('Longest flight segment, in hours').fill(t.longest_segment_hours == null ? '' : String(t.longest_segment_hours));
    if (t.cost_saving != null) await page.getByRole('group', { name: LABEL.cost_saving }).getByLabel(t.cost_saving ? 'Yes' : 'No').check();
  }
  if (t.gov_official != null) await page.getByRole('group', { name: LABEL.gov_official }).getByLabel(t.gov_official ? 'Yes' : 'No').check();
}
/** The error shown under one field: each field (or fieldset) holds its own message. */
const errorOf = (page: Page, f: keyof TripInput) => page.getByTestId(`err-${f}`);

let ctx: BrowserContext;
let page: Page;
let persona = '';
let submitted = 0;          // trips this seat has submitted so far in this serial run

async function traveler(browser: Browser, info: TestInfo) {
  const owner = await browser.newContext();
  const o = await owner.newPage();
  await o.goto(info.project.use.baseURL!);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  const code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  ctx = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });
  page = await ctx.newPage();
  await page.goto(`${info.project.use.baseURL}?r=${code}`);
  await page.getByRole('button', { name: 'Traveler' }).click();
  persona = (await page.getByText(/^Traveler seat · /).textContent())!.replace('Traveler seat · ', '');
  await owner.close();
}

async function breaksOnScreen(row: string, info: TestInfo) {
  const c = rowCases().find((x) => x.row === row)!;
  await page.goto(`${info.project.use.baseURL}#new`);
  const before = await page.evaluate(() => sessionStorage.length);   // keep the window's seat
  expect(before).toBeGreaterThan(0);
  await fill(page, { ...validTrip(), ...c.breaks });
  await page.getByRole('button', { name: 'Submit request' }).click();
  await expect(errorOf(page, c.field)).toHaveText(c.message);
  await expect(page.locator('[data-testid^="err-"]')).toHaveCount(1);   // fields that meet their rules show none
  if (c.row === 'RF-01') await shot(page, info, 'st01-errors');
  await page.goto(`${info.project.use.baseURL}#`);
  await expect(page.getByRole('heading', { name: 'My trips' })).toBeVisible();
  await expect(page.getByTestId('trip-row')).toHaveCount(submitted);   // the refused submit created no trip
}

async function meetsOnScreen(rowId: string, info: TestInfo) {
  const c = rowCases().find((x) => x.row === rowId)!;
  await page.goto(`${info.project.use.baseURL}#new`);
  if (c.row === 'RF-01') { await expect(page.getByText('Org rule: approval required · SAMPLE: configurable, not Walmart policy')).toBeVisible(); await shot(page, info, 'st01-form'); }
  const trip = { ...validTrip(), ...c.meets, destination: `Toronto ${c.row}` };
  await fill(page, trip);
  await page.getByRole('button', { name: 'Submit request' }).click();
  await expect(page.getByRole('heading', { name: 'My trips' })).toBeVisible({ timeout: 15000 });
  submitted++;
  const row = page.getByTestId('trip-row').filter({ hasText: `Toronto ${c.row} · ${trip.start_date} to ${trip.end_date}` });
  await expect(row).toContainText('Waiting for manager');
  if (c.row === 'RF-12') { await shot(page, info, 'st01-submitted'); await checkA11y(page); }
  await row.click();
  await expect(page.getByRole('heading', { name: new RegExp(`^Toronto ${c.row}`) })).toBeVisible();
  await expect(page.getByTestId('history').getByRole('listitem')).toHaveText([new RegExp(`^Submitted · ${persona.replace(/[()]/g, '\\$&')} · \\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2} CT$`)]);
  if (c.row === 'RF-12') { await shot(page, info, 'st01-trip'); await checkA11y(page); }
}

test.describe('ST-01 Request a trip', () => {
  test.beforeAll(async ({ browser }, info) => { await traveler(browser, info); });
  test.afterAll(async () => { await ctx?.close(); });

  test('AC-01.2 RF-01 a destination that breaks the row shows "Needed to submit" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-01', info));
  test('AC-01.2 RF-02 a start_date that breaks the row shows "Needed to submit" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-02', info));
  test('AC-01.2 RF-03 a start_date that breaks the row shows "Start date has passed" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-03', info));
  test('AC-01.2 RF-04 a end_date that breaks the row shows "Needed to submit" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-04', info));
  test('AC-01.2 RF-05 a end_date that breaks the row shows "End date is before the start date" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-05', info));
  test('AC-01.2 RF-06 a business_reason that breaks the row shows "Add the business reason" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-06', info));
  test('AC-01.2 RF-07 a estimated_cost that breaks the row shows "Enter a cost above 0" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-07', info));
  test('AC-01.2 RF-08 a travel_class that breaks the row shows "Needed to submit" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-08', info));
  test('AC-01.2 RF-09 a longest_segment_hours that breaks the row shows "Needed for Business class" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-09', info));
  test('AC-01.2 RF-10 a longest_segment_hours that breaks the row shows "Enter hours above 0" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-10', info));
  test('AC-01.2 RF-11 a cost_saving that breaks the row shows "Needed for Business class" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-11', info));
  test('AC-01.2 RF-12 a gov_official that breaks the row shows "Needed to submit" on that field only, and no trip is created', ({}, info) => breaksOnScreen('RF-12', info));
  test('AC-01.1 RF-01 a trip whose destination meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-01', info));
  test('AC-01.1 RF-02 a trip whose start_date meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-02', info));
  test('AC-01.1 RF-03 a trip whose start_date meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-03', info));
  test('AC-01.1 RF-04 a trip whose end_date meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-04', info));
  test('AC-01.1 RF-05 a trip whose end_date meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-05', info));
  test('AC-01.1 RF-06 a trip whose business_reason meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-06', info));
  test('AC-01.1 RF-07 a trip whose estimated_cost meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-07', info));
  test('AC-01.1 RF-08 a trip whose travel_class meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-08', info));
  test('AC-01.1 RF-09 a trip whose longest_segment_hours meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-09', info));
  test('AC-01.1 RF-10 a trip whose longest_segment_hours meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-10', info));
  test('AC-01.1 RF-11 a trip whose cost_saving meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-11', info));
  test('AC-01.1 RF-12 a trip whose gov_official meets the row appears in My trips as "Waiting for manager", its history "Submitted" with the persona and the time', ({}, info) => meetsOnScreen('RF-12', info));

  test('AC-01.3 NL-16 a destination or business reason over 500 characters shows "Use 500 characters or fewer" and nothing is saved; 500 is accepted', async ({}, info) => {
    for (const field of ['destination', 'business_reason'] as const) {
      await page.goto(`${info.project.use.baseURL}#new`);
      await fill(page, { ...validTrip(), [field]: chars(501) });
      await page.getByRole('button', { name: 'Submit request' }).click();
      await expect(errorOf(page, field)).toHaveText(TOO_LONG);
      await expect(page.locator('[data-testid^="err-"]')).toHaveCount(1);
      if (field === 'business_reason') await shot(page, info, 'st01-toolong');
    }
    await page.goto(`${info.project.use.baseURL}#`);
    await expect(page.getByTestId('trip-row')).toHaveCount(submitted);
    await page.goto(`${info.project.use.baseURL}#new`);
    await fill(page, { ...validTrip(), destination: chars(500) });
    await page.getByRole('button', { name: 'Submit request' }).click();
    await expect(page.getByTestId('trip-row')).toHaveCount(submitted + 1, { timeout: 15000 });
  });
});
