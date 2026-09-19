// Optional browser check for the disposable P7.5 edge fixture.
// The browser resolves only the example edge hostname to loopback.
const { chromium } = require('../frontend/node_modules/playwright');

(async () => {
  const browser = await chromium.launch({
    args: ['--host-resolver-rules=MAP omaverstas.com 127.0.0.1'],
  });
  try {
    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    for (const path of ['/en/', '/ru/', '/en/feed']) {
      const page = await context.newPage();
      const response = await page.goto(`https://omaverstas.com:18443${path}`);
      if (!response || response.status() !== 200) {
        throw new Error(`${path}: HTTPS document did not load`);
      }
      await page.locator('app-root').waitFor();
      if (!page.url().includes(`omaverstas.com:18443${path}`)) {
        throw new Error(`${path}: unexpected browser navigation`);
      }
      await page.close();
      process.stdout.write(`PASS browser loaded ${path} through HTTPS edge\n`);
    }
    await context.close();
  } finally {
    await browser.close();
  }
})().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});
