import { test, expect, checkA11y } from './fixtures';
import type { BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { orgDay, validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-20 on screen (AC-20.1): for every "no" cell of "Who may do what", that seat's screens do not offer the action,
// and a link opened straight to the screen for it shows "Your seat can't do this" and none of the data. A seeded trip
// opened from a Traveler seat is another traveler's trip: "You can't open this trip" (AC-20.2). Rows whose action has
// no screen in MVP 1 (PM-03, PM-07, PM-08, PM-10, PM-11, PM-14, PM-15, PM-16, PM-18) are checked here as "not offered
// on any seat's screens"; the server refusal for them is app/tests/security/st20-seats.test.ts (AC-20.4).
test.describe.configure({ mode: 'serial' });
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function sql(q: string, args: unknown[] = []) {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { return (await db.query(q, args)).rows; } finally { await db.end(); }
}
const NO = "Your seat can't do this";
const NOT_YOURS = "You can't open this trip";

let ctxT: BrowserContext, ctxM: BrowserContext, ctxO: BrowserContext, trav: Page, mgr: Page, org: Page;
let base = '', code = '', waitingId = '', clearedId = '', seededId = '', seededDest = '';
async function seat(ctx: BrowserContext, role: 'Traveler' | 'Manager') {
  const p = await ctx.newPage();
  await p.goto(`${base}?r=${code}`);
  await p.getByRole('button', { name: role }).click();
  await expect(p.getByText(new RegExp(`^${role} seat · `))).toBeVisible({ timeout: 15000 });
  return p;
}
async function submitted(name: string): Promise<string> {
  await trav.goto(`${base}?r=${code}#`);
  await trav.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(trav, { ...validTrip(), destination: name });
  await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: name })).toBeVisible({ timeout: 15000 });
  return (await sql('select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, name]))[0].id;
}
/** Opens a screen by its link in this window (the seat stays: it belongs to the window). */
async function link(page: Page, hash: string) {
  await page.goto(`${base}?r=${code}#${hash}`);
  await page.reload();
}
async function refused(page: Page, hash: string, heading: string, back: string, secret: string[] = []) {
  await link(page, hash);
  await expect(page.getByText(NO, { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(page.getByRole('heading', { name: heading })).toBeVisible();
  await expect(page.getByRole('button', { name: back })).toBeVisible();
  for (const s of secret) await expect(page.getByText(s)).toHaveCount(0);                   // none of the data
}
const home = (page: Page) => link(page, '');
async function tripScreen(page: Page, id: string) {
  await link(page, `trip/${id}`);
  await expect(page.getByTestId('history')).toBeVisible({ timeout: 15000 });
}

test.beforeAll(async ({ browser }, info) => {
  base = info.project.use.baseURL!;
  const vp = { viewport: info.project.use.viewport ?? undefined };
  ctxO = await browser.newContext(vp);
  org = await ctxO.newPage();
  await org.goto(base);
  await expect(org.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  code = (await org.getByTestId('room-code').getAttribute('data-code'))!;
  ctxT = await browser.newContext(vp); trav = await seat(ctxT, 'Traveler');
  ctxM = await browser.newContext(vp); mgr = await seat(ctxM, 'Manager');
  waitingId = await submitted('Refuse W');
  clearedId = await submitted('Refuse C');
  await tripScreen(mgr, clearedId);
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: /^Refuse C/ })).toContainText('Cleared to book', { timeout: 15000 });
  const s = (await sql('select t.id, t.destination from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.seeded order by t.id limit 1', [code]))[0];
  seededId = s.id; seededDest = s.destination;
});
test.afterAll(async () => { await ctxT?.close(); await ctxM?.close(); await ctxO?.close(); });

test('AC-20.1 PM-01 the Org leader is not offered a trip, and a trip link shows "Your seat can\'t do this" and none of the trip', async ({}, info) => {
  await home(org);
  await expect(org.getByTestId('trip-row')).toHaveCount(0);
  await refused(org, `trip/${clearedId}`, 'Trip link', 'Back to Org', ['Refuse C', 'History']);
  await shot(org, info, 'st20-org-trip'); await checkA11y(org);
  await org.getByRole('button', { name: 'Back to Org' }).click();
  await expect(org.getByRole('button', { name: 'Org report' })).toBeVisible();
});

test('AC-20.1 PM-02 a Manager or the Org leader is not offered "New trip", and its link shows "Your seat can\'t do this"', async () => {
  for (const [p, back] of [[mgr, 'Back to Team trips'], [org, 'Back to Org']] as const) {
    await home(p);
    await expect(p.getByRole('button', { name: 'New trip' })).toHaveCount(0);
    await refused(p, 'new', 'New trip', back);
    await expect(p.getByRole('button', { name: 'Submit request' })).toHaveCount(0);
  }
  const declined = await submitted('Refuse D');
  await tripScreen(mgr, declined);
  await mgr.getByLabel('Reason (needed to decline, optional to approve)').fill('Not this quarter');
  await mgr.getByRole('button', { name: 'Decline' }).click();
  await expect(mgr.getByRole('heading', { name: /^Refuse D/ })).toContainText('Declined', { timeout: 15000 });
  await expect(mgr.getByRole('button', { name: 'Revise and submit again' })).toHaveCount(0);
  await refused(mgr, `revise/${declined}`, 'Trip link', 'Back to Team trips');
  await expect(mgr.getByRole('button', { name: 'Submit again' })).toHaveCount(0);
});

test('AC-20.1 PM-03 no Manager or Org leader screen offers changing or cancelling a trip (no screen in MVP 1)', async () => {
  await tripScreen(mgr, clearedId);
  await expect(mgr.getByRole('button', { name: /Change trip|Cancel this trip/ })).toHaveCount(0);
  await home(org);
  await expect(org.getByRole('button', { name: /Change trip|Cancel this trip/ })).toHaveCount(0);
});

test('AC-20.1 PM-04 a Traveler is not offered Approve or Decline on their own trip; the Org leader cannot open the trip', async () => {
  await tripScreen(trav, waitingId);
  await expect(trav.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0);
  await refused(org, `trip/${waitingId}`, 'Trip link', 'Back to Org', ['Refuse W']);
  await expect(org.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0);
});

test('AC-20.1 PM-05 a Manager is not offered "Record the agency\'s confirmation" on a cleared trip; the Org leader cannot open the trip', async () => {
  await tripScreen(mgr, clearedId);
  await expect(mgr.getByRole('heading', { name: /^Refuse C/ })).toContainText('Cleared to book');
  await expect(mgr.getByRole('button', { name: "Record the agency's confirmation" })).toHaveCount(0);
  await refused(org, `trip/${clearedId}`, 'Trip link', 'Back to Org', ['Refuse C']);
});

test('AC-20.1 PM-06 the Org leader sees no booking confirmation: the trip link is refused', async () => {
  await tripScreen(trav, clearedId);
  await trav.getByRole('button', { name: "Record the agency's confirmation" }).click();
  await trav.getByLabel('Booking reference').fill('AG-20601');
  await trav.getByLabel('Booked date').fill(orgDay(0));
  await trav.getByLabel('Total, in US dollars').fill('500');
  await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(trav.getByRole('heading', { name: /^Refuse C/ })).toContainText('Booked', { timeout: 15000 });
  await refused(org, `trip/${clearedId}`, 'Trip link', 'Back to Org', ['AG-20601', 'Refuse C']);
});

test('AC-20.1 PM-07 no Traveler or Org leader screen offers writing a comment (no screen in MVP 1)', async () => {
  await tripScreen(trav, waitingId);
  await expect(trav.getByRole('button', { name: /comment/i })).toHaveCount(0);
  await home(org);
  await expect(org.getByRole('button', { name: /comment/i })).toHaveCount(0);
});

test('AC-20.1 PM-08 the Org leader is offered no comment: the trip link is refused', async () => {
  await home(org);
  await expect(org.getByText(/comment/i)).toHaveCount(0);
  await refused(org, `trip/${waitingId}`, 'Trip link', 'Back to Org', ['Refuse W']);
});

test('AC-20.1 PM-09 every seat sees which rule the org applies (every cell says yes)', async () => {
  for (const p of [trav, mgr]) {
    await home(p);
    await expect(p.getByText('Org rule: approval required · SAMPLE: configurable, not Walmart policy')).toBeVisible({ timeout: 15000 });
  }
  await home(org);                                                                              // the Org leader's card (o-home)
  await expect(org.getByText('Org rule', { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(org.getByText('Approval required', { exact: true })).toBeVisible();
});

test('AC-20.1 PM-10 no Traveler or Manager screen offers setting the org\'s rule (no screen in MVP 1)', async () => {
  for (const p of [trav, mgr]) {
    await home(p);
    await expect(p.getByRole('button', { name: /rule/i })).toHaveCount(0);
    await expect(p.getByRole('radio')).toHaveCount(0);
  }
});

test('AC-20.1 PM-11 no Traveler screen offers the rule log (no screen in MVP 1)', async () => {
  await home(trav);
  await expect(trav.getByRole('button', { name: /log/i })).toHaveCount(0);
  await expect(trav.getByRole('link', { name: /log/i })).toHaveCount(0);
});

test('AC-20.1 PM-12 a Traveler or a Manager is not offered the org report, and its link shows "Your seat can\'t do this" and none of the report', async ({}, info) => {
  for (const [p, back] of [[trav, 'Back to My trips'], [mgr, 'Back to Team trips']] as const) {
    await home(p);
    await expect(p.getByRole('button', { name: 'Org report' })).toHaveCount(0);
    await refused(p, 'report', 'Org report link', back, ['M-01', 'M-02', 'M-03', 'Time to a decision']);
    if (p === trav) { await shot(trav, info, 'st20-trav-report'); await checkA11y(trav); }
  }
});

test('AC-20.1 PM-13 a Traveler is not offered a seeded trip, and its link shows "You can\'t open this trip" and none of it; a Manager sees it labeled "Demo data"', async ({}, info) => {
  await home(trav);
  await expect(trav.getByTestId('trip-row').filter({ hasText: seededDest })).toHaveCount(0);
  await link(trav, `trip/${seededId}`);
  await expect(trav.getByText(NOT_YOURS, { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(trav.getByRole('heading', { name: 'Trip link' })).toBeVisible();              // review J2: as #st20-other-trip
  await expect(trav.getByRole('button', { name: 'Back to My trips' })).toBeVisible();
  await expect(trav.getByText(seededDest)).toHaveCount(0);
  await expect(trav.getByTestId('history')).toHaveCount(0);
  await shot(trav, info, 'st20-other-trip'); await checkA11y(trav);
  await tripScreen(mgr, seededId);
  await expect(mgr.getByText('Demo data', { exact: true })).toBeVisible();
});

test('AC-20.1 PM-14 no seat is offered deciding, changing, cancelling or booking a seeded trip', async () => {
  await tripScreen(mgr, seededId);
  await expect(mgr.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0);
  await expect(mgr.getByRole('button', { name: /Change trip|Cancel this trip|Record the agency's confirmation/ })).toHaveCount(0);
  await link(trav, `trip/${seededId}`);
  await expect(trav.getByText(NOT_YOURS, { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(trav.getByRole('button', { name: /Change trip|Cancel this trip|Record the agency's confirmation/ })).toHaveCount(0);
  await refused(org, `trip/${seededId}`, 'Trip link', 'Back to Org', [seededDest]);
});

test('AC-20.1 PM-15 no seat is offered editing or deleting a decision, a history entry or a comment', async () => {
  for (const [p, id] of [[trav, clearedId], [mgr, clearedId]] as const) {
    await tripScreen(p, id);
    await expect(p.getByTestId('history').getByRole('button')).toHaveCount(0);
    await expect(p.getByRole('button', { name: /edit|delete/i })).toHaveCount(0);
  }
  await home(org);
  await expect(org.getByRole('button', { name: /edit|delete/i })).toHaveCount(0);
});

test('AC-20.1 PM-16 a seat in another room is offered nothing of this room: its trip link shows "You can\'t open this trip"', async ({ browser }, info) => {
  test.setTimeout(90000);                                                                       // it opens a second room
  const vp = { viewport: info.project.use.viewport ?? undefined };
  const other = await browser.newContext(vp);
  try {
    const o = await other.newPage();
    await o.goto(base);
    await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
    const code2 = (await o.getByTestId('room-code').getAttribute('data-code'))!;
    const w = await other.newPage();                                                            // a second window: the seat picker
    await w.goto(`${base}?r=${code2}`);
    await w.getByRole('button', { name: 'Manager' }).click();
    await expect(w.getByText(/^Manager seat · /)).toBeVisible({ timeout: 15000 });
    await expect(w.getByTestId('trip-row').filter({ hasText: /Refuse/ })).toHaveCount(0);
    await w.goto(`${base}?r=${code2}#trip/${waitingId}`); await w.reload();
    await expect(w.getByText(NOT_YOURS, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(w.getByText('Refuse W')).toHaveCount(0);
  } finally { await other.close(); }
});

test('AC-20.1 PM-17 a Manager is not offered the hand-off summary or "Copy summary"; the Org leader cannot open the trip', async () => {
  await tripScreen(mgr, clearedId);
  await expect(mgr.getByTestId('handoff')).toHaveCount(0);
  await expect(mgr.getByRole('button', { name: /Copy summary|Hand-off summary/ })).toHaveCount(0);
  await refused(org, `trip/${clearedId}`, 'Trip link', 'Back to Org', ['Hand-off summary']);
});

test('AC-20.1 PM-18 no Manager or Org leader screen offers asking the assistant (no screen in MVP 1)', async () => {
  for (const p of [mgr, org]) {
    await home(p);
    await expect(p.getByRole('button', { name: /assistant|read it/i })).toHaveCount(0);
  }
});

test('AC-20.1 PM-19 a Manager is not offered "Get the demo agency reply"; the Org leader cannot open the trip', async () => {
  const c2 = await submitted('Refuse R');
  await tripScreen(mgr, c2);
  await mgr.getByRole('button', { name: 'Approve' }).click();
  await expect(mgr.getByRole('heading', { name: /^Refuse R/ })).toContainText('Cleared to book', { timeout: 15000 });
  await expect(mgr.getByRole('button', { name: /Get the demo agency reply|Record the agency's confirmation/ })).toHaveCount(0);
  await refused(org, `trip/${c2}`, 'Trip link', 'Back to Org', ['Refuse R']);
});

test('AC-20.1 PM-20 a Traveler or a Manager is not offered Invite, and the invite link shows "Your seat can\'t do this" and no code or link', async () => {
  for (const [p, back] of [[trav, 'Back to My trips'], [mgr, 'Back to Team trips']] as const) {
    await home(p);
    await expect(p.getByRole('button', { name: 'Invite' })).toHaveCount(0);
    await refused(p, 'invite', 'Invite to this room', back);
    await expect(p.getByTestId('short-link')).toHaveCount(0);
    await expect(p.getByRole('img', { name: /QR code/ })).toHaveCount(0);
  }
});

test('AC-20.2 another traveler\'s trip opened by its link shows "You can\'t open this trip" and none of its details', async ({ browser }, info) => {
  test.setTimeout(90000);
  const other = await browser.newContext({ viewport: info.project.use.viewport ?? undefined });   // another browser: another persona
  try {
    const t2 = await seat(other, 'Traveler');
    await link(t2, `trip/${waitingId}`);
    await expect(t2.getByText(NOT_YOURS, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(t2.getByRole('heading', { name: 'Trip link' })).toBeVisible();
    await expect(t2.getByText('Refuse W')).toHaveCount(0);
    await expect(t2.getByTestId('history')).toHaveCount(0);
    await expect(t2.getByRole('button', { name: /Record the agency's confirmation|Revise and submit again/ })).toHaveCount(0);
    await t2.getByRole('button', { name: 'Back to My trips' }).click();
    await expect(t2.getByRole('heading', { name: 'My trips' })).toBeVisible();
  } finally { await other.close(); }
});
