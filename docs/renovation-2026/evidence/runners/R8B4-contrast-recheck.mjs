import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B4_APP_ROOT;
const evidenceRoot = process.env.R8B4_EVIDENCE_ROOT;
const origin = process.env.R8B4_ORIGIN ?? "http://127.0.0.1:14374";
const ordinaryPassword = process.env.R8B4_ORDINARY_PASSWORD;

if (!appRoot || !evidenceRoot || !ordinaryPassword) {
  throw new Error(
    "R8B4_APP_ROOT, R8B4_EVIDENCE_ROOT and R8B4_ORDINARY_PASSWORD are required",
  );
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshotDirectory = join(evidenceRoot, "screenshots");
const resultDirectory = join(evidenceRoot, "results");
await mkdir(screenshotDirectory, { recursive: true });
await mkdir(resultDirectory, { recursive: true });

const result = {
  runner: "R8B4-contrast-recheck.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  viewport: { width: 390, height: 844 },
  status: "RUNNING",
  roles: {},
  sequences: [],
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

async function loginOrdinary(context) {
  const csrf = await context.request.get(`${origin}/api/v1/auth/csrf`);
  check(csrf.status() === 200, "ordinary login CSRF bootstrap");
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email: "r5d-owner@example.com", password: ordinaryPassword },
  });
  check(response.status() === 200, "ordinary login accepted");
  const me = await context.request.get(`${origin}/api/v1/auth/me`);
  check(me.status() === 200, "ordinary identity readable");
  const actor = await me.json();
  check(
    actor.email === "r5d-owner@example.com",
    "exact ordinary fixture identity",
  );
  check(actor.is_owner_admin === false, "ordinary fixture is not Owner Admin");
  check(
    actor.is_catalogue_reviewer === false,
    "ordinary fixture is not Reviewer",
  );
  check(
    actor.is_community_moderator === false,
    "ordinary fixture is not moderator",
  );
  return {
    email: actor.email,
    status: actor.status,
    closedAlphaParticipant: actor.closed_alpha_participant,
    isOwnerAdmin: actor.is_owner_admin,
    isCatalogueReviewer: actor.is_catalogue_reviewer,
    isCommunityModerator: actor.is_community_moderator,
  };
}

async function sample(page, drawerSelector, stage, startedAt) {
  const measured = await page.evaluate(
    ({ drawerSelector: selector, stageLabel, originTime }) => {
      const drawer = document.querySelector(selector);
      const button = drawer?.querySelector(
        ".mobile-drawer-header .icon-button",
      );
      const mark = button?.querySelector("span[aria-hidden='true']");
      if (!(drawer instanceof HTMLElement) || !(button instanceof HTMLElement))
        throw new Error("mobile drawer close control is unavailable");
      const markElement = mark instanceof HTMLElement ? mark : button;
      const foreground = getComputedStyle(markElement).color;
      const background = getComputedStyle(drawer).backgroundColor;
      const buttonRect = button.getBoundingClientRect();
      return {
        stage: stageLabel,
        elapsedMs: Number((performance.now() - originTime).toFixed(2)),
        dataTheme: document.documentElement.dataset["theme"] ?? null,
        storedTheme: localStorage.getItem("oma-verstas.theme"),
        foreground,
        background,
        accessibleName: button.getAttribute("aria-label"),
        geometry: {
          width: Number(buttonRect.width.toFixed(2)),
          height: Number(buttonRect.height.toFixed(2)),
        },
      };
    },
    { drawerSelector, stageLabel: stage, originTime: startedAt },
  );
  return {
    ...measured,
    contrast: Number(
      contrast(measured.foreground, measured.background).toFixed(4),
    ),
  };
}

async function transitionWindow(page, drawerSelector) {
  return page.evaluate((selector) => {
    const drawer = document.querySelector(selector);
    const button = drawer?.querySelector(".mobile-drawer-header .icon-button");
    const mark = button?.querySelector("span[aria-hidden='true']");
    const nodes = [
      document.documentElement,
      document.body,
      drawer,
      button,
      mark,
    ].filter(Boolean);
    const parseTime = (value) =>
      value.endsWith("ms")
        ? Number.parseFloat(value)
        : Number.parseFloat(value) * 1000;
    let maximum = 0;
    for (const node of nodes) {
      const style = getComputedStyle(node);
      const durations = style.transitionDuration
        .split(",")
        .map((value) => parseTime(value.trim()));
      const delays = style.transitionDelay
        .split(",")
        .map((value) => parseTime(value.trim()));
      for (let index = 0; index < durations.length; index += 1) {
        maximum = Math.max(
          maximum,
          durations[index] + (delays[index] ?? delays.at(-1) ?? 0),
        );
      }
    }
    return maximum;
  }, drawerSelector);
}

async function measureSequence(page, role, name, drawerSelector, action) {
  const startedAt = await page.evaluate(() => performance.now());
  await action();
  const immediate = await sample(page, drawerSelector, "immediate", startedAt);
  const transitionMs = await transitionWindow(page, drawerSelector);
  await page.waitForTimeout(Math.max(50, Math.ceil(transitionMs) + 50));
  const settled = await sample(
    page,
    drawerSelector,
    "after-transitions",
    startedAt,
  );
  await page.waitForTimeout(350);
  const delayed = await sample(
    page,
    drawerSelector,
    "after-additional-350ms",
    startedAt,
  );
  check(
    settled.foreground === delayed.foreground,
    `${role}/${name}: stable foreground`,
  );
  check(
    settled.background === delayed.background,
    `${role}/${name}: stable background`,
  );
  check(
    Math.abs(settled.contrast - delayed.contrast) < 0.001,
    `${role}/${name}: stable contrast`,
  );
  result.sequences.push({
    role,
    name,
    transitionMs,
    samples: [immediate, settled, delayed],
  });
  return delayed;
}

async function capture(page, filename) {
  const path = join(screenshotDirectory, filename);
  await page.screenshot({ path, fullPage: false });
  const sha256 = createHash("sha256")
    .update(await readFile(path))
    .digest("hex");
  result.screenshots.push({ filename, sha256, url: page.url() });
}

async function exerciseRole(browser, role, login) {
  const context = await browser.newContext({
    viewport: result.viewport,
    colorScheme: "light",
  });
  if (login) result.roles[role] = await loginOrdinary(context);
  else result.roles[role] = { authentication: "anonymous", ownerAdmin: false };
  const page = await context.newPage();
  const openButton = login ? "#mobile-menu-button" : "#public-menu-button";
  const drawer = login ? "#mobile-navigation" : "#public-navigation";

  await page.goto(`${origin}/en/${login ? "home" : "login"}`);
  await page.evaluate(() => localStorage.setItem("oma-verstas.theme", "dark"));
  await page.reload();
  await page.waitForFunction(
    () => document.documentElement.dataset["theme"] === "dark",
  );
  const saved = await measureSequence(
    page,
    role,
    "saved-dark-reload-open",
    drawer,
    async () => {
      await page.locator(openButton).click();
      await page.locator(drawer).waitFor({ state: "visible" });
    },
  );

  const themeSelector = page.locator(`${drawer} app-theme-selector select`);
  await themeSelector.selectOption("light");
  await page.waitForFunction(
    () => document.documentElement.dataset["theme"] === "light",
  );
  const switched = await measureSequence(
    page,
    role,
    "open-light-switch-dark",
    drawer,
    async () => {
      await themeSelector.selectOption("dark");
      await page.waitForFunction(
        () => document.documentElement.dataset["theme"] === "dark",
      );
    },
  );

  await page.locator(`${drawer} .mobile-drawer-header .icon-button`).click();
  await page.locator(drawer).waitFor({ state: "detached" });
  const reopened = await measureSequence(
    page,
    role,
    "close-reopen-existing-dark",
    drawer,
    async () => {
      await page.locator(openButton).click();
      await page.locator(drawer).waitFor({ state: "visible" });
    },
  );
  await page
    .locator(`${drawer} .mobile-drawer-header .icon-button`)
    .scrollIntoViewIfNeeded();
  await capture(page, `${role}-dark-menu-settled-390.png`);
  await context.close();
  return { saved, switched, reopened };
}

const browser = await chromium.launch();
try {
  const guest = await exerciseRole(browser, "guest", false);
  const ordinary = await exerciseRole(browser, "ordinary-authenticated", true);
  result.decision = {
    guestMinimumSettledContrast: Math.min(
      guest.saved.contrast,
      guest.switched.contrast,
      guest.reopened.contrast,
    ),
    ordinaryMinimumSettledContrast: Math.min(
      ordinary.saved.contrast,
      ordinary.switched.contrast,
      ordinary.reopened.contrast,
    ),
  };
  result.status = "PASS";
} catch (error) {
  result.status = "FAIL";
  result.error = error instanceof Error ? error.stack : String(error);
  throw error;
} finally {
  await writeFile(
    join(resultDirectory, "contrast-recheck-rc1.json"),
    JSON.stringify(result, null, 2),
  );
  await browser.close();
}
