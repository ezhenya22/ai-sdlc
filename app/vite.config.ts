import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';

// Served at eugenetarasov.com/ai-sdlc/app/ on GitHub Pages (ADR-004).
export default defineConfig({
  root: fileURLToPath(new URL('.', import.meta.url)),
  base: '/ai-sdlc/app/',
  plugins: [react()],
  build: { outDir: '../dist/app', emptyOutDir: true },
  envDir: fileURLToPath(new URL('..', import.meta.url)),
  envPrefix: 'VITE_',
});
