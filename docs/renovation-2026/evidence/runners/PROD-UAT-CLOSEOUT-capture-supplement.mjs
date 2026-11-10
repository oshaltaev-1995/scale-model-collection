import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const { chromium, expect } = await import(
  pathToFileURL(resolve("frontend/node_modules/@playwright/test/index.mjs"))
    .href
);
const origin = "http://127.0.0.1:14300";
const directory = resolve(
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/workflows",
);
const previous = JSON.parse(
  await readFile(join(directory, "results.json"), "utf8"),
);
const report = {
  assertions: [],
  screenshots: [],
  status: "RUNNING",
  requestFailures: [],
  pageErrors: [],
};
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  colorScheme: "dark",
  serviceWorkers: "block",
});
const page = await context.newPage();
page.on("pageerror", (error) => report.pageErrors.push(String(error)));
page.on("requestfailed", (request) =>
  report.requestFailures.push({
    path: new URL(request.url()).pathname,
    reason: request.failure()?.errorText,
  }),
);
async function capture(target, name) {
  await target.screenshot({ path: join(directory, name), fullPage: false });
  report.screenshots.push({
    name,
    sha256: createHash("sha256")
      .update(await readFile(join(directory, name)))
      .digest("hex"),
  });
}
async function settledViewer() {
  await page.evaluate(
    () =>
      new Promise((resolvePaint) =>
        requestAnimationFrame(() => requestAnimationFrame(resolvePaint)),
      ),
  );
  await expect(page.locator(".viewer-loading")).toHaveCount(0);
  await expect
    .poll(() =>
      page
        .locator(".photo-viewer img")
        .evaluate(
          (image) =>
            image.complete &&
            image.naturalWidth > 0 &&
            !image.classList.contains("loading"),
        ),
    )
    .toBe(true);
}
try {
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  const login = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: { Origin: origin, "X-XSRF-TOKEN": token ?? "" },
    data: {
      email: "r2b2c-reviewer@example.com",
      password: process.env.UAT_R2_PASSWORD,
    },
  });
  expect(login.status()).toBe(200);
  await page.goto(
    `${origin}/en/items/6dab583b-fc35-4387-8f13-b3536d860837?firstSuccess=1`,
  );
  await expect(page.locator(".first-success strong")).toBeVisible();
  await expect(page.getByText("Loading photos…", { exact: true })).toBeHidden();
  expect(
    await page
      .locator(".first-success")
      .evaluate((node) => getComputedStyle(node).position),
  ).toBe("static");
  expect(
    await page
      .locator(".first-success strong")
      .evaluate((node) => getComputedStyle(node).display),
  ).toBe("block");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.evaluate(() => window.scrollTo(0, 0));
  await capture(page, "00a-first-item-title-settled-en-dark-390.png");
  report.assertions.push(
    "Original first-ever item recreated only as read-only screenshot of retained firstSuccess route; title/body gap and in-flow position verified",
  );
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${origin}/en/items/${previous.created.importedItem}`);
  await page
    .getByRole("button", { name: "Open photo full screen", exact: true })
    .click();
  await expect(page.locator(".photo-viewer")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
  await settledViewer();
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
  await settledViewer();
  await capture(page, "04a-two-personal-photos-final-en-dark-320.png");
  await page.keyboard.press("Escape");
  await page.reload();
  await page
    .getByRole("button", { name: "Open photo full screen", exact: true })
    .click();
  await expect(page.locator(".photo-viewer")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
  await settledViewer();
  report.assertions.push(
    "Final-source real rapid previous-next and reload keep second photo loaded without stuck loading",
  );
  const guest = await browser.newContext({
    viewport: { width: 768, height: 1024 },
    colorScheme: "dark",
    serviceWorkers: "block",
  });
  const guestPage = await guest.newPage();
  await guestPage.goto(
    `${origin}/ru/catalogue/items/${previous.created.catalogueItem}`,
  );
  await expect(guestPage.locator(".detail-image-frame img")).toBeVisible();
  await expect
    .poll(() =>
      guestPage
        .locator(".detail-image-frame img")
        .evaluate((image) => image.complete && image.naturalWidth > 0),
    )
    .toBe(true);
  await expect(guestPage.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(guestPage.locator(".image-edit-action")).toHaveCount(0);
  await capture(guestPage, "09-published-catalogue-guest-ru-dark-768.png");
  report.assertions.push(
    "Guest real public Catalogue image loaded; Owner upload action absent",
  );
  await guest.close();
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.error = String(error.stack ?? error);
  throw error;
} finally {
  await writeFile(
    join(directory, "capture-supplement-results.json"),
    JSON.stringify(report, null, 2),
  );
  await browser.close();
}
