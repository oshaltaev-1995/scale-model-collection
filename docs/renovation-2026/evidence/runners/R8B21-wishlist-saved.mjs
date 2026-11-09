import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const itemId = process.env.SMC_R8B21_ITEM_ID;
const evidenceDir = process.env.SMC_R8B21_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B21_RESULT_PATH;
if (!appRoot || !origin || !itemId || !evidenceDir || !resultPath) {
  throw new Error("R8B2.1 Wishlist runner environment is incomplete");
}

const { chromium } = createRequire(join(appRoot, "frontend", "package.json"))(
  "playwright",
);
const gateway = new URL(origin).origin;

function check(value, message) {
  if (!value) throw new Error(message);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(gateway)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  return { Origin: gateway, "X-XSRF-TOKEN": token ?? "" };
}

async function login(context) {
  check(
    (await context.request.get(`${gateway}/api/v1/auth/csrf`)).status() === 200,
    "csrf",
  );
  const response = await context.request.post(`${gateway}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: {
      email: "r2b2c-ordinary@example.com",
      password: "bounded R2B2C browser passphrase",
    },
  });
  check(response.status() === 200, `login ${response.status()}`);
}

async function allSaved(context) {
  const rows = [];
  const statuses = [];
  let cursor = null;
  do {
    const url = new URL(`${gateway}/api/v1/saved/unified`);
    url.searchParams.set("kind", "all");
    url.searchParams.set("limit", "48");
    if (cursor) url.searchParams.set("cursor", cursor);
    const response = await context.request.get(url.toString());
    statuses.push(response.status());
    check(response.status() === 200, `Saved aggregate ${response.status()}`);
    const body = await response.json();
    rows.push(...body.items);
    cursor = body.next_cursor;
  } while (cursor);
  return {
    statuses,
    rows,
    keys: rows.map((row) => `${row.source}:${row.saved_id}`).sort(),
  };
}

const browser = await chromium.launch({ headless: true });
const result = { status: "RUNNING" };
try {
  const context = await browser.newContext();
  await login(context);
  const catalogue = await context.request.get(
    `${gateway}/api/v1/catalogue/items/${itemId}`,
  );
  check(catalogue.status() === 200, `catalogue item ${catalogue.status()}`);
  const modelName = (await catalogue.json()).name;
  const before = await allSaved(context);

  const page = await context.newPage();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${origin}/catalogue/items/${itemId}`);
  await page.getByRole("button", { name: "Add to Wishlist" }).click();
  await page.getByRole("button", { name: "In Wishlist" }).waitFor();
  await page.goto(`${origin}/wishlist`);
  await page.getByText(modelName, { exact: true }).first().waitFor();

  const aggregateResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/saved/unified") &&
      response.status() === 200,
  );
  await page.goto(`${origin}/saved?kind=all`);
  const settled = await aggregateResponse;
  check(
    settled.status() === 200,
    "Saved UI aggregate did not settle successfully",
  );
  await page.locator("main").waitFor({ state: "visible" });
  await page.waitForFunction(
    () => !document.querySelector('[aria-busy="true"]'),
  );
  check(
    (await page.getByText(modelName, { exact: true }).count()) === 0,
    "Wishlist Catalogue model appeared in Saved UI",
  );

  const after = await allSaved(context);
  check(
    JSON.stringify(after.keys) === JSON.stringify(before.keys),
    `Saved relationships changed: ${JSON.stringify({ before: before.keys, after: after.keys })}`,
  );
  check(
    !JSON.stringify(after.rows).includes(itemId) &&
      !JSON.stringify(after.rows).includes(modelName),
    "Wishlist Catalogue identity leaked into Saved aggregate",
  );

  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({
    path: join(
      evidenceDir,
      "01-wishlist-absent-from-settled-saved-en-light-390.png",
    ),
    fullPage: false,
  });

  await page.goto(`${origin}/catalogue/items/${itemId}`);
  await page.getByRole("button", { name: "In Wishlist" }).click();
  await page.getByRole("button", { name: "Add to Wishlist" }).waitFor();

  Object.assign(result, {
    status: "PASS",
    catalogue_item_id: itemId,
    catalogue_item_name: modelName,
    saved_before: {
      request_statuses: before.statuses,
      relationship_keys: before.keys,
    },
    saved_ui_response_status: settled.status(),
    saved_after: {
      request_statuses: after.statuses,
      relationship_keys: after.keys,
    },
    relationship_set_unchanged: true,
    wishlist_removed: true,
  });
  await context.close();
} finally {
  await browser.close();
}

await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2.1 Wishlist/Saved separation: ${JSON.stringify(result)}`);
