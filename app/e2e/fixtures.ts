import { test as base, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mkdirSync, writeFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';

// Every Playwright test imports `test` from here. After the test body, an automatic fixture scans the page the test
// ended on with axe (WCAG 2.0, 2.1 and 2.2, A and AA) and fails on any violation: the PRD asks for 0 on every screen.
// A test that visits several screens calls `checkA11y(page)` on each one it wants scanned mid-way. With AXE_OUT set
// (the release run), each scan's result is also saved there for docs/travel/release/evidence/axe.json.
export async function checkA11y(page: import('@playwright/test').Page) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  if (process.env.AXE_OUT) {                                       // release evidence: one axe result per scanned page
    mkdirSync(process.env.AXE_OUT, { recursive: true });
    writeFileSync(`${process.env.AXE_OUT}/${randomUUID()}.json`, JSON.stringify({ url: r.url, violations: r.violations, passes: r.passes.length }));
  }
  expect(r.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`), `axe on ${page.url()}`).toEqual([]);
}

export const test = base.extend<{ axeAfter: void }>({
  axeAfter: [async ({ page }, use, testInfo) => {
    await use();
    if (testInfo.status === testInfo.expectedStatus && page.url() !== 'about:blank') await checkA11y(page);
  }, { auto: true }],
});
export { expect };
