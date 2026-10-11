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
      const securityErrors = [];
      page.on('console', (message) => {
        if (message.type() === 'error') securityErrors.push(message.text());
      });
      await page.addInitScript(() => {
        window.__cspViolations = [];
        document.addEventListener('securitypolicyviolation', (event) => {
          window.__cspViolations.push(`${event.violatedDirective}:${event.blockedURI}`);
        });
      });
      const response = await page.goto(`https://omaverstas.com:18443${path}`);
      if (!response || response.status() !== 200) {
        throw new Error(`${path}: HTTPS document did not load`);
      }
      await page.locator('app-root').waitFor();
      const shell = await page.evaluate(() => ({
        clientWidth: document.documentElement.clientWidth,
        scrollWidth: document.documentElement.scrollWidth,
        deferredStylesheets: [...document.querySelectorAll('link[rel="stylesheet"]')]
          .filter((link) => link.media === 'print' || link.hasAttribute('data-beasties-media'))
          .map((link) => link.getAttribute('href')),
      }));
      if (shell.deferredStylesheets.length !== 0) {
        throw new Error(
          `${path}: production stylesheet depends on blocked inline script: ` +
            shell.deferredStylesheets.join(', '),
        );
      }
      if (shell.scrollWidth > shell.clientWidth + 1) {
        throw new Error(
          `${path}: document overflows viewport (${shell.scrollWidth} > ${shell.clientWidth})`,
        );
      }
      const violations = await page.evaluate(() =>
        performance
          .getEntriesByType('resource')
          .filter((entry) => !entry.name.startsWith(window.location.origin))
          .map((entry) => entry.name),
      );
      if (violations.length !== 0) {
        throw new Error(`${path}: unexpected cross-origin resources: ${violations.join(', ')}`);
      }
      const cspViolations = await page.evaluate(() => window.__cspViolations);
      if (cspViolations.length !== 0) {
        throw new Error(`${path}: CSP violation: ${cspViolations.join(', ')}`);
      }
      if (securityErrors.some((message) => message.includes('Content Security Policy'))) {
        throw new Error(`${path}: browser reported a CSP console error`);
      }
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
