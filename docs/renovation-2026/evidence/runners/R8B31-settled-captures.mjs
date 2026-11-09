import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B31_APP_ROOT;
const evidenceRoot = process.env.R8B31_EVIDENCE_ROOT;
const origin = process.env.R8B31_ORIGIN ?? "http://127.0.0.1:14363";
const password = process.env.R8B31_R2_PASSWORD;
if (!appRoot || !evidenceRoot || !password) {
  throw new Error(
    "R8B31_APP_ROOT, R8B31_EVIDENCE_ROOT and R8B31_R2_PASSWORD are required",
  );
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshotsDirectory = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshotsDirectory, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const result = {
  runner: "R8B31-settled-captures.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  status: "RUNNING",
  checks: [],
  screenshots: [],
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  result.checks.push(label);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(Boolean(token), "session-bound CSRF token available");
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function capture(page, filename, assertions) {
  const path = join(screenshotsDirectory, filename);
  await page.screenshot({ path, fullPage: false });
  result.screenshots.push({
    filename,
    sha256: createHash("sha256")
      .update(await readFile(path))
      .digest("hex"),
    url: page.url(),
    assertions,
  });
}

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const login = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email: "r2b2c-owner@example.com", password },
  });
  check(login.status() === 200, "Owner login accepted");

  const page = await context.newPage();
  await page.goto(`${origin}/en/admin`);
  await page
    .locator("#admin-user-search")
    .fill("r5d-active-follower@example.com");
  await page.locator('form button[type="submit"]').first().click();
  const exactCard = page
    .locator("article.user-card")
    .filter({ hasText: "r5d-active-follower@example.com" });
  await exactCard.waitFor({ state: "visible", timeout: 30_000 });
  await page.getByText("Loading administration data…").waitFor({
    state: "detached",
    timeout: 30_000,
  });
  check((await exactCard.count()) === 1, "exact Admin search result settled");
  await exactCard.scrollIntoViewIfNeeded();
  await capture(page, "05-admin-search-settled-en-light-1440.png", {
    exactResult: "r5d-active-follower@example.com",
    loadingVisible: false,
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(
    `${origin}/en/catalogue/manage/items/72d2c000-0000-4000-8000-000000000001`,
  );
  await page.locator(".loading-card").waitFor({
    state: "detached",
    timeout: 30_000,
  });
  await page.locator("#workspace-visual-title").waitFor({
    state: "visible",
    timeout: 30_000,
  });
  await page.locator("#mobile-menu-button").click();
  await page
    .locator("#mobile-navigation app-theme-selector select")
    .selectOption("dark");
  await page.waitForFunction(
    () => document.documentElement.getAttribute("data-theme") === "dark",
  );
  await page.keyboard.press("Escape");
  await page.locator("#mobile-navigation").waitFor({ state: "detached" });
  check(
    (await page.locator(".loading-card").count()) === 0,
    "Owner workspace is settled",
  );
  check(
    (await page.locator("#mobile-navigation").count()) === 0,
    "Owner menu is closed",
  );
  await capture(page, "06-owner-workspace-menu-closed-en-dark-390.png", {
    workspaceLoaded: true,
    mobileNavigationPresent: false,
    theme: "dark",
  });
  result.status = "PASS";
} catch (error) {
  result.status = "FAIL";
  result.error = error instanceof Error ? error.stack : String(error);
  throw error;
} finally {
  await writeFile(
    join(resultsDirectory, "settled-captures.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
  await browser.close();
}
