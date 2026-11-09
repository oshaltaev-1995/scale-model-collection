import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B3_APP_ROOT;
const evidenceRoot = process.env.R8B3_EVIDENCE_ROOT;
const origin = process.env.R8B3_ORIGIN ?? "http://127.0.0.1:14362";
if (!appRoot || !evidenceRoot)
  throw new Error("R8B3_APP_ROOT and R8B3_EVIDENCE_ROOT are required");

const playwright = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const { AxeBuilder } = await import(
  pathToFileURL(
    join(appRoot, "frontend/node_modules/@axe-core/playwright/dist/index.mjs"),
  ).href
);

function requiredSecret(name) {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is required`);
  return value;
}

const participant = {
  email: "r5b-target@example.com",
  password: requiredSecret("R8B3_R5B_PASSWORD"),
};
const manufacturerId = "72b2c000-0000-4000-8000-000000000003";
const seriesId = "72b2c000-0000-4000-8000-000000000004";
const screenshots = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshots, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const result = {
  runner: "R8B3-cross-browser-accessibility.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  status: "RUNNING",
  engines: [],
  checks: [],
  axe: [],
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
  check(Boolean(token), "participant login has CSRF token");
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function login(context) {
  const csrf = await context.request.get(`${origin}/api/v1/auth/csrf`);
  check(csrf.status() === 200, "participant login CSRF initialized");
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: participant,
  });
  check(response.status() === 200, "participant login accepted");
}

async function settled(page) {
  await page
    .locator("h1")
    .first()
    .waitFor({ state: "visible", timeout: 30_000 });
}

async function noOverflow(page, label) {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  check(
    dimensions.scrollWidth <= dimensions.clientWidth + 1,
    `${label}: no horizontal overflow`,
  );
}

async function capture(page, filename) {
  const path = join(screenshots, filename);
  await page.screenshot({ path, fullPage: false });
  result.screenshots.push({
    filename,
    sha256: createHash("sha256")
      .update(await readFile(path))
      .digest("hex"),
  });
}

async function axe(page, engine, surface) {
  const scan = await new AxeBuilder({ page }).analyze();
  const blocking = scan.violations.filter((entry) =>
    ["critical", "serious"].includes(entry.impact),
  );
  result.axe.push({
    engine,
    surface,
    violations: scan.violations.map((entry) => ({
      id: entry.id,
      impact: entry.impact,
      nodes: entry.nodes.length,
      help: entry.help,
    })),
    blocking: blocking.length,
  });
  check(
    blocking.length === 0,
    `${engine} ${surface}: no critical/serious axe violations`,
  );
}

const configurations = [
  {
    name: "Chromium",
    type: playwright.chromium,
    viewport: { width: 1440, height: 900 },
  },
  {
    name: "Firefox",
    type: playwright.firefox,
    viewport: { width: 768, height: 900 },
  },
  {
    name: "WebKit",
    type: playwright.webkit,
    viewport: { width: 390, height: 844 },
  },
];

try {
  for (const configuration of configurations) {
    const browser = await configuration.type.launch({ headless: true });
    result.engines.push({
      name: configuration.name,
      version: browser.version(),
      viewport: configuration.viewport,
    });
    try {
      const guest = await browser.newContext({
        viewport: configuration.viewport,
        locale: "en-US",
      });
      const publicPage = await guest.newPage();
      await publicPage.goto(
        `${origin}/en/catalogue/manufacturers/${manufacturerId}`,
      );
      await settled(publicPage);
      check(
        /Nordic Heritage/u.test(await publicPage.locator("h1").innerText()),
        `${configuration.name}: manufacturer renders`,
      );
      await publicPage
        .locator(`a[href*="/catalogue/series/${seriesId}"]`)
        .first()
        .click();
      await publicPage.waitForURL((url) =>
        url.pathname.endsWith(`/catalogue/series/${seriesId}`),
      );
      await settled(publicPage);
      check(
        /R2B2C Browser Fixture Series/u.test(
          await publicPage.locator("h1").innerText(),
        ),
        `${configuration.name}: Series link renders exact target`,
      );
      await publicPage.goBack();
      await settled(publicPage);
      check(
        /Nordic Heritage/u.test(await publicPage.locator("h1").innerText()),
        `${configuration.name}: browser Back restores manufacturer`,
      );
      await noOverflow(publicPage, `${configuration.name} manufacturer`);
      await axe(publicPage, configuration.name, "public manufacturer");

      await publicPage.goto(`${origin}/en/support-project`);
      await settled(publicPage);
      await noOverflow(publicPage, `${configuration.name} Support`);
      await axe(publicPage, configuration.name, "Support");
      await capture(
        publicPage,
        `11-support-${configuration.name.toLowerCase()}-${configuration.viewport.width}.png`,
      );
      if (configuration.name === "Chromium") {
        await publicPage.getByRole("link", { name: "RU", exact: true }).click();
        await publicPage.waitForURL(
          (url) => url.pathname === "/ru/support-project",
        );
        check(
          /Поддерж/u.test(await publicPage.locator("h1").innerText()),
          "Chromium: language switch preserves Support route",
        );
        await publicPage.getByRole("link", { name: "EN", exact: true }).click();
        await publicPage.waitForURL(
          (url) => url.pathname === "/en/support-project",
        );
        check(
          /Support/u.test(await publicPage.locator("h1").innerText()),
          "Chromium: language switch returns to the same Support route",
        );
      }
      await guest.close();

      const accountContext = await browser.newContext({
        viewport: configuration.viewport,
        locale: "en-US",
      });
      await login(accountContext);
      const accountPage = await accountContext.newPage();
      await accountPage.goto(`${origin}/en/account`);
      await settled(accountPage);
      const opener = accountPage.getByRole("button", { name: /Log out all/u });
      await opener.focus();
      await accountPage.keyboard.press("Enter");
      const dialog = accountPage.getByRole("dialog");
      await dialog.waitFor({ state: "visible" });
      check(
        await dialog
          .getByRole("button")
          .first()
          .evaluate((node) => node === document.activeElement),
        `${configuration.name}: dialog receives focus`,
      );
      await accountPage.keyboard.press("Escape");
      await dialog.waitFor({ state: "detached" });
      await accountPage.waitForFunction(() =>
        document.activeElement?.textContent?.includes("Log out all devices"),
      );
      check(
        await opener.evaluate((node) => node === document.activeElement),
        `${configuration.name}: dialog restores focus`,
      );
      await noOverflow(accountPage, `${configuration.name} Account`);
      await axe(accountPage, configuration.name, "Account");
      await accountContext.close();
    } finally {
      await browser.close();
    }
  }
  result.status = "PASS";
} catch (error) {
  result.status = "FAIL";
  result.error =
    error instanceof Error
      ? `${error.message}\n${error.stack ?? ""}`
      : String(error);
  throw error;
} finally {
  await writeFile(
    join(resultsDirectory, "cross-browser-accessibility.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
}
