import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B31_APP_ROOT;
const evidenceRoot = process.env.R8B31_EVIDENCE_ROOT;
const origin = process.env.R8B31_ORIGIN ?? "http://127.0.0.1:14363";
if (!appRoot || !evidenceRoot)
  throw new Error("R8B31_APP_ROOT and R8B31_EVIDENCE_ROOT are required");

function requiredSecret(name) {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is required`);
  return value;
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshotsDirectory = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshotsDirectory, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const r2Password = requiredSecret("R8B31_R2_PASSWORD");
const r5Password = requiredSecret("R8B31_R5_PASSWORD");
const accounts = {
  admin: { email: "r2b2c-owner@example.com", password: r2Password },
  reviewer: { email: "r2b2c-reviewer@example.com", password: r2Password },
  author: { email: "r5d-owner@example.com", password: r5Password },
  commenter: { email: "r5d-active-follower@example.com", password: r5Password },
};
const liveItemId = "72d2c000-0000-4000-8000-000000000001";
const unique = `R8B31-${Date.now()}`;
const result = {
  runner: "R8B31-interface-delta.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  status: "RUNNING",
  checks: [],
  routeAssertions: [],
  actions: [],
  keyboard: [],
  contrast: [],
  screenshots: [],
  story: {
    postId: null,
    commentId: null,
    notificationId: null,
    postText: null,
    commentText: null,
  },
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

async function settle(page) {
  await page.waitForLoadState("domcontentloaded");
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
  const path = join(screenshotsDirectory, filename);
  await page.screenshot({ path, fullPage: false });
  const sha256 = createHash("sha256")
    .update(await readFile(path))
    .digest("hex");
  result.screenshots.push({ filename, sha256, url: page.url() });
}

async function selectTheme(page, preference, drawerSelector) {
  const selector = page.locator(`${drawerSelector} app-theme-selector select`);
  await selector.waitFor({ state: "visible" });
  await selector.selectOption(preference);
  await page.waitForFunction(
    (expected) =>
      document.documentElement.getAttribute("data-theme") === expected,
    preference,
  );
}

async function tabUntil(page, selector, backwards = false, maximum = 80) {
  for (let index = 0; index < maximum; index += 1) {
    await page.keyboard.press(backwards ? "Shift+Tab" : "Tab");
    if (
      await page
        .locator(selector)
        .evaluate((node) => node === document.activeElement)
        .catch(() => false)
    )
      return index + 1;
  }
  throw new Error(`Tab traversal did not reach ${selector}`);
}

async function tabUntilText(page, role, name, maximum = 80) {
  const target = page.getByRole(role, { name });
  for (let index = 0; index < maximum; index += 1) {
    await page.keyboard.press("Tab");
    if (
      await target
        .evaluate((node) => node === document.activeElement)
        .catch(() => false)
    )
      return { target, presses: index + 1 };
  }
  throw new Error(`Tab traversal did not reach ${String(name)}`);
}

async function measuredClose(page, drawerSelector, roleLabel) {
  const close = page.locator(
    `${drawerSelector} .mobile-drawer-header .icon-button`,
  );
  await close.waitFor({ state: "visible" });
  const measurement = await close.evaluate((node) => {
    function parse(value) {
      const match = value.match(/[\d.]+/gu)?.map(Number) ?? [];
      return match.slice(0, 3);
    }
    function luminance(rgb) {
      const values = rgb.map((part) => {
        const value = part / 255;
        return value <= 0.04045
          ? value / 12.92
          : ((value + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2];
    }
    let current = node;
    let background = "rgba(0, 0, 0, 0)";
    while (current) {
      const candidate = getComputedStyle(current).backgroundColor;
      if (
        candidate &&
        !candidate.endsWith(", 0)") &&
        candidate !== "transparent"
      ) {
        background = candidate;
        break;
      }
      current = current.parentElement;
    }
    const foreground = getComputedStyle(node).color;
    const light = Math.max(
      luminance(parse(foreground)),
      luminance(parse(background)),
    );
    const dark = Math.min(
      luminance(parse(foreground)),
      luminance(parse(background)),
    );
    const rect = node.getBoundingClientRect();
    return {
      foreground,
      background,
      contrast: (light + 0.05) / (dark + 0.05),
      accessibleName: node.getAttribute("aria-label"),
      width: rect.width,
      height: rect.height,
    };
  });
  check(
    measurement.accessibleName === "Close navigation",
    `${roleLabel}: close has accessible name`,
  );
  result.contrast.push({ role: roleLabel, ...measurement });
  return { close, measurement };
}

const browser = await chromium.launch({ headless: true });
try {
  const guest = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  const author = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  const commenter = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  const reviewer = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  const admin = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  await login(author, accounts.author);
  await login(commenter, accounts.commenter);
  await login(reviewer, accounts.reviewer);
  await login(admin, accounts.admin);

  const guestPage = await guest.newPage();
  await guestPage.goto(`${origin}/en/verify-email`);
  await settle(guestPage);
  const verifyToken = guestPage.locator("#token");
  check(
    (await verifyToken.inputValue()) === "",
    "verify-email without URL token keeps token blank",
  );
  check(
    await guestPage.locator('button[type="submit"]').isDisabled(),
    "verify-email without token cannot submit",
  );
  result.routeAssertions.push({
    route: "/verify-email",
    level: "action_and_result",
    evidence: "blank required token and disabled primary action",
  });

  await guestPage.goto(`${origin}/en/reset-password`);
  await settle(guestPage);
  check(
    (await guestPage.locator("#token").inputValue()) === "",
    "reset-password without URL token keeps token blank",
  );
  check(
    await guestPage.locator('button[type="submit"]').isDisabled(),
    "reset-password without token cannot submit",
  );
  result.routeAssertions.push({
    route: "/reset-password",
    level: "action_and_result",
    evidence: "blank required token and disabled primary action",
  });

  await guestPage.goto(`${origin}/en/terms`);
  await settle(guestPage);
  await guestPage
    .getByRole("link", { name: /Privacy Policy/u })
    .first()
    .click();
  await guestPage.waitForURL((url) => url.pathname === "/en/privacy-policy");
  check(
    /Privacy|Personal/u.test(await guestPage.locator("h1").innerText()),
    "Terms visible Privacy link opens Privacy",
  );
  result.actions.push({
    family: "legal_navigation",
    result: "Terms → Privacy through visible link",
  });

  await guestPage.goto(`${origin}/en/contacts`);
  await settle(guestPage);
  await guestPage
    .locator('a[href^="mailto:"]')
    .first()
    .waitFor({ state: "visible" });
  const contactLinks = await guestPage
    .locator('a[href^="mailto:"]')
    .evaluateAll((nodes) =>
      nodes.map((node) => ({
        href: node.getAttribute("href"),
        text: node.textContent?.trim(),
      })),
    );
  check(
    contactLinks.some(
      (entry) => entry.href === "mailto:support@omaverstas.com",
    ),
    "Contacts exposes support mailto",
  );
  check(
    contactLinks.some(
      (entry) => entry.href === "mailto:privacy@automation.smc.test",
    ),
    "Contacts exposes configured privacy mailto",
  );
  result.routeAssertions.push({
    route: "/contacts",
    level: "action_and_result",
    evidence: contactLinks,
  });

  const commenterPage = await commenter.newPage();
  await commenterPage.setViewportSize({ width: 390, height: 844 });
  await commenterPage.goto(`${origin}/en/account`);
  await settle(commenterPage);
  await commenterPage.locator("body").click({ position: { x: 1, y: 1 } });
  const menuTabs = await tabUntil(commenterPage, "#mobile-menu-button");
  await commenterPage.keyboard.press("Enter");
  const ownerDrawer = commenterPage.locator("#mobile-navigation");
  await ownerDrawer.waitFor({ state: "visible" });
  await selectTheme(commenterPage, "dark", "#mobile-navigation");
  const homeTraversal = await tabUntilText(commenterPage, "link", /^Home$/u);
  await commenterPage.keyboard.press("Enter");
  await commenterPage.waitForURL((url) => url.pathname === "/en/home");
  await settle(commenterPage);
  result.keyboard.push({
    journey: "natural account → Menu → Home",
    menuTabs,
    drawerTabs: homeTraversal.presses,
  });
  check(
    new URL(commenterPage.url()).pathname === "/en/home",
    "visible mobile navigation opens Home",
  );
  const communityBlock = commenterPage.locator("article.home-block", {
    hasText: "From the community",
  });
  await communityBlock.getByRole("link", { name: "View all" }).click();
  await commenterPage.waitForURL((url) => url.pathname === "/en/feed");
  await settle(commenterPage);
  await commenterPage
    .locator(".feed-list, .state-card, .feed-page")
    .first()
    .waitFor({ state: "visible" });
  check(
    !(await commenterPage
      .locator('[role="alert"]')
      .isVisible()
      .catch(() => false)),
    "Feed opens without delivery error",
  );
  result.routeAssertions.push({
    route: "/feed",
    level: "action_and_result",
    evidence: "Home community View all link; settled feed",
  });

  await commenterPage.goto(`${origin}/en/account`);
  await settle(commenterPage);
  await commenterPage.locator("body").click({ position: { x: 1, y: 1 } });
  await tabUntil(commenterPage, "#mobile-menu-button");
  await commenterPage.keyboard.press("Enter");
  await ownerDrawer.waitFor({ state: "visible" });
  await selectTheme(commenterPage, "dark", "#mobile-navigation");
  const { close: ownerClose, measurement: ownerContrast } = await measuredClose(
    commenterPage,
    "#mobile-navigation",
    "authenticated mobile menu",
  );
  await capture(commenterPage, "01-owner-menu-close-en-dark-390.png");
  await ownerDrawer.getByRole("link").first().focus();
  const shiftTabs = await tabUntil(
    commenterPage,
    "#mobile-navigation .mobile-drawer-header .icon-button",
    true,
  );
  await commenterPage.keyboard.press("Enter");
  await ownerDrawer.waitFor({ state: "detached" });
  check(
    await commenterPage
      .locator("#mobile-menu-button")
      .evaluate((node) => node === document.activeElement),
    "close button returns focus to mobile Menu initiator",
  );
  await commenterPage.keyboard.press("Tab");
  check(
    !(await commenterPage.locator("#mobile-navigation").count()),
    "Tab after menu close cannot enter removed drawer",
  );
  result.keyboard.push({
    journey: "authenticated menu close",
    shiftTabs,
    closeContrast: ownerContrast.contrast,
  });

  const logoutTraversal = await tabUntilText(
    commenterPage,
    "button",
    /Log out all devices/u,
  );
  await commenterPage.keyboard.press("Enter");
  const dialog = commenterPage.getByRole("dialog");
  await dialog.waitFor({ state: "visible" });
  check(
    await dialog
      .getByRole("button")
      .first()
      .evaluate((node) => node === document.activeElement),
    "dialog receives focus after keyboard activation",
  );
  await commenterPage.keyboard.press("Escape");
  await dialog.waitFor({ state: "detached" });
  const logoutButton = commenterPage.getByRole("button", {
    name: /Log out all devices/u,
  });
  check(
    await logoutButton.evaluate((node) => node === document.activeElement),
    "dialog Escape restores focus to initiator",
  );
  await commenterPage.keyboard.press("Tab");
  check(
    !(await logoutButton.evaluate((node) => node === document.activeElement)),
    "Tab proceeds after dialog closes",
  );
  result.keyboard.push({
    journey: "account destructive dialog",
    tabsToOpener: logoutTraversal.presses,
  });

  await guestPage.setViewportSize({ width: 390, height: 844 });
  await guestPage.goto(`${origin}/en/terms`);
  await settle(guestPage);
  await guestPage.locator("body").click({ position: { x: 1, y: 1 } });
  const guestMenuTabs = await tabUntil(guestPage, "#public-menu-button");
  await guestPage.keyboard.press("Enter");
  const guestDrawer = guestPage.locator("#public-navigation");
  await guestDrawer.waitFor({ state: "visible" });
  await selectTheme(guestPage, "dark", "#public-navigation");
  const { measurement: guestContrast } = await measuredClose(
    guestPage,
    "#public-navigation",
    "guest mobile menu",
  );
  await capture(guestPage, "02-guest-menu-close-en-dark-390.png");
  await guestPage.keyboard.press("Escape");
  await guestDrawer.waitFor({ state: "detached" });
  check(
    await guestPage
      .locator("#public-menu-button")
      .evaluate((node) => node === document.activeElement),
    "guest Escape returns focus to Menu initiator",
  );
  await guestPage.keyboard.press("Tab");
  check(
    !(await guestPage.locator("#public-navigation").count()),
    "guest Tab after close cannot enter removed drawer",
  );
  result.keyboard.push({
    journey: "guest menu Escape",
    menuTabs: guestMenuTabs,
    closeContrast: guestContrast.contrast,
  });

  const reviewerPage = await reviewer.newPage();
  await reviewerPage.goto(`${origin}/en/catalogue/media-review?view=images`);
  await settle(reviewerPage);
  const candidate = reviewerPage.locator(".candidate-card").first();
  await candidate.waitFor({ state: "visible", timeout: 30_000 });
  const candidateId = await candidate.getAttribute("id");
  check(
    Boolean(candidateId?.startsWith("media-audit-media-")),
    "Reviewer reads an exact loaded media candidate",
  );
  check(
    (await candidate.innerText()).trim().length > 40,
    "Reviewer candidate has loaded human-readable facts",
  );
  check(
    (await reviewerPage
      .getByRole("button", { name: /Publish|Approve|Select|Reject/u })
      .count()) === 0,
    "Reviewer loaded media audit exposes no Owner mutation controls",
  );
  result.routeAssertions.push({
    route: "/catalogue/media-review?view=images",
    level: "action_and_result",
    evidence: { candidateId, ownerMutationButtons: 0 },
  });
  await capture(reviewerPage, "03-reviewer-loaded-media-en-light-1440.png");

  const authorPage = await author.newPage();
  await authorPage.goto(`${origin}/en/community`);
  await settle(authorPage);
  const postText = `${unique} author post`;
  const postResponsePromise = authorPage.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/api/v1/community/posts",
  );
  await authorPage.locator("details.composer > summary").click();
  await authorPage
    .locator("details.composer textarea[name=body]")
    .fill(postText);
  await authorPage
    .getByRole("button", { name: "Publish", exact: true })
    .click();
  const postResponse = await postResponsePromise;
  check(
    postResponse.status() === 201,
    "A creates unique post through UI and real API",
  );
  const post = await postResponse.json();
  result.story.postId = post.id;
  result.story.postText = postText;
  await authorPage.goto(`${origin}/en/community/posts/${post.id}`);
  await authorPage
    .locator("app-community-post-card")
    .waitFor({ state: "visible" });
  await authorPage
    .getByText(postText, { exact: true })
    .waitFor({ state: "visible" });
  check(
    await authorPage.getByText(postText, { exact: true }).isVisible(),
    "A opens the exact post created through UI",
  );

  const commentText = `${unique} commenter reply`;
  await commenterPage.setViewportSize({ width: 1440, height: 900 });
  await commenterPage.goto(
    `${origin}/en/community/posts/${post.id}#discussion`,
  );
  await commenterPage
    .locator("app-community-post-card")
    .waitFor({ state: "visible" });
  const commentResponsePromise = commenterPage.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname ===
        `/api/v1/community/posts/${post.id}/comments`,
  );
  await commenterPage
    .locator("#discussion textarea[name=commentBody]")
    .fill(commentText);
  await commenterPage
    .getByRole("button", { name: "Add comment", exact: true })
    .click();
  const commentResponse = await commentResponsePromise;
  check(
    commentResponse.status() === 201,
    "B creates unique comment through UI and real API",
  );
  const comment = await commentResponse.json();
  result.story.commentId = comment.id;
  result.story.commentText = commentText;
  await commenterPage
    .getByText(commentText, { exact: true })
    .waitFor({ state: "visible" });

  const notificationsLoaded = authorPage.waitForResponse(
    (response) =>
      response.request().method() === "GET" &&
      new URL(response.url()).pathname === "/api/v1/notifications",
  );
  await authorPage.goto(`${origin}/en/notifications`);
  await settle(authorPage);
  check(
    (await notificationsLoaded).ok(),
    "Notifications loaded from real API before inspection",
  );
  const exactLink = authorPage
    .locator(`a.source-link[href*="/community/posts/${post.id}#discussion"]`)
    .first();
  await exactLink.waitFor({ state: "visible", timeout: 30_000 });
  const card = exactLink.locator(
    "xpath=ancestor::li[contains(@class,'notification-card')]",
  );
  result.story.notificationId = await card.getAttribute("data-notification");
  const href = await exactLink.getAttribute("href");
  check(
    href?.includes(`/community/posts/${post.id}#discussion`),
    "A notification targets exact post discussion",
  );
  await capture(authorPage, "04-notifications-loaded-en-light-1440.png");
  await exactLink.click();
  await authorPage.waitForURL(
    (url) =>
      url.pathname === `/en/community/posts/${post.id}` &&
      url.hash === "#discussion",
  );
  await authorPage
    .getByText(commentText, { exact: true })
    .waitFor({ state: "visible" });
  check(
    await authorPage.getByText(commentText, { exact: true }).isVisible(),
    "notification opens exact unique B comment",
  );
  await authorPage.goBack();
  await authorPage.waitForURL((url) => url.pathname === "/en/notifications");
  await authorPage
    .locator(`[data-notification="${result.story.notificationId}"]`)
    .waitFor({ state: "visible" });
  check(
    new URL(authorPage.url()).pathname === "/en/notifications",
    "browser Back returns to Notifications",
  );
  result.actions.push({
    family: "two_account_notification",
    result: {
      postId: post.id,
      commentId: comment.id,
      notificationId: result.story.notificationId,
      href,
    },
  });

  const adminPage = await admin.newPage();
  await adminPage.goto(`${origin}/en/admin`);
  await settle(adminPage);
  await adminPage.locator("#admin-user-search").fill(accounts.commenter.email);
  await adminPage.locator('form button[type="submit"]').first().click();
  await adminPage
    .getByText(accounts.commenter.email, { exact: true })
    .waitFor({ state: "visible" });
  await capture(adminPage, "05-admin-search-settled-en-light-1440.png");

  await adminPage.setViewportSize({ width: 390, height: 844 });
  await adminPage.goto(`${origin}/en/catalogue/manage/items/${liveItemId}`);
  await settle(adminPage);
  check(
    (await adminPage.locator("#mobile-navigation").count()) === 0,
    "Owner workspace capture has closed mobile menu",
  );
  await adminPage.locator("#mobile-menu-button").click();
  await selectTheme(adminPage, "dark", "#mobile-navigation");
  await adminPage.keyboard.press("Escape");
  await adminPage.locator("#mobile-navigation").waitFor({ state: "detached" });
  await adminPage.locator("main").click({ position: { x: 10, y: 10 } });
  await capture(adminPage, "06-owner-workspace-menu-closed-en-dark-390.png");

  await noOverflow(authorPage, "Notifications return");
  await noOverflow(reviewerPage, "Reviewer Media Review");
  await noOverflow(adminPage, "Owner workspace 390");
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
    join(resultsDirectory, "interface-delta.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
  await browser.close();
}
