import { defineConfig, devices } from '@playwright/test';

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
  use: {
    // Route-heavy UI tests must observe their mocked API responses rather than a
    // previously activated production service worker. The dedicated PWA test
    // creates its own contexts with service workers enabled.
    serviceWorkers: 'block',
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'phone-chromium',
      use: { ...devices['Pixel 7'] },
    },
  ],
  webServer: {
    command: `env SMC_BACKEND_PROXY_TARGET=${backendTarget} SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=${gatewayOrigin.port} SMC_LOCALIZED_WATCH=false node tools/localized-dev-server.mjs`,
    url: `${gatewayOrigin.origin}/en/login`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
