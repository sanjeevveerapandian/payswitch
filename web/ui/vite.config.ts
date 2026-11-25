// Vite builds the React app into plain files (dist/) that nginx serves, and runs a fast dev server.
// Vitest (the test runner) reads the "test" part of this same file.
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],

  // "npm run dev": the UI on http://localhost:5173 with instant reload. Every /api and /grafana
  // call is passed on to the gateway of the running Docker stack, so the dev UI talks to the same
  // nginx rules (allow-list, admin password, rate limits) as production.
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
      '/grafana': 'http://localhost:8000',
    },
  },

  build: {
    outDir: 'dist',
    // No source maps in the image: smaller, and the code is public on GitHub anyway.
    sourcemap: false,
  },

  test: {
    environment: 'jsdom',          // a browser-like DOM inside Node, for component tests
    setupFiles: './src/test/setup.ts',
    css: false,
  },
});
