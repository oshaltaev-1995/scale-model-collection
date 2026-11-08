import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B11_APP_ROOT;
const evidenceRoot = process.env.R8B11_EVIDENCE_ROOT;
const fixturePassword = process.env.R8B11_FIXTURE_PASSWORD;
const origin = process.env.R8B11_ORIGIN ?? "http://127.0.0.1:14359";
const backend = process.env.R8B11_BACKEND ?? "http://127.0.0.1:18159";

if (!appRoot || !evidenceRoot || !fixturePassword) {
  throw new Error(
    "R8B11_APP_ROOT, R8B11_EVIDENCE_ROOT and R8B11_FIXTURE_PASSWORD are required",
  );
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshots, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const ownerEmail = "r3b-owner@example.com";
const intruderEmail = "r3b-intruder@example.com";
const ownerCollectionId = "73b00000-0000-4000-8000-000000000002";
const intruderCollectionId = "73b00000-0000-4000-8000-000000000004";
const linkedItemId = "73b00000-0000-4000-8000-00000000000c";
const secondItemId = "73b00000-0000-4000-8000-00000000000f";
const catalogueMediaId = "73b00000-0000-4000-8000-00000000000b";
const expectedForeignCollectionName = "R3B other collection";
const uniquePrivateFilename = "r8b11-linked-private-photo.png";
const uniquePrivateLabel = "R8B11 PRIVATE LINKED ITEM";

const results = {
  runner: "R8B11-collector-gaps.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  checks: [],
  stories: {},
  defects: [],
  status: "RUNNING",
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  results.checks.push(label);
}

async function waitForHttp(url) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out waiting for ${new URL(url).origin}`);
}

async function waitUntil(read, predicate, label, timeout = 90_000) {
  const started = Date.now();
  let current;
  while (Date.now() - started < timeout) {
    current = await read();
    if (predicate(current)) return current;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out: ${label}; last=${JSON.stringify(current)}`);
}

async function loadedImage(scope, label) {
  const image = scope.locator("img").first();
  await image.waitFor({ state: "visible", timeout: 30_000 });
  await waitUntil(
    () =>
      image.evaluate(
        (node) =>
          node instanceof HTMLImageElement &&
          node.complete &&
          node.naturalWidth > 0,
      ),
    Boolean,
    label,
  );
  results.checks.push(label);
}

async function noOverflow(page, label) {
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(dimensions.scroll <= dimensions.client + 1, label);
}

async function capture(page, filename) {
  await page.screenshot({
    path: join(screenshots, filename),
    fullPage: false,
    timeout: 30_000,
  });
}

async function setTheme(page, theme) {
  await page.evaluate((value) => {
    localStorage.setItem("oma-verstas.theme", value);
    document.documentElement.setAttribute("data-theme", value);
  }, theme);
}

async function loginApi(context, email) {
  const csrf = await context.request.get(`${origin}/api/v1/auth/csrf`);
  check(csrf.status() === 200, `${email}: CSRF initialized`);
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password: fixturePassword },
  });
  check(response.status() === 200, `${email}: API login accepted`);
}

async function unsafeHeaders(context) {
  const token = (await context.cookies(origin)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  check(Boolean(token), "unsafe request has session-bound CSRF token");
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}

async function expectStatus(response, expected, label) {
  check(response.status() === expected, `${label}: HTTP ${expected}`);
  return response;
}

async function getJson(context, path, expected = 200) {
  const response = await context.request.get(`${origin}${path}`);
  await expectStatus(
    response,
    expected,
    `GET ${new URL(`${origin}${path}`).pathname}`,
  );
  return response.json();
}

async function createCollection(context, headers, name) {
  const response = await context.request.post(`${origin}/api/v1/collections`, {
    headers,
    data: { name },
  });
  await expectStatus(response, 201, `create collection ${name}`);
  return String((await response.json()).id);
}

async function createItem(context, headers, collectionId, data) {
  const response = await context.request.post(
    `${origin}/api/v1/collections/${collectionId}/items`,
    { headers, data },
  );
  await expectStatus(response, 201, `create item ${data.name}`);
  return String((await response.json()).id);
}

async function putAcquisition(context, headers, itemId, data) {
  const response = await context.request.put(
    `${origin}/api/v1/items/${itemId}/acquisition`,
    {
      headers,
      data: {
        acquisition_type: "purchase",
        date: {
          start: "2026-11-09",
          end: null,
          precision: "exact_day",
          display_text: "2026-11-09",
        },
        seller_name: data.seller,
        source: "R8B1.1 isolated fixture",
        price: data.price,
        currency: data.currency,
      },
    },
  );
  await expectStatus(response, 200, `record acquisition for ${itemId}`);
}

function sha256(value) {
  return createHash("sha256").update(value).digest("hex");
}

function collectFieldNames(value, into = []) {
  if (Array.isArray(value)) {
    for (const row of value) collectFieldNames(row, into);
    return into;
  }
  if (value !== null && typeof value === "object") {
    for (const [key, nested] of Object.entries(value)) {
      into.push(key);
      collectFieldNames(nested, into);
    }
  }
  return into;
}

function collectStrings(value, into = []) {
  if (Array.isArray(value)) {
    for (const row of value) collectStrings(row, into);
    return into;
  }
  if (value !== null && typeof value === "object") {
    for (const nested of Object.values(value)) collectStrings(nested, into);
  } else if (typeof value === "string") {
    into.push(value);
  }
  return into;
}

function assertSafeProjection(value, label) {
  const forbiddenKeys = new Set([
    "storage_key",
    "original_storage_key",
    "quarantine_storage_key",
    "permission_reference",
    "rights_basis",
    "rights_evidence",
    "evidence_note",
    "generation_prompt",
    "provider_payload",
    "worker_payload",
    "research_url",
    "reference_url",
  ]);
  const keys = collectFieldNames(value);
  const forbidden = keys.filter((key) => forbiddenKeys.has(key));
  check(forbidden.length === 0, `${label}: no forbidden nested field names`);
  check(
    !forbiddenKeys.has("deletion_generation_id"),
    `${label}: contractual deletion_generation_id is not treated as storage exposure`,
  );
  const strings = collectStrings(value);
  check(
    !strings.includes(uniquePrivateFilename) &&
      !strings.includes(uniquePrivateLabel),
    `${label}: private media sentinels are absent`,
  );
}

function normalizedRejectedUrl(value) {
  const url = new URL(value);
  const collections = url.searchParams.getAll("collection").sort();
  const otherEntries = [...url.searchParams.entries()].filter(
    ([key]) => key !== "collection",
  );
  return {
    origin: url.origin,
    pathname: url.pathname,
    hash: url.hash,
    otherEntries,
    collections,
    collectionMultiplicity: collections.length,
  };
}

async function syntheticPng(page, label, start, end) {
  const dataUrl = await page.evaluate(
    ({ imageLabel, startColour, endColour }) => {
      const canvas = document.createElement("canvas");
      canvas.width = 960;
      canvas.height = 720;
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Canvas unavailable");
      const gradient = context.createLinearGradient(0, 0, 960, 720);
      gradient.addColorStop(0, startColour);
      gradient.addColorStop(1, endColour);
      context.fillStyle = gradient;
      context.fillRect(0, 0, 960, 720);
      context.fillStyle = "#fffaf0";
      context.font = "bold 52px sans-serif";
      context.textAlign = "center";
      context.fillText(imageLabel, 480, 350);
      return canvas.toDataURL("image/png");
    },
    { imageLabel: label, startColour: start, endColour: end },
  );
  return Buffer.from(dataUrl.split(",")[1] ?? "", "base64");
}

async function navigateFromMobileMenu(page, linkName) {
  await page.locator("#mobile-menu-button").click();
  const navigation = page.locator("#mobile-navigation");
  await navigation.waitFor({ state: "visible" });
  await navigation.getByRole("link", { name: linkName, exact: true }).click();
}

async function storyA(browser) {
  const guestContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const guest = await guestContext.newPage();
  await guest.goto(`${origin}/en`);
  check(
    ["/en", "/en/"].includes(new URL(guest.url()).pathname),
    "A: guest starts at normal public entry",
  );
  await guest.locator("#public-menu-button").click();
  const publicNavigation = guest.locator("#public-navigation");
  await publicNavigation.waitFor({ state: "visible" });
  await publicNavigation
    .getByRole("link", { name: "Catalogue", exact: true })
    .click();
  await guest
    .getByRole("heading", { name: "Catalogue", exact: true })
    .waitFor();
  const modelLink = guest.getByRole("link", {
    name: /R3B reference model/u,
  });
  await modelLink.waitFor({ state: "visible" });
  await capture(guest, "01-a-guest-mobile-catalogue-list-en-light-390.png");
  await modelLink.click();
  await guest.getByRole("heading", { name: "R3B reference model" }).waitFor();
  const detailUrl = guest.url();
  await guest.goBack();
  check(
    new URL(guest.url()).pathname === "/en/catalogue",
    "A: real Back returns to Catalogue",
  );
  await modelLink.waitFor({ state: "visible" });
  await guest.goForward();
  check(guest.url() === detailUrl, "A: real Forward restores exact detail URL");
  await guest.getByRole("heading", { name: "R3B reference model" }).waitFor();
  await noOverflow(
    guest,
    "A: guest mobile navigation has no horizontal overflow",
  );
  await guestContext.close();

  const memberContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const member = await memberContext.newPage();
  await member.goto(`${origin}/en/login`);
  await member.locator('input[type="email"]').fill(intruderEmail);
  await member.locator('input[type="password"]').fill(fixturePassword);
  await member.locator('button[type="submit"]').click();
  await member.waitForURL(/\/en\/home$/u, { timeout: 30_000 });
  check(
    (await member.viewportSize())?.width === 390,
    "A: authenticated mobile width was not expanded",
  );
  await member.locator("#mobile-menu-button").click();
  const mobileNavigation = member.locator("#mobile-navigation");
  await mobileNavigation.waitFor({ state: "visible" });
  await mobileNavigation
    .getByRole("link", { name: "Collections", exact: true })
    .click();
  await member.waitForURL(/\/en\/collections/u);
  await member
    .getByRole("heading", { name: expectedForeignCollectionName })
    .waitFor();
  await member.getByText("Loading collections…", { exact: true }).waitFor({
    state: "hidden",
  });
  const collectionResponse = await memberContext.request.get(
    `${origin}/api/v1/collections`,
  );
  await expectStatus(collectionResponse, 200, "A: member collections read");
  const memberCollections = await collectionResponse.json();
  check(
    memberCollections.length === 1 && memberCollections[0].item_count === 0,
    "A: member has one factual empty first Collection",
  );
  await setTheme(member, "dark");
  await member.goto(`${origin}/ru/collections`);
  await member
    .getByRole("heading", { name: expectedForeignCollectionName })
    .waitFor();
  await member.getByText("Загрузка коллекций…", { exact: true }).waitFor({
    state: "hidden",
  });
  await member.getByText("0", { exact: true }).first().waitFor();
  await noOverflow(
    member,
    "A: settled RU empty Collection has no horizontal overflow",
  );
  await capture(member, "02-a-settled-empty-collection-ru-dark-390.png");
  await memberContext.close();

  results.stories.A = {
    inherited: "Invitation/no-invite/Mailpit verification from R8B1",
    executed: [
      "public entry -> visible mobile menu -> Catalogue -> model",
      "real Back and Forward with URL and visible content",
      "ordinary mobile sign-in -> visible menu -> Collections",
      "settled RU empty first Collection",
    ],
    status: "PASS",
  };
}

async function storyB(browser) {
  const ownerContext = await browser.newContext({
    viewport: { width: 768, height: 900 },
  });
  await loginApi(ownerContext, ownerEmail);
  const owner = await ownerContext.newPage();
  await owner.goto(`${origin}/en/items/${linkedItemId}`);
  const addPhoto = owner.getByRole("button", {
    name: "Add a photo of your model",
  });
  await addPhoto.click();
  const privateBytes = await syntheticPng(
    owner,
    uniquePrivateLabel,
    "#194d59",
    "#b45b46",
  );
  await owner.locator('.photo-management input[type="file"]').setInputFiles({
    name: uniquePrivateFilename,
    mimeType: "image/png",
    buffer: privateBytes,
  });
  const personal = await waitUntil(
    () =>
      getJson(ownerContext, `/api/v1/items/${linkedItemId}?image_kind=detail`),
    (value) => value.display_image?.source === "personal",
    "B: personal photo becomes ready",
  );
  const personalMediaId = String(personal.display_image.media_id);
  const mediaRows = await getJson(
    ownerContext,
    `/api/v1/items/${linkedItemId}/media`,
  );
  const readyRow = mediaRows.find((row) => row.id === personalMediaId);
  check(
    readyRow?.processing_status === "ready",
    "B: exact personal media is ready",
  );
  const detailDerivative = readyRow.derivatives.find(
    (row) => row.kind === "detail",
  );
  check(
    Boolean(detailDerivative),
    "B: exact personal media has a detail derivative",
  );

  const ownerDetail = await getJson(
    ownerContext,
    `/api/v1/items/${linkedItemId}?image_kind=detail`,
  );
  const ownerList = await getJson(
    ownerContext,
    `/api/v1/collections/${ownerCollectionId}/items?page_size=24`,
  );
  const ownerSearch = await getJson(
    ownerContext,
    `/api/v1/search/items?q=${encodeURIComponent("R3B physical model")}`,
  );
  for (const [label, projection] of [
    ["detail", ownerDetail],
    ["list", ownerList],
    ["search", ownerSearch],
  ]) {
    assertSafeProjection(projection, `B ${label} projection`);
  }

  const intruderContext = await browser.newContext();
  await loginApi(intruderContext, intruderEmail);
  const foreignDetail = await intruderContext.request.get(
    `${origin}/api/v1/items/${linkedItemId}`,
  );
  const foreignMediaList = await intruderContext.request.get(
    `${origin}/api/v1/items/${linkedItemId}/media`,
  );
  const foreignDetailGrant = await intruderContext.request.get(
    `${origin}/api/v1/media/${personalMediaId}/read-grant?kind=detail`,
  );
  check(
    foreignDetail.status() === 404,
    "B: foreign private item detail is non-disclosing 404",
  );
  check(
    foreignMediaList.status() === 404,
    "B: foreign supported media-list surface is non-disclosing 404",
  );
  check(
    foreignDetailGrant.status() === 404,
    "B: foreign supported detail derivative grant is non-disclosing 404",
  );
  await intruderContext.close();

  const deleted = await ownerContext.request.delete(
    `${origin}/api/v1/media/${personalMediaId}`,
    { headers: await unsafeHeaders(ownerContext), data: {} },
  );
  await expectStatus(deleted, 204, "B: delete exact personal media");
  await waitUntil(
    () =>
      getJson(ownerContext, `/api/v1/items/${linkedItemId}?image_kind=detail`),
    (value) => value.display_image?.media_id === catalogueMediaId,
    "B: same linked item restores exact Catalogue media",
  );

  await owner.goto(`${origin}/en/items/${linkedItemId}`);
  await owner.reload();
  await owner.getByText("From Catalogue", { exact: true }).waitFor();
  await loadedImage(
    owner.locator(".media-hero"),
    "B: detail reload renders Catalogue image",
  );
  await capture(
    owner,
    "03-b-linked-detail-catalogue-fallback-en-light-768.png",
  );

  await owner.goto(`${origin}/en/collections`);
  await owner
    .getByRole("link", { name: "My R3B physical model", exact: true })
    .waitFor();
  await owner.reload();
  const fallbackCard = owner.locator(".item-card").filter({
    hasText: "My R3B physical model",
  });
  await loadedImage(fallbackCard, "B: list reload renders Catalogue image");
  await owner.getByLabel("Search items").fill("My R3B physical model");
  await owner.getByRole("button", { name: "Search", exact: true }).click();
  await owner.getByText("Loading items…", { exact: true }).waitFor({
    state: "hidden",
  });
  await owner.getByText("Results: 1", { exact: true }).waitFor();
  const searchFallbackCard = owner.locator(".item-card").filter({
    hasText: "My R3B physical model",
  });
  await loadedImage(searchFallbackCard, "B: search renders Catalogue image");
  await owner
    .getByRole("link", { name: "My R3B physical model", exact: true })
    .scrollIntoViewIfNeeded();
  await capture(
    owner,
    "04-b-linked-search-catalogue-fallback-en-light-768.png",
  );

  const fallbackDetail = await getJson(
    ownerContext,
    `/api/v1/items/${linkedItemId}?image_kind=detail`,
  );
  const fallbackList = await getJson(
    ownerContext,
    `/api/v1/collections/${ownerCollectionId}/items?page_size=24`,
  );
  const fallbackSearch = await getJson(
    ownerContext,
    `/api/v1/search/items?q=${encodeURIComponent("My R3B physical model")}`,
  );
  const listItem = fallbackList.items.find((row) => row.id === linkedItemId);
  const searchItem = fallbackSearch.items.find(
    (row) => row.id === linkedItemId,
  );
  for (const row of [fallbackDetail, listItem, searchItem]) {
    check(
      row.id === linkedItemId,
      "B: UI/API refer to the same physical item ID",
    );
    check(
      row.display_image?.media_id === catalogueMediaId &&
        row.display_image?.source === "catalogue",
      "B: exact Catalogue media is restored on detail/list/search",
    );
  }

  results.stories.B = {
    itemId: linkedItemId,
    catalogueMediaId,
    personalMediaId,
    privateUploadSha256: sha256(privateBytes),
    derivativeKinds: readyRow.derivatives.map((row) => row.kind).sort(),
    detailGrantUrlSha256: sha256(detailDerivative.url),
    foreignStatuses: {
      itemDetail: foreignDetail.status(),
      mediaList: foreignMediaList.status(),
      detailGrant: foreignDetailGrant.status(),
    },
    status: "PASS",
  };
  await ownerContext.close();
}

async function storyC(browser) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 950 },
  });
  await loginApi(context, ownerEmail);
  const headers = await unsafeHeaders(context);
  await putAcquisition(context, headers, linkedItemId, {
    seller: "R8B11 OLD SERVER SELLER",
    price: "12.0000",
    currency: "RUB",
  });
  const page = await context.newPage();
  await page.goto(`${origin}/en/items/${linkedItemId}`);
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  await page
    .getByLabel("Colour", { exact: true })
    .fill("R8B11 SAVED TERRACOTTA");
  const acquisition = page.locator("details.edit-disclosure").filter({
    has: page.locator("summary").getByText("Acquisition", { exact: true }),
  });
  await acquisition.locator("summary").click();
  const seller = acquisition.getByLabel("Seller", { exact: true });
  await seller.fill("R8B11 UNSAVED SELLER DRAFT");
  await page.getByRole("button", { name: "Save item information" }).click();
  await page.getByText("Overview saved.", { exact: true }).waitFor();
  check(
    (await getJson(context, `/api/v1/items/${linkedItemId}`)).colour ===
      "R8B11 SAVED TERRACOTTA",
    "C: first independent section persisted through API",
  );
  check(
    (await getJson(context, `/api/v1/items/${linkedItemId}/acquisition`))
      .seller_name === "R8B11 OLD SERVER SELLER",
    "C: second independent section remains old on server",
  );
  check(
    (await seller.inputValue()) === "R8B11 UNSAVED SELLER DRAFT",
    "C: second-section draft remains visible after first save",
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, "dark");
  await navigateFromMobileMenu(page, "Collections");
  const dialog = page.getByRole("alertdialog");
  await dialog.waitFor({ state: "visible" });
  await dialog
    .getByRole("button", { name: "Stay and continue editing" })
    .click();
  check(
    (await seller.inputValue()) === "R8B11 UNSAVED SELLER DRAFT",
    "C: Stay preserves the unsaved second-section draft",
  );
  await seller.scrollIntoViewIfNeeded();
  await capture(page, "05-c-two-independent-drafts-stay-en-dark-390.png");

  await navigateFromMobileMenu(page, "Collections");
  await dialog.getByRole("button", { name: "Leave without saving" }).click();
  await page.waitForURL(/\/en\/collections/u);
  await page.getByLabel("Search items").fill("My credited R3B model");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .getByRole("link", { name: "My credited R3B model", exact: true })
    .click();
  await page.getByRole("heading", { name: "My credited R3B model" }).waitFor();
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const bAcquisition = page.locator("details.edit-disclosure").filter({
    has: page.locator("summary").getByText("Acquisition", { exact: true }),
  });
  await bAcquisition.locator("summary").click();
  check(
    (await bAcquisition.getByLabel("Seller", { exact: true }).inputValue()) !==
      "R8B11 UNSAVED SELLER DRAFT",
    "C: item B has no item A draft",
  );
  const itemB = await getJson(context, `/api/v1/items/${secondItemId}`);
  check(
    itemB.colour !== "R8B11 SAVED TERRACOTTA",
    "C: item B has no item A saved overview value",
  );

  await page
    .getByRole("button", { name: "Cancel", exact: true })
    .first()
    .click();
  await navigateFromMobileMenu(page, "Collections");
  await page.getByLabel("Search items").fill("My R3B physical model");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .getByRole("link", { name: "My R3B physical model", exact: true })
    .click();
  await page.reload();
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  check(
    (await page.getByLabel("Colour", { exact: true }).inputValue()) ===
      "R8B11 SAVED TERRACOTTA",
    "C: saved first section survives a real reload",
  );
  const finalAcquisition = page.locator("details.edit-disclosure").filter({
    has: page.locator("summary").getByText("Acquisition", { exact: true }),
  });
  await finalAcquisition.locator("summary").click();
  check(
    (await finalAcquisition
      .getByLabel("Seller", { exact: true })
      .inputValue()) === "R8B11 OLD SERVER SELLER",
    "C: discarded second-section draft is gone after A -> B -> A reload",
  );
  const finalA = await getJson(context, `/api/v1/items/${linkedItemId}`);
  const finalAcquisitionApi = await getJson(
    context,
    `/api/v1/items/${linkedItemId}/acquisition`,
  );
  check(
    finalA.colour === "R8B11 SAVED TERRACOTTA" &&
      finalAcquisitionApi.seller_name === "R8B11 OLD SERVER SELLER",
    "C: final UI and API values agree",
  );
  await finalAcquisition
    .getByLabel("Seller", { exact: true })
    .scrollIntoViewIfNeeded();
  await capture(page, "06-c-reload-saved-and-discarded-values-en-dark-390.png");

  results.stories.C = {
    itemA: linkedItemId,
    itemB: secondItemId,
    savedSection: { colour: finalA.colour },
    discardedSection: { seller_name: finalAcquisitionApi.seller_name },
    status: "PASS",
  };
  await context.close();
}

async function storyD(browser) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 950 },
  });
  await loginApi(context, ownerEmail);
  const headers = await unsafeHeaders(context);
  const collectionX = await createCollection(
    context,
    headers,
    "R8B11 Navigator X",
  );
  const collectionY = await createCollection(
    context,
    headers,
    "R8B11 Navigator Y",
  );
  const fixtureRows = [
    {
      collectionId: collectionX,
      name: "R8B11 issue exact zero",
      model_number: "MODEL-100",
      issue_number: "I-7",
      acquisition: {
        seller: "R8B11 seller zero",
        price: "0.0000",
        currency: "RUB",
      },
    },
    {
      collectionId: collectionX,
      name: "R8B11 issue substring null",
      model_number: "MODEL-101",
      issue_number: "I-70",
      acquisition: null,
    },
    {
      collectionId: collectionY,
      name: "R8B11 issue exact rub",
      model_number: "MODEL-102",
      issue_number: "I-7",
      acquisition: {
        seller: "R8B11 seller rub",
        price: "125.0000",
        currency: "RUB",
      },
    },
    {
      collectionId: collectionY,
      name: "R8B11 issue exact eur",
      model_number: "MODEL-103",
      issue_number: "I-7",
      acquisition: {
        seller: "R8B11 seller eur",
        price: "75.0000",
        currency: "EUR",
      },
    },
    {
      collectionId: collectionY,
      name: "R8B11 model exact trap",
      model_number: "I-7",
      issue_number: "M-1",
      acquisition: {
        seller: "R8B11 seller model",
        price: "20.0000",
        currency: "RUB",
      },
    },
  ];
  for (const row of fixtureRows) {
    row.itemId = await createItem(context, headers, row.collectionId, {
      name: row.name,
      model_manufacturer: "R8B11 Models",
      model_number: row.model_number,
      issue_number: row.issue_number,
      scale: "1:43",
    });
    if (row.acquisition) {
      await putAcquisition(context, headers, row.itemId, row.acquisition);
    }
  }

  const intruder = await browser.newContext();
  await loginApi(intruder, intruderEmail);
  const intruderHeaders = await unsafeHeaders(intruder);
  const foreignItemId = await createItem(
    intruder,
    intruderHeaders,
    intruderCollectionId,
    {
      name: "R8B11 FOREIGN USD SENTINEL",
      model_manufacturer: "Foreign private maker",
      model_number: "FOREIGN-1",
      issue_number: "I-7",
      scale: "1:43",
    },
  );
  await putAcquisition(intruder, intruderHeaders, foreignItemId, {
    seller: "Foreign private seller",
    price: "999.0000",
    currency: "USD",
  });
  await intruder.close();

  const page = await context.newPage();
  await page.goto(`${origin}/en/collections`);
  await page.getByRole("button", { name: "Change", exact: true }).click();
  await page.locator('input[name="scopeMode"][value="selected"]').check();
  for (const checkbox of await page
    .locator("[data-collection-id]:checked")
    .all()) {
    await checkbox.uncheck();
  }
  for (const id of [collectionX, collectionY]) {
    await page.locator(`[data-collection-id="${id}"]`).check();
  }
  await page.getByRole("button", { name: "Apply scope" }).click();
  const filters = page.locator("details.filters");
  await filters.locator("summary").click();
  await page.locator("#filter-issue-number-exact").fill("I-7");
  await filters.getByRole("button", { name: "Apply filters" }).click();
  const issueNames = [
    "R8B11 issue exact zero",
    "R8B11 issue exact rub",
    "R8B11 issue exact eur",
  ];
  for (const name of issueNames) {
    await page.getByRole("link", { name, exact: true }).waitFor();
  }
  check(
    (await page
      .getByRole("link", { name: "R8B11 issue substring null", exact: true })
      .count()) === 0,
    "D: exact issue filter excludes substring I-70",
  );
  check(
    (await page
      .getByRole("link", { name: "R8B11 model exact trap", exact: true })
      .count()) === 0,
    "D: exact issue filter does not confuse model_number",
  );
  await page.goto(page.url().replace(`${origin}/en/`, `${origin}/ru/`));
  const ruResultCounter = page
    .locator(".collection-header-meta > span")
    .filter({ hasText: "Результаты" })
    .last();
  await ruResultCounter.waitFor({ state: "visible" });
  await waitUntil(
    () => ruResultCounter.textContent(),
    (value) => value?.replace(/\s+/gu, "") === "3Результаты",
    "D: source UI renders the confirmed RU numeric-plural defect",
  );
  results.checks.push(
    "D: source UI renders the confirmed RU numeric-plural defect",
  );
  await capture(page, "07-d-counter-defect-3-results-ru-light-1440.png");

  if (!(await filters.evaluate((node) => node.open))) {
    await filters.locator("summary").click();
  }
  await page.getByRole("button", { name: "Сбросить фильтры" }).click();
  await page.locator("#filter-model-number-exact").fill("I-7");
  await filters.getByRole("button", { name: "Применить фильтры" }).click();
  await page
    .getByRole("link", { name: "R8B11 model exact trap", exact: true })
    .waitFor();
  check(
    (await page
      .getByRole("link", { name: "R8B11 issue exact zero", exact: true })
      .count()) === 0,
    "D: exact model-number filter does not confuse issue_number",
  );

  if (!(await filters.evaluate((node) => node.open))) {
    await filters.locator("summary").click();
  }
  await page.getByRole("button", { name: "Сбросить фильтры" }).click();
  await page.locator("#filter-price-min").fill("0");
  await page.locator("#filter-price-max").fill("0");
  await page.locator("#filter-price-currency").fill("RUB");
  await page.locator("#filter-price-state").selectOption("present");
  await filters.getByRole("button", { name: "Применить фильтры" }).click();
  await page
    .getByRole("link", { name: "R8B11 issue exact zero", exact: true })
    .waitFor();
  await waitUntil(
    () =>
      page
        .getByRole("link", {
          name: "R8B11 issue substring null",
          exact: true,
        })
        .count(),
    (count) => count === 0,
    "D: recorded zero is distinct from NULL/missing acquisition",
  );
  results.checks.push(
    "D: recorded zero is distinct from NULL/missing acquisition",
  );
  await page.goto(page.url().replace(`${origin}/ru/`, `${origin}/en/`));
  const enResultCounter = page
    .locator(".collection-header-meta > span")
    .filter({ hasText: "Results" })
    .last();
  await enResultCounter.waitFor({ state: "visible" });
  await waitUntil(
    () => enResultCounter.textContent(),
    (value) => value?.replace(/\s+/gu, "") === "1Results",
    "D: source UI renders the confirmed EN numeric-plural defect",
  );
  results.checks.push(
    "D: source UI renders the confirmed EN numeric-plural defect",
  );
  await capture(page, "08-d-counter-defect-1-results-en-light-1440.png");

  if (!(await filters.evaluate((node) => node.open))) {
    await filters.locator("summary").click();
  }
  await page.getByRole("button", { name: "Clear filters" }).click();
  await page.locator("#filter-price-state").selectOption("missing");
  await filters.getByRole("button", { name: "Apply filters" }).click();
  await page
    .getByRole("link", { name: "R8B11 issue substring null", exact: true })
    .waitFor();
  await waitUntil(
    () =>
      page
        .getByRole("link", { name: "R8B11 issue exact zero", exact: true })
        .count(),
    (count) => count === 0,
    "D: missing-price filter excludes recorded zero",
  );
  results.checks.push("D: missing-price filter excludes recorded zero");

  const analyticsParams = new URLSearchParams([
    ["scope", "selected"],
    ["collection_id", collectionX],
    ["collection_id", collectionY],
    ["period", "year"],
    ["valuation_scope", "owned"],
  ]);
  const analytics = await getJson(
    context,
    `/api/v1/analytics/summary?${analyticsParams}`,
  );
  const actualMoney = analytics.acquisitions.purchase_spending
    .map((row) => ({ currency: row.currency, amount: row.amount }))
    .sort((left, right) => left.currency.localeCompare(right.currency));
  const expectedMoney = [
    { currency: "EUR", amount: "75.0000" },
    { currency: "RUB", amount: "145.0000" },
  ];
  check(
    JSON.stringify(actualMoney) === JSON.stringify(expectedMoney),
    "D: Analytics exact currency/amount set matches independent fixture arithmetic",
  );
  check(
    !actualMoney.some((row) => row.currency === "USD"),
    "D: foreign Collection currency is excluded",
  );

  const mixedSearchParams = new URLSearchParams([
    ["scope", "selected"],
    ["collection_id", collectionX],
    ["collection_id", intruderCollectionId],
  ]);
  const mixedSearch = await context.request.get(
    `${origin}/api/v1/search/items?${mixedSearchParams}`,
  );
  const mixedAnalytics = await context.request.get(
    `${origin}/api/v1/analytics/summary?${mixedSearchParams}`,
  );
  check(
    mixedSearch.status() === 404,
    "D: mixed foreign Navigator scope rejects wholly",
  );
  check(
    mixedAnalytics.status() === 404,
    "D: mixed foreign Analytics scope rejects wholly",
  );
  const mixedBodies = `${await mixedSearch.text()}\n${await mixedAnalytics.text()}`;
  check(
    !mixedBodies.includes(expectedForeignCollectionName) &&
      !mixedBodies.includes("R8B11 FOREIGN USD SENTINEL"),
    "D: mixed foreign responses do not disclose the known foreign name",
  );

  const invalidUrl =
    `${origin}/en/analytics?scope=selected&collection=${collectionX}` +
    `&collection=${intruderCollectionId}&period=month&valuation_scope=owned`;
  await page.goto(invalidUrl);
  await page.getByRole("alert").waitFor();
  check(
    JSON.stringify(normalizedRejectedUrl(page.url())) ===
      JSON.stringify(normalizedRejectedUrl(invalidUrl)),
    "D: invalid mixed scope URL is preserved apart from repeated-collection ordering",
  );
  check(
    !(await page.getByRole("alert").textContent()).includes(
      expectedForeignCollectionName,
    ),
    "D: invalid-scope UI remains neutral about the foreign Collection",
  );
  check(
    new URL(page.url()).searchParams.get("scope") === "selected",
    "D: invalid scope does not broaden to All/default",
  );

  const rejectedUrl =
    `${origin}/ru/analytics?scope=selected&collection=${collectionX}` +
    `&collection=${collectionY}&period=year&valuation_scope=curated`;
  await context.route("**/api/v1/collections**", async (route) => {
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: "{}",
    });
  });
  const rejectedPage = await context.newPage();
  await rejectedPage.goto(rejectedUrl);
  await rejectedPage
    .getByText("Выбрано коллекций: 2", { exact: true })
    .waitFor();
  await rejectedPage
    .getByText("Не удалось загрузить список коллекций.", { exact: true })
    .waitFor();
  const beforeRejectedApply = normalizedRejectedUrl(rejectedPage.url());
  await rejectedPage.locator("#analytics-period").selectOption("month");
  await rejectedPage.locator("#valuation-scope").selectOption("owned");
  await rejectedPage
    .locator("form.analytics-filters")
    .getByRole("button", { name: "Выбрать коллекции", exact: true })
    .click();
  const rejectedChooser = rejectedPage.locator("#analytics-scope-chooser");
  await rejectedChooser
    .locator('input[name="analyticsScopeDraft"][value="collection"]')
    .check();
  await rejectedPage
    .locator("#analytics-scope-chooser")
    .getByRole("button", { name: "Применить" })
    .click();
  const rejectedApplyAlert = rejectedChooser.getByRole("alert");
  await rejectedApplyAlert.waitFor({ state: "visible" });
  check(
    Boolean((await rejectedApplyAlert.textContent())?.trim()),
    "D: rejected Apply exposes a visible localized recovery message",
  );
  const afterRejectedApply = normalizedRejectedUrl(rejectedPage.url());
  check(
    JSON.stringify(afterRejectedApply) === JSON.stringify(beforeRejectedApply),
    "D: rejected Apply preserves full locale/path/scope/period/valuation/collection multiplicity",
  );
  await setTheme(rejectedPage, "dark");
  await rejectedPage.setViewportSize({ width: 390, height: 844 });
  await noOverflow(
    rejectedPage,
    "D: rejected-Apply recovery has no horizontal overflow at 390 px",
  );
  await rejectedApplyAlert.scrollIntoViewIfNeeded();
  await capture(rejectedPage, "09-d-rejected-apply-full-url-ru-dark-390.png");
  await rejectedPage.close();
  await context.unroute("**/api/v1/collections**");

  results.defects.push({
    id: "R8B11-UX-001",
    severity: "P3",
    observed: ["1 Results", "3 Результаты"],
    source: "frontend/src/app/collections/collections-page.html:30,38",
    status: "CONFIRMED — NOT FIXED IN ACCEPTANCE BRANCH",
  });
  results.stories.D = {
    collections: [collectionX, collectionY],
    exactIssueNames: issueNames,
    exactModelName: "R8B11 model exact trap",
    zeroPriceName: "R8B11 issue exact zero",
    missingPriceName: "R8B11 issue substring null",
    independentMoneyInputs: [
      { currency: "RUB", amount: "0.0000" },
      { currency: "RUB", amount: "125.0000" },
      { currency: "RUB", amount: "20.0000" },
      { currency: "EUR", amount: "75.0000" },
    ],
    expectedMoney,
    actualMoney,
    foreignCurrencyExcluded: "USD",
    foreignCollectionNameSha256: sha256(expectedForeignCollectionName),
    rejectedApplyUrl: beforeRejectedApply,
    status: "PASS",
  };
  await context.close();
}

const serverLog = [];
const server = spawn(
  process.execPath,
  [join(appRoot, "frontend/tools/localized-dev-server.mjs")],
  {
    cwd: join(appRoot, "frontend"),
    env: {
      ...process.env,
      SMC_BACKEND_PROXY_TARGET: backend,
      SMC_LOCALIZED_HOST: "127.0.0.1",
      SMC_LOCALIZED_PORT: new URL(origin).port,
      SMC_LOCALIZED_WATCH: "false",
    },
    stdio: ["ignore", "pipe", "pipe"],
  },
);
server.stdout.on("data", (chunk) => serverLog.push(chunk.toString()));
server.stderr.on("data", (chunk) => serverLog.push(chunk.toString()));

let browser;
try {
  await waitForHttp(`${origin}/en`);
  browser = await chromium.launch({ headless: true });
  await storyA(browser);
  await storyB(browser);
  await storyC(browser);
  await storyD(browser);
  results.status = "PASS";
} catch (error) {
  results.status = "FAIL";
  results.error = String(error instanceof Error ? error.stack : error)
    .replace(/token=[^&\s]+/gu, "token=[REDACTED]")
    .replace(/X-XSRF-TOKEN[^\s]*/gu, "X-XSRF-TOKEN=[REDACTED]");
  throw error;
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
  await writeFile(
    join(resultsDirectory, "stories-a-d.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  await writeFile(
    join(evidenceRoot, "logs", "collector-gaps-localized-server.log"),
    serverLog.join(""),
  );
}
