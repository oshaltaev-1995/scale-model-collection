import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const ruOrigin = process.env.SMC_E2E_RU_ORIGIN;
const evidenceDir = process.env.SMC_R8B2_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B2_RESULT_PATH;
if (!appRoot || !origin || !ruOrigin || !evidenceDir || !resultPath) {
  throw new Error(
    "SMC_APP_ROOT, origins, evidence and result paths are required",
  );
}

const requireFromFrontend = createRequire(
  join(appRoot, "frontend", "package.json"),
);
const { chromium } = requireFromFrontend("playwright");
const gatewayOrigin = new URL(origin).origin;
const password = "bounded R2B2C browser passphrase";
const existingBatchId = process.env.SMC_R8B2_BATCH_ID ?? "";

function check(value, message) {
  if (!value) throw new Error(message);
}

async function login(context, email) {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  check(csrf.status() === 200, `csrf failed for ${email}: ${csrf.status()}`);
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(token, `csrf cookie missing for ${email}`);
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/auth/login`,
    {
      headers: { Origin: gatewayOrigin, "X-XSRF-TOKEN": token },
      data: { email, password },
    },
  );
  check(
    response.status() === 200,
    `login failed for ${email}: ${response.status()}`,
  );
}

async function screenshot(page, name) {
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
    `horizontal overflow: ${JSON.stringify(widths)}`,
  );
}

const browser = await chromium.launch({ headless: true });
const results = { passed: [], denied: {}, batchId: null };
try {
  const context = await browser.newContext();
  await login(context, "r2b2c-owner@example.com");
  const page = await context.newPage();
  await page.setViewportSize({ width: 1440, height: 1000 });
  if (existingBatchId) {
    results.batchId = existingBatchId;
    await page.goto(
      `${origin}/catalogue/media-review?q=R2C2%20Batch&batch=${encodeURIComponent(existingBatchId)}`,
    );
  } else {
    await page.goto(`${origin}/catalogue/media-review?q=R2C2%20Batch`);
    const cards = page.locator(".review-card");
    await cards.first().waitFor({ state: "visible", timeout: 30_000 });
    check(
      (await cards.count()) === 3,
      `expected 3 batch cards, got ${await cards.count()}`,
    );
    for (const name of [
      "R2C2 Batch Ready",
      "R2C2 Batch Current",
      "R2C2 Batch Blocked",
    ]) {
      const card = cards.filter({ hasText: name });
      await card.getByRole("checkbox", { name: "Select model" }).check();
    }
    await page.getByRole("button", { name: "Preview readiness" }).click();
    const preview = page.locator(".batch-preview");
    await preview.waitFor({ state: "visible" });
    const previewText = await preview.innerText();
    for (const expected of [
      "Ready:2",
      "Blocked:1",
      "Already published:1",
      "No image is selected.",
    ]) {
      check(
        previewText
          .replaceAll(/\s+/g, "")
          .includes(expected.replaceAll(/\s+/g, "")),
        `preview missing ${expected}`,
      );
    }
    await noOverflow(page);
    await screenshot(page, "01-owner-batch-preview-en-light-1440.png");

    const publish = preview.getByRole("button", { name: "Publish: 1" });
    await publish.click();
    const dialog = page.getByRole("dialog", {
      name: "Publish selected images?",
    });
    await dialog.waitFor({ state: "visible" });
    await screenshot(page, "02-owner-batch-confirm-en-light-1440.png");
    const accepted = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        /\/batch-publications$/u.test(response.url()) &&
        response.status() === 202,
    );
    await dialog.getByRole("button", { name: "Confirm publication" }).click();
    const response = await accepted;
    const acceptedBody = await response.json();
    results.batchId = acceptedBody.id;
    check(results.batchId, "batch id missing");
    await page.reload();
  }
  await page
    .getByRole("heading", { name: "Batch complete" })
    .waitFor({ timeout: 90_000 });
  const progress = page.locator(".batch-progress");
  const progressText = await progress.innerText();
  for (const expected of [
    "3/3",
    "Published:1",
    "Alreadycurrent:1",
    "Blocked:1",
  ]) {
    check(
      progressText.replaceAll(/\s+/g, "").includes(expected),
      `result missing ${expected}: ${progressText}`,
    );
  }
  results.passed.push(
    "one Owner confirmation produced independent 1 published / 1 current / 1 blocked results",
  );
  await screenshot(page, "03-owner-batch-results-en-light-1440.png");

  await page.evaluate(() => localStorage.setItem("oma-verstas.theme", "dark"));
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(
    `${ruOrigin}/catalogue/media-review?q=R2C2%20Batch&batch=${encodeURIComponent(results.batchId)}`,
  );
  await page.getByRole("heading", { name: "Пакет завершён" }).waitFor();
  await page.locator(".batch-progress").scrollIntoViewIfNeeded();
  await noOverflow(page);
  await screenshot(page, "04-owner-batch-results-ru-dark-320.png");
  results.passed.push("RU dark 320 batch result has no horizontal overflow");

  for (const [role, email, expected] of [
    ["reviewer", "r2b2c-reviewer@example.com", 200],
    ["ordinary", "r2b2c-ordinary@example.com", 403],
  ]) {
    const roleContext = await browser.newContext();
    await login(roleContext, email);
    const roleResponse = await roleContext.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications/${results.batchId}`,
    );
    results.denied[role] = roleResponse.status();
    check(
      roleResponse.status() === expected,
      `${role} batch history status ${roleResponse.status()} != ${expected}`,
    );
    await roleContext.close();
  }
  const guestContext = await browser.newContext();
  const guestResponse = await guestContext.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications/${results.batchId}`,
  );
  results.denied.guest = guestResponse.status();
  check(
    guestResponse.status() === 401,
    `guest batch history status ${guestResponse.status()} != 401`,
  );
  await guestContext.close();
  results.passed.push(
    "Reviewer read-only history allowed; ordinary and guest denied",
  );
  await context.close();
} finally {
  await browser.close();
}

await mkdir(new URL(".", `file://${resultPath}`).pathname, { recursive: true });
await writeFile(resultPath, `${JSON.stringify(results, null, 2)}\n`, "utf8");
console.log(`PASS R8B2 Owner batch: ${JSON.stringify(results)}`);
