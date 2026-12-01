import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import { orgDay, validTrip, type TripInput } from '../tests/helpers/trips';
import { SHOWN, type Shown } from '../tests/helpers/flags';

// ST-04 on screen: the traveler and a manager open the same trip and see the same flags, word for word, with the
// section. One room, one Traveler and one Manager window per width; the rows run in turn (serial).
test.describe.configure({ mode: 'serial' });
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function fill(page: Page, t: TripInput) {
  await page.getByLabel('Destination').fill(t.destination ?? '');
  await page.getByLabel('Start date').fill(t.start_date ?? '');
  await page.getByLabel('End date').fill(t.end_date ?? '');
  await page.getByLabel('Business reason').fill(t.business_reason ?? '');
  await page.getByLabel('Estimated cost, in US dollars').fill(String(t.estimated_cost ?? ''));
  await page.getByLabel('Travel class').selectOption(t.travel_class ?? '');
  if (t.travel_class === 'Business') {
    await page.getByLabel('Longest flight segment, in hours').fill(String(t.longest_segment_hours ?? ''));
    await page.getByRole('group', { name: 'Is there a cost saving?' }).getByLabel(t.cost_saving ? 'Yes' : 'No').check();
  }
  await page.getByRole('group', { name: 'Travel or lodging for a non-US government official?' }).getByLabel(t.gov_official ? 'Yes' : 'No').check();
}

let ctxT: BrowserContext, ctxM: BrowserContext, trav: Page, mgr: Page;
test.beforeAll(async ({ browser }, info) => {
  const base = info.project.use.baseURL!;
  ctxT = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });
  const o = await ctxT.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  const code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  trav = await ctxT.newPage();
  await trav.goto(`${base}?r=${code}`);
  await trav.getByRole('button', { name: 'Traveler' }).click();
  await expect(trav.getByText(/^Traveler seat · /)).toBeVisible({ timeout: 15000 });
  ctxM = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });
  mgr = await ctxM.newPage();
  await mgr.goto(`${base}?r=${code}`);
  await mgr.getByRole('button', { name: 'Manager' }).click();
  await expect(mgr.getByText(/^Manager seat · /)).toBeVisible({ timeout: 15000 });
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); });

/** Submits a trip from the Traveler window and returns its id, read from the trip's address. */
async function submitted(t: Partial<TripInput>, name: string): Promise<string> {
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fill(trav, { ...validTrip(), ...t, destination: name });
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await trav.getByTestId('trip-row').filter({ hasText: name }).click();
  await expect(trav.getByRole('heading', { name: new RegExp(`^${name}`) })).toBeVisible({ timeout: 15000 });
  return trav.url().split('#trip/')[1];
}
async function seesFlags(page: Page, shown: Shown[]) {
  const flags = page.getByTestId('flag');
  await expect(flags).toHaveCount(shown.length);
  for (const [i, s] of shown.entries()) {
    const f = flags.nth(i);
    await expect(f.getByTestId('flag-title')).toHaveText(`⚑ ${s.title}`);
    await expect(f.getByTestId('flag-line')).toHaveText(s.lines);
    await expect(f.getByTestId('flag-quote')).toHaveText(s.quote);
    await expect(f.getByTestId('flag-after')).toHaveText(s.after);   // the PRD's order: the exact words, then the line
    await expect(f.getByTestId('flag-source')).toHaveText(s.source);
  }
  if (!shown.length) await expect(page.getByText('No policy flags', { exact: true })).toBeVisible();
}
async function bothSee(info: TestInfo, id: string, shown: Shown[], shotName?: string) {
  await seesFlags(trav, shown);
  if (shotName) { await shot(trav, info, `${shotName}-traveler`); await checkA11y(trav); }
  await mgr.goto(`${info.project.use.baseURL}#trip/${id}`);
  await expect(mgr.getByText(/^Manager seat · /)).toBeVisible({ timeout: 15000 });
  await seesFlags(mgr, shown);
  if (shotName) { await shot(mgr, info, `${shotName}-manager`); await checkA11y(mgr); }
  await trav.getByRole('link', { name: '‹ My trips' }).click();
}
const far = { start_date: orgDay(30), end_date: orgDay(32) };

test('AC-04.1 PF-01 the traveler and the manager see the Business class flag word for word, with its section', async ({}, info) => {
  const id = await submitted({ ...far, travel_class: 'Business', longest_segment_hours: 8, cost_saving: false }, 'Flag PF-01');
  await bothSee(info, id, [SHOWN['PF-01']!]);
});
test('AC-04.1 PF-02 the traveler and the manager see "Business class: the traveler states a cost saving"', async ({}, info) => {
  const id = await submitted({ ...far, travel_class: 'Business', longest_segment_hours: 3, cost_saving: true }, 'Flag PF-02');
  await bothSee(info, id, [SHOWN['PF-02']!], 'st04-traveler');
});
test('AC-04.1 PF-04 the traveler and the manager see the government-official words and "This app flags it and does not decide it"', async ({}, info) => {
  const id = await submitted({ ...far, gov_official: true }, 'Flag PF-04');
  await bothSee(info, id, [SHOWN['PF-04']!]);
});
test('AC-04.1 PF-05 a trip starting in 9 days shows the SAMPLE threshold and the exact words, together with the other rows that fire', async ({}, info) => {
  const id = await submitted({ start_date: orgDay(9), end_date: orgDay(12), travel_class: 'Business', longest_segment_hours: 8, cost_saving: false, gov_official: true }, 'Flag PF-05');
  await bothSee(info, id, [SHOWN['PF-01']!, SHOWN['PF-04']!, SHOWN['PF-05']!], 'st04-trip');
});
test('AC-04.2 PF-03 Business class over 9 hours and nothing else: both see "No policy flags"', async ({}, info) => {
  const id = await submitted({ ...far, travel_class: 'Business', longest_segment_hours: 11, cost_saving: false }, 'Flag PF-03');
  await bothSee(info, id, [], 'st04-noflags');
});
