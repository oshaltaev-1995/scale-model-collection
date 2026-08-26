import { defineConfig, devices } from '@playwright/test';

const englishOrigin = process.env['SMC_E2E_ORIGIN'] ?? 'http://127.0.0.1:14300';
const russianOrigin = process.env['SMC_E2E_RU_ORIGIN'] ?? 'http://127.0.0.1:14301';
const backendTarget = process.env['SMC_E2E_BACKEND_PROXY_TARGET'] ?? 'http://127.0.0.1:18100';

function localPort(origin: string): number {
  const parsed = new URL(origin);
  if (parsed.protocol !== 'http:' || parsed.hostname !== '127.0.0.1' || !parsed.port) {
    throw new Error('Playwright origins must use explicit 127.0.0.1 HTTP ports');
  }
  return Number(parsed.port);
}

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env['CI']),
  retries: process.env['CI'] ? 2 : 0,
  workers: process.env['CI'] ? undefined : 1,
  reporter: process.env['CI'] ? 'github' : 'list',
  use: {
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'phone-chromium',
      use: { ...devices['Pixel 7'] },
    },
  ],
  webServer: [
    ...(process.env['SMC_E2E_LOCALE'] !== 'ru'
      ? [
          {
            command: `env SMC_BACKEND_PROXY_TARGET=${backendTarget} npx ng serve --configuration development --host 127.0.0.1 --port ${localPort(englishOrigin)}`,
            url: englishOrigin,
            reuseExistingServer: false,
            timeout: 120_000,
          },
        ]
      : []),
    ...(process.env['SMC_E2E_LOCALE'] !== 'en'
      ? [
          {
            command: `env SMC_BACKEND_PROXY_TARGET=${backendTarget} npx ng serve --configuration ru --host 127.0.0.1 --port ${localPort(russianOrigin)}`,
            url: russianOrigin,
            reuseExistingServer: false,
            timeout: 120_000,
          },
        ]
      : []),
  ],
});
