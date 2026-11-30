import { test, expect, checkA11y } from './fixtures';
import { devices, type Browser, type Page, type TestInfo } from '@playwright/test';
import pg from 'pg';
import jsQR from 'jsqr';
import { PNG } from 'pngjs';

// ST-10 on screen, at 360 CSS pixels and laptop size. Names start with their AC id and row (sdlc/ids.md).
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}
async function sql<T = Record<string, unknown>>(q: string, args: unknown[] = []): Promise<T[]> {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { return (await db.query(q, args)).rows as T[]; } finally { await db.end(); }
}
const seats = async (code: string) => (await sql<{ n: number }>(
  'select count(*)::int as n from public.seats s join public.rooms r on r.id = s.room_id where r.code = $1', [code]))[0].n;
async function fill(code: string, total: number) {
  await sql(`insert into public.seats (room_id, user_id, role, persona)
     select r.id, gen_random_uuid(), 'traveler', n || ' (demo)' from public.rooms r, unnest(public.guest_personas()) as n
      where r.code = $1 and n || ' (demo)' not in (select persona from public.seats s where s.room_id = r.id)
      limit greatest(0, $2 - (select count(*) from public.seats s join public.rooms r2 on r2.id = s.room_id where r2.code = $1))`, [code, total]);
}
async function openRoom(page: Page): Promise<string> {
  await page.goto('./');
  await expect(page.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  return (await page.getByTestId('room-code').getAttribute('data-code'))!;
}
const link = (info: TestInfo, code: string) => `${info.project.use.baseURL}?r=${code}`;
async function noPersonalFields(page: Page) {
  await expect(page.locator('input:not([type=hidden]), textarea, select')).toHaveCount(0);
}
async function newDevice(browser: Browser, phone: boolean) {
  return browser.newContext(phone ? { ...devices['Pixel 7'], viewport: { width: 360, height: 740 }, deviceScaleFactor: 1 } : { viewport: { width: 1280, height: 800 } });
}

test.describe('ST-10 Join from my own device', () => {
  test('AC-10.1 a phone that scans the QR code opens this room in its browser and is asked to pick a seat, nothing to install or sign up for', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    await page.getByRole('button', { name: 'Invite' }).click();
    const png = PNG.sync.read(await page.getByRole('img', { name: /QR code for this room's link/ }).screenshot());
    const scanned = jsQR(new Uint8ClampedArray(png.data), png.width, png.height)!.data;   // what a phone camera reads
    expect(scanned).toContain(`?r=${code}`);
    const phone = await newDevice(browser, true);
    const p = await phone.newPage();
    await p.goto(scanned.replace(/^https?:\/\/[^/]+\/ai-sdlc\/app\//, info.project.use.baseURL!));
    await expect(p.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 15000 });
    await expect(p.getByTestId('room-code')).toHaveAttribute('data-code', code);
    await expect(p.getByRole('button', { name: 'Traveler' })).toBeVisible();
    await noPersonalFields(p);
    await shot(p, info, 'st10-scan');
    await phone.close();
  });

  test('AC-10.2 a laptop that opens the short link lands in the same room and is asked to pick a seat', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    await page.getByRole('button', { name: 'Invite' }).click();
    const href = (await page.getByTestId('short-link').textContent())!.trim();
    const laptop = await newDevice(browser, false);
    const p = await laptop.newPage();
    await p.goto(href.replace(/^https?:\/\/[^/]+\/ai-sdlc\/app\//, info.project.use.baseURL!));
    await expect(p.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 15000 });
    await expect(p.getByTestId('room-code')).toHaveAttribute('data-code', code);
    expect(new URL(p.url()).searchParams.get('r')).toBe(code);
    await laptop.close();
  });

  test('AC-10.3 Traveler and Manager each get an invented persona no other guest holds, with nothing asked, and land on their first screen', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    const names: string[] = [];
    for (const [role, first] of [['Traveler', 'My trips'], ['Manager', 'Team trips']]) {
      const ctx = await newDevice(browser, role === 'Traveler');
      const p = await ctx.newPage();
      await p.goto(link(info, code));
      await noPersonalFields(p);
      await p.getByRole('button', { name: role }).click();
      await expect(p.getByRole('heading', { name: first })).toBeVisible({ timeout: 15000 });
      const line = (await p.getByText(new RegExp(`^${role} seat · `)).textContent())!;
      const persona = line.replace(`${role} seat · `, '');
      expect(persona).toMatch(/^[A-Z][a-z]+ \(demo\)$/);
      await expect(p.getByText(`You are ${persona}, ${role}.`)).toBeVisible();
      if (role === 'Traveler') {                                       // a new guest's list starts empty (#st10-mytrips)
        await expect(p.getByText('No trips yet.')).toBeVisible();
        await expect(p.getByRole('button', { name: 'New trip' })).toBeVisible();   // enabled since ST-01 built the form
      }
      await noPersonalFields(p);
      names.push(persona);
      if (role === 'Traveler') await shot(p, info, 'st10-persona');
      await ctx.close();
    }
    const opener = (await page.getByText(/^Org leader seat · /).textContent())!.replace('Org leader seat · ', '');
    expect(new Set([...names, opener]).size).toBe(3);
  });

  test('AC-10.4 NL-18 a second window of a browser holding one seat is offered Traveler and Manager, and each window keeps its own seat', async ({ browser }, info) => {
    const owner = await newDevice(browser, false);
    const code = await openRoom(await owner.newPage());
    const ctx = await newDevice(browser, true);
    const w1 = await ctx.newPage();
    await w1.goto(link(info, code));
    await w1.getByRole('button', { name: 'Traveler' }).click();
    const p1 = (await w1.getByText(/^Traveler seat · /).textContent())!;
    const w2 = await ctx.newPage();                                     // same browser, second window
    await w2.goto(link(info, code));
    await expect(w2.getByRole('button', { name: 'Traveler' })).toBeVisible({ timeout: 15000 });
    await expect(w2.getByRole('button', { name: 'Manager' })).toBeVisible();
    await shot(w2, info, 'st10-window2');
    await w2.getByRole('button', { name: 'Manager' }).click();
    const p2 = (await w2.getByText(/^Manager seat · /).textContent())!;
    expect(p2.replace('Manager', '')).not.toBe(p1.replace('Traveler', ''));
    await w1.reload();
    await expect(w1.getByText(p1)).toBeVisible({ timeout: 15000 });   // window 1 keeps its own seat and persona
    await ctx.close(); await owner.close();
  });

  test('AC-10.4 NL-17 with 23 of 24 seats taken, a new window is still offered a seat and takes the last one', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    await fill(code, 23);
    const ctx = await newDevice(browser, true);
    const p = await ctx.newPage();
    await p.goto(link(info, code));
    await p.getByRole('button', { name: 'Manager' }).click();
    await expect(p.getByText(/^Manager seat · /)).toBeVisible({ timeout: 15000 });
    expect(await seats(code)).toBe(24);
    await ctx.close();
  });

  test('AC-10.5 a link to a room that never existed shows "This room has closed" and no trip, persona or other room', async ({ browser }, info) => {
    const ctx = await newDevice(browser, true);
    const p = await ctx.newPage();
    await p.goto(link(info, 'ZZZZZZZZZZZZZZZZ'));
    await expect(p.getByText('This room has closed')).toBeVisible({ timeout: 15000 });
    await expect(p.getByText('No seat', { exact: true })).toBeVisible();
    await expect(p.getByText(/\(demo\)/)).toHaveCount(0);
    await expect(p.getByTestId('room-code')).toHaveCount(0);
    await shot(p, info, 'st10-closed');
    await checkA11y(p);
    await ctx.close();
  });

  test('AC-10.6 NL-10 when sign-ins for the hour are used up, the screen says so, takes no seat, creates no room, and seated guests keep working', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    const seated = await newDevice(browser, false);
    const s = await seated.newPage();
    await s.goto(link(info, code));
    await s.getByRole('button', { name: 'Traveler' }).click();
    const mine = (await s.getByText(/^Traveler seat · /).textContent())!;
    const before = await seats(code);

    for (const target of [link(info, code), info.project.use.baseURL!]) {   // a room link, and the app with no link
      const ctx = await newDevice(browser, true);
      await ctx.route('**/auth/v1/signup*', (r) => r.fulfill({ status: 429, contentType: 'application/json',
        body: JSON.stringify({ code: 429, error_code: 'over_request_rate_limit', msg: 'Request rate limit reached' }) }));
      const writes: string[] = [];                                   // no room or seat can exist without one of these
      await ctx.route('**/rest/v1/rpc/**', (r) => { writes.push(new URL(r.request().url()).pathname); return r.continue(); });
      const p = await ctx.newPage();
      await p.goto(target);
      await expect(p.getByText('Too many people joined in the last hour. Try again in a few minutes.')).toBeVisible({ timeout: 15000 });
      expect(writes.filter((w) => /open_room|take_seat/.test(w))).toEqual([]);
      await expect(p.getByRole('button', { name: 'Traveler' })).toHaveCount(0);
      if (target !== info.project.use.baseURL) await shot(p, info, 'st10-limit');
      await ctx.close();
    }
    expect(await seats(code)).toBe(before);
    await s.reload();
    await expect(s.getByText(mine)).toBeVisible({ timeout: 15000 });
    await seated.close();
  });

  test('AC-10.7 NL-17 a browser with no seat in a full room sees "This room is full…", takes no seat and creates nothing', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    await fill(code, 24);
    const ctx = await newDevice(browser, true);
    const p = await ctx.newPage();
    await p.goto(link(info, code));
    await expect(p.getByText('This room is full. Ask the person who invited you to open a new room.')).toBeVisible({ timeout: 15000 });
    await expect(p.getByRole('button', { name: 'Traveler' })).toHaveCount(0);
    await expect(p.getByText('Continue as')).toHaveCount(0);
    expect(await seats(code)).toBe(24);
    await ctx.close();
  });

  test('AC-10.7 NL-18 in a full room, a second window and "Take a new seat" are refused while "Continue as" still lists this browser\'s free seat', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    const ctx = await newDevice(browser, true);
    const w1 = await ctx.newPage();
    await w1.goto(link(info, code));
    await w1.getByRole('button', { name: 'Traveler' }).click();
    const persona = (await w1.getByText(/^Traveler seat · /).textContent())!.replace('Traveler seat · ', '');

    // (a) "Take a new seat" in a browser holding fewer than 3, when the room fills up meanwhile
    const w2 = await ctx.newPage();
    await w2.goto(link(info, code));
    await expect(w2.getByRole('button', { name: 'Manager' })).toBeVisible({ timeout: 15000 });
    await fill(code, 24);
    await w2.getByRole('button', { name: 'Manager' }).click();
    await expect(w2.getByText('This room is full. Ask the person who invited you to open a new room.')).toBeVisible({ timeout: 15000 });
    await w2.close();

    // (b) a second window of a browser that holds one seat: here window 1 is closed, so its seat is free to continue
    await w1.close();
    const w3 = await ctx.newPage();
    await w3.goto(link(info, code));
    await expect(w3.getByText('This room is full. Ask the person who invited you to open a new room.')).toBeVisible({ timeout: 15000 });
    await expect(w3.getByText('Continue as')).toBeVisible();
    await expect(w3.getByRole('button', { name: `Traveler · ${persona}` })).toBeVisible();
    await expect(w3.getByRole('button', { name: 'Manager' })).toHaveCount(0);
    await shot(w3, info, 'st10-full');
    await checkA11y(w3);
    expect(await seats(code)).toBe(24);
    await w3.getByRole('button', { name: `Traveler · ${persona}` }).click();
    await expect(w3.getByText(`Traveler seat · ${persona}`)).toBeVisible({ timeout: 15000 });
    await ctx.close();
  });

  test('ST-10 carry-over from ST-11 review: a guest whose sign-in was deleted gets a new one instead of acting on a dead token', async ({ browser }, info) => {
    const ctx = await newDevice(browser, true);
    const p = await ctx.newPage();
    const code = await openRoom(p);
    const uid = (await sql<{ opened_by: string }>('select opened_by from public.rooms where code = $1', [code]))[0].opened_by;
    await sql('delete from public.rooms where code = $1', [code]);
    await sql('delete from auth.users where id = $1', [uid]);
    await p.goto(info.project.use.baseURL!);
    await expect(p.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
    const code2 = (await p.getByTestId('room-code').getAttribute('data-code'))!;
    const owner = (await sql<{ opened_by: string }>('select opened_by from public.rooms where code = $1', [code2]))[0].opened_by;
    expect(owner).not.toBe(uid);
    expect((await sql('select 1 from auth.users where id = $1', [owner])).length).toBe(1);
    await ctx.close();
  });
});
