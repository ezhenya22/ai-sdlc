import { defineConfig, devices } from '@playwright/test';
import { fileURLToPath } from 'node:url';

// Two widths, read by release-gate (G12) and build-story (B14) from metadata.viewportWidth only:
// the JSON reporter does not write a project's `use` settings.
const PORT = 4173;
// Absolute paths, so the root playwright.config.ts can re-export this file unchanged.
const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
export default defineConfig({
  testDir: here('./e2e'),
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  // One worker in CI (owner's decision, 2026-12-01): the TEST project throttles guest sign-ups per IP, and a parallel
  // full run outpaced it (sign-ups unanswered for ~20 minutes, tests stuck on the first screen). Run evidence locally
  // with --workers=1 for the same reason. No retries: a retry would hide a real NL-01 miss.
  workers: process.env.CI ? 1 : undefined,
  retries: 0,
  reporter: process.env.CI ? [['list'], ['json', { outputFile: here('../test-results/playwright.json') }]] : 'list',
  use: { baseURL: `http://localhost:${PORT}/ai-sdlc/app/`, trace: 'retain-on-failure' },
  projects: [
    {
      name: 'phone-360',
      use: { ...devices['Desktop Chrome'], viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true },
      metadata: { viewportWidth: 360 },
    },
    {
      name: 'laptop-1280',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } },
      metadata: { viewportWidth: 1280 },
    },
  ],
  webServer: {
    command: 'npm run build && npm run preview',
    cwd: here('..'),
    url: `http://localhost:${PORT}/ai-sdlc/app/`,
    reuseExistingServer: !process.env.CI,
    timeout: 120000,
  },
});
