import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";

const origin = "http://127.0.0.1:14300";
const suffix = Date.now().toString(36);
const output = resolve(
  process.env.UAT_WORKFLOW_OUTPUT ??
    "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/workflows",
);
const { chromium } = await import(
  pathToFileURL(resolve("frontend/node_modules/playwright/index.mjs")).href
);
const { expect } = await import(
  pathToFileURL(resolve("frontend/node_modules/@playwright/test/index.mjs"))
    .href
);
await mkdir(output, { recursive: true });
const report = {
  status: "RUNNING",
  execution: {
    applicationSha: process.env.UAT_TESTED_APPLICATION_SHA ?? null,
    buildCommand: process.env.UAT_TESTED_BUILD_COMMAND ?? null,
    purpose:
      process.env.UAT_WORKFLOW_PURPOSE ??
      "initial isolated workflow acceptance",
  },
  assertions: [],
  screenshots: [],
  created: {},
  apiSetup: [],
};
const check = (condition, name) => {
  if (!condition) throw new Error(name);
  report.assertions.push(name);
};
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  serviceWorkers: "block",
});
const page = await context.newPage();
report.browserErrors = [];
page.on("pageerror", (error) => report.browserErrors.push(String(error)));
page.on("requestfailed", (request) =>
  report.browserErrors.push({
    path: new URL(request.url()).pathname,
    failure: request.failure()?.errorText,
  }),
);
page.setDefaultTimeout(20000);
async function headers() {
  const token = (await context.cookies(origin)).find(
    (c) => c.name === "XSRF-TOKEN",
  )?.value;
  return { Origin: origin, "X-XSRF-TOKEN": token ?? "" };
}
async function jsonRequest(method, path, data) {
  const response = await context.request[method](`${origin}/api/v1${path}`, {
    headers: await headers(),
    data,
  });
  check(response.ok(), `${method} ${path}: ${response.status()}`);
  return response.status() === 204 ? null : response.json();
}
async function capture(name) {
  await expect(page.locator("main")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: join(output, name), fullPage: false });
  report.screenshots.push({
    name,
    sha256: createHash("sha256")
      .update(await readFile(join(output, name)))
      .digest("hex"),
  });
}
async function captureHero(name) {
  await expect(page.locator(".item-hero")).toBeVisible();
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await capture(name);
}
async function settledViewer() {
  await page.evaluate(
    () =>
      new Promise((done) =>
        requestAnimationFrame(() => requestAnimationFrame(done)),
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
async function png(label, colour) {
  const url = await page.evaluate(
    ({ label, colour }) => {
      const canvas = document.createElement("canvas");
      canvas.width = 960;
      canvas.height = 640;
      const draw = canvas.getContext("2d");
      draw.fillStyle = colour;
      draw.fillRect(0, 0, 960, 640);
      draw.fillStyle = "#fff";
      draw.font = "36px sans-serif";
      draw.fillText(label, 40, 320);
      return canvas.toDataURL("image/png");
    },
    { label, colour },
  );
  return Buffer.from(url.split(",")[1], "base64");
}
async function noOverflow() {
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    dimensions.scroll <= dimensions.client + 1,
    `no overflow ${page.url()}`,
  );
}
async function linkCurrent() {
  await page
    .getByRole("button", { name: "Link to Catalogue", exact: true })
    .click();
  await page
    .getByLabel("Search Catalogue manually")
    .fill("R3B reference model");
  await page
    .locator("form.catalogue-search")
    .getByRole("button", { name: "Search", exact: true })
    .click();
  const result = page
    .locator(".catalogue-search-results li")
    .filter({ hasText: "R3B reference model" });
  await expect(result).toHaveCount(1);
  await result
    .getByRole("button", { name: "Link reference", exact: true })
    .click();
  await expect(
    page.getByText("Catalogue reference linked.", { exact: true }),
  ).toBeVisible();
  await expect(page.locator(".prototype-hero-image")).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator(".prototype-hero-image")
        .evaluate((image) => image.complete && image.naturalWidth > 0),
    )
    .toBe(true);
}
try {
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  await jsonRequest("post", "/auth/login", {
    email: process.env.UAT_WORKFLOW_EMAIL ?? "r2b2c-reviewer@example.com",
    password: process.env.UAT_R2_PASSWORD,
  });
  const me = await jsonRequest("get", "/auth/me");
  if (!process.env.UAT_RESUME_IMPORT && !process.env.UAT_EXISTING_IMPORTED) {
    const before = await jsonRequest(
      "get",
      `/collections/${me.default_collection_id}/items`,
    );
    check(
      before.total === 0,
      "ordinary fixture has truly zero prior physical items",
    );
    await page.goto(`${origin}/en/collections?gettingStarted=1`);
    await page.getByRole("button", { name: "Quick Add", exact: true }).click();
    await page
      .getByLabel("Item name", { exact: true })
      .fill(`UAT closeout manually saved model ${suffix}`);
    await page
      .getByRole("button", { name: "Save and add details", exact: true })
      .click();
    await expect(
      page.getByText("Your collection has started.", { exact: true }),
    ).toBeVisible();
    const manualId = new URL(page.url()).pathname.split("/").at(-1);
    report.created.manualItem = manualId;
    await expect(
      page.getByText("Loading photos…", { exact: true }),
    ).toBeHidden();
    await expect(
      page.getByText("Loading item editor data…", { exact: true }),
    ).toBeHidden();
    await captureHero("00-true-first-item-en-light-390.png");
    await page.getByRole("button", { name: "Edit", exact: true }).click();
    const label = page.getByLabel("Name", { exact: true });
    await label.scrollIntoViewIfNeeded();
    const actions = page.locator("form .form-actions").first();
    check(
      (await actions.evaluate((node) => getComputedStyle(node).position)) !==
        "sticky",
      "server Save/Cancel does not inherit local sticky rule",
    );
    await expect(label).toBeInViewport();
    await noOverflow();
    await capture("01-first-item-editor-en-light-390.png");
    await page
      .getByRole("button", { name: "Cancel", exact: true })
      .first()
      .click();
    await linkCurrent();
    await captureHero("02-manual-linked-image-en-light-390.png");
    await page.reload();
    await expect(page.locator(".prototype-hero-image")).toBeVisible();
    check(
      (await jsonRequest("get", `/items/${manualId}`)).catalogue_item_id ===
        "73b00000-0000-4000-8000-00000000000a",
      "manual link persists after reload",
    );
  } else {
    report.apiSetup.push(
      "First-item/manual-link phase retained in results-first.json; continuing import with the same real account",
    );
  }

  // Import setup uses real upload, worker parsing, mapping, approval and apply APIs.
  let importedId = process.env.UAT_EXISTING_IMPORTED;
  if (!importedId) {
    const importedName = `UAT closeout imported saved model ${suffix}`;
    const intent = await jsonRequest("post", "/imports", {
      target_collection_id: me.default_collection_id,
      filename: "uat-closeout.csv",
      delimiter_mode: "semicolon",
    });
    const upload = await context.request.post(intent.upload.url, {
      multipart: {
        ...intent.upload.fields,
        file: {
          name: "uat-closeout.csv",
          mimeType: "text/csv",
          buffer: Buffer.from(`Name;Scale\n${importedName};1:43\n`),
        },
      },
    });
    check(upload.ok(), "CSV bytes uploaded to isolated Garage");
    await jsonRequest("post", `/imports/${intent.job.id}/finalize`, {});
    let job;
    await expect
      .poll(
        async () => {
          job = await jsonRequest("get", `/imports/${intent.job.id}`);
          return job.status;
        },
        { timeout: 60000 },
      )
      .toBe("mapping_required");
    await jsonRequest("put", `/imports/${job.id}/mapping`, {
      sheet_name: job.sheets[0].name,
      header_row: 1,
      columns: [
        { column: 1, target: "item.name" },
        { column: 2, target: "item.scale" },
      ],
      catalogue_decisions: [{ source_row_number: 2, action: "unlinked" }],
    });
    await expect
      .poll(
        async () => {
          job = await jsonRequest("get", `/imports/${job.id}`);
          return job.status;
        },
        { timeout: 60000 },
      )
      .toBe("ready_to_apply");
    const preview = await jsonRequest("get", `/imports/${job.id}/preview`);
    const hash = job.summary.preview_hash;
    await jsonRequest("post", `/imports/${job.id}/approve`, {
      preview_hash: hash,
    });
    await jsonRequest("post", `/imports/${job.id}/apply`, {
      preview_hash: hash,
    });
    await expect
      .poll(
        async () => (await jsonRequest("get", `/imports/${job.id}`)).status,
        { timeout: 60000 },
      )
      .toBe("completed");
    const items = await jsonRequest(
      "get",
      `/collections/${me.default_collection_id}/items?q=${encodeURIComponent(importedName)}`,
    );
    check(items.items.length === 1, "one authoritative saved imported item");
    importedId = items.items[0].id;
    report.created.importedItem = importedId;
    report.apiSetup.push(
      "CSV upload/finalize/mapping/approve/apply used real API and worker; Catalogue link performed through UI",
    );
    await page.goto(`${origin}/en/items/${importedId}`);
    await linkCurrent();
    await page.reload();
    await expect(page.locator(".prototype-hero-image")).toBeVisible();
    await page.setViewportSize({ width: 320, height: 760 });
    await noOverflow();
    await captureHero("03-imported-linked-image-en-light-320.png");
    check(
      (await jsonRequest("get", `/items/${importedId}`)).catalogue_item_id ===
        "73b00000-0000-4000-8000-00000000000a",
      "imported saved link persists",
    );
  } else {
    report.created.importedItem = importedId;
    report.apiSetup.push(
      "Continuing exact successful saved/imported linkage from results-linkage-actual.json",
    );
    await page.goto(`${origin}/en/items/${importedId}`);
    await expect(page.locator(".item-hero")).toBeVisible();
  }

  // Real personal upload keeps its priority over the published Catalogue fallback.
  await page.setViewportSize({ width: 320, height: 760 });
  await page
    .locator(".hero-gallery")
    .getByRole("button", { name: /Add.*photo/u })
    .first()
    .click();
  const existingPhotos = await jsonRequest("get", `/items/${importedId}/media`);
  if (!existingPhotos.length) {
    await page.locator('.photo-management input[type="file"]').setInputFiles([
      {
        name: "closeout-personal-front.png",
        mimeType: "image/png",
        buffer: await png("PERSONAL FRONT", "#514c77"),
      },
      {
        name: "closeout-personal-rear.png",
        mimeType: "image/png",
        buffer: await png("PERSONAL REAR", "#456854"),
      },
    ]);
  } else
    check(
      existingPhotos.length === 2,
      "resume exact two uploaded fixture photos",
    );
  await expect(page.locator(".manage-card")).toHaveCount(2, { timeout: 90000 });
  await expect
    .poll(
      () =>
        page
          .locator(".manage-card img")
          .evaluateAll(
            (images) =>
              images.length === 2 &&
              images.every((image) => image.complete && image.naturalWidth > 0),
          ),
      { timeout: 90000 },
    )
    .toBe(true);
  await page
    .getByRole("button", { name: "Done managing", exact: true })
    .click();
  await expect(page.locator(".media-viewer-trigger img")).toBeVisible();
  check(
    (await page.locator(".prototype-hero-image").count()) === 0,
    "personal photos retain priority over linked Catalogue",
  );
  await page
    .getByRole("button", { name: "Open photo full screen", exact: true })
    .click();
  await expect(page.locator(".photo-viewer")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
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
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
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
  await settledViewer();
  await capture("04-two-personal-photos-en-light-320.png");
  await page.keyboard.press("Escape");
  await page.reload();
  await page
    .getByRole("button", { name: "Open photo full screen", exact: true })
    .click();
  await expect(page.locator(".photo-viewer")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator(".photo-position")).toHaveText("2 / 2");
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
  await settledViewer();
  await page.keyboard.press("Escape");
  check(true, "two real private photos survive rapid navigation and reload");

  // Controlled isolated metadata setup creates stale legal evidence, not a forged success response.
  check(
    /^72b2c000-0000-4000-8000-00000000000[68]$/u.test(me.id),
    "legal fixture actor allowlist",
  );
  execFileSync("docker", [
    "exec",
    "scale-model-collection-automation-postgres-1",
    "sh",
    "-c",
    '[ "$POSTGRES_DB" = smc_automation_test ]',
  ]);
  execFileSync("docker", [
    "exec",
    "scale-model-collection-automation-postgres-1",
    "psql",
    "-U",
    "smc_test",
    "-d",
    "smc_automation_test",
    "-v",
    "ON_ERROR_STOP=1",
    "-c",
    `DELETE FROM legal_acceptances WHERE user_id='${me.id}' AND document_type='privacy_notice' AND document_version='2026-11-10';`,
  ]);
  report.apiSetup.push(
    "Exact isolated synthetic actor current privacy acknowledgement removed via guarded local SQL to reproduce legal403; UI submits new explicit acknowledgement",
  );
  const legalResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/items/${importedId}/exchange-offer`) &&
      response.status() === 403,
  );
  await page.goto(`${origin}/en/items/${importedId}`);
  check(
    (await (await legalResponse).json()).detail.code ===
      "LEGAL_ACCEPTANCE_REQUIRED",
    "real Exchange legal403 code",
  );
  await page.locator(".exchange-feedback").scrollIntoViewIfNeeded();
  await expect(
    page.getByRole("link", { name: "Review documents", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Loading Tags…", { exact: true })).toBeHidden();
  await capture("05-legal-acceptance-required-en-light-320.png");
  await page.goto(`${origin}/ru/items/${importedId}`);
  await page.locator(".exchange-feedback").scrollIntoViewIfNeeded();
  await expect(page.locator(".exchange-feedback a")).toBeVisible();
  await capture("06-legal-acceptance-required-ru-light-320.png");
  await page.locator(".exchange-feedback a").click();
  await expect(page).toHaveURL(
    new RegExp(`/ru/account\\?exchangeItem=${importedId}`),
  );
  check(
    !(await page.locator('[name="acceptTerms"]').isChecked()) &&
      !(await page.locator('[name="acknowledgePrivacy"]').isChecked()),
    "legal confirmations are not prechecked",
  );
  await page.locator('[name="acceptTerms"]').check();
  await page.locator('[name="acknowledgePrivacy"]').check();
  const recovered = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/items/${importedId}/exchange-offer`) &&
      response.status() === 200,
  );
  await page.locator(".legal-acceptance-card .primary-action").click();
  await recovered;
  await expect(page).toHaveURL(new RegExp(`/ru/items/${importedId}`));
  await expect(page.locator(".exchange-feedback")).toHaveCount(0);
  check(
    true,
    "explicit legal confirmation returns to exact item and retries real Exchange successfully",
  );

  await page.goto(`${origin}/en/items/${importedId}`);
  let transient = true;
  await page.route(
    `**/api/v1/items/${importedId}/exchange-offer`,
    async (route) => {
      if (transient && route.request().method() === "GET") {
        transient = false;
        await route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            detail: { code: "SYNTHETIC_TEMPORARY_FAILURE" },
          }),
        });
      } else await route.continue();
    },
  );
  await page.reload();
  await expect(page.locator(".exchange-feedback button")).toHaveText("Retry");
  const retryResponse = page.waitForResponse(
    (response) =>
      response.request().method() === "GET" &&
      response.url().endsWith(`/items/${importedId}/exchange-offer`) &&
      response.status() === 200,
  );
  await page.locator(".exchange-feedback button").click();
  await retryResponse;
  await expect(page.locator(".exchange-feedback")).toHaveCount(0);
  report.apiSetup.push(
    "One Exchange GET controlled503 proves transient Retry; success retry is real API",
  );

  // Existing published synthetic Catalogue card -> direct image action -> real Quick Publish.
  await jsonRequest("post", "/auth/logout", {});
  await jsonRequest("post", "/auth/login", {
    email: "r2b2c-owner@example.com",
    password: process.env.UAT_R2_PASSWORD,
  });
  const model = await jsonRequest("post", "/catalogue/authoring/items", {
    manufacturer_id: "72b2c000-0000-4000-8000-000000000003",
    series_id: "72b2c000-0000-4000-8000-000000000004",
    name: `UAT closeout existing manual-image card ${suffix}`,
    article_number: `UAT-${suffix}`,
  });
  await jsonRequest("post", `/catalogue/authoring/items/${model.id}/publish`, {
    expected_lock_version: model.lock_version,
  });
  report.created.catalogueItem = model.id;
  report.apiSetup.push(
    "Synthetic existing published card created by real Owner authoring APIs; image upload/publication entirely UI",
  );
  await page.goto(`${origin}/en/catalogue/items/${model.id}`);
  await page.getByRole("link", { name: "Add image", exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(`/catalogue/manage/items/${model.id}\\?image=upload`),
  );
  await expect(page.locator("#workspace-file")).toBeFocused();
  await page.locator("#workspace-file").setInputFiles({
    name: "closeout-owner-image.png",
    mimeType: "image/png",
    buffer: await png("OWNER PREPARED CATALOGUE IMAGE", "#724a37"),
  });
  await page.locator("#workspace-content-kind").selectOption("photograph");
  await page.locator("#workspace-rights-basis").selectOption("own_work");
  await page
    .getByRole("checkbox", { name: /I confirm the right to use this image/u })
    .check();
  await expect(
    page.getByRole("button", { name: "Save and publish", exact: true }),
  ).toBeEnabled();
  await page.setViewportSize({ width: 390, height: 844 });
  await page
    .getByRole("button", { name: "Save and publish", exact: true })
    .scrollIntoViewIfNeeded();
  await noOverflow();
  await capture("07-card-upload-quick-publish-en-light-390.png");
  await page
    .getByRole("button", { name: "Save and publish", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Image published", exact: true }),
  ).toBeVisible({ timeout: 90000 });
  const quickIntent = await jsonRequest(
    "get",
    `/catalogue/media/items/${model.id}/quick-publish-intent`,
  );
  check(
    quickIntent.status === "published" && quickIntent.public_derivative_id,
    "real Quick Publish verified public derivative",
  );
  await page.locator(".back-link").click();
  await expect(page).toHaveURL(`${origin}/en/catalogue/items/${model.id}`);
  await expect
    .poll(() =>
      page
        .locator(".detail-image-frame img")
        .evaluate((image) => image.complete && image.naturalWidth > 0),
    )
    .toBe(true);
  await expect(
    page.getByRole("link", { name: "Replace image", exact: true }),
  ).toBeVisible();
  await capture("08-catalogue-published-image-en-light-390.png");
  const guest = await browser.newContext({ serviceWorkers: "block" });
  const guestDto = await guest.request.get(
    `${origin}/api/v1/catalogue/items/${model.id}`,
  );
  check(guestDto.status() === 200, "guest catalogue DTO after Quick Publish");
  const publicItem = await guestDto.json();
  check(
    publicItem.primary_image.media_id === quickIntent.catalogue_media_id,
    "guest exact published media identity",
  );
  const guestBytes = await guest.request.get(publicItem.primary_image.url);
  check(
    guestBytes.status() === 200 &&
      guestBytes.headers()["content-type"].startsWith("image/"),
    "guest actual derivative bytes delivered",
  );
  await guest.close();
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.error = String(error.stack ?? error);
  await page.screenshot({ path: join(output, "failure.png") }).catch(() => {});
  throw error;
} finally {
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(report, null, 2),
  );
  await browser.close();
}
