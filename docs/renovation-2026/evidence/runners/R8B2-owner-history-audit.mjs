import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const evidenceDir = process.env.SMC_R8B2_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B2_RESULT_PATH;
const itemId = process.env.SMC_R8B2_ITEM_ID;
if (!appRoot || !origin || !evidenceDir || !resultPath || !itemId)
  throw new Error("R8B2 env incomplete");
const { chromium } = createRequire(join(appRoot, "frontend", "package.json"))(
  "playwright",
);
const gateway = new URL(origin).origin;
const password = "bounded R2B2C browser passphrase";

function check(value, message) {
  if (!value) throw new Error(message);
}
async function login(context) {
  check(
    (await context.request.get(`${gateway}/api/v1/auth/csrf`)).status() === 200,
    "csrf failed",
  );
  const token = (await context.cookies(gateway)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(token, "csrf token missing");
  const response = await context.request.post(`${gateway}/api/v1/auth/login`, {
    headers: { Origin: gateway, "X-XSRF-TOKEN": token },
    data: { email: "r2b2c-owner@example.com", password },
  });
  check(response.status() === 200, `login ${response.status()}`);
}
async function shot(page, name) {
  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({ path: join(evidenceDir, name), fullPage: false });
}
async function noOverflow(page) {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    widths.scroll <= widths.client + 1,
    `overflow ${JSON.stringify(widths)}`,
  );
}

const browser = await chromium.launch({ headless: true });
const result = { itemId, timeline: {}, audit: {} };
try {
  const context = await browser.newContext();
  await login(context);
  const page = await context.newPage();
  await page.setViewportSize({ width: 1440, height: 1000 });
  const timelineResponse = page.waitForResponse(
    (response) =>
      response
        .url()
        .includes(`/api/v1/catalogue/review/items/${itemId}/timeline`) &&
      response.status() === 200,
  );
  await page.goto(`${origin}/catalogue/manage/items/${itemId}?history=1`);
  const timeline = page.locator("app-catalogue-timeline-panel");
  await timeline.waitFor({ state: "visible", timeout: 30_000 });
  const timelineBody = await timelineResponse;
  const timelineJson = await timelineBody.json();
  check(timelineJson.items.length > 0, "timeline has no events");
  result.timeline = {
    eventCount: timelineJson.items.length,
    families: [...new Set(timelineJson.items.map((event) => event.family))],
  };
  await timeline.scrollIntoViewIfNeeded();
  await noOverflow(page);
  await shot(page, "01-quick-publish-timeline-en-light-1440.png");

  await page.goto(
    `${origin}/catalogue/media-review?view=images&q=R2B2C%20Quick`,
  );
  const cards = page.locator("app-catalogue-media-audit-panel .candidate-card");
  await cards.first().waitFor({ state: "visible", timeout: 30_000 });
  const imageCount = await cards.count();
  check(imageCount > 0, "media audit has no quick-publish candidates");
  result.audit.images = imageCount;
  await noOverflow(page);
  await shot(page, "02-quick-publish-media-audit-en-light-1440.png");

  await page.getByRole("button", { name: "History" }).click();
  const history = page.locator(".history-card");
  await history.first().waitFor({ state: "visible", timeout: 30_000 });
  const historyCount = await history.count();
  check(historyCount > 0, "media audit history has no quick-publish events");
  result.audit.history = historyCount;
  await page.evaluate(() => localStorage.setItem("oma-verstas.theme", "dark"));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await history.first().waitFor({ state: "visible", timeout: 30_000 });
  await noOverflow(page);
  await shot(page, "03-quick-publish-media-history-en-dark-390.png");
  await context.close();
} finally {
  await browser.close();
}
await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2 Owner timeline/audit: ${JSON.stringify(result)}`);
