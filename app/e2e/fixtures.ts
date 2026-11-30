import { test as base, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

// Every Playwright test imports `test` from here. After the test body, an automatic fixture scans the page the test
// ended on with axe (WCAG 2.0, 2.1 and 2.2, A and AA) and fails on any violation: the PRD asks for 0 on every screen.
// A test that visits several screens calls `checkA11y(page)` on each one it wants scanned mid-way.
export async function checkA11y(page: import('@playwright/test').Page) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  expect(r.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`), `axe on ${page.url()}`).toEqual([]);
}

export const test = base.extend<{ axeAfter: void }>({
  axeAfter: [async ({ page }, use, testInfo) => {
    await use();
    if (testInfo.status === testInfo.expectedStatus && page.url() !== 'about:blank') await checkA11y(page);
  }, { auto: true }],
});
export { expect };
