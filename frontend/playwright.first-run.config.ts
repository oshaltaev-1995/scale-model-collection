import { defineConfig, devices } from '@playwright/test';

const englishOrigin = process.env['SMC_E2E_ORIGIN'] ?? 'http://127.0.0.1:14300/en';
const gateway = new URL(englishOrigin);

export default defineConfig({
  testDir: './e2e',
  testMatch: 'first-run-experience.spec.ts',
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  use: { trace: 'on-first-retry' },
  projects: [
    { name: 'phone-chromium', use: { ...devices['iPhone SE'] } },
    { name: 'desktop-firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'desktop-webkit', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: {
    command: `env SMC_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=${gateway.port} SMC_LOCALIZED_WATCH=false node tools/localized-dev-server.mjs`,
    url: `${gateway.origin}/en/login`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
