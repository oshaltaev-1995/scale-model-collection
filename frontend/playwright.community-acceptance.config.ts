import { defineConfig, devices } from '@playwright/test';

const desktopExclusions = /theme control|representative platform visual matrix/u;
const mobileJourneys =
  /Community is localized|Community detail|For You records|theme control|anonymous RU route/u;

const englishOrigin = process.env['SMC_E2E_ORIGIN'] ?? 'http://127.0.0.1:14300/en';
const russianOrigin = process.env['SMC_E2E_RU_ORIGIN'] ?? 'http://127.0.0.1:14300/ru';
const backendTarget = process.env['SMC_E2E_BACKEND_PROXY_TARGET'] ?? 'http://127.0.0.1:18100';

function gateway(origin: string): URL {
  const parsed = new URL(origin);
  if (parsed.protocol !== 'http:' || parsed.hostname !== '127.0.0.1' || !parsed.port) {
    throw new Error('Playwright origins must use explicit 127.0.0.1 HTTP ports');
  }
  return new URL(parsed.origin);
}

const gatewayOrigin = gateway(englishOrigin);
if (gateway(russianOrigin).origin !== gatewayOrigin.origin) {
  throw new Error('English and Russian Playwright origins must use the same localized gateway');
}

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env['CI']),
  retries: process.env['CI'] ? 2 : 0,
  workers: process.env['CI'] ? undefined : 1,
  reporter: process.env['CI'] ? 'github' : 'list',
  testMatch: /(?:community-posts|public-profile|theme-system)\.spec\.ts/u,
  use: {
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'community-chromium',
      grepInvert: desktopExclusions,
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'community-firefox',
      grepInvert: desktopExclusions,
      use: { ...devices['Desktop Firefox'] },
    },
    {
      name: 'community-webkit',
      grepInvert: desktopExclusions,
      use: { ...devices['Desktop Safari'] },
    },
    {
      name: 'community-android-chromium',
      grep: mobileJourneys,
      use: { ...devices['Pixel 7'] },
    },
    {
      name: 'community-iphone-webkit',
      grep: mobileJourneys,
      use: { ...devices['iPhone 13'] },
    },
  ],
  webServer: {
    command: `env SMC_BACKEND_PROXY_TARGET=${backendTarget} SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=${gatewayOrigin.port} SMC_LOCALIZED_WATCH=false node tools/localized-dev-server.mjs`,
    url: `${gatewayOrigin.origin}/en/login`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
