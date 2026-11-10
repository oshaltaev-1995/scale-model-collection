import { chromium } from "../../../../frontend/node_modules/playwright/index.mjs";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { resolve, join } from "node:path";
const origin = "http://127.0.0.1:14300";
const base = resolve("artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110");
const output = join(base, "visual-supplement");
await mkdir(join(output, "screenshots"), { recursive: true });
const result = { screenshots: [], checks: [], errors: [] };
const browser = await chromium.launch();
const fixture = await readFile(
  "backend/scripts/r2b2c_owner_fixture.py",
  "utf8",
);
const savedFixture = await readFile(
  "backend/scripts/r5b_unified_saved_fixture.py",
  "utf8",
);
const socialFixture = await readFile(
  "backend/scripts/r5d_followers_messaging_fixture.py",
  "utf8",
);
const value = (source, key) =>
  source.match(new RegExp(`^${key} = "([^"]+)"`, "m"))?.[1];
async function actor(role) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
    serviceWorkers: "block",
  });
  if (role !== "guest") {
    const source =
      role === "member"
        ? savedFixture
        : role === "social"
          ? socialFixture
          : fixture;
    await context.request.get(`${origin}/api/v1/auth/csrf`);
    const csrf = (await context.cookies(origin)).find(
      (row) => row.name === "XSRF-TOKEN",
    )?.value;
    const response = await context.request.post(`${origin}/api/v1/auth/login`, {
      headers: { Origin: origin, "X-XSRF-TOKEN": csrf ?? "" },
      data: {
        email: value(
          source,
          role === "member" ? "TARGET_EMAIL" : "OWNER_EMAIL",
        ),
        password: value(source, "PASSWORD"),
      },
    });
    if (response.status() !== 200)
      throw new Error(`${role} fixture login failed ${response.status()}`);
  }
  return context.newPage();
}
const pages = {
  owner: await actor("owner"),
  member: await actor("member"),
  social: await actor("social"),
  guest: await actor("guest"),
};
async function settle(page) {
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  await page
    .waitForLoadState("networkidle", { timeout: 15000 })
    .catch(() => {});
  await page
    .waitForFunction(
      () =>
        ![
          ...document.querySelectorAll(
            '#main-content p,#main-content [role="status"]',
          ),
        ].some((node) => /^(Loading|Загрузка)/.test(node.textContent.trim())),
      null,
      { timeout: 15000 },
    )
    .catch(() => {});
}
let serial = 0;
async function capture(page, name, scope) {
  if (scope) await scope.scrollIntoViewIfNeeded();
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  const filename = `${String(++serial).padStart(3, "0")}-${name}.png`;
  await page.screenshot({
    path: join(output, "screenshots", filename),
    fullPage: false,
  });
  const geometry = await page.evaluate(() => ({
    width: innerWidth,
    height: innerHeight,
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
    headingTop: document.querySelector("h1")?.getBoundingClientRect().top,
  }));
  result.screenshots.push({
    filename,
    sha256: createHash("sha256")
      .update(await readFile(join(output, "screenshots", filename)))
      .digest("hex"),
    path: page.url().replace(origin, ""),
    ...geometry,
    bounds: scope ? await scope.boundingBox() : null,
    visualInspection: "PENDING_ORIGINAL_REVIEW",
  });
  if (geometry.scroll > geometry.client + 1)
    result.errors.push({ name, problem: "horizontal_overflow", ...geometry });
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
}
async function visit(page, path, width = 1440, locale = "en", theme = "light") {
  await page.setViewportSize({ width, height: width < 700 ? 844 : 900 });
  await page.goto(`${origin}/${locale}${path}`);
  await settle(page);
  let choice = page
    .locator(`app-theme-selector [data-theme-choice="${theme}"]:visible`)
    .first();
  if (!(await choice.count())) {
    const menu = page
      .locator("#mobile-menu-button,#public-menu-button")
      .filter({ visible: true })
      .first();
    await menu.click();
    choice = page
      .locator(`app-theme-selector [data-theme-choice="${theme}"]:visible`)
      .first();
    await choice.click();
    await page.keyboard.press("Escape");
  } else await choice.click();
  await settle(page);
}
async function attempt(name, task) {
  try {
    await task();
    result.checks.push({ name, status: "CAPTURED" });
  } catch (error) {
    result.errors.push({ name, problem: error.message });
  }
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
}
try {
  for (const [locale, width, theme] of [
    ["en", 1440, "light"],
    ["ru", 390, "dark"],
    ["en", 320, "light"],
  ]) {
    const tag = `${locale}-${theme}-${width}`;
    await attempt(`collections-${tag}`, async () => {
      const page = pages.member;
      await visit(page, "/collections", width, locale, theme);
      await capture(page, `collections-${tag}`);
      await page.locator(".scope-summary button").click();
      await settle(page);
      await capture(
        page,
        `collection-scope-${tag}`,
        page.locator("#collection-scope-chooser"),
      );
      await page
        .locator("#collection-scope-chooser button")
        .filter({ hasText: locale === "ru" ? "Отмена" : "Cancel" })
        .click();
      await page
        .getByRole("button", {
          name: locale === "ru" ? "Настройки" : "Settings",
          exact: true,
        })
        .click();
      await capture(
        page,
        `collection-settings-${tag}`,
        page.locator("#collection-settings-panel"),
      );
      const advanced = page.locator(".advanced-settings summary");
      await advanced.click();
      await capture(page, `collection-advanced-${tag}`, advanced);
      await visit(page, "/collections", width, locale, theme);
      const actions = page.locator(".item-card .row-actions summary").first();
      await actions.scrollIntoViewIfNeeded();
      await actions.click();
      const panel = page.locator(".item-card .row-actions[open] > div");
      await capture(page, `collection-row-menu-${tag}`, panel);
    });
    await attempt(`review-${tag}`, async () => {
      const page = pages.owner;
      await visit(page, "/catalogue/media-review", width, locale, theme);
      await capture(page, `review-models-${tag}`);
      if (width < 600) {
        await page.locator(".advanced-filter-toggle").click();
        await capture(
          page,
          `review-filters-${tag}`,
          page.locator(".advanced-filter-fields"),
        );
      }
      for (const view of ["images", "attention", "history", "r7"]) {
        await page.goto(
          `${origin}/${locale}/catalogue/media-review?view=${view}`,
        );
        await settle(page);
        await capture(page, `review-${view}-${tag}`);
      }
    });
    for (const role of ["guest", "owner"])
      await attempt(`drawer-${role}-${tag}`, async () => {
        const page = pages[role];
        await visit(
          page,
          role === "guest" ? "/login" : "/home",
          Math.min(width, 390),
          locale,
          theme,
        );
        await page
          .locator(
            role === "guest" ? "#public-menu-button" : "#mobile-menu-button",
          )
          .click();
        await capture(
          page,
          `drawer-${role}-${tag}`,
          page.locator(
            role === "guest" ? "#public-navigation" : "#mobile-navigation",
          ),
        );
        await page.keyboard.press("Escape");
      });
  }
  await attempt("short-sidebar-keyboard", async () => {
    const page = pages.owner;
    await visit(page, "/home", 1440);
    await page.setViewportSize({ width: 1440, height: 480 });
    await page
      .locator(".app-sidebar")
      .evaluate((node) => (node.scrollTop = node.scrollHeight));
    const account = page.locator(".app-sidebar .account-summary");
    await account.focus();
    await capture(page, "short-sidebar-account-theme-1440x480", account);
    result.checks.push({
      name: "short_sidebar_account_reachable",
      visible: await account.isVisible(),
      focused: await account.evaluate(
        (node) => document.activeElement === node,
      ),
    });
  });
  await attempt("account-confirm-dialog", async () => {
    const page = pages.member;
    await visit(page, "/account", 390, "ru", "dark");
    const trigger = page.getByRole("button", {
      name: /Выйти на всех устройствах/,
    });
    await trigger.click();
    await capture(
      page,
      "account-confirm-ru-dark-390",
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
  });
  await attempt("wishlist-new-dialog", async () => {
    const page = pages.member;
    await visit(page, "/wishlist", 390, "ru", "dark");
    await page
      .getByRole("button", { name: "Добавить желаемую модель", exact: true })
      .click();
    await capture(page, "wishlist-add-ru-dark-390", page.getByRole("dialog"));
    await page.keyboard.press("Escape");
  });
  await attempt("post-delete-confirm-dialog", async () => {
    const page = pages.member;
    await visit(
      page,
      "/community/posts/75b00000-0000-4000-8000-000000000005",
      390,
      "en",
      "light",
    );
    await page
      .getByRole("button", { name: "Delete post", exact: true })
      .click();
    await capture(
      page,
      "post-delete-confirm-en-light-390",
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
  });
  await attempt("post-report-dialog", async () => {
    const page = pages.social;
    await visit(
      page,
      "/community/posts/75b00000-0000-4000-8000-000000000005",
      390,
      "en",
      "light",
    );
    await page.getByRole("button", { name: "Report", exact: true }).click();
    await capture(page, "post-report-en-light-390", page.getByRole("dialog"));
    await page.keyboard.press("Escape");
  });
  for (const role of ["guest", "member"])
    await attempt(`footer-${role}`, async () => {
      const page = pages[role];
      await visit(
        page,
        role === "guest" ? "/login" : "/home",
        320,
        "ru",
        "dark",
      );
      await capture(
        page,
        `footer-${role}-ru-dark-320`,
        page.locator("footer").last(),
      );
    });
} finally {
  await browser.close();
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
  console.log(
    JSON.stringify({
      screenshots: result.screenshots.length,
      checks: result.checks.length,
      errors: result.errors,
    }),
  );
}
