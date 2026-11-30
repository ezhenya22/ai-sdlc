// Fixture: each project declares its width in metadata, where release-gate reads it (its JSON report has no `use`).
import { defineConfig } from '@playwright/test'

export default defineConfig({
  projects: [
    { name: 'phone-360', use: { viewport: { width: 360, height: 740 } }, metadata: { viewportWidth: 360 } },
    { name: 'laptop', use: { viewport: { width: 1280, height: 800 } }, metadata: { viewportWidth: 1280 } },
  ],
})
