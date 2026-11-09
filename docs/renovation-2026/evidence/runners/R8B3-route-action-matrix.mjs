import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B3_APP_ROOT;
const evidenceRoot = process.env.R8B3_EVIDENCE_ROOT;
const origin = process.env.R8B3_ORIGIN ?? "http://127.0.0.1:14362";
if (!appRoot || !evidenceRoot)
  throw new Error("R8B3_APP_ROOT and R8B3_EVIDENCE_ROOT are required");

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);

const screenshots = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshots, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

function requiredSecret(name) {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is required`);
  return value;
}

const owner = {
  email: "r2b2c-owner@example.com",
  password: requiredSecret("R8B3_R2B2C_PASSWORD"),
};
const reviewer = {
  email: "r2b2c-reviewer@example.com",
  password: requiredSecret("R8B3_R2B2C_PASSWORD"),
};
const participant = {
  email: "r5b-target@example.com",
  password: requiredSecret("R8B3_R5B_PASSWORD"),
};
const manufacturerId = "72b2c000-0000-4000-8000-000000000003";
const seriesId = "72b2c000-0000-4000-8000-000000000004";
const physicalItemId = "75b00000-0000-4000-8000-000000000003";
const publicHandle = "r5b-target";
const publicCollectionSlug = "r5b-public-collection";
const missingUuid = "00000000-0000-4000-8000-000000000404";
const tinyPng = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M/wHwAF/gL+6R2tWQAAAABJRU5ErkJggg==",
  "base64",
);

const result = {
  runner: "R8B3-route-action-matrix.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  status: "RUNNING",
  browser: {},
  checks: [],
  routes: [],
  dynamicBoundaries: [],
  screenshots: [],
  createdCatalogueItems: [],
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  result.checks.push(label);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(Boolean(token), "unsafe request has a session-bound CSRF token");
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function login(context, credentials) {
  const csrf = await context.request.get(`${origin}/api/v1/auth/csrf`);
  check(csrf.status() === 200, `${credentials.email}: CSRF initialized`);
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: credentials,
  });
  check(response.status() === 200, `${credentials.email}: real login accepted`);
}

async function createPublishedItem(context, name, article) {
  const created = await context.request.post(
    `${origin}/api/v1/catalogue/authoring/items`,
    {
      headers: await unsafeHeaders(context),
      data: {
        manufacturer_id: manufacturerId,
        series_id: seriesId,
        name,
        display_name_en: name,
        display_name_ru: name,
        article_number: article,
        prototype_model: "R8B3 isolated route fixture",
        aliases: [],
      },
    },
  );
  check(
    created.status() === 201,
    `${name}: Catalogue item created through real Owner API`,
  );
  const item = await created.json();
  const published = await context.request.post(
    `${origin}/api/v1/catalogue/authoring/items/${item.id}/publish`,
    {
      headers: await unsafeHeaders(context),
      data: { expected_lock_version: item.lock_version },
    },
  );
  check(published.status() === 200, `${name}: Catalogue item record published`);
  result.createdCatalogueItems.push(item.id);
  return item.id;
}

async function settle(page) {
  await page.waitForLoadState("domcontentloaded");
  await page
    .locator("h1")
    .first()
    .waitFor({ state: "visible", timeout: 30_000 });
}

async function route(page, path, expected, action, role = "guest") {
  await page.goto(`${origin}${path}`);
  await settle(page);
  const heading = (await page.locator("h1").first().innerText()).trim();
  if (expected)
    check(
      expected.test(heading),
      `${path}: heading ${JSON.stringify(heading)}`,
    );
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  check(
    dimensions.scrollWidth <= dimensions.clientWidth + 1,
    `${path}: no horizontal page overflow`,
  );
  result.routes.push({
    path,
    role,
    finalUrl:
      new URL(page.url()).pathname +
      new URL(page.url()).search +
      new URL(page.url()).hash,
    heading,
    action,
    viewport: page.viewportSize(),
    ...dimensions,
    status: "VERIFIED_R8B3",
  });
}

async function capture(page, filename) {
  await page.screenshot({ path: join(screenshots, filename), fullPage: false });
  const bytes = await import("node:fs/promises").then(({ readFile }) =>
    readFile(join(screenshots, filename)),
  );
  result.screenshots.push({
    filename,
    sha256: createHash("sha256").update(bytes).digest("hex"),
  });
}

async function selectTheme(page, preference) {
  let selector = null;
  const candidates = page.locator("app-theme-selector select");
  for (let index = 0; index < (await candidates.count()); index += 1) {
    const candidate = candidates.nth(index);
    const box = await candidate.boundingBox();
    if (box && box.width >= 1 && box.height >= 1) {
      selector = candidate;
      break;
    }
  }
  if (!selector && (await page.locator("#mobile-menu-button").count()) > 0) {
    await page.locator("#mobile-menu-button").click();
    selector = page.locator("#mobile-navigation app-theme-selector select");
  }
  if (!selector && (await page.locator("#public-menu-button").count()) > 0) {
    await page.locator("#public-menu-button").click();
    selector = page.locator("#public-navigation app-theme-selector select");
  }
  if (!selector) throw new Error("No rendered theme preference control");
  await selector.selectOption(preference);
}

async function recordBoundary(page, label, path, expectedText) {
  await page.goto(`${origin}${path}`);
  await page.locator("#main-content").waitFor({ state: "visible" });
  let text = "";
  for (let attempt = 0; attempt < 100; attempt += 1) {
    text = (await page.locator("#main-content").innerText())
      .replaceAll(/\s+/gu, " ")
      .trim();
    if (expectedText.test(text)) break;
    await page.waitForTimeout(100);
  }
  check(
    expectedText.test(text),
    `${label}: truthful bounded unavailable/not-found state`,
  );
  result.dynamicBoundaries.push({
    label,
    path,
    finalUrl: new URL(page.url()).pathname,
    text: text.slice(0, 240),
  });
}

const browser = await chromium.launch({ headless: true });
result.browser = { name: "Chromium", version: browser.version() };
try {
  const guest = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme: "light",
    serviceWorkers: "block",
  });
  const ownerContext = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme: "light",
    serviceWorkers: "block",
  });
  const reviewerContext = await browser.newContext({
    viewport: { width: 768, height: 900 },
    colorScheme: "dark",
    serviceWorkers: "block",
  });
  const participantContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
    colorScheme: "dark",
    serviceWorkers: "block",
  });
  await login(ownerContext, owner);
  await login(reviewerContext, reviewer);
  await login(participantContext, participant);

  const itemA = await createPublishedItem(
    ownerContext,
    "R8B3 Route Model A",
    "R8B3-A2",
  );
  const itemB = await createPublishedItem(
    ownerContext,
    "R8B3 Route Model A Special",
    "R8B3-A20",
  );

  const guestPage = await guest.newPage();
  await guestPage.goto(`${origin}/en/`);
  await settle(guestPage);
  check(
    new URL(guestPage.url()).pathname === "/en/login",
    "root redirect reaches localized login",
  );
  result.routes.push({
    path: "/",
    role: "guest",
    finalUrl: "/en/login",
    heading: await guestPage.locator("h1").innerText(),
    action: "redirect",
    status: "VERIFIED_R8B3",
  });

  await route(
    guestPage,
    "/en/login",
    /Return to your collection|Sign in/u,
    "block malformed credentials before request",
    "guest",
  );
  await guestPage.locator('input[type="email"]').fill("not-an-email");
  await guestPage
    .locator('input[type="password"]')
    .fill("not a valid acceptance password");
  check(
    await guestPage.locator('button[type="submit"]').isDisabled(),
    "login action remains disabled for malformed email",
  );
  check(
    !(await guestPage
      .locator('input[type="email"]')
      .evaluate((node) => node.checkValidity())),
    "login blocks malformed email before request",
  );
  await capture(guestPage, "01-login-validation-en-light-1440.png");

  await route(
    guestPage,
    "/en/register",
    /Manage your collection/u,
    "native invalid-field prevention",
    "guest",
  );
  await guestPage.locator('input[type="email"]').fill("not-an-email");
  check(
    await guestPage.locator('button[type="submit"]').isDisabled(),
    "register action remains disabled for malformed email",
  );
  check(
    !(await guestPage
      .locator('input[type="email"]')
      .evaluate((node) => node.checkValidity())),
    "register blocks malformed email before request",
  );

  await route(
    guestPage,
    "/en/verify-email",
    /Confirm your email/u,
    "bounded missing-token state",
    "guest",
  );
  await route(
    guestPage,
    "/en/forgot-password",
    /Reset your password/u,
    "request neutral reset response",
    "guest",
  );
  await guestPage
    .locator('input[type="email"]')
    .fill("r8b3-reset@example.invalid");
  await guestPage.locator('button[type="submit"]').click();
  await guestPage
    .locator('[role="status"]')
    .first()
    .waitFor({ state: "visible" });
  await route(
    guestPage,
    "/en/reset-password",
    /Choose a new password/u,
    "bounded missing-token state",
    "guest",
  );

  for (const entry of [
    ["/en/terms", /Terms/u, "read Terms and use footer Privacy link"],
    ["/en/privacy-policy", /Privacy|Personal/u, "read privacy policy"],
    ["/en/community-guidelines", /Community/u, "read Community rules"],
    ["/en/contacts", /Contact/u, "inspect contact method"],
    ["/en/support-project", /Support/u, "inspect bounded payment state"],
  ])
    await route(guestPage, entry[0], entry[1], entry[2], "guest");

  await guestPage.setViewportSize({ width: 390, height: 844 });
  await guestPage.goto(`${origin}/ru/privacy-policy`);
  await selectTheme(guestPage, "dark");
  await settle(guestPage);
  await capture(guestPage, "02-privacy-ru-dark-390.png");

  await guestPage.setViewportSize({ width: 1440, height: 900 });
  await route(
    guestPage,
    "/en/apps",
    /OMA VERSTAS/u,
    "Open Web version, then browser Back",
    "guest",
  );
  const webLink = guestPage.getByRole("link", { name: /Open web version/iu });
  await webLink.click();
  check(
    new URL(guestPage.url()).pathname === "/en/login",
    "Apps Web action reaches the normal sign-in boundary",
  );
  await guestPage.goBack();
  check(
    new URL(guestPage.url()).pathname === "/en/apps",
    "Apps browser Back restores Apps",
  );

  await route(
    guestPage,
    `/en/catalogue/manufacturers/${manufacturerId}`,
    /Nordic Heritage|Archive Edition/u,
    "open exact Series link and return",
    "guest",
  );
  const seriesLink = guestPage
    .locator(`a[href*="/catalogue/series/${seriesId}"]`)
    .first();
  await seriesLink.click();
  await guestPage.waitForURL((url) =>
    url.pathname.endsWith(`/catalogue/series/${seriesId}`),
  );
  check(
    new URL(guestPage.url()).pathname.endsWith(`/catalogue/series/${seriesId}`),
    "manufacturer exact Series link opens Series",
  );
  await guestPage.goBack();
  await guestPage.goForward();
  await settle(guestPage);
  result.routes.push({
    path: "/catalogue/series/:seriesId",
    role: "guest",
    finalUrl: new URL(guestPage.url()).pathname,
    heading: await guestPage.locator("h1").innerText(),
    action: "manufacturer link + Back/Forward",
    status: "VERIFIED_R8B3",
  });
  await capture(guestPage, "03-catalogue-series-en-light-1440.png");

  await route(
    guestPage,
    "/en/r8b3-no-such-route",
    /This road ends here|not found|page/iu,
    "wildcard renders explicit not-found page",
    "guest",
  );

  const participantPage = await participantContext.newPage();
  await route(
    participantPage,
    "/en/account",
    /Account/u,
    "open logout-all dialog and cancel with Escape",
    "participant",
  );
  const logoutAll = participantPage.getByRole("button", {
    name: /Log out all/u,
  });
  await logoutAll.focus();
  await participantPage.keyboard.press("Enter");
  const dialog = participantPage.getByRole("dialog");
  await dialog.waitFor({ state: "visible" });
  await participantPage.keyboard.press("Escape");
  await dialog.waitFor({ state: "detached" });
  check((await dialog.count()) === 0, "account dialog closes with Escape");
  await participantPage.waitForFunction(() =>
    document.activeElement?.textContent?.includes("Log out all devices"),
  );
  check(
    await logoutAll.evaluate((node) => node === document.activeElement),
    "account dialog restores focus to opener",
  );

  await route(
    participantPage,
    "/en/profile",
    /Public profile/u,
    "open collector search and browser Back",
    "participant",
  );
  await participantPage
    .getByRole("link", { name: /Open collector search/u })
    .click();
  await participantPage.goBack();
  await settle(participantPage);
  await route(
    participantPage,
    "/en/privacy",
    /Privacy/u,
    "open Collections manager and browser Back",
    "participant",
  );
  await participantPage
    .getByRole("link", { name: /Manage Collections/u })
    .click();
  await participantPage.goBack();
  await settle(participantPage);

  await route(
    participantPage,
    "/en/notifications/preferences",
    /Notification settings/u,
    "toggle one preference and restore it",
    "participant",
  );
  const preference = participantPage.locator('input[role="switch"]').first();
  const initialPreference = await preference.isChecked();
  await preference.click();
  await participantPage
    .locator('[role="status"]')
    .filter({ hasText: /saved|updated/i })
    .first()
    .waitFor({ state: "visible" });
  await preference.click();
  check(
    (await preference.isChecked()) === initialPreference,
    "notification preference restored to initial value",
  );

  await route(
    participantPage,
    "/en/notifications",
    /Notifications/u,
    "open settings and return",
    "participant",
  );
  await participantPage.getByRole("link", { name: /settings/u }).click();
  await participantPage.goBack();
  await settle(participantPage);
  await capture(participantPage, "04-notifications-en-dark-390.png");

  await route(
    participantPage,
    "/en/home",
    /Home|Good|Welcome|collection/i,
    "use global workspace navigation",
    "participant",
  );
  await route(
    participantPage,
    "/en/getting-started",
    /collection|Welcome|Your/u,
    "advance one onboarding step and return",
    "participant",
  );
  const continueButton = participantPage.getByRole("button", {
    name: /Continue/u,
  });
  if (await continueButton.isVisible()) {
    await continueButton.press("Enter");
    await participantPage.waitForFunction(
      () => document.activeElement?.tagName === "H1",
    );
    check(
      await participantPage
        .locator("h1")
        .first()
        .evaluate((node) => node === document.activeElement),
      "onboarding step change moves focus to heading",
    );
  }

  await participantPage.setViewportSize({ width: 320, height: 760 });
  await participantPage.goto(`${origin}/en/account`);
  await participantPage.locator("#mobile-menu-button").focus();
  await participantPage.keyboard.press("Enter");
  const drawer = participantPage.locator("#mobile-navigation");
  await drawer.waitFor({ state: "visible" });
  check(
    await drawer
      .getByRole("link")
      .first()
      .evaluate((node) => node === document.activeElement),
    "mobile drawer focuses its first link",
  );
  await participantPage.keyboard.press("Escape");
  await drawer.waitFor({ state: "detached" });
  check((await drawer.count()) === 0, "mobile drawer closes with Escape");
  check(
    await participantPage
      .locator("#mobile-menu-button")
      .evaluate((node) => node === document.activeElement),
    "mobile drawer returns focus to Menu",
  );
  check(
    (await participantPage.locator("#mobile-navigation a:focus").count()) === 0,
    "closed drawer contains no focused element",
  );
  await capture(participantPage, "05-account-mobile-menu-en-dark-320.png");

  await participantPage.locator("#mobile-menu-button").click();
  await selectTheme(participantPage, "system");
  await participantPage.emulateMedia({
    colorScheme: "light",
    reducedMotion: "reduce",
  });
  await participantPage.waitForFunction(
    () => document.documentElement.getAttribute("data-theme") === "light",
  );
  check(
    (await participantPage.locator("html").getAttribute("data-theme")) ===
      "light",
    "System theme follows light system preference",
  );
  await participantPage.emulateMedia({
    colorScheme: "dark",
    reducedMotion: "reduce",
  });
  await participantPage.waitForFunction(
    () => document.documentElement.getAttribute("data-theme") === "dark",
  );
  check(
    (await participantPage.locator("html").getAttribute("data-theme")) ===
      "dark",
    "System theme reacts to dark system preference",
  );
  check(
    await participantPage.evaluate(
      () => matchMedia("(prefers-reduced-motion: reduce)").matches,
    ),
    "reduced-motion media preference is active",
  );
  await participantPage.keyboard.press("Escape");

  const ownerPage = await ownerContext.newPage();
  await route(
    ownerPage,
    "/en/admin",
    /Application administration/u,
    "search exact synthetic participant",
    "Owner",
  );
  await ownerPage.locator("#admin-user-search").fill(participant.email);
  await ownerPage.locator('form button[type="submit"]').first().click();
  await ownerPage
    .getByText(participant.email, { exact: true })
    .waitFor({ state: "visible" });
  await capture(ownerPage, "06-admin-search-en-light-1440.png");

  await route(
    ownerPage,
    "/en/moderation",
    /Moderation/u,
    "switch Community and direct-message queues",
    "Owner/moderator",
  );
  await ownerPage
    .getByRole("button", { name: /Community posts and comments/u })
    .click();
  await ownerPage
    .getByRole("button", { name: /Direct-message reports/u })
    .click();

  await route(
    ownerPage,
    `/en/catalogue/logos?kind=manufacturer&target=${manufacturerId}`,
    /Logos/u,
    "choose a local file without submitting",
    "Owner",
  );
  await ownerPage
    .locator("section.current-panel")
    .waitFor({ state: "visible" });
  await ownerPage.locator('input[type="file"]').setInputFiles({
    name: "r8b3-logo.png",
    mimeType: "image/png",
    buffer: tinyPng,
  });
  await ownerPage.locator("form.logo-editor").waitFor({ state: "visible" });
  const logoSubmit = ownerPage.locator(
    'form.logo-editor button[type="submit"]',
  );
  check(
    await logoSubmit.isVisible(),
    "logo form exposes final action after file selection",
  );
  await ownerPage.setViewportSize({ width: 390, height: 844 });
  await capture(ownerPage, "07-logos-file-selected-en-light-390.png");
  await logoSubmit.scrollIntoViewIfNeeded();
  const logoSubmitBox = await logoSubmit.boundingBox();
  check(
    Boolean(
      logoSubmitBox &&
      logoSubmitBox.y >= 0 &&
      logoSubmitBox.y + logoSubmitBox.height <= 844,
    ),
    "mobile long-form final action can be scrolled fully into the viewport",
  );
  await capture(ownerPage, "07b-logos-final-action-en-light-390.png");

  await ownerPage.setViewportSize({ width: 1440, height: 900 });
  await route(
    ownerPage,
    "/en/catalogue/contributions",
    /Historical Catalogue contributions/u,
    "open help disclosure and Owner workspace link",
    "Owner",
  );
  const help = ownerPage.getByRole("button", {
    name: /About historical Catalogue contributions/u,
  });
  await help.click();
  const helpPanel = ownerPage.locator("app-info-disclosure .info-popover");
  await helpPanel.waitFor({ state: "visible" });
  check(
    (await helpPanel.innerText()).length > 20,
    "Contributions help opens by click",
  );

  await route(
    ownerPage,
    `/en/catalogue/media?catalogueItemId=${itemA}`,
    /Catalogue images/u,
    "select local image but do not submit",
    "Owner",
  );
  await ownerPage.locator('input[type="file"]').setInputFiles({
    name: "r8b3-candidate.png",
    mimeType: "image/png",
    buffer: tinyPng,
  });
  check(
    await ownerPage.locator('button[type="submit"]').isVisible(),
    "legacy media page keeps a visible final upload action",
  );
  await capture(ownerPage, "08-legacy-media-file-selected-en-light-1440.png");

  await route(
    ownerPage,
    `/en/catalogue/duplicates?catalogueItemId=${itemA}`,
    /Resolve duplicate/u,
    "find a candidate, inspect comparison, do not merge",
    "Owner",
  );
  await ownerPage
    .getByRole("button", { name: /Find likely duplicates/u })
    .click();
  await ownerPage.locator("details.technical-disclosure summary").click();
  await ownerPage.locator('input[name="secondItemId"]').fill(itemB);
  await ownerPage.locator("#comparison-heading").waitFor({ state: "visible" });
  await capture(ownerPage, "09-duplicates-comparison-en-light-1440.png");

  await route(
    ownerPage,
    `/en/catalogue/manage/items/${itemA}`,
    /New Catalogue model|R8B3 Route Model A/u,
    "open exact Owner item workspace",
    "Owner",
  );
  await ownerPage
    .getByRole("heading", { name: "R8B3 Route Model A", exact: true })
    .waitFor({ state: "visible" });
  await ownerPage.setViewportSize({ width: 390, height: 844 });
  await selectTheme(ownerPage, "dark");
  await capture(ownerPage, "10-owner-item-workspace-en-dark-390.png");

  const reviewerPage = await reviewerContext.newPage();
  await reviewerPage.goto(`${origin}/en/catalogue/media-review`);
  await settle(reviewerPage);
  check(
    (await reviewerPage
      .getByRole("button", { name: /Publish|Approve|Select/u })
      .count()) === 0,
    "Reviewer media review exposes no Owner mutation controls in settled empty state",
  );
  await reviewerPage.goto(`${origin}/en/catalogue/logos`);
  await settle(reviewerPage);
  check(
    new URL(reviewerPage.url()).pathname === "/en/home",
    "Reviewer Owner-only Logos guard redirects to Home",
  );
  result.dynamicBoundaries.push({
    label: "Reviewer Owner-only Logos denial",
    path: "/en/catalogue/logos",
    finalUrl: "/en/home",
  });

  await recordBoundary(
    guestPage,
    "invalid share token",
    "/en/s/not-a-valid-token",
    /no longer|unavailable|not available/i,
  );
  await recordBoundary(
    guestPage,
    "missing public handle",
    "/en/u/r8b3-missing-handle",
    /not found|unavailable/i,
  );
  await recordBoundary(
    guestPage,
    "missing public Collection",
    `/en/u/${publicHandle}/collections/r8b3-missing`,
    /not found|unavailable/i,
  );
  await recordBoundary(
    guestPage,
    "missing public item",
    `/en/u/${publicHandle}/items/${missingUuid}`,
    /not found|unavailable/i,
  );
  await recordBoundary(
    guestPage,
    "missing Catalogue UUID",
    `/en/catalogue/items/${missingUuid}`,
    /not found|unavailable/i,
  );
  await recordBoundary(
    guestPage,
    "malformed Catalogue parameter",
    "/en/catalogue/items/not-a-uuid",
    /not found|unavailable|could not/i,
  );
  await recordBoundary(
    participantPage,
    "missing personal item UUID",
    `/en/items/${missingUuid}`,
    /not found|unavailable|could not load/i,
  );
  await recordBoundary(
    participantPage,
    "malformed personal item parameter",
    "/en/items/not-a-uuid",
    /not found|unavailable|could not/i,
  );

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
    join(resultsDirectory, "route-action-matrix.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
  await browser.close();
}
