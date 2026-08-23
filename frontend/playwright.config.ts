import { defineConfig, devices } from '@playwright/test';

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
            command: 'npx ng serve --configuration development --host 127.0.0.1 --port 4200',
            url: 'http://127.0.0.1:4200',
            reuseExistingServer: !process.env['CI'],
            timeout: 120_000,
          },
        ]
      : []),
    ...(process.env['SMC_E2E_LOCALE'] !== 'en'
      ? [
          {
            command: 'npx ng serve --configuration ru --host 127.0.0.1 --port 4201',
            url: 'http://127.0.0.1:4201',
            reuseExistingServer: !process.env['CI'],
            timeout: 120_000,
          },
        ]
      : []),
  ],
});
