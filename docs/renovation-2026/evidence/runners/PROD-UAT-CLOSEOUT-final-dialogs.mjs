import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
const { chromium, expect: baseExpect } = await import(
  pathToFileURL(resolve("frontend/node_modules/@playwright/test/index.mjs"))
    .href
);
const expect = baseExpect.configure({ timeout: 30000 });
const directory = resolve(
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/item-menus",
);
const result = {
  source: "2447079592f2481429bb6957487771ca2fbf0ca3",
  assertions: [],
  screenshots: [],
  errors: [],
};
const browser = await chromium.launch();
const origin = "http://127.0.0.1:14300";
async function login(base, email, password) {
  expect(["http://127.0.0.1:14300", "http://127.0.0.1:14335"]).toContain(base);
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    colorScheme: "dark",
    serviceWorkers: "block",
    reducedMotion: "reduce",
  });
  await context.request.get(base + "/api/v1/auth/csrf");
  const token = (await context.cookies(base)).find(
    (c) => c.name === "XSRF-TOKEN",
  )?.value;
  const response = await context.request.post(base + "/api/v1/auth/login", {
    headers: { Origin: base, "X-XSRF-TOKEN": token ?? "" },
    data: { email, password },
  });
  expect(response.status(), `synthetic login status for ${email}`).toBe(200);
  const page = await context.newPage();
  page.on("pageerror", (error) => result.errors.push(error.message));
  return page;
}
async function capture(page, name, target) {
  await expect(target).toBeVisible();
  await target.scrollIntoViewIfNeeded();
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(
    () =>
      new Promise((done) =>
        requestAnimationFrame(() => requestAnimationFrame(done)),
      ),
  );
  const bounds = await target.boundingBox();
  expect(bounds.x).toBeGreaterThanOrEqual(-1);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(391);
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth + 1,
    ),
  ).toBe(true);
  await page.screenshot({ path: join(directory, name), fullPage: false });
  result.screenshots.push({
    name,
    sha256: createHash("sha256")
      .update(await readFile(join(directory, name)))
      .digest("hex"),
    bounds,
  });
}
try {
  const personal = await login(
    origin,
    "r2b2c-reviewer@example.com",
    process.env.UAT_R2_PASSWORD,
  );
  await personal.goto(
    origin + "/en/items/335b633e-3914-4c7c-bc4b-7a3445da56ae",
  );
  await personal
    .getByRole("button", { name: "Add or manage photos", exact: true })
    .click();
  const photos = personal.locator(".photo-management");
  await expect(photos).toHaveAttribute("aria-busy", "false");
  await expect(photos.locator("img")).toHaveCount(2);
  await expect
    .poll(() =>
      photos
        .locator("img")
        .evaluateAll((images) =>
          images.every((image) => image.complete && image.naturalWidth > 0),
        ),
    )
    .toBe(true);
  await capture(personal, "12-photo-management-en-dark-390.png", photos);
  await photos
    .getByRole("button", { name: "Done managing", exact: true })
    .click();
  result.assertions.push(
    "Actual two-ready-photo management dialog opened and closed without writes; exact current item membership and loaded thumbnails confirmed",
  );
  const r5d = await readFile(
    "backend/scripts/r5d_followers_messaging_fixture.py",
    "utf8",
  );
  const socialPassword = r5d.match(/^PASSWORD = "([^"]+)"/m)?.[1];
  const exchange = await login(
    origin,
    "r5d-exchange@example.com",
    socialPassword,
  );
  await exchange.goto(
    origin + "/en/u/r5d-owner/items/75d60000-0000-4000-8000-000000000014",
  );
  await exchange
    .getByRole("button", { name: "Propose exchange", exact: true })
    .click();
  const compose = exchange.getByRole("dialog");
  await expect(compose.locator(".context-preview")).toContainText("Excellent");
  await expect(compose.locator(".context-preview")).not.toContainText(
    "excellent",
  );
  await capture(
    exchange,
    "13-exchange-localized-condition-final-en-dark-390.png",
    compose,
  );
  await exchange.keyboard.press("Escape");
  await expect(compose).toHaveCount(0);
  result.assertions.push(
    "Final optimized app renders human condition label in Exchange compose and Escape closes without sending",
  );
  const r5b = await readFile(
    "backend/scripts/r5b_unified_saved_fixture.py",
    "utf8",
  );
  const viewer = await login(
    origin,
    "r5b-viewer@example.com",
    r5b.match(/^PASSWORD = "([^"]+)"/m)?.[1],
  );
  await viewer.goto(
    origin + "/en/u/r5b-target/items/75b00000-0000-4000-8000-000000000003",
  );
  const trigger = viewer
    .locator("article")
    .filter({
      has: viewer.getByText(
        "UAT dialog inspection: synthetic comment, no moderation submission.",
        { exact: true },
      ),
    })
    .getByRole("button", { name: "Report", exact: true })
    .last();
  await trigger.click();
  await capture(
    viewer,
    "14-public-comment-report-final-en-dark-390.png",
    viewer.getByRole("dialog"),
  );
  await viewer.keyboard.press("Escape");
  await expect(viewer.getByRole("dialog")).toHaveCount(0);
  await expect(trigger).toBeFocused();
  result.assertions.push(
    "Actual public-comment Report Escape closes and returns focus to exact initiating Report button; no report submitted",
  );
  const manifest = JSON.parse(
    await readFile(
      "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/r7-ui-manifest.json",
      "utf8",
    ),
  );
  const r7origin = "http://127.0.0.1:14335";
  const r7 = await login(r7origin, manifest.reviewer.email, manifest.password);
  const registration = manifest.candidates.approve.registration_id;
  await r7.goto(
    r7origin +
      "/en/catalogue/media-review?view=r7&r7_candidate=" +
      registration,
  );
  await expect(r7.locator(".review-detail")).toBeVisible();
  await r7.locator("#mobile-menu-button").click();
  await expect(r7.locator("#mobile-navigation")).toBeVisible();
  await r7.locator("[data-theme-choice=dark]:visible").click();
  await r7.keyboard.press("Escape");
  await expect(r7.locator("#mobile-navigation")).toHaveCount(0);
  await expect(r7).toHaveURL(new RegExp("r7_candidate=" + registration));
  await expect(r7.locator(".review-detail")).toBeVisible();
  await capture(
    r7,
    "15-r7-menu-escape-retains-candidate-final-en-dark-390.png",
    r7.locator(".review-detail .candidate-copy"),
  );
  const history = r7.locator("details.history");
  await history.locator("summary").click();
  const times = history.locator("time");
  await expect(times.first()).toBeVisible();
  const records = await times.evaluateAll((rows) =>
    rows.map((row) => ({
      recorded: row.getAttribute("datetime"),
      visible: row.textContent,
    })),
  );
  expect(
    records.every(
      (row) =>
        row.recorded &&
        row.visible &&
        row.visible !== row.recorded &&
        !/^\d{4}-\d{2}-\d{2}T/.test(row.visible),
    ),
  ).toBe(true);
  await capture(
    r7,
    "16-r7-localized-review-history-final-en-dark-390.png",
    history,
  );
  result.assertions.push({
    message:
      "Live R7 mobile-menu Escape retains exact candidate and localized history timestamps keep exact machine datetime; Reviewer reads only",
    registrationId: registration,
    recordedTimes: records,
  });
  result.status = "PASS";
} catch (error) {
  result.status = "FAIL";
  result.error = String(error.stack ?? error);
  throw error;
} finally {
  await browser.close();
  await writeFile(
    join(directory, "final-dialogs-results.json"),
    JSON.stringify(result, null, 2),
  );
}
