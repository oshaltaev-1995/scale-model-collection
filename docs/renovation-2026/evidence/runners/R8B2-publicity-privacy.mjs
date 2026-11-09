import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B2_APP_ROOT;
const evidenceRoot = process.env.R8B2_EVIDENCE_ROOT;
const privacyInput = process.env.R8B2_PRIVACY_INPUT;
const origin = process.env.R8B2_ORIGIN ?? "http://127.0.0.1:14360";
if (!appRoot || !evidenceRoot || !privacyInput)
  throw new Error("R8B2 runner env is incomplete");

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots");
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
const results = { status: "RUNNING", checks: [], effects: {}, screenshots: [] };

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  results.checks.push(label);
}

async function waitUntil(read, predicate, label) {
  const start = Date.now();
  let current;
  while (Date.now() - start < 30_000) {
    current = await read();
    if (predicate(current)) return current;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`Timed out: ${label}; last=${JSON.stringify(current)}`);
}

async function login(context, email) {
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  check(response.status() === 200, `${email}: real login accepted`);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (row) => row.name === "XSRF-TOKEN",
  )?.value;
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function capture(page, name) {
  await page.screenshot({ path: join(screenshots, name), fullPage: false });
  results.screenshots.push(name);
}

async function setTheme(page, theme) {
  await page.evaluate((value) => {
    localStorage.setItem("oma-verstas.theme", value);
    document.documentElement.setAttribute("data-theme", value);
  }, theme);
}

async function noOverflow(page, label) {
  const size = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(size.scroll <= size.client + 1, label);
}

async function setProfileActive(page, active) {
  await page.goto(`${origin}/en/profile`);
  const name = active ? "Make profile visible" : "Hide profile";
  if (active) await page.locator('input[name="consentConfirmed"]').check();
  const button = page
    .locator("main")
    .getByRole("button", { name, exact: true });
  await button.waitFor({ state: "visible" });
  const [response] = await Promise.all([
    page.waitForResponse(
      (row) =>
        row.url().endsWith("/api/v1/public-profile") &&
        row.request().method() === "PATCH",
    ),
    button.click(),
  ]);
  check(response.status() === 200, `profile active=${active} persisted`);
}

async function setItemVisibility(page, visibility) {
  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  const select = page.locator("#item-visibility");
  await select.waitFor({ state: "visible" });
  if ((await select.inputValue()) !== visibility) {
    const response = page.waitForResponse(
      (row) =>
        row.url().endsWith(`/api/v1/privacy/items/${itemId}`) &&
        row.request().method() === "PUT",
    );
    await select.selectOption(visibility);
    check(
      (await response).status() === 200,
      `item visibility=${visibility} persisted`,
    );
  }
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
  if ((await select.inputValue()) !== visibility) {
    const response = page.waitForResponse(
      (row) =>
        row.url().endsWith(`/api/v1/privacy/collections/${collectionId}`) &&
        row.request().method() === "PUT",
    );
    await select.selectOption(visibility);
    check(
      (await response).status() === 200,
      `collection visibility=${visibility} persisted`,
    );
  }
}

async function status(context, path) {
  return (await context.request.get(`${origin}${path}`)).status();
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

  await setItemVisibility(page, "private");
  await setCollectionVisibility(page, "private");
  await setProfileActive(page, false);
  check(
    (await status(guest, `/api/v1/public-profiles/${handle}`)) === 404,
    "guest profile private",
  );
  check(
    (await status(
      viewer,
      `/api/v1/public-profiles/${handle}/items/${itemId}`,
    )) === 404,
    "other participant cannot read private item",
  );

  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  const createLink = page
    .locator("main")
    .getByRole("button", { name: "Create share link", exact: true });
  await createLink.click();
  const shareInput = page.locator("#item-share-url");
  await shareInput.waitFor({ state: "visible" });
  const shareUrl = await shareInput.inputValue();
  const sharePath = new URL(shareUrl, origin).pathname;
  const shareToken = sharePath.split("/").at(-1);
  const shareApiPath = `/api/v1/shared/${shareToken}`;
  check(
    (await status(guest, shareApiPath)) === 200,
    "private item share link independently readable",
  );
  results.effects.share_url_sha256 = createHash("sha256")
    .update(shareUrl)
    .digest("hex");
  await setTheme(page, "light");
  await capture(page, "r8b2-01-private-item-share-en-light-1440.png");

  await setProfileActive(page, true);
  await setCollectionVisibility(page, "public");
  await setItemVisibility(page, "public");
  const publicProfileResponse = await guest.request.get(
    `${origin}/api/v1/public-profiles/${handle}`,
  );
  const publicCollectionResponse = await viewer.request.get(
    `${origin}/api/v1/public-profiles/${handle}/collections/${collectionSlug}`,
  );
  const publicItemResponse = await guest.request.get(
    `${origin}/api/v1/public-profiles/${handle}/items/${itemId}`,
  );
  check(
    publicProfileResponse.status() === 200,
    "guest reads activated public profile",
  );
  check(
    publicCollectionResponse.status() === 200,
    "participant reads public collection",
  );
  check(publicItemResponse.status() === 200, "guest reads exact public item");

  const ownerItemResponse = await owner.request.get(
    `${origin}/api/v1/items/${itemId}`,
  );
  check(ownerItemResponse.status() === 200, "owner reads owner-only item DTO");
  const publicProfile = await publicProfileResponse.json();
  const publicItem = await publicItemResponse.json();
  const ownerItem = await ownerItemResponse.json();
  check(
    JSON.stringify(publicProfile).includes(privateMarker) === false,
    "profile has no marker",
  );
  check(
    JSON.stringify(publicItem).includes(privateMarker) === false,
    "public item has no marker",
  );
  check(
    JSON.stringify(ownerItem).includes(privateMarker),
    "owner item retains private marker",
  );

  const ownerPaths = [];
  function collect(value, prefix = "") {
    if (Array.isArray(value)) {
      if (prefix) ownerPaths.push(`${prefix}[]`);
      for (const nested of value) collect(nested, `${prefix}[]`);
    } else if (value !== null && typeof value === "object") {
      for (const [key, nested] of Object.entries(value)) {
        const path = prefix ? `${prefix}.${key}` : key;
        ownerPaths.push(path);
        collect(nested, path);
      }
    }
  }
  collect(ownerItem);
  await writeFile(
    privacyInput,
    `${JSON.stringify({
      privateMarker,
      ownerItemAllowedPaths: [...new Set(ownerPaths)],
      real: { publicProfile, publicItem, ownerItem },
    })}\n`,
  );

  const guestPage = await guest.newPage();
  await guestPage.goto(`${origin}/ru/u/${handle}/items/${itemId}`);
  await setTheme(guestPage, "dark");
  await noOverflow(
    guestPage,
    "public item has no horizontal overflow at 390 px",
  );
  await capture(guestPage, "r8b2-02-public-item-guest-ru-dark-390.png");

  await setItemVisibility(page, "private");
  await setCollectionVisibility(page, "private");
  await setProfileActive(page, false);
  check(
    (await status(
      guest,
      `/api/v1/public-profiles/${handle}/items/${itemId}`,
    )) === 404,
    "old canonical item URL closes after revoke",
  );
  check(
    (await status(
      viewer,
      `/api/v1/public-profiles/${handle}/collections/${collectionSlug}`,
    )) === 404,
    "linked public collection surface closes after revoke",
  );
  check(
    (await status(guest, shareApiPath)) === 200,
    "independent share link remains active",
  );

  await page.goto(`${origin}/en/items/${itemId}`);
  await page.getByText("Visibility & sharing", { exact: true }).click();
  const revoke = page
    .locator("main")
    .getByRole("button", { name: "Revoke link", exact: true });
  await revoke.click();
  await waitUntil(
    () => status(guest, shareApiPath),
    (value) => value === 404,
    "share revoke",
  );
  check(
    (await status(guest, shareApiPath)) === 404,
    "old share URL closes after explicit revoke",
  );
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, "dark");
  await noOverflow(
    page,
    "revoked sharing state has no horizontal overflow at 320 px",
  );
  await capture(page, "r8b2-03-revoked-sharing-en-dark-320.png");

  results.status = "PASS";
  results.effects = {
    ...results.effects,
    canonical_profile_after_revoke: 404,
    canonical_collection_after_revoke: 404,
    canonical_item_after_revoke: 404,
    share_after_revoke: 404,
  };
  await writeFile(
    join(resultsDirectory, "publicity-privacy.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  await owner.close();
  await viewer.close();
  await guest.close();
} finally {
  await browser.close();
}
