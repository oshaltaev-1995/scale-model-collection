import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const evidenceRoot = process.env.SMC_R8B21_EVIDENCE_ROOT;
const dtoInput = process.env.SMC_R8B21_DTO_INPUT;
if (!appRoot || !origin || !evidenceRoot || !dtoInput) {
  throw new Error("R8B2.1 publicity runner environment is incomplete");
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots", "publicity");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshots, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const targetEmail = "r5b-target@example.com";
const viewerEmail = "r5b-viewer@example.com";
const password = "bounded R5B browser passphrase";
const collectionId = "75b00000-0000-4000-8000-000000000002";
const itemId = "75b00000-0000-4000-8000-000000000003";
const handle = "r5b-target";
const collectionSlug = "r5b-public-collection";
const privateMarker = "R5B PRIVATE ITEM SENTINEL";

const canonical = {
  profile: `/api/v1/public-profiles/${handle}`,
  collection: `/api/v1/public-profiles/${handle}/collections/${collectionSlug}`,
  item: `/api/v1/public-profiles/${handle}/items/${itemId}`,
};

const expected = {
  initial_public: { profile: 200, collection: 200, item: 200, share: 200 },
  item_private: { profile: 200, collection: 200, item: 404, share: 200 },
  collection_private: { profile: 200, collection: 404, item: 404, share: 200 },
  profile_inactive: { profile: 404, collection: 404, item: 404, share: 200 },
  profile_active_only: { profile: 200, collection: 404, item: 404, share: 200 },
  collection_public_item_private: {
    profile: 200,
    collection: 200,
    item: 404,
    share: 200,
  },
  item_public: { profile: 200, collection: 200, item: 200, share: 200 },
  item_private_again: { profile: 200, collection: 200, item: 404, share: 200 },
  collection_private_again: {
    profile: 200,
    collection: 404,
    item: 404,
    share: 200,
  },
  profile_inactive_again: {
    profile: 404,
    collection: 404,
    item: 404,
    share: 200,
  },
  share_revoked: { profile: 404, collection: 404, item: 404, share: 404 },
};

const result = {
  status: "RUNNING",
  matrix_contract: expected,
  observations: [],
  effects: {},
  screenshots: [],
};

function check(condition, message) {
  if (!condition) throw new Error(message);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (row) => row.name === "XSRF-TOKEN",
  )?.value;
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function login(context, email) {
  check(
    (await context.request.get(`${origin}/api/v1/auth/csrf`)).status() === 200,
    `csrf failed for ${email}`,
  );
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  check(response.status() === 200, `login ${email}: ${response.status()}`);
}

async function setProfileActive(page, active) {
  await page.goto(`${origin}/en/profile`);
  const name = active ? "Make profile visible" : "Hide profile";
  if (active) await page.locator('input[name="consentConfirmed"]').check();
  const button = page
    .locator("main")
    .getByRole("button", { name, exact: true });
  await button.waitFor({ state: "visible" });
  const response = page.waitForResponse(
    (row) =>
      row.url().endsWith("/api/v1/public-profile") &&
      row.request().method() === "PATCH",
  );
  await button.click();
  check(
    (await response).status() === 200,
    `profile active=${active} was not persisted`,
  );
}

async function setItemVisibility(page, visibility) {
  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  const select = page.locator("#item-visibility");
  await select.waitFor({ state: "visible" });
  if ((await select.inputValue()) === visibility) return;
  const response = page.waitForResponse(
    (row) =>
      row.url().endsWith(`/api/v1/privacy/items/${itemId}`) &&
      row.request().method() === "PUT",
  );
  await select.selectOption(visibility);
  check(
    (await response).status() === 200,
    `item visibility=${visibility} was not persisted`,
  );
}

async function setCollectionVisibility(page, visibility) {
  await page.goto(
    `${origin}/en/collections?collection=${collectionId}&section=collection`,
  );
  await page
    .locator("main")
    .getByRole("button", { name: "Settings", exact: true })
    .click();
  const select = page.locator("#collection-visibility");
  await select.waitFor({ state: "visible" });
  if ((await select.inputValue()) === visibility) return;
  const response = page.waitForResponse(
    (row) =>
      row.url().endsWith(`/api/v1/privacy/collections/${collectionId}`) &&
      row.request().method() === "PUT",
  );
  await select.selectOption(visibility);
  check(
    (await response).status() === 200,
    `collection visibility=${visibility} was not persisted`,
  );
}

async function observe(step, contexts, shareApiPath) {
  const contract = expected[step];
  for (const [role, context] of Object.entries(contexts)) {
    for (const [resource, path] of Object.entries({
      ...canonical,
      share: shareApiPath,
    })) {
      const observed = (await context.request.get(`${origin}${path}`)).status();
      const wanted = contract[resource];
      result.observations.push({
        step,
        role,
        resource,
        expected: wanted,
        observed,
      });
      check(
        observed === wanted,
        `${step}/${role}/${resource}: ${observed} != ${wanted}`,
      );
    }
  }
}

async function maskShareField(page) {
  const input = page.locator("#item-share-url");
  if ((await input.count()) === 0) return;
  await input.evaluate((node) => {
    node.value = "https://masked.invalid/shared/[redacted]";
    node.setAttribute("value", "https://masked.invalid/shared/[redacted]");
  });
}

async function capture(page, name) {
  await page.screenshot({ path: join(screenshots, name), fullPage: false });
  result.screenshots.push(name);
}

const browser = await chromium.launch({ headless: true });
try {
  const owner = await browser.newContext({
    viewport: { width: 1440, height: 900 },
  });
  const viewer = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const guest = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  await login(owner, targetEmail);
  await login(viewer, viewerEmail);
  const page = await owner.newPage();
  page.on("dialog", (dialog) => dialog.accept());

  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  await page
    .getByRole("button", { name: "Create share link", exact: true })
    .click();
  const shareInput = page.locator("#item-share-url");
  await shareInput.waitFor({ state: "visible" });
  const shareUrl = await shareInput.inputValue();
  const sharePath = new URL(shareUrl, origin).pathname;
  const shareToken = sharePath.split("/").at(-1);
  const shareApiPath = `/api/v1/shared/${shareToken}`;
  result.effects.share_url_sha256 = createHash("sha256")
    .update(shareUrl)
    .digest("hex");
  await maskShareField(page);
  await capture(page, "01-initial-public-share-masked-en-light-1440.png");

  const independent = { guest, participant: viewer };
  await observe("initial_public", independent, shareApiPath);
  await setItemVisibility(page, "private");
  await observe("item_private", independent, shareApiPath);
  await setCollectionVisibility(page, "private");
  await observe("collection_private", independent, shareApiPath);
  await setProfileActive(page, false);
  await observe("profile_inactive", independent, shareApiPath);

  await setProfileActive(page, true);
  await observe("profile_active_only", independent, shareApiPath);
  await setCollectionVisibility(page, "public");
  await observe("collection_public_item_private", independent, shareApiPath);
  await setItemVisibility(page, "public");
  await observe("item_public", independent, shareApiPath);

  const publicProfileResponse = await guest.request.get(
    `${origin}${canonical.profile}`,
  );
  const publicItemResponse = await guest.request.get(
    `${origin}${canonical.item}`,
  );
  const ownerItemResponse = await owner.request.get(
    `${origin}/api/v1/items/${itemId}`,
  );
  check(
    publicProfileResponse.status() === 200,
    "public profile DTO unavailable",
  );
  check(publicItemResponse.status() === 200, "public item DTO unavailable");
  check(ownerItemResponse.status() === 200, "owner item DTO unavailable");
  const real = {
    publicProfile: await publicProfileResponse.json(),
    publicItem: await publicItemResponse.json(),
    ownerItem: await ownerItemResponse.json(),
  };
  check(
    !JSON.stringify(real.publicProfile).includes(privateMarker),
    "profile leaked marker",
  );
  check(
    !JSON.stringify(real.publicItem).includes(privateMarker),
    "public item leaked marker",
  );
  check(
    JSON.stringify(real.ownerItem).includes(privateMarker),
    "owner item lost marker control",
  );
  await writeFile(
    dtoInput,
    `${JSON.stringify({ privateMarker, real }, null, 2)}\n`,
  );

  const guestPage = await guest.newPage();
  await guestPage.goto(`${origin}/ru/u/${handle}/items/${itemId}`);
  await guestPage
    .getByRole("heading", { name: "R5B physical saved model" })
    .waitFor({ state: "visible" });
  await guestPage.evaluate(() => {
    localStorage.setItem("oma-verstas.theme", "dark");
    document.documentElement.setAttribute("data-theme", "dark");
  });
  await capture(guestPage, "02-item-public-guest-ru-dark-390.png");

  await setItemVisibility(page, "private");
  await observe("item_private_again", independent, shareApiPath);
  await setCollectionVisibility(page, "private");
  await observe("collection_private_again", independent, shareApiPath);
  await setProfileActive(page, false);
  await observe("profile_inactive_again", independent, shareApiPath);

  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  await maskShareField(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await capture(page, "03-profile-revoked-share-active-en-light-390.png");
  await page.getByRole("button", { name: "Revoke link", exact: true }).click();
  await observe("share_revoked", independent, shareApiPath);
  await page.setViewportSize({ width: 320, height: 760 });
  await page.evaluate(() => {
    localStorage.setItem("oma-verstas.theme", "dark");
    document.documentElement.setAttribute("data-theme", "dark");
  });
  await capture(page, "04-share-revoked-en-dark-320.png");

  result.status = "PASS";
  result.effects.observation_count = result.observations.length;
  await writeFile(
    join(resultsDirectory, "publicity-step-matrix.json"),
    `${JSON.stringify(result, null, 2)}\n`,
  );
  await owner.close();
  await viewer.close();
  await guest.close();
} finally {
  await browser.close();
}

console.log(
  `PASS R8B2.1 publicity matrix: ${result.observations.length} observed independent requests`,
);
