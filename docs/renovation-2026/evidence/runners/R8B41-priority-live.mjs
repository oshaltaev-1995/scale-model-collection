import { createHash } from "node:crypto";
import { createRequire } from "node:module";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B41_APP_ROOT;
const evidenceRoot = process.env.R8B41_EVIDENCE_ROOT;
const origin = process.env.R8B41_ORIGIN ?? "http://127.0.0.1:14375";
const password = process.env.R8B41_FIXTURE_PASSWORD;
const expectCtaPass = process.env.R8B41_EXPECT_CTA_PASS === "1";
if (!appRoot || !evidenceRoot || !password) {
  throw new Error(
    "R8B41_APP_ROOT, R8B41_EVIDENCE_ROOT and R8B41_FIXTURE_PASSWORD are required",
  );
}

const require = createRequire(join(appRoot, "frontend/package.json"));
const { default: AxeBuilder } = require("@axe-core/playwright");
const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);

const screenshotsDirectory = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshotsDirectory, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const fixture = {
  email: "r5d-active-follower@example.com",
  password,
};
const uniqueName = `R8B41 Quick Add ${Date.now()}`;
const result = {
  runner: "R8B41-priority-live.mjs",
  applicationSha: process.env.R8B41_APPLICATION_SHA ?? null,
  status: "RUNNING",
  role: null,
  cta: [],
  axe: [],
  findings: [],
  quickAdd: {
    name: uniqueName,
    requests: [],
    createdItemId: null,
    exactRows: null,
    sessionValidAfterRetry: false,
  },
  sessionExpiry: {},
  screenshots: [],
};

function check(condition, message) {
  if (!condition) throw new Error(`FAILED: ${message}`);
}

function parseRgb(value) {
  const channels =
    value
      .match(/[\d.]+/gu)
      ?.slice(0, 3)
      .map(Number) ?? [];
  check(channels.length === 3, `parse RGB ${value}`);
  return channels;
}

function luminance(channels) {
  const linear = channels.map((channel) => {
    const value = channel / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrast(foreground, background) {
  const first = luminance(parseRgb(foreground));
  const second = luminance(parseRgb(background));
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(Boolean(token), "session-bound CSRF token exists");
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function login(context) {
  check(
    (await context.request.get(`${origin}/api/v1/auth/csrf`)).status() === 200,
    "CSRF bootstrap",
  );
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: fixture,
  });
  check(response.status() === 200, "real ordinary login succeeds");
  const me = await context.request.get(`${origin}/api/v1/auth/me`);
  check(me.status() === 200, "ordinary actor readable");
  const actor = await me.json();
  check(actor.email === fixture.email, "exact ordinary fixture actor");
  check(!actor.is_owner_admin, "actor is not Owner Admin");
  check(!actor.is_catalogue_reviewer, "actor is not Reviewer");
  result.role = {
    email: actor.email,
    status: actor.status,
    closedAlphaParticipant: actor.closed_alpha_participant,
    isOwnerAdmin: actor.is_owner_admin,
    isCatalogueReviewer: actor.is_catalogue_reviewer,
    isCommunityModerator: actor.is_community_moderator,
  };
}

async function settle(page) {
  await page.waitForLoadState("domcontentloaded");
  await page
    .locator("h1")
    .first()
    .waitFor({ state: "visible", timeout: 30_000 });
  await page.waitForTimeout(500);
}

async function capture(page, filename) {
  const path = join(screenshotsDirectory, filename);
  await page.screenshot({ path, fullPage: false });
  const sha256 = createHash("sha256")
    .update(await readFile(path))
    .digest("hex");
  result.screenshots.push({ filename, sha256, url: page.url() });
}

async function measureCta(page, locator, surface) {
  await locator.waitFor({ state: "visible" });
  const measurement = await locator.evaluate((node) => {
    const style = getComputedStyle(node);
    const rect = node.getBoundingClientRect();
    return {
      text: node.textContent?.trim() ?? "",
      foreground: style.color,
      background: style.backgroundColor,
      width: Number(rect.width.toFixed(2)),
      height: Number(rect.height.toFixed(2)),
      dataTheme: document.documentElement.dataset["theme"] ?? null,
      storedTheme: localStorage.getItem("oma-verstas.theme"),
    };
  });
  const ratio = Number(
    contrast(measurement.foreground, measurement.background).toFixed(4),
  );
  result.cta.push({ surface, ...measurement, contrast: ratio });
  check(
    measurement.text === "Add an item",
    `${surface}: exact Add an item label`,
  );
  check(measurement.dataTheme === "dark", `${surface}: settled Dark theme`);
  if (ratio < 4.5) {
    result.findings.push({
      id: "R8B41-UX-001",
      surface,
      expected: "Add an item text contrast >= 4.5:1",
      actual: ratio,
    });
  }
  if (expectCtaPass) {
    check(ratio >= 4.5, `${surface}: text contrast is at least 4.5:1`);
  }
}

async function assertAxe(page, surface) {
  const axe = await new AxeBuilder({ page }).analyze();
  const serious = axe.violations
    .filter((violation) =>
      ["serious", "critical"].includes(violation.impact ?? ""),
    )
    .map(({ id, impact, nodes }) => ({
      id,
      impact,
      targets: nodes.map((node) => node.target),
    }));
  result.axe.push({ surface, serious });
  if (serious.length) {
    result.findings.push({
      id: "R8B41-AXE-001",
      surface,
      expected: "no serious/critical axe violations",
      actual: serious,
    });
  }
  if (expectCtaPass) {
    check(
      serious.length === 0,
      `${surface}: no serious/critical axe violations`,
    );
  }
}

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    serviceWorkers: "block",
  });
  await login(context);
  const page = await context.newPage();
  await page.goto(`${origin}/en/home`);
  await page.evaluate(() => localStorage.setItem("oma-verstas.theme", "dark"));
  await page.reload();
  await settle(page);

  const homeCta = page.getByRole("link", { name: "Add an item", exact: true });
  await measureCta(page, homeCta, "empty Home");
  await assertAxe(page, "empty Home");
  await homeCta.scrollIntoViewIfNeeded();
  await capture(page, "01-empty-home-add-item-dark-390.png");
  await homeCta.click();
  await page.waitForURL(
    (url) =>
      url.pathname === "/en/collections" &&
      url.searchParams.get("quickAdd") === "1",
  );
  const initialDialog = page.getByRole("dialog", { name: "Add an item" });
  await initialDialog.waitFor({ state: "visible" });
  await page.keyboard.press("Escape");
  await initialDialog.waitFor({ state: "detached" });

  const collectionsCta = page.locator(".ui-empty-state button.primary", {
    hasText: "Add an item",
  });
  await measureCta(page, collectionsCta, "empty Collections");
  await assertAxe(page, "empty Collections");
  await collectionsCta.scrollIntoViewIfNeeded();
  await capture(page, "02-empty-collections-add-item-dark-390.png");

  let createAttempt = 0;
  await page.route("**/api/v1/collections/*/items", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    createAttempt += 1;
    const requestBody = route.request().postDataJSON();
    if (createAttempt === 1) {
      result.quickAdd.requests.push({
        attempt: 1,
        mode: "controlled failure",
        requestBody,
        status: 503,
      });
      return route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ detail: "controlled R8B4.1 transient failure" }),
      });
    }
    const response = await route.fetch();
    result.quickAdd.requests.push({
      attempt: createAttempt,
      mode: "real API",
      requestBody,
      status: response.status(),
    });
    return route.fulfill({ response });
  });

  await collectionsCta.click();
  const dialog = page.getByRole("dialog", { name: "Add an item" });
  const itemName = dialog.getByLabel("Item name");
  await itemName.fill(uniqueName);
  await dialog.getByRole("button", { name: "Save and add details" }).click();
  await dialog.getByRole("alert").waitFor({ state: "visible" });
  check(
    (await itemName.inputValue()) === uniqueName,
    "Quick Add draft survives failure",
  );
  await dialog.getByRole("button", { name: "Save and add details" }).click();
  await page.waitForURL(/\/en\/items\/[0-9a-f-]{36}(?:\?.*)?$/u);
  result.quickAdd.createdItemId = new URL(page.url()).pathname
    .split("/")
    .at(-1);
  await page
    .getByRole("heading", { name: uniqueName, exact: true })
    .waitFor({ state: "visible" });

  const exactSearch = await context.request.get(
    `${origin}/api/v1/search/items?q=${encodeURIComponent(uniqueName)}&page=1&page_size=50`,
  );
  check(exactSearch.status() === 200, "exact post-create search succeeds");
  const searchBody = await exactSearch.json();
  const exactRows = searchBody.items.filter((item) => item.name === uniqueName);
  result.quickAdd.exactRows = exactRows.map((item) => item.id);
  check(exactRows.length === 1, "Quick Add creates exactly one physical item");
  check(
    exactRows[0].id === result.quickAdd.createdItemId,
    "Quick Add opens exact created item",
  );
  result.quickAdd.sessionValidAfterRetry =
    (await context.request.get(`${origin}/api/v1/auth/me`)).status() === 200;
  check(
    result.quickAdd.sessionValidAfterRetry,
    "session remains valid after Quick Add retry",
  );
  check(createAttempt === 2, "Quick Add made exactly two attempts");
  await capture(page, "03-quick-add-retry-result-dark-390.png");

  const privateName = uniqueName;
  const logout = await context.request.post(
    `${origin}/api/v1/auth/logout-all`,
    {
      headers: await unsafeHeaders(context),
      data: {},
    },
  );
  check(
    logout.status() === 200,
    "current synthetic session is revoked through real API",
  );
  const expiredRead = await page.evaluate(async (itemId) => {
    const response = await fetch(`/api/v1/items/${itemId}`, {
      credentials: "include",
    });
    return { status: response.status, body: await response.text() };
  }, result.quickAdd.createdItemId);
  result.sessionExpiry.itemReadStatus = expiredRead.status;
  check(
    expiredRead.status === 401,
    "post-revocation item read returns actual 401",
  );
  await page.reload();
  await page.waitForURL(/\/en\/(?:login)?$/u);
  await page
    .getByRole("heading", { name: "Return to your collection" })
    .waitFor({ state: "visible" });
  result.sessionExpiry.finalUrl = page.url();
  result.sessionExpiry.privateShellCount = await page
    .locator(".app-shell")
    .count();
  result.sessionExpiry.privateNameCount = await page
    .getByText(privateName, { exact: true })
    .count();
  check(
    result.sessionExpiry.privateShellCount === 0,
    "private shell is removed after expiry",
  );
  check(
    result.sessionExpiry.privateNameCount === 0,
    "private item content is absent after expiry",
  );
  await capture(page, "04-session-expired-private-shell-removed-390.png");

  result.status = result.findings.length ? "NEEDS_FIX" : "PASS";
  await context.close();
} finally {
  await browser.close();
  await writeFile(
    join(resultsDirectory, "priority-live.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
}

console.log(JSON.stringify(result, null, 2));
