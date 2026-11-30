import { test, expect } from './fixtures';

// Scaffolding checks (DEP-02): not a story's acceptance test, so the names cite no AC id.
test('shell: loads with the footer and the demo badge', async ({ page }) => {
  await page.goto('./');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Business travel');
  await expect(page.getByText('Independent work, not affiliated with Walmart.')).toBeVisible();
  await expect(page.getByText('Demo', { exact: true })).toBeVisible();
});

test('shell: is installable (manifest and service worker served)', async ({ page, request }) => {
  await page.goto('./');
  const href = await page.locator('link[rel="manifest"]').getAttribute('href');
  const manifest = await (await request.get(new URL(href!, page.url()).toString())).json();
  expect(manifest.display).toBe('standalone');
  expect((await request.get(new URL('sw.js', page.url()).toString())).ok()).toBe(true);
});

test('shell: no sideways scroll at this width', async ({ page }) => {
  await page.goto('./');
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
