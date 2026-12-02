import { test, expect, checkA11y } from './fixtures';
import type { Browser, BrowserContext, Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import { validTrip } from '../tests/helpers/trips';
import { fillTrip } from './trip-form';

// ST-18 on screen: a browser context is one device (its localStorage holds the guest sign-in and its seats); a page
// is one window (its sessionStorage holds that window's seat). Each test opens its own room.
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function sql(q: string, args: unknown[] = []) {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { return (await db.query(q, args)).rows; } finally { await db.end(); }
}
const esc = (p: string) => p.replace(/[()]/g, '\\$&');
const device = (browser: Browser, info: TestInfo) => browser.newContext({ viewport: info.project.use.viewport ?? undefined });

/** Opens a new room from this device; returns the window and the room code. */
async function openRoom(ctx: BrowserContext, base: string) {
  const o = await ctx.newPage();
  await o.goto(base);
  await expect(o.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  const code = (await o.getByTestId('room-code').getAttribute('data-code'))!;
  const persona = (await o.getByText(/^Org leader seat · /).textContent())!.replace('Org leader seat · ', '');
  return { o, code, persona };
}
async function take(ctx: BrowserContext, base: string, code: string, role: 'Traveler' | 'Manager') {
  const p = await ctx.newPage();
  await p.goto(`${base}?r=${code}`);
  await p.getByRole('button', { name: role, exact: true }).click();
  const line = (await p.getByText(new RegExp(`^${role} seat · `)).textContent({ timeout: 15000 }))!;
  return { p, persona: line.replace(`${role} seat · `, '') };
}
async function submit(p: Page, name: string) {
  await p.getByRole('button', { name: 'New trip' }).click();
  await fillTrip(p, { ...validTrip(), destination: name });
  await p.getByRole('button', { name: 'Submit request' }).click();
  await expect(p.getByTestId('trip-row').filter({ hasText: name })).toBeVisible({ timeout: 15000 });
}
const roomsOpenedBy = (code: string) => sql('select count(*)::int as n from public.rooms where opened_by = (select opened_by from public.rooms where code = $1)', [code]);
const roomsOfSeatUser = (code: string, persona: string) => sql(
  `select count(*)::int as n from public.rooms where opened_by = (select s.user_id from public.seats s join public.rooms r on r.id = s.room_id where r.code = $1 and s.persona = $2)`, [code, persona]);

test('AC-18.1 after a reload I keep my seat, my persona and my trips', async ({ browser }, info) => {
  test.setTimeout(90000);
  const ctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(ctx, base);
    const { p, persona } = await take(ctx, base, code, 'Traveler');
    await submit(p, 'Return A');
    await p.reload();
    await expect(p.getByText(`Traveler seat · ${persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(p.getByTestId('trip-row').filter({ hasText: 'Return A' })).toBeVisible({ timeout: 15000 });
    await expect(p.getByRole('heading', { name: 'Pick a seat' })).toHaveCount(0);
  } finally { await ctx.close(); }
});

test('AC-18.2 after closing my window, the room link offers "Continue as" with my persona and gives the same seat and trips back', async ({ browser }, info) => {
  test.setTimeout(90000);
  const ctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(ctx, base);
    const { p, persona } = await take(ctx, base, code, 'Traveler');
    await submit(p, 'Return B');
    await p.close();
    const w = await ctx.newPage();
    await w.goto(`${base}?r=${code}`);
    await expect(w.getByText('Continue as', { exact: true })).toBeVisible({ timeout: 15000 });
    await shot(w, info, 'st18-continue'); await checkA11y(w);
    await w.getByRole('button', { name: `Traveler · ${persona}` }).click();
    await expect(w.getByText(`Traveler seat · ${persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(w.getByTestId('trip-row').filter({ hasText: 'Return B' })).toBeVisible({ timeout: 15000 });
  } finally { await ctx.close(); }
});

test('AC-18.3 the opener who closed the window and opens the app with no room link is offered the room and its org-leader seat before any new room is created', async ({ browser }, info) => {
  test.setTimeout(90000);
  const ctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { o, code, persona } = await openRoom(ctx, base);
    await o.close();
    const w = await ctx.newPage();
    await w.goto(base);
    await expect(w.getByRole('heading', { name: 'Your room on this device' })).toBeVisible({ timeout: 15000 });
    await expect(w.getByTestId('room-code')).toHaveAttribute('data-code', code);
    expect((await roomsOpenedBy(code))[0].n).toBe(1);                                          // offered before any new room
    await shot(w, info, 'st18-own-room'); await checkA11y(w);
    await w.getByRole('button', { name: `Continue as Org leader · ${persona}` }).click();
    await expect(w.getByText(`Org leader seat · ${persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(w.getByTestId('room-code')).toHaveAttribute('data-code', code);
    expect((await roomsOpenedBy(code))[0].n).toBe(1);
  } finally { await ctx.close(); }
});

test('AC-18.4 a guest who joined is offered "Add to Home Screen": the browser\'s own prompt where it has one, the written steps where not, and "Not now" keeps the app working', async ({ browser }, info) => {
  test.setTimeout(90000);
  const ctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(ctx, base);
    const { p } = await take(ctx, base, code, 'Traveler');
    const card = p.getByTestId('install');
    await expect(card).toContainText('Open this room in one tap next time');
    await shot(p, info, 'st18-install'); await checkA11y(p);
    await card.getByRole('button', { name: 'Add to Home Screen' }).click();                    // no install prompt here: the steps
    await expect(card.getByText('Tap Share in Safari.')).toBeVisible();
    await expect(card.getByText('Tap Add to Home Screen.')).toBeVisible();
    // A browser with its own prompt (Chrome on Android): the button opens it.
    await p.reload();
    await expect(p.getByTestId('install')).toBeVisible({ timeout: 15000 });
    await p.evaluate(() => {
      const e = new Event('beforeinstallprompt') as Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
      (window as unknown as { prompted: number }).prompted = 0;
      e.prompt = async () => { (window as unknown as { prompted: number }).prompted++; };
      e.userChoice = Promise.resolve({ outcome: 'dismissed' });
      window.dispatchEvent(e);
    });
    await p.getByTestId('install').getByRole('button', { name: 'Add to Home Screen' }).click();
    await expect.poll(() => p.evaluate(() => (window as unknown as { prompted: number }).prompted)).toBe(1);
    // A browser's prompt opens once (review Check J5): a second tap gives the written steps, not a dead button.
    await p.getByTestId('install').getByRole('button', { name: 'Add to Home Screen' }).click();
    await expect(p.getByTestId('install').getByText('Tap Share in Safari.')).toBeVisible();
    expect(await p.evaluate(() => (window as unknown as { prompted: number }).prompted)).toBe(1);
    await p.getByTestId('install').getByRole('button', { name: 'Not now' }).click();
    await expect(p.getByTestId('install')).toHaveCount(0);
    await submit(p, 'Return D');                                                                 // still works in the browser
    await p.reload();
    await expect(p.getByTestId('trip-row').filter({ hasText: 'Return D' })).toBeVisible({ timeout: 15000 });
    await expect(p.getByTestId('install')).toHaveCount(0);                                      // "Not now" is remembered
  } finally { await ctx.close(); }
});

test('AC-18.5 opened from the home-screen icon, the app opens the same room and offers "Continue as" with my persona, and no new room is created', async ({ browser }, info) => {
  test.setTimeout(90000);
  const ctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(ctx, base);
    const { p, persona } = await take(ctx, base, code, 'Traveler');
    // What "Add to Home Screen" saves: the manifest this page links to, and its start_url.
    const start = await p.evaluate(async () => {
      const href = document.querySelector<HTMLLinkElement>('link[rel="manifest"]')!.href;
      return (await (await fetch(href)).json()).start_url as string;
    });
    expect(new URL(start, base).searchParams.get('r')).toBe(code);
    const before = (await roomsOfSeatUser(code, persona))[0].n;
    await p.close();
    const icon = await ctx.newPage();                                                          // the icon opens start_url
    await icon.addInitScript(() => {                                                            // as the installed app: no browser bar (review Check J2)
      const real = window.matchMedia.bind(window);
      window.matchMedia = (q: string) => (q.includes('display-mode: standalone')
        ? { ...real(q), matches: true, media: q } as MediaQueryList : real(q));
    });
    await icon.goto(new URL(start, base).href);
    await expect(icon.getByTestId('room-code')).toHaveAttribute('data-code', code, { timeout: 15000 });
    await expect(icon.getByText('Opened from the home-screen icon', { exact: true })).toBeVisible();  // prototype #st18-icon
    await expect(icon.getByTestId('install')).toHaveCount(0);                                   // no install offer inside the installed app
    await expect(icon.getByRole('button', { name: `Traveler · ${persona}` })).toBeVisible();
    await shot(icon, info, 'st18-icon');
    await icon.getByRole('button', { name: `Traveler · ${persona}` }).click();
    await expect(icon.getByText(`Traveler seat · ${persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    expect((await roomsOfSeatUser(code, persona))[0].n).toBe(before);                          // no new room
  } finally { await ctx.close(); }
});

test('AC-18.6 a browser that holds none of my seats gets no "Continue as" and a new persona; my earlier trips stay in the manager\'s list but this seat cannot open them', async ({ browser }, info) => {
  test.setTimeout(120000);
  const ctx = await device(browser, info); const other = await device(browser, info); const mctx = await device(browser, info);
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(ctx, base);
    const { p, persona } = await take(ctx, base, code, 'Traveler');
    await submit(p, 'Return F');
    const id = (await sql('select t.id from public.trips t join public.rooms r on r.id = t.room_id where r.code = $1 and t.destination = $2', [code, 'Return F']))[0].id;
    const w = await other.newPage();
    await w.goto(`${base}?r=${code}`);
    await expect(w.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 15000 });
    await expect(w.getByText('Continue as', { exact: true })).toHaveCount(0);
    await shot(w, info, 'st18-other');
    await w.getByRole('button', { name: 'Traveler', exact: true }).click();
    const line = (await w.getByText(/^Traveler seat · /).textContent({ timeout: 15000 }))!;
    expect(line).not.toBe(`Traveler seat · ${persona}`);                                        // a new persona
    await expect(w.getByTestId('trip-row').filter({ hasText: 'Return F' })).toHaveCount(0);
    await w.goto(`${base}?r=${code}#trip/${id}`); await w.reload();
    await expect(w.getByText("You can't open this trip", { exact: true })).toBeVisible({ timeout: 15000 });
    const { p: m } = await take(mctx, base, code, 'Manager');
    await expect(m.getByTestId('team-row').filter({ hasText: new RegExp(`${esc(persona)} · Return F`) })).toBeVisible({ timeout: 15000 });
  } finally { await ctx.close(); await other.close(); await mctx.close(); }
});

test('AC-18.7 NL-18 a new window lists the seats no open window uses, newest first, offers "Take a new seat" only under 3, and with all 3 open says to use one of them', async ({ browser }, info) => {
  test.setTimeout(120000);
  const opener = await device(browser, info); const ctx = await device(browser, info);           // a guest's device, not the opener's
  try {
    const base = info.project.use.baseURL!;
    const { code } = await openRoom(opener, base);                                              // (the opener's browser holds the org-leader seat)
    const t = await take(ctx, base, code, 'Traveler');
    const m = await take(ctx, base, code, 'Manager');                                          // newer than the Traveler seat
    await t.p.close(); await m.p.close();
    const w = await ctx.newPage();
    await w.goto(`${base}?r=${code}`);
    await expect(w.getByText('Continue as', { exact: true })).toBeVisible({ timeout: 15000 });
    const seats = w.getByRole('button', { name: /^(Traveler|Manager) · / });
    await expect(seats).toHaveText([`Manager · ${m.persona}`, `Traveler · ${t.persona}`]);      // newest first
    await expect(w.getByText('Take a new seat', { exact: true })).toBeVisible();               // 2 held, under 3
    await shot(w, info, 'st18-two'); await checkA11y(w);
    await w.getByRole('button', { name: 'Traveler', exact: true }).click();                    // the third seat, in this window
    await expect(w.getByText(/^Traveler seat · /)).toBeVisible({ timeout: 15000 });
    const w2 = await ctx.newPage();
    await w2.goto(`${base}?r=${code}`);
    await expect(w2.getByRole('button', { name: /^(Traveler|Manager) · / })).toHaveCount(2, { timeout: 15000 });
    await expect(w2.getByText('Take a new seat', { exact: true })).toHaveCount(0);              // 3 held: no new seat
    await expect(w2.getByRole('button', { name: 'Traveler', exact: true })).toHaveCount(0);
    await w2.getByRole('button', { name: `Manager · ${m.persona}` }).click();
    await expect(w2.getByText(`Manager seat · ${m.persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    const w3 = await ctx.newPage();
    await w3.goto(`${base}?r=${code}`);
    await expect(w3.getByRole('button', { name: `Traveler · ${t.persona}` })).toBeVisible({ timeout: 15000 });
    await w3.getByRole('button', { name: `Traveler · ${t.persona}` }).click();
    await expect(w3.getByText(`Traveler seat · ${t.persona}`, { exact: true })).toBeVisible({ timeout: 15000 });
    const w4 = await ctx.newPage();                                                             // all 3 open in other windows
    await w4.goto(`${base}?r=${code}`);
    await expect(w4.getByText('This browser already holds 3 seats in this room. Use one of its windows.')).toBeVisible({ timeout: 15000 });
    await expect(w4.getByText('Continue as', { exact: true })).toHaveCount(0);
    await expect(w4.getByRole('button', { name: /^(Traveler|Manager)/ })).toHaveCount(0);
  } finally { await ctx.close(); await opener.close(); }
});
