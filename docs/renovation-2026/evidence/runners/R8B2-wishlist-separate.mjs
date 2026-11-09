import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const itemId = process.env.SMC_R8B2_ITEM_ID;
const evidenceDir = process.env.SMC_R8B2_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B2_RESULT_PATH;
if (!appRoot || !origin || !itemId || !evidenceDir || !resultPath)
  throw new Error("R8B2 env incomplete");
const { chromium } = createRequire(join(appRoot, "frontend", "package.json"))(
  "playwright",
);
const gateway = new URL(origin).origin;
function check(value, message) {
  if (!value) throw new Error(message);
}

const browser = await chromium.launch({ headless: true });
const result = {};
try {
  const context = await browser.newContext();
  check(
    (await context.request.get(`${gateway}/api/v1/auth/csrf`)).status() === 200,
    "csrf failed",
  );
  const token = (await context.cookies(gateway)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  const login = await context.request.post(`${gateway}/api/v1/auth/login`, {
    headers: { Origin: gateway, "X-XSRF-TOKEN": token ?? "" },
    data: {
      email: "r2b2c-ordinary@example.com",
      password: "bounded R2B2C browser passphrase",
    },
  });
  check(login.status() === 200, `login ${login.status()}`);
  const dto = await context.request.get(
    `${gateway}/api/v1/catalogue/items/${itemId}`,
  );
  check(dto.status() === 200, `public item ${dto.status()}`);
  const modelName = (await dto.json()).name;
  const page = await context.newPage();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${origin}/catalogue/items/${itemId}`);
  const add = page.getByRole("button", { name: "Add to Wishlist" });
  await add.click();
  await page.getByRole("button", { name: "In Wishlist" }).waitFor();
  await page.goto(`${origin}/wishlist`);
  await page.getByText(modelName, { exact: true }).first().waitFor();
  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({
    path: join(evidenceDir, "01-wishlist-separate-en-light-390.png"),
    fullPage: false,
  });
  await page.goto(`${origin}/saved?kind=all`);
  check(
    (await page.getByText(modelName, { exact: true }).count()) === 0,
    "Wishlist item leaked into Saved",
  );
  result.wishlistContainsModel = true;
  result.savedDoesNotContainCatalogueWishlist = true;
  await page.goto(`${origin}/catalogue/items/${itemId}`);
  await page.getByRole("button", { name: "In Wishlist" }).click();
  await page.getByRole("button", { name: "Add to Wishlist" }).waitFor();
  result.cleanupRemovedWishlist = true;
  await context.close();
} finally {
  await browser.close();
}
await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2 Wishlist separation: ${JSON.stringify(result)}`);
