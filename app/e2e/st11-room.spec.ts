import { test, expect, checkA11y } from './fixtures';
import type { Page, TestInfo } from '@playwright/test';
import pg from 'pg';
import jsQR from 'jsqr';
import { PNG } from 'pngjs';

// ST-11 on screen, at 360 CSS pixels and laptop size. Names start with their AC id (sdlc/ids.md).
// SHOTS=<folder> saves a 360 CSS pixel screenshot of each screen (build-story step 7), from the phone project only.
async function shot(page: Page, info: TestInfo, name: string) {
  if (process.env.SHOTS && info.project.name === 'phone-360') await page.screenshot({ path: `${process.env.SHOTS}/${name}-360.png`, fullPage: true });
}

async function openRoom(page: Page) {
  await page.goto('./');
  await expect(page.getByText('Org leader seat', { exact: false })).toBeVisible({ timeout: 15000 });
  const code = (await page.getByTestId('room-code').getAttribute('data-code'))!;
  return code;
}

async function adminSql(sql: string, args: unknown[]) {
  const db = new pg.Client({ connectionString: process.env.SUPABASE_TEST_DB_URL!.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await db.connect();
  try { await db.query(sql, args); } finally { await db.end(); }
}

test.describe('ST-11 Open a room and invite others', () => {
  test('AC-11.1 opening the app with no room link opens a new room with its seeded history, org-leader seat, approval required', async ({ page }, info) => {
    await openRoom(page);
    await expect(page.getByText(/Org leader seat · [A-Z][a-z]+ \(demo\)/)).toBeVisible();
    await expect(page.getByText('Your demo room is ready, with its seeded demo history.')).toBeVisible();
    await expect(page.getByText('Approval required')).toBeVisible();
    await expect(page.getByText('SAMPLE: configurable, not Walmart policy')).toBeVisible();
    await shot(page, info, 'o-home');
  });

  test('AC-11.2 the invite screen shows the QR code, the short link and Copy link, and both open this same room', async ({ page, context }, info) => {
    const code = await openRoom(page);
    await page.getByRole('button', { name: 'Invite' }).click();
    await expect(page.getByRole('heading', { name: 'Invite to this room' })).toBeVisible();
    const link = page.getByTestId('short-link');
    const href = (await link.textContent())!.trim();
    expect(href).toContain(`?r=${code}`);
    const qr = page.getByRole('img', { name: /QR code for this room's link/ });
    await expect(qr).toBeVisible();
    const png = PNG.sync.read(await qr.screenshot());                 // decode the QR image itself, as a phone would
    const decoded = jsQR(new Uint8ClampedArray(png.data), png.width, png.height);
    expect(decoded?.data).toBe(href);
    await expect(page.getByRole('button', { name: 'Copy link' })).toBeVisible();
    await shot(page, info, 'st11-invite');
    await checkA11y(page);

    const other = await context.browser()!.newContext();            // another device opens the link
    const p2 = await other.newPage();
    await p2.goto(href.replace(/^https?:\/\/[^/]+\/ai-sdlc\/app\//, info.project.use.baseURL!));
    await expect(p2.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 15000 });
    await expect(p2.getByTestId('room-code')).toHaveAttribute('data-code', code);
    await other.close();
  });

  test('AC-11.2 PM-20 only the org-leader seat is offered the invite screen, not the opener\'s Traveler or Manager windows', async ({ page, context }, info) => {
    const code = await openRoom(page);
    await expect(page.getByRole('button', { name: 'Invite' })).toBeVisible();
    for (const role of ['Traveler', 'Manager']) {
      const w = await context.newPage();                             // the opener's own other window: same sign-in
      await w.goto(`./?r=${code}`);
      await w.getByRole('button', { name: role }).click();
      await expect(w.getByText(new RegExp(`${role} seat · `))).toBeVisible({ timeout: 15000 });
      await expect(w.getByRole('button', { name: 'Invite' })).toHaveCount(0);
      await w.goto(`./?r=${code}#invite`);
      await expect(w.getByText("Your seat can't do this")).toBeVisible({ timeout: 15000 });
      if (role === 'Traveler') await shot(w, info, 'st20-refused-invite');
      await expect(w.getByTestId('short-link')).toHaveCount(0);
      await expect(w.getByRole('img', { name: /QR code/ })).toHaveCount(0);
      await w.getByRole('button', { name: role === 'Traveler' ? 'Back to My trips' : 'Back to Team trips' }).click();
      await expect(w.getByRole('heading', { name: role === 'Traveler' ? 'My trips' : 'Team trips' })).toBeVisible();
      await w.close();
    }
  });

  test('AC-11.3 a guest who joined by link is offered Traveler and Manager only, never the org-leader seat', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    const ctx = await browser.newContext();
    const g = await ctx.newPage();
    await g.goto(`./?r=${code}`);
    await expect(g.getByRole('heading', { name: 'Pick a seat' })).toBeVisible({ timeout: 15000 });
    await expect(g.getByRole('button', { name: 'Traveler' })).toBeVisible();
    await expect(g.getByRole('button', { name: 'Manager' })).toBeVisible();
    await expect(g.getByRole('button', { name: /org leader/i })).toHaveCount(0);
    await expect(g.getByText('Only Traveler and Manager. The org-leader seat belongs to the guest who opened the room.')).toBeVisible();
    await shot(g, info, 'st11-guest');
    await checkA11y(g);
    await ctx.close();
  });

  test('AC-11.4 NL-09 a room link opened 30 days after the room opened shows "This room has closed" and nothing of it', async ({ page, browser }, info) => {
    const code = await openRoom(page);
    await adminSql(`update public.rooms set opened_at = now() - interval '30 days' where code = $1`, [code]);
    const ctx = await browser.newContext();
    const g = await ctx.newPage();
    await g.goto(`./?r=${code}`);
    await expect(g.getByText('This room has closed')).toBeVisible({ timeout: 15000 });
    // "No seat · a room opened 30 days ago" when this visit closed it; "No seat" when a concurrent call (the other
    // width's tests, or the daily keep-alive) closed it first. The server test asserts which status each case returns.
    await expect(g.getByText(/^No seat( · a room opened 30 days ago)?$/)).toBeVisible();
    await expect(g.getByRole('button', { name: 'Traveler' })).toHaveCount(0);
    await expect(g.getByText(/\(demo\)/)).toHaveCount(0);
    await shot(g, info, 'st11-closed');
    await checkA11y(g);
    await ctx.close();
  });

  test('AC-11.5 Copy link puts the short link on the clipboard and shows "Copied"', async ({ page, context }, info) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await openRoom(page);
    await page.getByRole('button', { name: 'Invite' }).click();
    const href = (await page.getByTestId('short-link').textContent())!.trim();
    // CR-04: a pressed button moves (pressed state), and the button itself confirms the copy for 2 seconds.
    const copyBtn = page.getByRole('button', { name: 'Copy link' });
    const box = (await copyBtn.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await expect.poll(() => copyBtn.evaluate((el) => getComputedStyle(el).transform)).not.toBe('none');
    await page.mouse.up();
    await expect(page.getByRole('button', { name: 'Copied ✓' })).toBeVisible();
    await expect(page.getByRole('status')).toHaveText('Copied');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(href);
    await expect(page.getByRole('button', { name: 'Copy link' })).toBeVisible({ timeout: 4000 });   // and it comes back
    await shot(page, info, 'st11-copied');
  });

  test('AC-11.6 when the browser refuses the copy, the message says so and the short link stays on screen', async ({ page }, info) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.reject(new Error('denied')) } });
    });
    await openRoom(page);
    await page.getByRole('button', { name: 'Invite' }).click();
    await page.getByRole('button', { name: 'Copy link' }).click();
    await expect(page.getByRole('alert')).toHaveText("Couldn't copy. Select the text and copy it by hand.");
    await expect(page.getByTestId('short-link')).toBeVisible();
    await shot(page, info, 'st11-copyfail');
  });
});
