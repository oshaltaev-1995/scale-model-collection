import { defineConfig, devices } from '@playwright/test';

const englishOrigin = process.env['SMC_E2E_ORIGIN'] ?? 'http://127.0.0.1:14307/en';
const russianOrigin = process.env['SMC_E2E_RU_ORIGIN'] ?? 'http://127.0.0.1:14307/ru';
const backendTarget = process.env['SMC_E2E_BACKEND_PROXY_TARGET'] ?? 'http://127.0.0.1:18107';
const reportPath =
  process.env['SMC_R7F_BROWSER_REPORT'] ?? '../artifacts/renovation-2026/R7F-browser.json';

function gateway(origin: string): URL {
  const parsed = new URL(origin);
  if (parsed.protocol !== 'http:' || parsed.hostname !== '127.0.0.1' || !parsed.port) {
    throw new Error('R7F Playwright origins require explicit 127.0.0.1 HTTP ports');
  }
  return new URL(parsed.origin);
}

const gatewayOrigin = gateway(englishOrigin);
if (gateway(russianOrigin).origin !== gatewayOrigin.origin) {
  throw new Error('R7F localized origins must use one gateway');
}

export default defineConfig({
  testDir: './e2e',
  testMatch: 'r7f-reviewer-owner-real-api.spec.ts',
  fullyParallel: false,
  forbidOnly: true,
  retries: 0,
  workers: 1,
  reporter: [['list'], ['json', { outputFile: reportPath }]],
  timeout: 180_000,
  expect: { timeout: 15_000 },
  use: {
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium-read', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
    { name: 'chromium-stateful', use: { ...devices['Desktop Chrome'] } },
  ],
  webServer: {
    command: `env SMC_BACKEND_PROXY_TARGET=${backendTarget} SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=${gatewayOrigin.port} SMC_LOCALIZED_WATCH=false node tools/localized-dev-server.mjs`,
    url: `${gatewayOrigin.origin}/en/login`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
