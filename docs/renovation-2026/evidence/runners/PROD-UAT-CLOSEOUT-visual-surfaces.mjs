import { chromium } from "../../../../frontend/node_modules/playwright/index.mjs";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { resolve, join } from "node:path";

const repository = process.cwd();
const origin = process.env.VISUAL_ORIGIN ?? "http://127.0.0.1:14300";
if (!/^http:\/\/127\.0\.0\.1:14300$/.test(origin))
  throw new Error("Local automation origin required");
const output = resolve(
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110",
  process.env.VISUAL_OUTPUT ?? "visual",
);
await mkdir(join(output, "screenshots"), { recursive: true });
const ledger = {
  startedAt: new Date().toISOString(),
  origin,
  routes: [],
  surfaces: [],
  errors: [],
  screenshots: [],
};
function fixtureValue(source, key) {
  const match = source.match(new RegExp(`^${key} = "([^"]+)"`, "m"));
  if (!match) throw new Error(`Missing synthetic fixture constant ${key}`);
  return match[1];
}
const r2 = await readFile("backend/scripts/r2b2c_owner_fixture.py", "utf8");
const r5 = await readFile(
  "backend/scripts/r5b_unified_saved_fixture.py",
  "utf8",
);
const r5d = await readFile(
  "backend/scripts/r5d_followers_messaging_fixture.py",
  "utf8",
);
const browser = await chromium.launch({ headless: true });
const contexts = {};
async function context(role) {
  if (contexts[role]) return contexts[role];
  const current = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    reducedMotion: "reduce",
    serviceWorkers: "block",
  });
  contexts[role] = current;
  if (role !== "guest") {
    const source = role === "member" ? r5 : role === "social" ? r5d : r2;
    const key =
      role === "reviewer"
        ? "REVIEWER_EMAIL"
        : role === "member"
          ? "TARGET_EMAIL"
          : "OWNER_EMAIL";
    await current.request.get(`${origin}/api/v1/auth/csrf`);
    const xsrf = (await current.cookies(origin)).find(
      (cookie) => cookie.name === "XSRF-TOKEN",
    )?.value;
    const response = await current.request.post(`${origin}/api/v1/auth/login`, {
      headers: { Origin: origin, "X-XSRF-TOKEN": xsrf ?? "" },
      data: {
        email: fixtureValue(source, key),
        password: fixtureValue(source, "PASSWORD"),
      },
    });
    if (response.status() !== 200)
      throw new Error(`Synthetic ${role} login ${response.status()}`);
  }
  return current;
}
const slug = (value) => value.replace(/[^a-zA-Z0-9_-]+/g, "-").slice(0, 90);
let screenshotNumber = 0;
async function capture(page, name, scope = null) {
  if (scope) await scope.scrollIntoViewIfNeeded();
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  const filename = `${String(++screenshotNumber).padStart(3, "0")}-${slug(name)}.png`;
  const path = join(output, "screenshots", filename);
  await page.screenshot({ path, fullPage: false });
  const sha256 = createHash("sha256")
    .update(await readFile(path))
    .digest("hex");
  const geometry = await page.evaluate(() => ({
    viewport: { width: innerWidth, height: innerHeight },
    pageWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  const bounds = scope ? await scope.boundingBox() : null;
  ledger.screenshots.push({
    filename,
    sha256,
    url: page.url().replace(origin, ""),
    ...geometry,
    bounds,
    visualInspection: "PENDING_ORIGINAL_IMAGE_REVIEW",
  });
  return filename;
}
async function settle(page) {
  await page.locator("#main-content").waitFor({ state: "visible" });
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  await page
    .waitForLoadState("networkidle", { timeout: 15000 })
    .catch(() => undefined);
  await page
    .locator("h1")
    .first()
    .waitFor({ state: "visible", timeout: 15000 })
    .catch(() => undefined);
  await page
    .waitForFunction(
      () =>
        ![
          ...document.querySelectorAll(
            '#main-content [role="status"], #main-content .empty, #main-content .loading',
          ),
        ].some((node) => /^(Loading|Загрузка)/.test(node.textContent.trim())),
      null,
      { timeout: 15000 },
    )
    .catch(() => undefined);
}
async function inspectControls(page, routeKey) {
  const seen = new Set();
  const openedDetails = [];
  for (let round = 0; round < 3; round++) {
    const summaries = page.locator("#main-content details > summary");
    for (let index = 0; index < (await summaries.count()); index++) {
      const summary = summaries.nth(index);
      if (!(await summary.isVisible())) continue;
      const label = (await summary.innerText()).trim();
      const key = `details:${label}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const details = summary.locator("..");
      const originallyOpen = (await details.getAttribute("open")) !== null;
      if (!originallyOpen) {
        await summary.click();
        openedDetails.push(summary);
      }
      const screenshot = await capture(
        page,
        `${routeKey}-details-${label}`,
        summary,
      );
      ledger.surfaces.push({
        routeKey,
        type: "details",
        label,
        screenshot,
        opened: true,
      });
    }
    const disclosures = page.locator(
      "#main-content app-info-disclosure button",
    );
    for (let index = 0; index < (await disclosures.count()); index++) {
      const trigger = disclosures.nth(index);
      if (!(await trigger.isVisible())) continue;
      const label = await trigger.getAttribute("aria-label");
      const key = `info:${label}`;
      if (seen.has(key)) continue;
      seen.add(key);
      await trigger.click();
      const panel = trigger.locator("..").locator(".info-popover");
      await panel.waitFor({ state: "visible" });
      const screenshot = await capture(page, `${routeKey}-info-${label}`);
      const bounds = await panel.boundingBox();
      await page.keyboard.press("Escape");
      ledger.surfaces.push({
        routeKey,
        type: "info",
        label,
        screenshot,
        opened: true,
        bounds,
        escapeClosed: (await panel.count()) === 0,
        focusReturned: await trigger.evaluate(
          (node) => document.activeElement === node,
        ),
      });
    }
    const buttons = page.locator('#main-content button[aria-expanded="false"]');
    const triggers = [];
    for (let index = 0; index < (await buttons.count()); index++) {
      const button = buttons.nth(index);
      if (!(await button.isVisible()) || !(await button.isEnabled())) continue;
      if (
        await button
          .locator("..")
          .evaluate((node) => node.tagName === "APP-INFO-DISCLOSURE")
      )
        continue;
      const label = (await button.innerText()).trim();
      if (!label || seen.has(`expanded:${label}`)) continue;
      triggers.push(label);
    }
    for (const label of triggers) {
      const button = page
        .locator("#main-content button")
        .filter({ hasText: label })
        .first();
      if (!(await button.isVisible().catch(() => false))) continue;
      seen.add(`expanded:${label}`);
      await button.click();
      await settle(page);
      const screenshot = await capture(
        page,
        `${routeKey}-panel-${label}`,
        button,
      );
      ledger.surfaces.push({
        routeKey,
        type: "expanded-panel",
        label,
        screenshot,
        opened: true,
      });
      if ((await button.getAttribute("aria-expanded")) === "true")
        await button.click();
    }
  }
  const selects = page.locator("#main-content select");
  for (let index = 0; index < (await selects.count()); index++) {
    const control = selects.nth(index);
    if (!(await control.isVisible())) continue;
    await control.focus();
    await page.keyboard.press("Space");
    const screenshot = await capture(
      page,
      `${routeKey}-select-${index + 1}`,
      control,
    );
    const options = await control.locator("option").allTextContents();
    await page.keyboard.press("Escape");
    ledger.surfaces.push({
      routeKey,
      type: "native-select",
      label:
        (await control.getAttribute("name")) ??
        (await control.getAttribute("id")),
      screenshot,
      opened: true,
      options,
    });
  }
  for (const summary of openedDetails.reverse())
    if (await summary.isVisible()) await summary.click();
}
const item = "75b00000-0000-4000-8000-000000000003";
const catalogue = "72d2c000-0000-4000-8000-000000000001";
const maker = "72b2c000-0000-4000-8000-000000000003";
const series = "72b2c000-0000-4000-8000-000000000004";
const post = "75b00000-0000-4000-8000-000000000005";
const missing = "00000000-0000-4000-8000-000000000404";
const routes = [
  ["guest", "/"],
  ["guest", "/login"],
  ["guest", "/register"],
  ["guest", "/verify-email"],
  ["guest", "/forgot-password"],
  ["guest", "/reset-password"],
  ...[
    "terms",
    "privacy-policy",
    "community-guidelines",
    "contacts",
    "support-project",
    "apps",
  ].map((path) => ["guest", `/${path}`]),
  ["member", "/account"],
  ["member", "/profile"],
  ["member", "/privacy"],
  ["social", "/community"],
  ["member", `/community/posts/${post}`],
  ["social", "/feed"],
  ["social", "/following"],
  ["social", "/followers"],
  ["member", "/collectors"],
  ["social", "/saved"],
  ["social", "/messages"],
  ["social", `/messages/${missing}`],
  ["member", "/notifications/preferences"],
  ["member", "/notifications"],
  ["owner", "/moderation"],
  ["owner", "/admin"],
  ["guest", "/s/not-a-valid-token"],
  ["guest", "/u/r5b-target/collections/r5b-public-collection"],
  ["guest", `/u/r5b-target/items/${item}`],
  ["guest", "/u/r5b-target"],
  ["member", "/home"],
  ["member", "/getting-started"],
  ["guest", "/collections/local"],
  ["member", "/collections"],
  ["member", "/wishlist"],
  ["member", "/transfers"],
  ["member", "/analytics"],
  ["guest", "/catalogue"],
  ["guest", `/catalogue/items/${catalogue}`],
  ["guest", `/catalogue/manufacturers/${maker}`],
  ["guest", `/catalogue/series/${series}`],
  ["owner", `/catalogue/manage/items/${catalogue}`],
  ["owner", "/catalogue/manage"],
  ["owner", `/catalogue/logos?kind=manufacturer&target=${maker}`],
  ["owner", "/catalogue/contributions"],
  ["owner", `/catalogue/media?catalogueItemId=${catalogue}`],
  ["owner", "/catalogue/media-review"],
  ["owner", "/catalogue/duplicates"],
  ["member", `/items/${item}`],
  ["guest", "/no-such-uat-route"],
];
try {
  for (let index = 0; index < routes.length; index++) {
    const [role, path] = routes[index];
    if (
      process.env.VISUAL_FILTER &&
      !path.match(new RegExp(process.env.VISUAL_FILTER))
    )
      continue;
    const page = await (await context(role)).newPage();
    page.on("pageerror", (error) =>
      ledger.errors.push({
        path,
        role,
        type: "pageerror",
        message: error.message,
      }),
    );
    const key = `${String(index + 1).padStart(2, "0")}-${role}-${slug(path)}`;
    try {
      await page.goto(`${origin}/en${path}`);
      await settle(page);
      const screenshot = await capture(page, key);
      const heading = await page
        .locator("h1")
        .first()
        .innerText()
        .catch(() => "");
      ledger.routes.push({
        sourceRouteIndex: index + 1,
        role,
        path,
        finalPath: page.url().replace(origin, ""),
        heading,
        screenshot,
        status: "OPENED_CAPTURED_PENDING_VISUAL_REVIEW",
      });
      if (process.env.VISUAL_NO_CONTROLS === "1") {
        await page.close();
        await writeFile(
          join(output, "ledger.json"),
          JSON.stringify(ledger, null, 2),
        );
        continue;
      }
      await inspectControls(page, key);
      const tabs = page.locator(
        '#main-content [role="tab"], #main-content nav.tabs > button, #main-content nav.workspace-views > button',
      );
      const tabLabels = await tabs.allTextContents();
      for (const tabLabel of tabLabels) {
        const label = tabLabel.trim();
        const tab = tabs.filter({ hasText: label }).first();
        if (!(await tab.isVisible())) continue;
        await tab.click();
        await settle(page);
        const tabScreenshot = await capture(page, `${key}-tab-${label}`);
        ledger.surfaces.push({
          routeKey: key,
          type: "tab",
          label,
          screenshot: tabScreenshot,
          opened: true,
        });
        await inspectControls(page, `${key}-tab-${slug(label)}`);
      }
    } catch (error) {
      ledger.errors.push({
        path,
        role,
        type: "inspection",
        message: error.message,
      });
    }
    await page.close();
    await writeFile(
      join(output, "ledger.json"),
      JSON.stringify(ledger, null, 2),
    );
    console.log(
      `${index + 1}/${routes.length} ${role} ${path}: ${ledger.screenshots.length} captures`,
    );
  }
  ledger.finishedAt = new Date().toISOString();
} finally {
  await browser.close();
  await writeFile(join(output, "ledger.json"), JSON.stringify(ledger, null, 2));
}
