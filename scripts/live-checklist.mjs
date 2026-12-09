// An automated run of the UAT checklist's steps on the LIVE app, driven by a script (Chromium).
// It is NOT the hands-on test: UAT is run by a person who did not build the app, and only that goes in
// docs/travel/uat/uat-record.md. This run answers one question: do the checklist's steps pass on the live app today?
//   node scripts/live-checklist.mjs [out.json]
// Five browser profiles in all (five guest sign-ins), far below the live limit of 30 new guests per hour (NL-10).
// Everything it creates is demo data in one new room, plus one more new room for the seeded numbers (step 33).
import { chromium, expect as baseExpect } from '@playwright/test';
import { readFileSync, writeFileSync } from 'node:fs';
import { PNG } from 'pngjs';
import jsQR from 'jsqr';

const BASE = 'https://eugenetarasov.com/ai-sdlc/app/';
const expect = baseExpect.configure({ timeout: 12000 });
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const orgDay = (off = 0) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(Date.now() + off * 86400000));
const T = '\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2} CT';
const R = [];
const log = (r) => { R.push(r); console.log(`${String(r.n).padStart(3)} ${r.result.toUpperCase().padEnd(7)} ${r.ac.padEnd(9)} ${r.title}${r.note ? '  ·  ' + r.note : ''}`); };
async function step(n, ac, title, fn) { try { const note = await fn(); log({ n, ac, title, result: 'pass', note: note ?? '' }); } catch (e) { log({ n, ac, title, result: 'fail', note: String(e?.message ?? e).replace(/\u001b\[[0-9;]*m/g, '').split('\n').slice(0, 3).join(' ').slice(0, 320) }); } }
const skip = (n, ac, title, why) => log({ n, ac, title, result: 'not run', note: why });

// The release test reports (docs/travel/release/evidence), for the steps the checklist reads from them.
const vit = JSON.parse(readFileSync('docs/travel/release/evidence/vitest.json', 'utf8')), pw = JSON.parse(readFileSync('docs/travel/release/evidence/playwright.json', 'utf8'));
function inReport(ac) {
  let pass = 0, other = 0;
  for (const f of vit.testResults) for (const a of f.assertionResults) if (a.fullName.includes(ac)) (a.status === 'passed' ? pass++ : other++);
  const walk = (s, t = '') => { const tt = t + ' ' + (s.title ?? ''); for (const sp of s.specs ?? []) if ((tt + ' ' + sp.title).includes(ac)) for (const te of sp.tests) (te.status === 'expected' ? pass++ : other++); for (const c of s.suites ?? []) walk(c, tt); };
  for (const s of pw.suites) walk(s);
  return { pass, other };
}
const report = (n, ac, title) => { const r = inReport(ac); log({ n, ac, title, result: r.pass > 0 && r.other === 0 ? 'report' : 'fail', note: `release test report of 2 Dec: ${r.pass} passed, ${r.other} not passed` }); };

const VALID = { destination: 'Toronto', start_date: '2027-01-11', end_date: '2027-01-13', business_reason: 'Supplier review', estimated_cost: 1200, travel_class: 'Economy', gov_official: false };
const BIZ = { ...VALID, travel_class: 'Business', longest_segment_hours: 8, cost_saving: false };
async function fillTrip(p, t) {
  await p.getByLabel('Destination').fill(t.destination ?? '');
  await p.getByLabel('Start date').fill(t.start_date ?? '');
  await p.getByLabel('End date').fill(t.end_date ?? '');
  await p.getByLabel('Business reason').fill(t.business_reason ?? '');
  await p.getByLabel('Estimated cost, in US dollars').fill(t.estimated_cost == null ? '' : String(t.estimated_cost));
  await p.getByLabel('Travel class').selectOption(t.travel_class ?? '');
  if (t.travel_class === 'Business') {
    await p.getByLabel('Longest flight segment, in hours').fill(t.longest_segment_hours == null ? '' : String(t.longest_segment_hours));
    if (t.cost_saving != null) await p.getByRole('group', { name: 'Is there a cost saving?' }).getByLabel(t.cost_saving ? 'Yes' : 'No').check();
  }
  if (t.gov_official != null) await p.getByRole('group', { name: 'Travel or lodging for a non-US government official?' }).getByLabel(t.gov_official ? 'Yes' : 'No').check();
}
const go = async (p, hash) => { await p.goto(p.url().split('#')[0] + '#' + hash); };
const head = (p, dest) => p.getByRole('heading', { name: new RegExp('^' + esc(dest)) });
async function submit(p, t) { await go(p, ''); await p.getByRole('button', { name: 'New trip' }).click(); await fillTrip(p, t); await p.getByRole('button', { name: 'Submit request' }).click(); await expect(p.getByTestId('trip-row').filter({ hasText: t.destination })).toBeVisible({ timeout: 20000 }); }
async function openOwn(p, dest) { await go(p, ''); await p.getByTestId('trip-row').filter({ hasText: dest }).first().click(); await expect(p.getByTestId('history')).toBeVisible({ timeout: 20000 }); return p.url().split('#trip/')[1]; }
async function openTeam(p, dest) { await go(p, ''); await p.getByTestId('team-row').filter({ hasText: dest }).first().click(); await expect(p.getByTestId('history')).toBeVisible({ timeout: 20000 }); return p.url().split('#trip/')[1]; }
const REASON = 'Reason (needed to decline, optional to approve)';
async function decide(p, dest, action, reason) { await openTeam(p, dest); if (reason) await p.getByLabel(REASON).fill(reason); await p.getByRole('button', { name: action, exact: true }).click(); await expect(head(p, dest)).toContainText(action === 'Approve' ? 'Cleared to book' : 'Declined', { timeout: 20000 }); }
const persona = async (p, role) => (await p.getByText(new RegExp(`^${role} seat · `)).first().textContent()).replace(`${role} seat · `, '');
const REFUSED = "Your seat can't do this", NOT_YOURS = "You can't open this trip", TOO_LONG = 'Use 500 characters or fewer';
const RF = [['RF-01', 'destination', 'Needed to submit', { destination: '' }], ['RF-02', 'start_date', 'Needed to submit', { start_date: null }], ['RF-03', 'start_date', 'Start date has passed', { start_date: orgDay(-1) }],
  ['RF-04', 'end_date', 'Needed to submit', { end_date: null }], ['RF-05', 'end_date', 'End date is before the start date', { end_date: '2027-01-10' }], ['RF-06', 'business_reason', 'Add the business reason', { business_reason: '' }],
  ['RF-07', 'estimated_cost', 'Enter a cost above 0', { estimated_cost: 0 }], ['RF-08', 'travel_class', 'Needed to submit', { travel_class: '' }],
  ['RF-09', 'longest_segment_hours', 'Needed for Business class', { ...BIZ, longest_segment_hours: null }], ['RF-10', 'longest_segment_hours', 'Enter hours above 0', { ...BIZ, longest_segment_hours: 0 }],
  ['RF-11', 'cost_saving', 'Needed for Business class', { ...BIZ, cost_saving: null }], ['RF-12', 'gov_official', 'Needed to submit', { gov_official: null }]];

const browser = await chromium.launch();
const mk = (o = {}) => browser.newContext({ viewport: { width: 1280, height: 800 }, ...o });
const A = await mk(), P = await mk({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }), S = await mk();
await A.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: 'https://eugenetarasov.com' });
let org = await A.newPage(), trav, third, pMgr = await P.newPage(), pTrav, sMgr = await S.newPage(), sTrav;
let code = '', href = '', nm = {}, ids = {};

await step(1, 'AC-11.1', 'A new visitor gets a new demo room', async () => {
  await org.goto(BASE);
  await expect(org.getByText(/Org leader seat · [A-Z][a-z]+ \(demo\)/)).toBeVisible({ timeout: 30000 });
  await expect(org.getByText('Your demo room is ready, with its seeded demo history.')).toBeVisible();
  await expect(org.getByText('Approval required')).toBeVisible(); await expect(org.getByText('SAMPLE: configurable, not Walmart policy')).toBeVisible();
  code = await org.getByTestId('room-code').getAttribute('data-code'); nm.org = await persona(org, 'Org leader'); return `room ${code.slice(0, 4)}…, ${nm.org}`;
});
await step(2, 'AC-11.2', 'Invite others into the same room', async () => {
  await org.getByRole('button', { name: 'Invite' }).click(); await expect(org.getByRole('heading', { name: 'Invite to this room' })).toBeVisible();
  href = (await org.getByTestId('short-link').textContent()).trim(); expect(href).toContain(`?r=${code}`);
  await expect(org.getByRole('img', { name: /QR code/ })).toBeVisible(); await expect(org.getByRole('button', { name: 'Copy link' })).toBeVisible();
  await pMgr.goto(href); await expect(pMgr.getByTestId('room-code')).toHaveAttribute('data-code', code, { timeout: 30000 }); await pMgr.getByRole('button', { name: 'Manager', exact: true }).click(); nm.pMgr = await persona(pMgr, 'Manager');
  trav = await A.newPage(); await trav.goto(href); await expect(trav.getByTestId('room-code')).toHaveAttribute('data-code', code, { timeout: 30000 }); await trav.getByRole('button', { name: 'Traveler', exact: true }).click(); nm.trav = await persona(trav, 'Traveler');
  await expect(trav.getByRole('button', { name: 'Invite' })).toHaveCount(0); await expect(pMgr.getByRole('button', { name: 'Invite' })).toHaveCount(0);
  return `phone = Manager ${nm.pMgr}, laptop window 2 = Traveler ${nm.trav}`;
});
await step(3, 'AC-11.3', 'A guest who joins by link can never get the Org leader seat', async () => {
  const t = await P.newPage(); await t.goto(href); await expect(t.getByRole('button', { name: 'Traveler', exact: true })).toBeVisible({ timeout: 30000 }); await expect(t.getByRole('button', { name: 'Manager', exact: true })).toBeVisible();
  await expect(t.getByRole('button', { name: /Org leader/ })).toHaveCount(0); await t.close(); const r = inReport('AC-11.3'); return `screen: only Traveler and Manager offered; server half in the report: ${r.pass} passed`;
});
report(4, 'AC-11.4', 'A room closes 30 days after it opens');
await step(5, 'AC-11.5', '"Copy link" copies the short link', async () => {
  await org.bringToFront(); await org.getByRole('button', { name: 'Copy link' }).click(); await expect(org.getByText('Copied', { exact: true })).toBeVisible();
  expect(await org.evaluate(() => navigator.clipboard.readText())).toBe(href);
});
report(6, 'AC-11.6', 'If the browser refuses to copy, the app says so');
await step(7, 'AC-10.1', 'The QR code works (decoded from the screen; not through a video call)', async () => {
  const png = PNG.sync.read(await org.getByRole('img', { name: /QR code/ }).screenshot()); const d = jsQR(new Uint8ClampedArray(png.data), png.width, png.height);
  expect(d?.data).toBe(href); return 'the code on the Invite screen decodes to the room link. The video-call part needs a person';
});
await step(8, 'AC-10.2', 'The short link opens the same room in another browser', async () => {
  await sMgr.goto(href); await expect(sMgr.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 30000 }); await expect(sMgr.getByTestId('room-code')).toHaveAttribute('data-code', code);
  expect(new URL(sMgr.url()).searchParams.get('r')).toBe(code); await expect(sMgr.locator('input:not([type=hidden]), textarea, select')).toHaveCount(0);
});
await step(9, 'AC-10.3', 'Each guest gets an invented name and lands on the right screen', async () => {
  pTrav = await P.newPage(); await pTrav.goto(href); await pTrav.getByRole('button', { name: 'Traveler', exact: true }).click(); await expect(pTrav.getByRole('heading', { name: 'My trips' })).toBeVisible({ timeout: 20000 }); nm.pTrav = await persona(pTrav, 'Traveler');
  await sMgr.getByRole('button', { name: 'Manager', exact: true }).click(); await expect(sMgr.getByRole('heading', { name: 'Team trips' })).toBeVisible({ timeout: 20000 }); nm.sMgr = await persona(sMgr, 'Manager');
  const all = [nm.org, nm.trav, nm.pMgr, nm.pTrav, nm.sMgr]; for (const x of all) expect(x).toMatch(/^[A-Z][a-z]+ \(demo\)$/); expect(new Set(all).size).toBe(all.length); return all.join(', ');
});
await step(10, 'AC-10.4', 'A second window of the same browser gets its own seat', async () => {
  third = await A.newPage(); await third.goto(href); await expect(third.getByRole('button', { name: 'Traveler', exact: true })).toBeVisible({ timeout: 20000 }); await third.getByRole('button', { name: 'Manager', exact: true }).click();
  nm.third = await persona(third, 'Manager'); expect(nm.third).not.toBe(nm.trav); await trav.bringToFront(); expect(await persona(trav, 'Traveler')).toBe(nm.trav); await third.bringToFront(); expect(await persona(third, 'Manager')).toBe(nm.third);
});
await step(11, 'AC-10.5', 'A wrong room code shows a closed room', async () => {
  const bad = code.slice(0, -1) + (code.endsWith('A') ? 'B' : 'A'); const w = await S.newPage(); await w.goto(`${BASE}?r=${bad}`);
  await expect(w.getByRole('heading', { name: /Room link|This room has closed/ }).first()).toBeVisible({ timeout: 20000 }); await expect(w.getByText('This room has closed')).toBeVisible(); await expect(w.getByTestId('trip-row')).toHaveCount(0); await w.close();
});
report(12, 'AC-10.6', 'The 31st new guest in an hour is refused politely');
report(13, 'AC-10.7', 'A full room (24 seats) refuses a new seat');

await step(14, 'AC-01.1', 'Submit a valid trip (two trips cover RF-01 to RF-12)', async () => {
  for (const t of [{ ...VALID, destination: 'Toronto 14A' }, { ...BIZ, destination: 'Toronto 14B', longest_segment_hours: 0.5 }]) {
    await submit(trav, t); await expect(trav.getByTestId('trip-row').filter({ hasText: t.destination })).toContainText('Waiting for manager'); await openOwn(trav, t.destination);
    await expect(trav.getByTestId('history').getByRole('listitem')).toHaveText([new RegExp(`^Submitted · ${esc(nm.trav)} · ${T}$`)]);
  }
  const rows = await trav.getByTestId('trip-row').filter({ hasText: 'Toronto 14A' }).allTextContents(); return `list row: "${(await (async () => { await go(trav, ''); return trav.getByTestId('trip-row').filter({ hasText: 'Toronto 14A' }).first().textContent(); })())}"` + (rows.length ? '' : '');
});
await step(15, 'AC-01.2', 'Each broken field shows its own message (12 cases)', async () => {
  await go(trav, ''); const before = await trav.getByTestId('trip-row').count();
  for (const [row, field, message, breaks] of RF) { await go(trav, ''); await trav.getByRole('button', { name: 'New trip' }).click();   // a fresh form for every case
    await fillTrip(trav, { ...VALID, ...breaks, destination: breaks.destination ?? 'Broken ' + row }); await trav.getByRole('button', { name: 'Submit request' }).click();
    await expect(trav.getByTestId(`err-${field}`), row).toHaveText(message); await expect(trav.locator('[data-testid^="err-"]'), row + ' only one message').toHaveCount(1); }
  await go(trav, ''); await expect(trav.getByTestId('trip-row')).toHaveCount(before); return '12 of 12 messages, no trip created';
});
await step(16, 'AC-01.3', 'Text fields stop at 500 characters', async () => {
  const long = 'x'.repeat(501); let n = 0;
  for (const [label, field] of [['Destination', 'destination'], ['Business reason', 'business_reason']]) { await go(trav, 'new'); await fillTrip(trav, VALID); await trav.getByLabel(label).fill(long); await trav.getByRole('button', { name: 'Submit request' }).click(); await expect(trav.getByTestId(`err-${field}`)).toHaveText(TOO_LONG); n++; }
  await openTeam(pMgr, 'Toronto 14A'); for (const act of ['Approve', 'Decline']) { await pMgr.getByLabel(REASON).fill(long); await pMgr.getByRole('button', { name: act, exact: true }).click(); await expect(pMgr.getByText(TOO_LONG)).toBeVisible(); await expect(head(pMgr, 'Toronto 14A')).toContainText('Waiting for manager'); n++; }
  const r = inReport('AC-01.3'); return `${n} of 4 screen cases here (the booking reference is checked in step 45); server half in the report: ${r.pass} passed`;
});
const FLAGS = [
  ['PF-01', { ...BIZ, destination: 'Flag PF-01' }, '⚑ Business class', 'Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving.', 'Air Travel'],
  ['PF-02', { ...BIZ, destination: 'Flag PF-02', cost_saving: true }, '⚑ Business class: the traveler states a cost saving', 'Business Class travel may only be booked if the flight time on the longest segment is greater than 9 hours or if there is a cost saving.', 'Air Travel'],
  ['PF-04', { ...VALID, destination: 'Flag PF-04', gov_official: true }, '⚑ Government official', 'If the associate plans to provide travel and/or lodging for a non-US government official, additional approvals may be required.', 'Travel Approval'],
  ['PF-05', { ...VALID, destination: 'Flag PF-05', start_date: orgDay(5), end_date: orgDay(7) }, '⚑ Short notice', 'Generally, airfare increases significantly closer to the travel date.', 'Advance Booking Requirements']];
await step(17, 'AC-04.1', 'Each policy flag shows its exact words, for the traveler and the manager (4 trips)', async () => {
  for (const [row, t, title, quote, section] of FLAGS) {
    await submit(trav, t);
    for (const [p, open] of [[trav, openOwn], [pMgr, openTeam]]) { await open(p, t.destination); const card = p.getByTestId('flag').filter({ has: p.getByTestId('flag-title').getByText(title, { exact: true }) });
      await expect(card, `${row} card`).toHaveCount(1); await expect(card.getByTestId('flag-quote')).toHaveText(quote); await expect(card.getByTestId('flag-source')).toContainText(section);
      if (row === 'PF-04') await expect(card.getByTestId('flag-after')).toHaveText(['This app flags it and does not decide it']);
      if (row === 'PF-05') await expect(card.getByTestId('flag-line')).toHaveText(['14 days is a sample threshold. SAMPLE: configurable, not Walmart policy', 'The guidelines give no number here. They say:']); }
  }
  return '4 flags x 2 seats, word for word';
});
await step(18, 'AC-04.2', 'A long Business flight raises no flag (PF-03)', async () => {
  const t = { ...BIZ, destination: 'Flag PF-03', longest_segment_hours: 11 }; await submit(trav, t); await openOwn(trav, t.destination); await expect(trav.getByText('No policy flags')).toBeVisible(); await expect(trav.getByTestId('flag')).toHaveCount(0);
  await openTeam(pMgr, t.destination); await expect(pMgr.getByText('No policy flags')).toBeVisible();
});
await step(19, 'AC-04.3', 'An approval records the flags shown at the time', async () => {
  const t = { ...BIZ, destination: 'London 19', estimated_cost: 4200, gov_official: true }; await submit(trav, t); await decide(pMgr, t.destination, 'Approve');
  await expect(pMgr.getByTestId('decision-flags')).toContainText('Flags shown at the decision: Business class · Government official'); ids.london = await openOwn(trav, 'London 19');
});
report(20, 'AC-04.4', 'A rule without a source or a SAMPLE label fails the build');
await step(21, 'AC-02.1', 'A new trip reaches the manager within 2 seconds', async () => {
  await go(pMgr, ''); await expect(pMgr.getByRole('heading', { name: 'Team trips' })).toBeVisible(); const t = { ...VALID, destination: 'Live 21' };
  await go(trav, ''); await trav.getByRole('button', { name: 'New trip' }).click(); await fillTrip(trav, t); await trav.getByRole('button', { name: 'Submit request' }).click();
  await expect(trav.getByTestId('trip-row').filter({ hasText: 'Live 21' })).toBeVisible({ timeout: 20000 }); const shown = Date.now();
  await expect(pMgr.getByTestId('team-row').filter({ hasText: 'Live 21' })).toBeVisible({ timeout: 2000 }); const ms = Date.now() - shown; expect(ms).toBeLessThanOrEqual(2000);
  await expect(trav.getByTestId('trip-row').filter({ hasText: 'Live 21' })).toContainText('Waiting for manager'); return `on the manager's phone ${ms} ms after the traveler saw it, no reload`;
});
report(22, 'AC-02.2', '"Notice only" rule: cleared at once, notice sent');
await step(23, 'AC-02.3', 'A waiting trip has no hand-off summary', async () => {
  await openOwn(trav, 'Live 21'); await expect(trav.getByText('Waiting for your manager', { exact: true })).toBeVisible(); await expect(trav.getByTestId('handoff')).toHaveCount(0); await expect(trav.getByRole('button', { name: /summary/i })).toHaveCount(0);
});
await step(24, 'AC-02.4', 'Revise a declined trip and submit it again', async () => {
  await decide(pMgr, 'Live 21', 'Decline', 'Pick cheaper dates'); await openOwn(trav, 'Live 21'); await expect(head(trav, 'Live 21')).toContainText('Declined');
  await trav.getByRole('button', { name: 'Revise and submit again' }).click(); await trav.getByLabel('Start date').fill('2027-01-18'); await trav.getByLabel('End date').fill('2027-01-20'); await trav.getByRole('button', { name: 'Submit again' }).click();
  await expect(head(trav, 'Live 21')).toContainText('Waiting for manager', { timeout: 20000 }); const h = await trav.getByTestId('history').getByRole('listitem').allTextContents();
  expect(h.map((x) => x.split(' · ')[0])).toEqual(['Submitted', 'Declined', 'Resubmitted']); const r = inReport('AC-02.4'); return `history: Submitted, Declined, Resubmitted; timing half in the report: ${r.pass} passed`;
});
await step(25, 'AC-02.5', 'Revising checks the same fields (12 cases)', async () => {
  const t = { ...VALID, destination: 'Declined 25' }; await submit(trav, t); await decide(pMgr, t.destination, 'Decline', 'Not now'); const id = await openOwn(trav, t.destination);
  for (const [row, field, message, breaks] of RF) { await go(trav, `revise/${id}`); await trav.reload(); await expect(trav.getByRole('heading', { name: /^Revise / })).toBeVisible({ timeout: 20000 });   // each case starts from the saved trip
    if (row === 'RF-12') {   // the form opens with the saved answer, and a person can't un-answer a radio: the answer is kept
      await expect(trav.getByRole('group', { name: 'Travel or lodging for a non-US government official?' }).getByLabel('No')).toBeChecked(); continue; }
    await fillTrip(trav, { ...VALID, ...breaks, destination: breaks.destination ?? t.destination }); await trav.getByRole('button', { name: 'Submit again' }).click(); await expect(trav.getByTestId(`err-${field}`), row).toHaveText(message); }
  await go(trav, `trip/${id}`); await trav.reload(); await expect(head(trav, t.destination)).toContainText('Declined', { timeout: 20000 }); const r = inReport('AC-02.5 RF-12');
  return `11 of 11 messages, trip still Declined. RF-12 can't be left blank on this screen (the saved answer is kept, checked); its server half is in the report: ${r.pass} passed`;
});
await step(26, 'AC-03.1', 'Approve with a reason', async () => {
  const t = { ...VALID, destination: 'Approve 26' }; await submit(trav, t); await decide(pMgr, t.destination, 'Approve', 'Within budget');
  await expect(pMgr.getByTestId('history').getByRole('listitem').last()).toHaveText(new RegExp(`^Approved · ${esc(nm.pMgr)} · ${T} · Reason: Within budget$`));
  await go(pMgr, ''); await expect(pMgr.getByTestId('team-row').filter({ hasText: 'Approve 26' })).toBeVisible();
});
await step(27, 'AC-03.2', 'Decline with a reason: a first submission and a resubmitted one', async () => {
  const why = 'Combine it with the January visit'; const t = { ...VALID, destination: 'Decline 27' }; await submit(trav, t); await decide(pMgr, t.destination, 'Decline', why); await decide(pMgr, 'Live 21', 'Decline', why);
  for (const d of ['Decline 27', 'Live 21']) { await openOwn(trav, d); await expect(head(trav, d)).toContainText('Declined'); await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toContainText(`Reason: ${why}`); }
});
await step(28, 'AC-03.3', 'Declining needs a reason', async () => {
  const t = { ...VALID, destination: 'No reason 28' }; await submit(trav, t); await openTeam(pMgr, t.destination); await pMgr.getByRole('button', { name: 'Decline', exact: true }).click();
  await expect(pMgr.getByTestId('err-reason')).toHaveText('Add a reason for declining'); await expect(head(pMgr, t.destination)).toContainText('Waiting for manager');
});
await step(29, 'AC-03.4', 'Two managers, one decision', async () => {
  const d = 'No reason 28'; await openTeam(pMgr, d); await openTeam(sMgr, d); await sMgr.getByLabel(REASON).fill('Not now');
  await pMgr.getByRole('button', { name: 'Approve', exact: true }).click(); const late = sMgr.getByRole('button', { name: 'Decline', exact: true });
  const raced = await late.click({ timeout: 1500 }).then(() => true, () => false); await expect(head(pMgr, d)).toContainText('Cleared to book', { timeout: 20000 });
  if (raced && await sMgr.getByRole('alert').filter({ hasText: 'Already decided' }).isVisible().catch(() => false) || raced && await sMgr.getByRole('alert').filter({ hasText: 'Already decided' }).waitFor({ timeout: 8000 }).then(() => true, () => false)) {
    await expect(sMgr.getByRole('alert').filter({ hasText: 'Already decided' })).toHaveText(new RegExp(`^Already decided · Approved by ${esc(nm.pMgr)} · ${T}$`)); return 'second manager saw "Already decided" with the first manager\'s name and time'; }
  await expect(head(sMgr, d)).toContainText('Cleared to book', { timeout: 20000 }); await expect(sMgr.getByRole('button', { name: 'Decline', exact: true })).toHaveCount(0); const r = inReport('AC-03.4');
  return `the second screen updated live and offered no buttons, so the race could not be set up by hand; in the report: ${r.pass} passed`;
});
await step(30, 'AC-03.5', "A decided trip can't be decided again", async () => {
  for (const d of ['Approve 26', 'Decline 27']) { await openTeam(pMgr, d); await expect(pMgr.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0); }
  const r = inReport('AC-03.5'); return `Cleared and Declined checked here, Booked in step 47; server half in the report: ${r.pass} passed`;
});
report(31, 'AC-03.6', 'A trip whose start date passed can only be declined');
report(32, 'AC-03.7', 'A decision on outdated values is refused');

await step(33, 'AC-09.1', 'The org report matches the hand-checked demo numbers (a new room)', async () => {
  const F = await mk(); const f = await F.newPage(); await f.goto(BASE); await expect(f.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 30000 }); await f.getByRole('button', { name: 'Org report' }).click();
  await expect(f.getByTestId('m01-value')).toHaveText('1.0 business days'); await expect(f.getByTestId('m01-from')).toHaveText('Target: 1 business day or less · from 10 decisions');
  await expect(f.getByTestId('m02-value')).toHaveText('86%'); await expect(f.getByTestId('m03-value')).toHaveText('89%'); await expect(f.getByTestId('waiting')).toHaveText('Requests waiting 0 · Demo data');
  for (const id of ['m01', 'm02', 'm03']) await expect(f.getByTestId(`${id}-label`)).toHaveText('Demo data');
  for (const [k, v] of [['waiting', 'Waiting for manager 0'], ['cleared', 'Cleared to book 1'], ['declined', 'Declined 1'], ['booked', 'Booked 7'], ['cancelled', 'Cancelled 1']]) await expect(f.getByTestId(`status-${k}`)).toHaveText(`${v} · Demo data`);
  await F.close(); return 'M-01 1.0 business days from 10 decisions, M-02 86%, M-03 89%, statuses 0 / 1 / 1 / 7 / 1';
});
await step(34, 'AC-09.2', 'The org report updates live', async () => {
  await org.bringToFront(); await go(org, ''); await org.getByRole('button', { name: 'Org report' }).click(); const from = await org.getByTestId('m01-from').textContent(); const n = Number(from.match(/from (\d+) decisions/)[1]);
  const t = { ...VALID, destination: 'Report 34' }; await submit(trav, t); await openTeam(pMgr, t.destination); const clicked = Date.now(); await pMgr.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(org.getByTestId('m01-from')).toHaveText(`Target: 1 business day or less · from ${n + 1} decisions`, { timeout: 2500 }); const ms = Date.now() - clicked; const r = inReport('AC-09.2');
  return `decisions ${n} → ${n + 1} on the org leader's screen ${ms} ms after the click, no reload; exact median in the report: ${r.pass} passed`;
});
report(35, 'AC-09.3', 'The measures are computed correctly (WE-01 to WE-11)');
await step(36, 'AC-09.4', 'The org report shows totals only', async () => { const text = await org.locator('main, body').first().innerText(); for (const leak of ['Toronto', 'Supplier review', '$', 'London']) expect(text, leak).not.toContain(leak); });
await step(37, 'AC-09.5', 'Seeded trips are labeled "Demo data"', async () => {
  await go(pMgr, ''); await pMgr.getByRole('button', { name: /^Show the demo history/ }).click();   // CR-03: the seeded trips start folded
  const seeded = pMgr.getByTestId('team-row').filter({ hasText: 'Ellis (demo) · London' }); await expect(seeded).toContainText('Demo data'); await expect(pMgr.getByTestId('team-row').filter({ hasText: 'Report 34' })).not.toContainText('Demo data');
  ids.seeded = await (async () => { await seeded.first().click(); await expect(pMgr.getByTestId('history')).toBeVisible(); return pMgr.url().split('#trip/')[1]; })(); await expect(pMgr.getByText('Demo data', { exact: true })).toBeVisible();
});
report(38, 'AC-09.6', 'A wrong measure fails the release check');

const BOOK = 'Booking happens at the approved agency or booking tool, not here';
async function summaryOK(p) {
  const s = p.getByTestId('handoff'); await expect(s).toBeVisible();
  for (const [k, v] of [['Traveler', nm.trav], ['Destination', 'London 19'], ['Dates', '2027-01-11 to 2027-01-13'], ['Business reason', 'Supplier review'], ['Travel class', 'Business'], ['Estimated cost, in US dollars', '$4,200']]) await expect(s.getByTestId('handoff-row').filter({ hasText: new RegExp(`^${esc(k)}`) }), k).toHaveText(`${k}${v}`);
  await expect(s.getByTestId('handoff-row').filter({ hasText: /^Cleared/ })).toHaveText(new RegExp(`^ClearedApproved by ${esc(nm.pMgr)} · ${T}$`));
  await expect(s.getByTestId('flag-quote')).toHaveText([FLAGS[0][3], FLAGS[2][3]]); await expect(s.getByText(BOOK, { exact: true })).toBeVisible();
}
await step(39, 'AC-06.1', 'The hand-off summary is complete (cleared trip)', async () => { await openOwn(trav, 'London 19'); await expect(head(trav, 'London 19')).toContainText('Cleared to book'); await summaryOK(trav); return 'the Booked half is checked in step 44'; });
await step(40, 'AC-06.2', 'Government-official trips carry the extra-approvals line', async () => { await expect(trav.getByTestId('handoff')).toContainText('Additional approvals may be required. This app does not give them.'); });
async function copyOK(p) { await p.bringToFront(); await p.getByRole('button', { name: 'Copy summary' }).click(); await expect(p.getByTestId('copy-status')).toHaveText('Copied'); const clip = await p.evaluate(() => navigator.clipboard.readText());
  for (const row of await p.getByTestId('handoff-row').allInnerTexts()) for (const part of row.split('\n')) expect(clip.replace(/\s+/g, ' '), part).toContain(part.replace(/\s+/g, ' ').trim()); expect(clip).toContain(BOOK); return clip.split('\n').length; }
await step(41, 'AC-06.3', '"Copy summary" copies the whole summary (cleared trip)', async () => { const n = await copyOK(trav); return `${n} lines copied and matched; the Booked half is checked in step 44`; });
report(42, 'AC-06.4', 'If the browser refuses to copy the summary, the app says so');
await step(43, 'AC-06.5', 'No hand-off summary before a trip is cleared', async () => {
  const t = { ...VALID, destination: 'Waiting 43' }; await submit(trav, t); for (const d of ['Waiting 43', 'Decline 27']) { await openOwn(trav, d); await expect(trav.getByTestId('handoff')).toHaveCount(0); }
  const r = inReport('AC-06.5'); return `Waiting and Declined checked; Cancelled in the report: ${r.pass} passed`;
});
await step(44, 'AC-07.1', "Record the agency's confirmation; then the summary and the copy on the Booked trip", async () => {
  await openOwn(trav, 'London 19'); await trav.getByRole('button', { name: "Record the agency's confirmation" }).click(); await trav.getByLabel('Booking reference').fill('ABC123'); await trav.getByLabel('Booked date').fill(orgDay(0)); await trav.getByLabel('Total, in US dollars').fill('1180');
  await trav.getByRole('button', { name: 'Record the confirmation' }).click(); await expect(head(trav, 'London 19')).toContainText('Booked', { timeout: 20000 });
  const last = await trav.getByTestId('history').getByRole('listitem').last().textContent(); for (const part of ['Booked', 'ABC123', orgDay(0), '1,180', nm.trav]) expect(last, part).toContain(part);
  await summaryOK(trav); await copyOK(trav); return `history: "${last}"; summary and copy also pass on the Booked trip (steps 39 and 41)`;
});
await step(45, 'AC-07.2', 'Each broken confirmation field shows its message (4 cases + the 501-character reference)', async () => {
  const id = await openOwn(trav, 'Approve 26'); const form = async () => { await go(trav, `trip/${id}`); await trav.reload(); await trav.getByRole('button', { name: "Record the agency's confirmation" }).click(); await trav.getByLabel('Booking reference').fill('ABC123'); await trav.getByLabel('Booked date').fill(orgDay(0)); await trav.getByLabel('Total, in US dollars').fill('1180'); };
  for (const [label, value, tid, message] of [['Booking reference', '', 'err-reference', 'Add the booking reference'], ['Booked date', '', 'err-booked_date', 'Add the booked date'], ['Booked date', orgDay(1), 'err-booked_date', "The booked date can't be in the future"], ['Total, in US dollars', '0', 'err-total', 'Enter a total above 0'], ['Booking reference', 'x'.repeat(501), 'err-reference', TOO_LONG]]) {
    await form(); await trav.getByLabel(label).fill(value); await trav.getByRole('button', { name: 'Record the confirmation' }).click(); await expect(trav.getByTestId(tid), message).toHaveText(message); }
  await go(trav, `trip/${id}`); await trav.reload(); await expect(head(trav, 'Approve 26')).toContainText('Cleared to book', { timeout: 20000 }); return '5 of 5 messages, trip still Cleared to book';
});
await step(46, 'AC-07.3', 'Booking before clearance is labeled and counted', async () => {
  await org.bringToFront(); const before = parseInt(await org.getByTestId('m02-value').textContent(), 10); await openOwn(trav, 'Approve 26'); await trav.getByRole('button', { name: "Record the agency's confirmation" }).click();
  await trav.getByLabel('Booking reference').fill('EARLY1'); await trav.getByLabel('Booked date').fill(orgDay(-1)); await trav.getByLabel('Total, in US dollars').fill('1200'); await trav.getByRole('button', { name: 'Record the confirmation' }).click();
  await expect(head(trav, 'Approve 26')).toContainText('Booked', { timeout: 20000 }); await expect(trav.getByTestId('booked-early')).toHaveText('Booked before it was cleared');
  await expect.poll(async () => parseInt(await org.getByTestId('m02-value').textContent(), 10), { timeout: 6000 }).toBeLessThan(before); const after = parseInt(await org.getByTestId('m02-value').textContent(), 10); expect(after).toBeLessThan(86); return `M-02 ${before}% → ${after}%, below the seeded 86%`;
});
await step(47, 'AC-07.4', 'Only a cleared trip can be booked', async () => {
  for (const d of ['Waiting 43', 'Decline 27', 'London 19']) { await openOwn(trav, d); await expect(trav.getByRole('button', { name: "Record the agency's confirmation" }), d).toHaveCount(0); }
  await openTeam(pMgr, 'London 19'); await expect(pMgr.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0); const r = inReport('AC-07.4'); return `Waiting, Declined and Booked checked; server half in the report: ${r.pass} passed`;
});
await step(48, 'AC-07.5', 'The demo agency reply fills the form', async () => {
  await openOwn(trav, 'Report 34'); await trav.getByRole('button', { name: "Record the agency's confirmation" }).click(); await trav.getByRole('button', { name: 'Get the demo agency reply' }).click();
  await expect(trav.getByTestId('demo-reply')).toContainText('Demo data: not a real booking'); await expect(trav.getByLabel('Booking reference')).toHaveValue(/^DEMO-[A-Z0-9]{6}$/); await expect(trav.getByLabel('Booked date')).toHaveValue(orgDay(0)); await expect(trav.getByLabel('Total, in US dollars')).toHaveValue(/^1200(\.00)?$/);
  await trav.getByRole('button', { name: 'Record the confirmation' }).click(); await expect(head(trav, 'Report 34')).toContainText('Booked', { timeout: 20000 });
});
await step(49, 'AC-20.1', 'Each seat is refused what it may not do', async () => {
  const refused = async (p, hash) => { await go(p, hash); await expect(p.getByText(REFUSED, { exact: true }), hash).toBeVisible(); };
  await go(trav, ''); for (const b of ['Org report', 'Invite']) await expect(trav.getByRole('button', { name: b })).toHaveCount(0); await refused(trav, 'report'); await refused(trav, 'invite');
  await go(sMgr, ''); for (const b of ['New trip', 'Org report', 'Invite']) await expect(sMgr.getByRole('button', { name: b })).toHaveCount(0); for (const x of ['new', 'report', 'invite']) await refused(sMgr, x);
  await go(org, ''); await expect(org.getByRole('button', { name: 'New trip' })).toHaveCount(0); await expect(org.getByTestId('trip-row')).toHaveCount(0); await refused(org, 'new'); await refused(org, `trip/${ids.london}`); await expect(org.getByText('London 19')).toHaveCount(0);
  await openOwn(trav, 'Waiting 43'); await expect(trav.getByRole('button', { name: /^(Approve|Decline)$/ })).toHaveCount(0);
  const t = { ...VALID, destination: 'Cleared 49' }; await submit(trav, t); await decide(pMgr, t.destination, 'Approve'); for (const b of ["Record the agency's confirmation", 'Copy summary', 'Get the demo agency reply']) await expect(pMgr.getByRole('button', { name: b })).toHaveCount(0); await expect(pMgr.getByTestId('handoff')).toHaveCount(0);
  await go(trav, ''); await expect(trav.getByTestId('trip-row').filter({ hasText: 'Ellis' })).toHaveCount(0); await go(trav, `trip/${ids.seeded}`); await expect(trav.getByText(NOT_YOURS, { exact: true })).toBeVisible();
  let rep = 0; for (const pm of ['PM-03', 'PM-07', 'PM-08', 'PM-10', 'PM-11', 'PM-14', 'PM-15', 'PM-16', 'PM-18']) { const r = inReport(`AC-20.1 ${pm}`); expect(r.pass, pm).toBeGreaterThan(0); expect(r.other, pm).toBe(0); rep++; }
  return `all six screen checks pass; the ${rep} rows with no screen in MVP 1 pass in the report`;
});
await step(50, 'AC-20.2', "A traveler can't open another traveler's trip", async () => { await go(pTrav, `trip/${ids.london}`); await expect(pTrav.getByText(NOT_YOURS, { exact: true })).toBeVisible(); await expect(pTrav.getByText('London 19')).toHaveCount(0); const r = inReport('AC-20.2'); return `server half in the report: ${r.pass} passed`; });
await step(51, 'AC-20.3', 'Allowed actions go through', async () => {
  const ok = (n) => R.find((x) => x.n === n)?.result === 'pass'; expect(ok(26), 'a manager approved another person\'s trip (step 26)').toBe(true); expect(ok(44), 'a traveler recorded a confirmation (step 44)').toBe(true); expect(ok(34), 'the org leader opened the report (step 34)').toBe(true);
  return 'manager approval (26), traveler confirmation (44) and the org report (34) all went through with no refusal';
});
report(52, 'AC-20.4', 'The server refuses every forbidden request (PM-01 to PM-20)');
await step(53, 'AC-05.1', 'A decline reaches the traveler within 2 seconds', async () => {
  await openOwn(trav, 'Waiting 43'); await openTeam(pMgr, 'Waiting 43'); await pMgr.getByLabel(REASON).fill('Combine it with the January visit'); const clicked = Date.now(); await pMgr.getByRole('button', { name: 'Decline', exact: true }).click();
  await expect(head(trav, 'Waiting 43')).toContainText('Declined', { timeout: 2500 }); const ms = Date.now() - clicked; await expect(trav.locator('p.msg').filter({ hasText: /^Declined by/ })).toContainText('Reason: Combine it with the January visit'); expect(ms).toBeLessThanOrEqual(2500);
  return `the traveler's open trip read Declined ${ms} ms after the manager's click (the click-to-screen time includes the server round trip), no reload`;
});
await step(54, 'AC-05.2', 'History keeps every step in order', async () => {
  const d = 'Waiting 43'; await trav.getByRole('button', { name: 'Revise and submit again' }).click(); await trav.getByLabel('Start date').fill('2027-02-01'); await trav.getByLabel('End date').fill('2027-02-03'); await trav.getByRole('button', { name: 'Submit again' }).click(); await expect(head(trav, d)).toContainText('Waiting for manager', { timeout: 20000 });
  await decide(pMgr, d, 'Approve'); await openOwn(trav, d); await trav.getByRole('button', { name: "Record the agency's confirmation" }).click(); await trav.getByRole('button', { name: 'Get the demo agency reply' }).click(); await expect(trav.getByLabel('Booking reference')).toHaveValue(/^DEMO-/); await trav.getByRole('button', { name: 'Record the confirmation' }).click(); await expect(head(trav, d)).toContainText('Booked', { timeout: 20000 });
  for (const [p, open] of [[trav, openOwn], [pMgr, openTeam]]) { await open(p, d); const h = (await p.getByTestId('history').getByRole('listitem').allTextContents()).map((x) => x.split(' · ')[0]); expect(h).toEqual(['Submitted', 'Declined', 'Resubmitted', 'Approved', 'Booked']); for (const li of await p.getByTestId('history').getByRole('listitem').allTextContents()) expect(li).toMatch(new RegExp(`\\(demo\\) · ${T}`)); }
  const r = inReport('AC-05.2'); return `Submitted, Declined, Resubmitted, Approved, Booked for both seats; other event kinds in the report: ${r.pass} passed`;
});
await step('E2E', 'End-to-end', 'The whole flow, one phone and one laptop', async () => {
  await org.bringToFront(); await go(org, ''); await org.getByRole('button', { name: 'Org report' }).click(); const n = Number((await org.getByTestId('m01-from').textContent()).match(/from (\d+) decisions/)[1]);
  const t = { ...BIZ, destination: 'End to end' }; await submit(pTrav, t); await openOwn(pTrav, t.destination); await expect(pTrav.getByTestId('flag-title').first()).toHaveText('⚑ Business class'); await expect(head(pTrav, t.destination)).toContainText('Waiting for manager');
  await go(third, ''); await expect(third.getByTestId('team-row').filter({ hasText: 'End to end' })).toBeVisible(); await third.getByTestId('team-row').filter({ hasText: 'End to end' }).click(); await third.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(head(pTrav, t.destination)).toContainText('Cleared to book', { timeout: 5000 }); await expect(pTrav.getByTestId('handoff')).toBeVisible();
  await pTrav.getByRole('button', { name: "Record the agency's confirmation" }).click(); await pTrav.getByRole('button', { name: 'Get the demo agency reply' }).click(); await expect(pTrav.getByLabel('Booking reference')).toHaveValue(/^DEMO-/); await pTrav.getByRole('button', { name: 'Record the confirmation' }).click(); await expect(head(pTrav, t.destination)).toContainText('Booked', { timeout: 20000 });
  await expect(org.getByTestId('m01-from')).toHaveText(`Target: 1 business day or less · from ${n + 1} decisions`); return `phone (390 px) as Traveler, laptop as Manager and Org leader: request, flag, approve, hand-off, booked; decisions ${n} → ${n + 1}`;
});
await step(55, 'AC-18.1', 'A reload keeps your seat', async () => { await go(trav, ''); await expect(trav.getByTestId('trip-row').first()).toBeVisible({ timeout: 20000 }); const rows = await trav.getByTestId('trip-row').count(); expect(rows).toBeGreaterThanOrEqual(2); await trav.reload(); await expect(trav.getByText(`Traveler seat · ${nm.trav}`, { exact: true })).toBeVisible({ timeout: 20000 }); await expect(trav.getByTestId('trip-row')).toHaveCount(rows); return `${rows} trips before and after`; });
await step(56, 'AC-18.2', 'Close the window and come back', async () => {
  const rows = await trav.getByTestId('trip-row').count(); await trav.close(); trav = await A.newPage(); await trav.goto(href); await expect(trav.getByText('Continue as', { exact: true })).toBeVisible({ timeout: 20000 });
  await trav.getByRole('button', { name: `Traveler · ${nm.trav}` }).click(); await expect(trav.getByText(`Traveler seat · ${nm.trav}`, { exact: true })).toBeVisible(); await expect(trav.getByTestId('trip-row')).toHaveCount(rows);
});
await step(57, 'AC-18.3', 'The opener gets the same room back', async () => {
  await org.close(); org = await A.newPage(); await org.goto(BASE); await expect(org.getByRole('heading', { name: 'Your room on this device' })).toBeVisible({ timeout: 20000 }); await expect(org.getByTestId('room-code')).toHaveAttribute('data-code', code);
  await org.getByRole('button', { name: `Continue as Org leader · ${nm.org}` }).click(); await expect(org.getByText(`Org leader seat · ${nm.org}`, { exact: true })).toBeVisible(); await expect(org.getByTestId('room-code')).toHaveAttribute('data-code', code);
});
skip(58, 'AC-18.4', '"Add to Home Screen" offer (iPhone and Android)', 'needs real phones: the install prompt belongs to the phone\'s browser');
skip(59, 'AC-18.5', 'The home-screen icon opens the same room', 'needs real phones');
await step(60, 'AC-18.6', 'A fresh device starts as a new person', async () => {
  const N = await mk(); const f = await N.newPage(); await f.goto(href); await expect(f.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 30000 }); await expect(f.getByText('Continue as', { exact: true })).toHaveCount(0);
  await f.getByRole('button', { name: 'Traveler', exact: true }).click(); const who = await persona(f, 'Traveler'); expect([nm.trav, nm.pTrav]).not.toContain(who); await expect(f.getByText('No trips yet.')).toBeVisible();
  await go(pMgr, ''); await expect(pMgr.getByTestId('team-row').filter({ hasText: `${nm.trav} · London 19` })).toBeVisible(); await go(f, `trip/${ids.london}`); await expect(f.getByText(NOT_YOURS, { exact: true })).toBeVisible(); await N.close(); return `new name ${who}`;
});
await step(61, 'AC-18.7', 'One browser holds at most 3 seats in a room', async () => {
  sTrav = await S.newPage(); await sTrav.goto(href); await sTrav.getByRole('button', { name: 'Traveler', exact: true }).click(); nm.sTrav = await persona(sTrav, 'Traveler'); await sTrav.close(); await sMgr.close();
  const w1 = await S.newPage(); await w1.goto(href); await expect(w1.getByText('Continue as', { exact: true })).toBeVisible({ timeout: 20000 });
  const offered = await w1.getByRole('button', { name: / · .+\(demo\)$/ }).allTextContents(); expect(offered).toEqual([`Traveler · ${nm.sTrav}`, `Manager · ${nm.sMgr}`]); await expect(w1.getByText('Take a new seat', { exact: true })).toBeVisible();
  await w1.getByRole('button', { name: 'Traveler', exact: true }).click(); await expect(w1.getByText(/^Traveler seat · /)).toBeVisible();
  const w2 = await S.newPage(); await w2.goto(href); await w2.getByRole('button', { name: `Traveler · ${nm.sTrav}` }).click(); const w3 = await S.newPage(); await w3.goto(href); await w3.getByRole('button', { name: `Manager · ${nm.sMgr}` }).click(); await expect(w3.getByText(/^Manager seat · /)).toBeVisible();
  const w4 = await S.newPage(); await w4.goto(href); await expect(w4.getByText('This browser already holds 3 seats in this room. Use one of its windows.')).toBeVisible({ timeout: 20000 }); return 'newest first, then the fourth window is refused with the exact words';
});
await browser.close();

const order = (x) => (x.n === 'E2E' ? 99 : Number(x.n)); R.sort((a, b) => order(a) - order(b));
const count = (k) => R.filter((x) => x.result === k).length;
console.log(`\n${R.length} steps · passed on the live app ${count('pass')} · passed in the release report ${count('report')} · failed ${count('fail')} · not run ${count('not run')}`);
writeFileSync(process.argv[2] ?? 'test-results/live-checklist.json', JSON.stringify({ ran_on: orgDay(0), base: BASE, room: code, by: 'scripts/live-checklist.mjs (a script, not a person)', steps: R }, null, 1));
