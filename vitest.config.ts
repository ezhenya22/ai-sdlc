import { defineConfig } from 'vitest/config';

// Vitest runs the rule, server and script tests. Playwright owns app/e2e/. Test names start with their AC id (sdlc/ids.md).
// Database tests read SUPABASE_TEST_URL / SUPABASE_TEST_PUBLISHABLE_KEY / SUPABASE_TEST_DB_URL (ADR-010), never the live project.
export default defineConfig({
  test: {
    include: ['app/**/*.test.{ts,tsx}', 'scripts/**/*.test.ts', 'supabase/**/*.test.ts'],
    exclude: ['node_modules/**', 'dist/**', 'app/e2e/**', 'supabase/functions/**'],
    testTimeout: 20000,
    // Database tests share one test project, and any call may close rooms that reached 30 days (NL-09): files run one
    // at a time so one file's call never closes another file's room mid-test.
    fileParallelism: false,
  },
});
