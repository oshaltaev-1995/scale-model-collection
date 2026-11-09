import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B31_APP_ROOT;
const evidenceRoot = process.env.R8B31_EVIDENCE_ROOT;
const origin = process.env.R8B31_ORIGIN ?? "http://127.0.0.1:14363";
const postId = process.env.R8B31_POST_ID;
const password = process.env.R8B31_R5_PASSWORD;
if (!appRoot || !evidenceRoot || !postId || !password)
  throw new Error(
    "R8B31_APP_ROOT, R8B31_EVIDENCE_ROOT, R8B31_POST_ID and R8B31_R5_PASSWORD are required",
  );

const playwright = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshotsDirectory = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshotsDirectory, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });
const result = {
  runner: "R8B31-cross-browser-action.mjs",
  status: "RUNNING",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  engines: [],
  screenshots: [],
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
}
async function login(context) {
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: { Origin: origin, "X-XSRF-TOKEN": token ?? "" },
    data: { email: "r5d-active-follower@example.com", password },
  });
  check(response.status() === 200, "cross-browser account login accepted");
}

const configurations = [
  ["Chromium", playwright.chromium, { width: 1440, height: 900 }],
  ["Firefox", playwright.firefox, { width: 768, height: 900 }],
  ["WebKit", playwright.webkit, { width: 390, height: 844 }],
];
try {
  for (const [name, type, viewport] of configurations) {
    const browser = await type.launch({ headless: true });
    try {
      const context = await browser.newContext({ viewport, locale: "en-US" });
      await login(context);
      const page = await context.newPage();
      await page.goto(`${origin}/en/community/posts/${postId}#discussion`);
      await page
        .locator("app-community-post-card")
        .waitFor({ state: "visible", timeout: 30_000 });
      const appreciate = page
        .getByRole("button", { name: /Appreciate/u })
        .first();
      const initial = await appreciate.getAttribute("aria-pressed");
      const firstResponse = page.waitForResponse(
        (response) =>
          ["PUT", "DELETE"].includes(response.request().method()) &&
          new URL(response.url()).pathname ===
            `/api/v1/community/posts/${postId}/reaction`,
      );
      await appreciate.click();
      check(
        (await firstResponse).ok(),
        `${name}: appreciation request succeeds`,
      );
      const changed = await appreciate.getAttribute("aria-pressed");
      check(
        changed !== initial,
        `${name}: appreciation observable state changes`,
      );
      const secondResponse = page.waitForResponse(
        (response) =>
          ["PUT", "DELETE"].includes(response.request().method()) &&
          new URL(response.url()).pathname ===
            `/api/v1/community/posts/${postId}/reaction`,
      );
      await appreciate.click();
      check(
        (await secondResponse).ok(),
        `${name}: appreciation restore request succeeds`,
      );
      await page.waitForFunction(
        ({ expected }) =>
          document
            .querySelector("button[aria-pressed]")
            ?.getAttribute("aria-pressed") === expected,
        { expected: initial },
      );
      const dimensions = await page.evaluate(() => ({
        clientWidth: document.documentElement.clientWidth,
        scrollWidth: document.documentElement.scrollWidth,
      }));
      check(
        dimensions.scrollWidth <= dimensions.clientWidth + 1,
        `${name}: no horizontal overflow`,
      );
      const filename = `07-post-action-${String(name).toLowerCase()}-${viewport.width}.png`;
      const path = join(screenshotsDirectory, filename);
      await page.screenshot({ path, fullPage: false });
      result.screenshots.push({
        filename,
        sha256: createHash("sha256")
          .update(await readFile(path))
          .digest("hex"),
      });
      result.engines.push({
        name,
        version: browser.version(),
        viewport,
        postId,
        initial,
        changed,
        restored: initial,
        ...dimensions,
      });
      await context.close();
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
    join(resultsDirectory, "cross-browser-action.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
}
