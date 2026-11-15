import { defineConfig } from '@playwright/test';
import { englishOrigin, russianOrigin } from './e2e/environment';

const en = new URL(englishOrigin);
const ru = new URL(russianOrigin);
if (
  en.protocol !== 'http:' ||
  en.hostname !== '127.0.0.1' ||
  !en.port ||
  en.pathname !== '/en' ||
  ru.origin !== en.origin ||
  ru.pathname !== '/ru'
) {
  throw new Error('Use an explicit isolated local origin for both localized demo routes');
}

export default defineConfig({
  testDir: '.',
  testMatch: process.env['UX_PASS1_TEST_PASSWORD']
    ? ['**/e2e/demo-real-browser.spec.ts', '**/acceptance/demo-account-isolation.spec.ts']
    : '**/e2e/demo-real-browser.spec.ts',
  fullyParallel: true,
  retries: 0,
  reporter: process.env['SMC_DEMO_JSON_RESULTS']
    ? [['list'], ['json', { outputFile: process.env['SMC_DEMO_JSON_RESULTS'] }]]
    : 'list',
  use: { serviceWorkers: 'block', actionTimeout: 8000 },
  projects: [
    { name: 'chromium', use: { browserName: 'chromium' } },
    { name: 'firefox', use: { browserName: 'firefox' } },
    { name: 'webkit', use: { browserName: 'webkit' } },
  ],
});
