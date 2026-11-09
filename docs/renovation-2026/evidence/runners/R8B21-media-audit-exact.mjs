import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const itemId = process.env.SMC_R8B21_ITEM_ID;
const mediaId = process.env.SMC_R8B21_MEDIA_ID;
const evidenceDir = process.env.SMC_R8B21_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B21_RESULT_PATH;
if (!appRoot || !origin || !itemId || !mediaId || !evidenceDir || !resultPath) {
  throw new Error("R8B2.1 exact Media Audit runner environment is incomplete");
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
      email: "r2b2c-owner@example.com",
      password: "bounded R2B2C browser passphrase",
    },
  });
  check(response.status() === 200, `login ${response.status()}`);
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
const result = { status: "RUNNING", item_id: itemId, media_id: mediaId };
try {
  const context = await browser.newContext();
  await login(context);

  const query = new URLSearchParams({
    view: "images",
    item_id: itemId,
    media_id: mediaId,
    limit: "50",
  });
  const imagesResponse = await context.request.get(
    `${gateway}/api/v1/catalogue/review/media/audit?${query}`,
  );
  check(
    imagesResponse.status() === 200,
    `exact images ${imagesResponse.status()}`,
  );
  const images = await imagesResponse.json();
  check(
    images.items.length === 1,
    `expected one exact media row, got ${images.items.length}`,
  );
  check(
    images.items[0].media_id === mediaId,
    "exact Images row media mismatch",
  );
  check(
    images.items[0].current_item.id === itemId,
    "exact Images row item mismatch",
  );

  const historyQuery = new URLSearchParams({
    item_id: itemId,
    media_id: mediaId,
    limit: "50",
  });
  const historyResponse = await context.request.get(
    `${gateway}/api/v1/catalogue/review/media/audit/history?${historyQuery}`,
  );
  check(
    historyResponse.status() === 200,
    `exact history ${historyResponse.status()}`,
  );
  const history = await historyResponse.json();
  check(history.items.length > 0, "exact History returned no events");
  for (const event of history.items) {
    check(
      event.catalogue_item.id === itemId,
      `History item mismatch ${event.event_id}`,
    );
    check(
      event.media_id === mediaId,
      `History media mismatch ${event.event_id}`,
    );
  }
  const auditPublication = history.items.find(
    (event) => event.event_type === "publication.item_published",
  );
  check(auditPublication, "exact History has no item publication event");

  const timelineResponse = await context.request.get(
    `${gateway}/api/v1/catalogue/review/items/${itemId}/timeline?limit=50`,
  );
  check(
    timelineResponse.status() === 200,
    `Timeline ${timelineResponse.status()}`,
  );
  const timeline = await timelineResponse.json();
  const timelinePublication = timeline.items.find(
    (event) =>
      event.event_type === "publication.item_published" &&
      event.catalogue_item_id === itemId &&
      event.related?.media_id === mediaId,
  );
  check(
    timelinePublication,
    "Timeline has no exact item/media publication event",
  );
  check(
    timelinePublication.source.id === auditPublication.source_id,
    "Timeline and audit publication source IDs differ",
  );

  const page = await context.newPage();
  await page.setViewportSize({ width: 1440, height: 900 });
  const uiImagesResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/catalogue/review/media/audit") &&
      !response.url().includes("/history") &&
      response.status() === 200,
  );
  await page.goto(
    `${origin}/catalogue/media-review?view=images&audit_item=${itemId}&audit_media=${mediaId}`,
  );
  await uiImagesResponse;
  await page.getByText("Exact model", { exact: true }).waitFor();
  await page.getByText("Exact image", { exact: true }).waitFor();
  await page
    .locator("app-catalogue-media-audit-panel .candidate-card")
    .waitFor();
  await noOverflow(page);
  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({
    path: join(evidenceDir, "01-exact-item-media-images-en-light-1440.png"),
    fullPage: false,
  });

  const uiHistoryResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/media/audit/history") &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "History", exact: true }).click();
  await uiHistoryResponse;
  await page.locator(".history-card").first().waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  const publicationCard = page
    .locator(".history-card")
    .filter({ hasText: "Image published" })
    .first();
  await publicationCard.waitFor({ state: "visible" });
  await publicationCard.scrollIntoViewIfNeeded();
  await noOverflow(page);
  await page.screenshot({
    path: join(evidenceDir, "02-exact-publication-history-en-light-390.png"),
    fullPage: false,
  });

  Object.assign(result, {
    status: "PASS",
    exact_images: {
      status: imagesResponse.status(),
      returned_count: images.returned_count,
      media_id: images.items[0].media_id,
      current_item_id: images.items[0].current_item.id,
      currently_public: images.items[0].current_item.currently_public,
    },
    exact_history: {
      status: historyResponse.status(),
      returned_count: history.returned_count,
      event_ids: history.items.map((event) => event.event_id),
      publication_event_id: auditPublication.event_id,
      publication_source_id: auditPublication.source_id,
    },
    timeline_publication: {
      event_id: timelinePublication.event_id,
      source_id: timelinePublication.source.id,
      related_media_id: timelinePublication.related.media_id,
    },
    exact_publication_source_match: true,
  });
  await context.close();
} finally {
  await browser.close();
}

await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2.1 exact Media Audit linkage: ${JSON.stringify(result)}`);
