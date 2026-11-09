import {
  defineConfig,
  devices,
} from "/Users/olegshaltaev/Code/scale-model-collection/frontend/node_modules/@playwright/test/index.mjs";

export default defineConfig({
  testDir: "/Users/olegshaltaev/Code/scale-model-collection/frontend/e2e",
  fullyParallel: false,
  forbidOnly: true,
  retries: 0,
  workers: 1,
  reporter: [
    ["list"],
    [
      "json",
      {
        outputFile:
          process.env.SMC_R8B2_BROWSER_REPORT ??
          "/Users/olegshaltaev/Code/scale-model-collection-r8a/artifacts/renovation-2026/R8B2-20261109-01/results/browser.json",
      },
    ],
  ],
  timeout: 180_000,
  expect: { timeout: 20_000 },
  use: {
    ...devices["Desktop Chrome"],
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
