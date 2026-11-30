// Defect on purpose (B14): the laptop project declares no metadata.viewportWidth, so release-gate can't read its width.
import { defineConfig } from '@playwright/test'

export default defineConfig({
  projects: [
    { name: 'phone-360', use: { viewport: { width: 360, height: 740 } }, metadata: { viewportWidth: 360 } },
    { name: 'laptop', use: { viewport: { width: 1280, height: 800 } } },
  ],
})
