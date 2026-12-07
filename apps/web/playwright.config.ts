import { defineConfig, devices } from '@playwright/test';

// End-to-end and accessibility tests run against the production build with the committed
// four-country fixture data (copy it first: `node tools/link-data.mjs`).
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: { baseURL: 'http://localhost:4173' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['Pixel 7'] }, testIgnore: /replay\.spec/ },
    // Bank replay must be exact in every browser engine (plan §8).
    { name: 'firefox', use: { ...devices['Desktop Firefox'] }, testMatch: /replay\.spec/ },
    { name: 'webkit', use: { ...devices['Desktop Safari'] }, testMatch: /replay\.spec/ },
  ],
  webServer: {
    command: 'pnpm build && pnpm preview --port 4173 --strictPort',
    port: 4173,
    reuseExistingServer: !process.env.CI,
    env: { VITE_DATA_BUILD: 'fixture', BASE_PATH: '' },
  },
});
