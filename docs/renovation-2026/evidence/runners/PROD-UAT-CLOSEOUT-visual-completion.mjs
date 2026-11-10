import { chromium } from "../../../../frontend/node_modules/playwright/index.mjs";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { join, resolve } from "node:path";
const origin = "http://127.0.0.1:14300";
const output = resolve(
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110",
  process.env.VISUAL_COMPLETION_OUTPUT ?? "visual-completion",
);
await mkdir(join(output, "screenshots"), { recursive: true });
const result = {
  testedSource:
    process.env.VISUAL_TESTED_SOURCE ??
    "source revision documented by the enclosing run",
  captures: [],
  unavailable: [],
  errors: [],
  dialogs: [],
};
const browser = await chromium.launch();
const fixtures = {};
for (const [key, file] of Object.entries({
  owner: "r2b2c_owner_fixture.py",
  member: "r5b_unified_saved_fixture.py",
  social: "r5d_followers_messaging_fixture.py",
}))
  fixtures[key] = await readFile(`backend/scripts/${file}`, "utf8");
const pages = {};
async function pageFor(role) {
  if (pages[role]) return pages[role];
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
    serviceWorkers: "block",
  });
  const source = fixtures[role];
  const value = (key) =>
    source.match(new RegExp(`^${key} = "([^"]+)"`, "m"))[1];
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const login = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: {
      Origin: origin,
      "X-XSRF-TOKEN": (await context.cookies(origin)).find(
        (row) => row.name === "XSRF-TOKEN",
      ).value,
    },
    data: {
      email: value(role === "member" ? "TARGET_EMAIL" : "OWNER_EMAIL"),
      password: value("PASSWORD"),
    },
  });
  if (login.status() !== 200)
    throw new Error(`${role} synthetic fixture login ${login.status()}`);
  return (pages[role] = await context.newPage());
}
async function settle(page) {
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  await page
    .waitForLoadState("networkidle", { timeout: 15000 })
    .catch(() => {});
  await page
    .waitForFunction(
      () =>
        ![...document.querySelectorAll("#main-content p")].some((node) =>
          /^(Loading|Загрузка)/.test(node.textContent.trim()),
        ),
      null,
      { timeout: 15000 },
    )
    .catch(() => {});
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .map((animation) => animation.finished.catch(() => {})),
    ),
  );
}
async function visit(role, path, width = 390) {
  const page = await pageFor(role);
  await page.setViewportSize({ width, height: 844 });
  await page.goto(`${origin}/en${path}`);
  await settle(page);
  return page;
}
let serial = 0;
async function capture(page, name, sources, scope) {
  await settle(page);
  if (scope) {
    await scope.evaluate((node) => node.scrollIntoView({ block: "start" }));
    await page.evaluate(() => scrollBy(0, -90));
  }
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  const filename = `${String(++serial).padStart(3, "0")}-${name}.png`;
  await page.screenshot({
    path: join(output, "screenshots", filename),
    fullPage: false,
  });
  const geometry = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
    width: innerWidth,
  }));
  result.captures.push({
    filename,
    sources,
    path: page.url().replace(origin, ""),
    sha256: createHash("sha256")
      .update(await readFile(join(output, "screenshots", filename)))
      .digest("hex"),
    ...geometry,
    visualInspection: "PENDING_ORIGINAL_REVIEW",
  });
  if (geometry.scroll > geometry.client + 1)
    result.errors.push({ name, problem: "horizontal_overflow", ...geometry });
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
}
async function attempt(name, run) {
  if (
    process.env.VISUAL_COMPLETION_FILTER &&
    !name.match(new RegExp(process.env.VISUAL_COMPLETION_FILTER))
  )
    return;
  try {
    await run();
  } catch (error) {
    result.errors.push({ name, problem: error.message });
  }
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
}
async function openDetails(page, selector, name, sources) {
  const details = page.locator(selector).first();
  if (!(await details.count()) || !(await details.isVisible())) {
    result.unavailable.push({
      name,
      sources,
      reason: "Not rendered by the current synthetic fixture/state",
    });
    return;
  }
  if ((await details.getAttribute("open")) === null)
    await details.locator("summary").first().click();
  await capture(page, name, sources, details.locator("summary").first());
}
async function modalKeyboard(page, name) {
  const dialog = page.getByRole("dialog");
  const controls = dialog.locator(
    "button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href]",
  );
  const initialFocusInside = await dialog.evaluate((node) =>
    node.contains(document.activeElement),
  );
  await controls.last().focus();
  await page.keyboard.press("Tab");
  const forwardWrap = await controls
    .first()
    .evaluate((node) => node === document.activeElement);
  await controls.first().focus();
  await page.keyboard.press("Shift+Tab");
  const reverseWrap = await controls
    .last()
    .evaluate((node) => node === document.activeElement);
  await page.keyboard.press("Escape");
  await settle(page);
  (result.modalKeyboard ??= []).push({
    name,
    initialFocusInside,
    forwardWrap,
    reverseWrap,
    escapeCloses: (await dialog.count()) === 0,
  });
}
try {
  await attempt("collections-remaining", async () => {
    let page = await visit("member", "/collections");
    await page
      .getByRole("button", { name: "New collection", exact: true })
      .click();
    await capture(
      page,
      "new-collection",
      [46],
      page.locator("#new-collection-form"),
    );
    await page.goto(`${origin}/en/collections`);
    await settle(page);
    for (const [id, source] of [
      ["collection", 51],
      ["duplicate", 52],
      ["former", 53],
      ["archive", 54],
      ["deleted", 55],
    ]) {
      const button = page.locator(`#state-tab-${id}`);
      await button.click();
      await capture(page, `collection-section-${id}`, [50, source], button);
    }
    await page.locator("#state-tab-collection").click();
    await settle(page);
    await page.getByRole("button", { name: "Table", exact: true }).click();
    await settle(page);
    await openDetails(
      page,
      "details.row-actions",
      "collection-table-row-menu-mobile",
      [59],
    );
    await page.setViewportSize({ width: 1440, height: 900 });
    await settle(page);
    await openDetails(
      page,
      "details.row-actions",
      "collection-table-row-menu-desktop",
      [58],
    );
  });
  await attempt("item-edit-disclosures", async () => {
    const page = await visit(
      "member",
      "/items/75b00000-0000-4000-8000-000000000003",
    );
    await openDetails(
      page,
      "details.visibility-control",
      "item-visibility-loaded",
      [63],
    );
    await page.getByRole("button", { name: "Edit", exact: true }).click();
    await settle(page);
    const details = page.locator("details");
    for (let index = 0; index < (await details.count()); index++) {
      const current = details.nth(index);
      if (!(await current.isVisible())) continue;
      const label = (
        await current.locator("summary").first().innerText()
      ).trim();
      const sources = label.includes("Description")
        ? [65]
        : label === "Additional fields"
          ? [66]
          : label.startsWith("Tags")
            ? [67]
            : label.startsWith("Manage Tags")
              ? [68]
              : label.startsWith("Acquisition")
                ? [69]
                : label.startsWith("Packaging")
                  ? [70]
                  : label.startsWith("Characteristics")
                    ? [71]
                    : [];
      if ((await current.getAttribute("open")) === null)
        await current.locator("summary").first().click();
      await capture(
        page,
        `item-edit-${index}-${label.replace(/[^a-zA-Z]+/g, "-").slice(0, 40)}`,
        sources,
        current.locator("summary").first(),
      );
    }
  });
  await attempt("workspace-nested", async () => {
    const page = await visit(
      "owner",
      "/catalogue/manage/items/72d2c000-0000-4000-8000-000000000001",
      1440,
    );
    await openDetails(
      page,
      "details.record-editor",
      "model-record-editor",
      [17],
    );
    await openDetails(
      page,
      "details.localized-details",
      "model-localized-details",
      [18],
    );
    await page.locator("details.record-editor > summary").click();
    await settle(page);
    await openDetails(
      page,
      "details.readiness-details",
      "model-readiness",
      [19],
    );
    const upload = page.getByRole("button", {
      name: "Upload another image",
      exact: true,
    });
    if (await upload.count()) await upload.click();
    const add = page.getByRole("button", { name: "Add image", exact: true });
    if (await add.count()) await add.click();
    await openDetails(
      page,
      "details.optional-media-details",
      "model-optional-media",
      [20],
    );
    await openDetails(
      page,
      "details.timeline-panel",
      "model-history-loaded",
      [34],
    );
    await openDetails(
      page,
      "details.event-technical",
      "model-event-technical",
      [35],
    );
    await openDetails(
      page,
      "details.inline-technical",
      "model-alternative-technical",
      [29],
    );
  });
  for (const view of ["images", "history"])
    await attempt(`audit-${view}`, async () => {
      const page = await visit("owner", `/catalogue/media-review?view=${view}`);
      await page.locator(".advanced-toggle").click();
      await capture(
        page,
        `audit-${view}-all-filters`,
        [30],
        page.locator("#media-audit-advanced"),
      );
      await page.locator(".advanced-toggle").click();
      await settle(page);
      await openDetails(
        page,
        "app-catalogue-media-audit-panel details.technical-details",
        `audit-${view}-record-details`,
        [view === "history" ? 32 : 31],
      );
    });
  await attempt("nested-community", async () => {
    const page = await visit("social", "/community");
    await openDetails(page, "details.composer", "community-composer", [76]);
    await openDetails(
      page,
      "details.attachment-panel",
      "community-attachments",
      [77],
    );
  });
  await attempt("profile-message-dialog", async () => {
    const page = await visit("social", "/u/r5d-sender");
    const trigger = page.getByRole("button", { name: "Message", exact: true });
    if ((await trigger.count()) && (await trigger.isEnabled())) {
      await trigger.click();
      await capture(
        page,
        "profile-start-message",
        [86],
        page.getByRole("dialog"),
      );
      await page.keyboard.press("Escape");
    } else
      result.unavailable.push({
        sources: [86],
        reason:
          "The current fixture profile does not expose a Message command to this actor",
      });
  });
  await attempt("native-post-delete-confirm", async () => {
    const page = await visit(
      "member",
      "/community/posts/75b00000-0000-4000-8000-000000000005",
    );
    page.once("dialog", async (dialog) => {
      result.dialogs.push({
        type: dialog.type(),
        message: dialog.message(),
        action: "dismiss",
        mutation: false,
      });
      await dialog.dismiss();
    });
    await page
      .getByRole("button", { name: "Delete post", exact: true })
      .click();
    await settle(page);
  });
  await attempt("settled-owner-menu", async () => {
    const page = await visit("owner", "/home");
    await page.locator("#mobile-menu-button").click();
    await settle(page);
    const close = page.locator(
      "#mobile-navigation .mobile-drawer-header button",
    );
    await close.focus();
    result.ownerMenu = await close.evaluate((node) => ({
      bounds: node.getBoundingClientRect().toJSON(),
      color: getComputedStyle(node).color,
      background: getComputedStyle(node).backgroundColor,
      label: node.getAttribute("aria-label"),
    }));
    await capture(page, "owner-menu-settled-close-focused", [8, 9]);
    await page.keyboard.press("Escape");
  });
  await attempt("exact-remaining-read-panels", async () => {
    let page = await visit("member", "/collections?view=table");
    await openDetails(
      page,
      ".mobile-item-list details.row-actions",
      "collection-mobile-list-row-menu",
      [59],
    );
    page = await visit(
      "owner",
      "/catalogue/media-review?item=72d2c000-0000-4000-8000-000000000001",
      1440,
    );
    await openDetails(
      page,
      ".detail-copy details.technical-disclosure",
      "review-detail-technical",
      [39],
    );
    await openDetails(
      page,
      ".detail-copy details",
      "review-detail-historical-cohort",
      [40],
    );
    await openDetails(
      page,
      "details.supporting-panel",
      "review-decision-history",
      [41],
    );
    await openDetails(
      page,
      "details.inline-technical",
      "review-alternative-technical",
      [29],
    );
    page = await visit(
      "owner",
      "/catalogue/media-review?selected=72d2c000-0000-4000-8000-000000000001",
      1440,
    );
    await page
      .getByRole("button", { name: "Preview readiness", exact: true })
      .click();
    await settle(page);
    await openDetails(
      page,
      "details.preview-technical",
      "batch-readonly-preview-technical",
      [13],
    );
    page = await visit(
      "owner",
      "/catalogue/manage/items/72d2c000-0000-4000-8000-000000000001",
      1440,
    );
    await openDetails(
      page,
      "details.readiness-details",
      "model-technical-status",
      [19],
    );
    await page
      .getByRole("button", { name: "Replace image", exact: true })
      .click();
    await openDetails(
      page,
      "details.optional-media-details",
      "model-optional-caption-attribution",
      [20],
    );
  });
  await attempt("logo-lifecycle", async () => {
    const page = await visit("owner", "/catalogue/logos", 390);
    const context = page.context();
    const headers = {
      Origin: origin,
      "X-XSRF-TOKEN": (await context.cookies(origin)).find(
        (row) => row.name === "XSRF-TOKEN",
      ).value,
    };
    const created = process.env.VISUAL_LOGO_TARGET
      ? await context.request.get(
          `${origin}/api/v1/catalogue/authoring/manufacturers/${process.env.VISUAL_LOGO_TARGET}`,
        )
      : await context.request.post(
          `${origin}/api/v1/catalogue/authoring/manufacturers`,
          {
            headers,
            data: {
              name: `UAT Closeout Logo Surface ${Date.now()}`,
              display_name_en: "Synthetic logo surface target",
              display_name_ru:
                "Синтетический изготовитель для проверки логотипа",
            },
          },
        );
    if (![200, 201].includes(created.status()))
      throw new Error(
        `Synthetic logo target creation/read ${created.status()}`,
      );
    const target = await created.json();
    result.logoFixture = {
      manufacturerId: target.id,
      name: target.name,
      purpose: "isolated synthetic UI surface coverage",
      cleanupRequired: true,
    };
    await writeFile(
      join(output, "results.json"),
      JSON.stringify(result, null, 2),
    );
    await page.goto(
      `${origin}/en/catalogue/logos?kind=manufacturer&target=${target.id}`,
    );
    await settle(page);
    const png = await page.screenshot({
      clip: { x: 0, y: 0, width: 128, height: 128 },
    });
    await page.getByRole("button", { name: "Add logo", exact: true }).click();
    await page
      .locator("input[type=file]")
      .setInputFiles({
        name: "synthetic-logo.png",
        mimeType: "image/png",
        buffer: png,
      });
    await page.locator("select[name=logoRights]").selectOption("own_work");
    await page
      .locator("[name=logoAuthor]")
      .fill("Synthetic test fixture author");
    await page
      .locator("[name=logoUsage]")
      .fill("Synthetic test navigation logo in isolated automation only.");
    await page
      .locator("[name=logoLegal]")
      .fill(
        "Own synthetic application screenshot, created for this isolated fixture.",
      );
    await page.locator("[name=logoRightsConfirmed]").check();
    await capture(
      page,
      "logo-explicit-rights",
      [],
      page.locator(".legal-confirmation"),
    );
    await page
      .getByRole("button", { name: "Save and activate", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Disable logo", exact: true })
      .waitFor({ timeout: 30000 });
    await settle(page);
    await openDetails(page, ".history-section > details", "logo-history", [23]);
    await openDetails(page, ".latest-operation", "logo-latest-operation", [24]);
    await openDetails(
      page,
      ".history-row details.technical-inline",
      "logo-record-technical",
      [25],
    );
    await page
      .getByRole("button", { name: "Disable logo", exact: true })
      .click();
    await capture(
      page,
      "logo-disable-confirm-cancel",
      [26],
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
    const logoIds = await page
      .locator(".history-row code,.history-row details.technical-inline p")
      .allTextContents();
    result.logoFixture.visibleRecordedIds = logoIds;
    await page
      .getByRole("button", { name: "Replace logo", exact: true })
      .click();
    await page
      .locator("input[type=file]")
      .setInputFiles({
        name: "synthetic-malformed.png",
        mimeType: "image/png",
        buffer: Buffer.from("deliberately malformed synthetic PNG fixture"),
      });
    await page.locator("select[name=logoRights]").selectOption("own_work");
    await page
      .locator("[name=logoAuthor]")
      .fill("Synthetic test fixture author");
    await page
      .locator("[name=logoUsage]")
      .fill("Synthetic rejected image fixture, isolated test only.");
    await page
      .locator("[name=logoLegal]")
      .fill(
        "Malformed synthetic bytes for bounded unavailable/recovery presentation.",
      );
    await page.locator("[name=logoRightsConfirmed]").check();
    await page
      .getByRole("button", { name: "Save and activate", exact: true })
      .click();
    await page.locator(".recovery-panel").waitFor({ timeout: 30000 });
    await settle(page);
    await openDetails(
      page,
      ".recovery-panel details.technical-inline",
      "logo-malformed-recovery-technical",
      [22],
    );
  });
  await attempt("wishlist-conditional", async () => {
    const page = await visit("member", "/wishlist");
    const context = page.context();
    const headers = {
      Origin: origin,
      "X-XSRF-TOKEN": (await context.cookies(origin)).find(
        (row) => row.name === "XSRF-TOKEN",
      ).value,
    };
    result.wishlistFixture = { ids: [], cleanupRequired: true };
    for (const name of [
      "Synthetic active surface model",
      "Synthetic dismissed surface model",
    ]) {
      const response = await context.request.post(`${origin}/api/v1/wishlist`, {
        headers,
        data: {
          name,
          target_collection_id: "75b00000-0000-4000-8000-000000000002",
        },
      });
      if (response.status() !== 201)
        throw new Error(`Synthetic Wishlist creation ${response.status()}`);
      result.wishlistFixture.ids.push((await response.json()).id);
      await writeFile(
        join(output, "results.json"),
        JSON.stringify(result, null, 2),
      );
    }
    const dismissed = await context.request.post(
      `${origin}/api/v1/wishlist/${result.wishlistFixture.ids[1]}/dismiss`,
      { headers, data: {} },
    );
    if (dismissed.status() !== 200)
      throw new Error(`Synthetic Wishlist dismiss ${dismissed.status()}`);
    await page.reload();
    await settle(page);
    const filters = page.locator(".filter-toggle");
    if ((await filters.getAttribute("aria-expanded")) === "false")
      await filters.click();
    await capture(
      page,
      "wishlist-mobile-filters",
      [91],
      page.locator("#wishlist-filters"),
    );
    await openDetails(page, ".card-action-menu", "wishlist-active-menu", [92]);
    await page
      .getByRole("button", { name: /Acquired|Convert/ })
      .first()
      .click();
    await capture(
      page,
      "wishlist-conversion-cancel",
      [95],
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Dismissed", exact: true }).click();
    await settle(page);
    await openDetails(
      page,
      ".card-action-menu",
      "wishlist-dismissed-menu",
      [93],
    );
  });
  await attempt("merge-confirmation-readonly", async () => {
    const page = await visit("owner", "/catalogue/duplicates");
    const context = page.context();
    const headers = {
      Origin: origin,
      "X-XSRF-TOKEN": (await context.cookies(origin)).find(
        (row) => row.name === "XSRF-TOKEN",
      ).value,
    };
    result.mergeFixture = {
      ids: process.env.VISUAL_MERGE_IDS?.split(",") ?? [],
      cleanupRequired: true,
      mergeExecuted: false,
    };
    if (!result.mergeFixture.ids.length)
      for (const suffix of ["A", "B"]) {
        const response = await context.request.post(
          `${origin}/api/v1/catalogue/authoring/items`,
          {
            headers,
            data: {
              name: `Synthetic merge surface ${suffix}`,
              manufacturer_id: "9a4c837e-7cf5-4639-8a6c-eb118cb80d7c",
              aliases: ["Synthetic identical surface subject"],
            },
          },
        );
        if (response.status() !== 201)
          throw new Error(`Synthetic merge item ${response.status()}`);
        result.mergeFixture.ids.push((await response.json()).id);
        await writeFile(
          join(output, "results.json"),
          JSON.stringify(result, null, 2),
        );
      }
    for (const id of result.mergeFixture.ids) {
      const current = await (
        await context.request.get(
          `${origin}/api/v1/catalogue/authoring/items/${id}`,
        )
      ).json();
      const patched = await context.request.patch(
        `${origin}/api/v1/catalogue/authoring/items/${id}`,
        {
          headers,
          data: {
            expected_lock_version: current.lock_version,
            aliases_to_add: ["Synthetic identical surface subject"],
          },
        },
      );
      if (patched.status() !== 200)
        throw new Error(`Synthetic alias setup ${patched.status()}`);
    }
    await page
      .locator("details.technical-disclosure > summary")
      .first()
      .click();
    await page
      .locator("[name=catalogueItemId]")
      .fill(result.mergeFixture.ids[0]);
    await page.locator("[name=secondItemId]").fill(result.mergeFixture.ids[1]);
    await page
      .getByRole("button", { name: "Preview merge", exact: true })
      .click();
    await page.locator("[aria-labelledby=preview-heading]").waitFor();
    await settle(page);
    await openDetails(
      page,
      "[aria-labelledby=preview-heading] details.technical-disclosure",
      "merge-preview-technical",
      [37],
    );
    await page
      .locator("[name=reason]")
      .fill(
        "Synthetic UI-only confirmation inspection; no merge will be executed.",
      );
    await page.locator("[name=confirmed]").check();
    await page
      .getByRole("button", { name: "Review and merge", exact: true })
      .click();
    await capture(
      page,
      "merge-confirmation-cancel",
      [38],
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
  });
  await attempt("fresh-owner-and-scope-panels", async () => {
    let page = await visit(
      "member",
      "/collections?scope=all&collection=75b00000-0000-4000-8000-000000000002",
    );
    const recover = page.getByRole("button", {
      name: "Choose Collections",
      exact: true,
    });
    await recover.click();
    await capture(
      page,
      "invalid-scope-explicit-chooser",
      [57],
      page.locator("#collection-scope-chooser"),
    );
    page = await visit(
      "owner",
      "/catalogue/manage/items/cdd2d6dd-db26-4dc1-90b8-2a9063fa9609",
    );
    await openDetails(
      page,
      "details.readiness-details",
      "mobile-model-technical-status",
      [19],
    );
    await page
      .getByRole("button", { name: "Replace image", exact: true })
      .click();
    await settle(page);
    await openDetails(
      page,
      "details.optional-media-details",
      "model-optional-caption",
      [20],
    );
    page = await visit(
      "owner",
      "/catalogue/media-review?item=72d2c000-0000-4000-8000-000000000001",
    );
    await openDetails(
      page,
      ".historical-cohort > details",
      "historical-cohort-readonly",
      [40],
    );
  });
  await attempt("batch-normal-api-fixture", async () => {
    const page = await visit("owner", "/catalogue/media-review", 1440),
      context = page.context();
    const headers = {
      Origin: origin,
      "X-XSRF-TOKEN": (await context.cookies(origin)).find(
        (row) => row.name === "XSRF-TOKEN",
      ).value,
    };
    async function api(method, path, data, expected = 200) {
      const response = await context.request[method](
        `${origin}/api/v1${path}`,
        { headers, data },
      );
      if (response.status() !== expected)
        throw new Error(
          `Synthetic batch setup ${method} ${path}: ${response.status()} ${(await response.json()).detail?.code ?? ""}`,
        );
      result.batchFixture.api.push({ method, path, status: response.status() });
      await writeFile(
        join(output, "results.json"),
        JSON.stringify(result, null, 2),
      );
      return response.json();
    }
    result.batchFixture = {
      api: [],
      cleanupRequired: true,
      batchPublicationSubmitted: false,
    };
    const maker = await api(
      "get",
      "/catalogue/authoring/manufacturers/9a4c837e-7cf5-4639-8a6c-eb118cb80d7c",
    );
    if (maker.editorial_state !== "published")
      await api(
        "post",
        `/catalogue/authoring/manufacturers/${maker.id}/publish`,
        { expected_lock_version: maker.lock_version },
      );
    const item = process.env.VISUAL_BATCH_ITEM
      ? await api(
          "get",
          `/catalogue/authoring/items/${process.env.VISUAL_BATCH_ITEM}`,
        )
      : await api(
          "post",
          "/catalogue/authoring/items",
          {
            name: `Synthetic batch confirmation surface ${Date.now()}`,
            manufacturer_id: "9a4c837e-7cf5-4639-8a6c-eb118cb80d7c",
          },
          201,
        );
    result.batchFixture.itemId = item.id;
    await api("post", `/catalogue/authoring/items/${item.id}/publish`, {
      expected_lock_version: item.lock_version,
    });
    const bytes = await page.screenshot({
      clip: { x: 0, y: 0, width: 256, height: 256 },
    });
    const intent = await api(
      "post",
      `/catalogue/media/items/${item.id}/upload-intent`,
      {
        filename: "synthetic-surface.png",
        media_type: "image/png",
        view_type: "front",
        content_kind: "photograph",
        prototype_granularity: null,
      },
      201,
    );
    result.batchFixture.mediaId = intent.submission.id;
    const upload = intent.upload;
    const uploadUrl = new URL(upload.url, origin);
    if (!["127.0.0.1", "localhost"].includes(uploadUrl.hostname))
      throw new Error("Synthetic upload refused outside local automation");
    const uploaded = await context.request.post(uploadUrl.href, {
      multipart: {
        ...upload.fields,
        file: {
          name: "synthetic-surface.png",
          mimeType: "image/png",
          buffer: bytes,
        },
      },
    });
    if (![200, 201, 204].includes(uploaded.status()))
      throw new Error(`Synthetic Garage upload ${uploaded.status()}`);
    await api("post", `/catalogue/media/${intent.submission.id}/finalize`, {
      rights_basis: "own_work",
      rights_confirmed: true,
    });
    let submission;
    for (let attempt = 0; attempt < 30; attempt++) {
      submission = await api(
        "get",
        `/catalogue/media/submissions/${intent.submission.id}`,
      );
      if (submission.status === "pending_review") break;
      await page.waitForTimeout(200);
    }
    if (submission.status !== "pending_review")
      throw new Error(
        `Synthetic processing did not settle: ${submission.status}`,
      );
    await api(
      "post",
      `/catalogue/review/media/${intent.submission.id}/approve`,
      {
        review_fingerprint: submission.review_fingerprint,
        reason: "Own synthetic image for bounded UI confirmation coverage.",
      },
    );
    await api(
      "post",
      `/catalogue/review/media/${intent.submission.id}/select`,
      {},
    );
    const detail = await api(
      "get",
      `/catalogue/review/illustrations/items/${item.id}`,
    );
    await api(
      "put",
      `/catalogue/review/illustrations/items/${item.id}/decision`,
      {
        expected_selection_fingerprint: detail.selection.selection_fingerprint,
        expected_item_lock_version: detail.item_lock_version,
        decision: "suitable",
      },
    );
    await page.goto(`${origin}/en/catalogue/media-review?selected=${item.id}`);
    await settle(page);
    const responseReady = page.waitForResponse(
      (response) =>
        response.url().includes("/batch-preview") &&
        response.request().method() === "POST",
    );
    await page
      .getByRole("button", { name: "Preview readiness", exact: true })
      .click();
    const previewResponse = await responseReady;
    result.batchFixture.previewStatus = previewResponse.status();
    await page.locator(".batch-preview").waitFor();
    await settle(page);
    await openDetails(
      page,
      ".preview-technical",
      "batch-prepublication-technical",
      [13],
    );
    const publish = page.locator(".batch-preview button.primary");
    await publish.click();
    await capture(
      page,
      "batch-publication-confirmation-cancel",
      [14],
      page.getByRole("dialog"),
    );
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Cancel", exact: true })
      .click();
  });
  await attempt("batch-existing-keyboard", async () => {
    const page = await visit(
      "owner",
      "/catalogue/media-review?selected=6a7a7a6c-bbdb-450c-b80f-b5d6ad20daf8",
      1440,
    );
    await page
      .getByRole("button", { name: "Preview readiness", exact: true })
      .click();
    await page.locator(".batch-preview").waitFor();
    await settle(page);
    await page.locator(".batch-preview button.primary").click();
    await settle(page);
    const dialog = page.getByRole("dialog"),
      confirm = page.locator("#batch-confirm-publish");
    await confirm.focus();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    result.batchKeyboard = {
      tabWrapsInDialog: await dialog.evaluate((node) =>
        node.contains(document.activeElement),
      ),
      activeText: await page.evaluate(() =>
        document.activeElement?.textContent?.trim().slice(0, 100),
      ),
    };
    await page.keyboard.press("Escape");
    await settle(page);
    result.batchKeyboard.escapeCloses = (await dialog.count()) === 0;
    result.batchKeyboard.returnedToPublish = await page
      .locator(".batch-preview button.primary")
      .evaluate((node) => node === document.activeElement);
    await page.goto(
      `${origin}/en/catalogue/media-review?item=6a7a7a6c-bbdb-450c-b80f-b5d6ad20daf8`,
    );
    await settle(page);
    await openDetails(
      page,
      "details.supporting-panel",
      "normal-manual-decision-history",
      [41],
    );
  });
  await attempt("modal-keyboard-audit", async () => {
    let page = await visit(
      "social",
      "/community/posts/75b00000-0000-4000-8000-000000000005",
    );
    await page.getByRole("button", { name: "Report", exact: true }).click();
    await settle(page);
    await modalKeyboard(page, "community-post-report");
    page = await visit("owner", "/catalogue/duplicates");
    await page
      .locator("details.technical-disclosure > summary")
      .first()
      .click();
    await page
      .locator("[name=catalogueItemId]")
      .fill("6da1222a-8697-4d3c-af64-da073bcfb1f6");
    await page
      .locator("[name=secondItemId]")
      .fill("a18d0b6c-ec9d-4203-9644-6a44365eb110");
    await page
      .getByRole("button", { name: "Preview merge", exact: true })
      .click();
    await page.locator("[name=reason]").waitFor();
    await page
      .locator("[name=reason]")
      .fill("Synthetic UI-only confirmation inspection; no merge execution.");
    await page.locator("[name=confirmed]").check();
    await page
      .getByRole("button", { name: "Review and merge", exact: true })
      .click();
    await settle(page);
    await modalKeyboard(page, "duplicate-merge-confirm");
  });
  await attempt("final-after-visual-fixes", async () => {
    let page = await visit("member", "/collections?view=table", 1440);
    await page
      .locator(".desktop-item-table .row-actions > summary")
      .first()
      .click();
    await settle(page);
    const menu = page.locator(".desktop-item-table .row-actions[open] > div");
    await capture(page, "table-menu-unclipped-final-1440", [58], menu);
    result.tableMenu = await menu.evaluate((node) => {
      const box = node.getBoundingClientRect(),
        table = node.closest(".table-wrap").getBoundingClientRect();
      const hit = document.elementFromPoint(
        box.left + box.width / 2,
        box.bottom - 8,
      );
      return {
        menu: box.toJSON(),
        table: table.toJSON(),
        bottomActionHit: node.contains(hit),
        wrapperScroll: node.closest(".table-wrap").scrollWidth,
        wrapperClient: node.closest(".table-wrap").clientWidth,
      };
    });
    page = await visit(
      "owner",
      "/catalogue/media-review?item=72d2c000-0000-4000-8000-000000000001",
    );
    await capture(
      page,
      "legacy-review-detail-final-390",
      [39],
      page.locator(".detail-panel"),
    );
    await capture(
      page,
      "legacy-alternatives-unavailable-final-390",
      [29],
      page.locator(".alternative-grid"),
    );
    page = await visit("owner", "/catalogue/media-review?view=history");
    await openDetails(
      page,
      "details.technical-details",
      "audit-history-wrap-final-390",
      [32],
    );
    page = await visit(
      "owner",
      "/catalogue/logos?kind=manufacturer&target=9a4c837e-7cf5-4639-8a6c-eb118cb80d7c",
    );
    const choose = page
      .getByRole("button", {
        name: /Replace logo|Review and try again/,
        exact: true,
      })
      .first();
    await choose.click();
    await page
      .locator("input[type=file]")
      .setInputFiles({
        name: "synthetic-bad-local-only.png",
        mimeType: "image/png",
        buffer: Buffer.from(
          "deliberately malformed local preview; no upload or submission",
        ),
      });
    await page.locator(".proposed-preview .image-empty").waitFor();
    await capture(
      page,
      "logo-local-invalid-preview-fallback-final-390",
      [22],
      page.locator(".new-image-card"),
    );
    result.logoLocalNoSubmit = true;
  });
  await attempt("loaded-tab-and-info-states", async () => {
    let page = await visit("social", "/community");
    for (const label of ["Latest", "Following"]) {
      await page.getByRole("tab", { name: label, exact: true }).click();
      await settle(page);
      await capture(
        page,
        `community-${label.toLowerCase()}-settled-final-390`,
        [78],
        page.locator(".feed-tabs"),
      );
    }
    page = await visit("owner", "/catalogue/manage", 1440);
    await page.getByRole("tab", { name: "Models", exact: true }).click();
    await settle(page);
    await capture(
      page,
      "catalogue-manage-models-settled-final-1440",
      [27, 28],
      page.locator("[role=tablist]"),
    );
    result.infoKeyboard = [];
    for (const path of ["/catalogue/media-review?view=images", "/transfers"]) {
      page = await visit(path === "/transfers" ? "member" : "owner", path, 390);
      const trigger = page.locator("app-info-disclosure button").first();
      await trigger.focus();
      await page.keyboard.press("Enter");
      const panel = trigger.locator("..").locator(".info-popover");
      await panel.waitFor();
      const bounds = await panel.boundingBox();
      await page.keyboard.press("Escape");
      await page.waitForFunction(
        (node) => node.getAttribute("aria-expanded") === "false",
        await trigger.elementHandle(),
      );
      await page.evaluate(
        () =>
          new Promise((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(resolve)),
          ),
      );
      result.infoKeyboard.push({
        path,
        bounds,
        closedAfterRender: (await panel.count()) === 0,
        focusReturned: await trigger.evaluate(
          (node) => document.activeElement === node,
        ),
      });
    }
  });
} finally {
  await browser.close();
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
  console.log(
    JSON.stringify({
      captures: result.captures.length,
      unavailable: result.unavailable,
      errors: result.errors,
      dialogs: result.dialogs,
    }),
  );
}
