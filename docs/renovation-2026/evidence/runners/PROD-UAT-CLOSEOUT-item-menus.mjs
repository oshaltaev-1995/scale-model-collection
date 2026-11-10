import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
const { chromium, expect: baseExpect } = await import(
  pathToFileURL(resolve("frontend/node_modules/@playwright/test/index.mjs"))
    .href
);
const expect = baseExpect.configure({ timeout: 30000 });
const origin = "http://127.0.0.1:14300";
const output = resolve(
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/item-menus",
);
await mkdir(output, { recursive: true });
const result = {
  screenshots: [],
  assertions: [],
  errors: [],
  fixtureSetup: [],
};
const browser = await chromium.launch();
let serial = 0;
async function login(email, password) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    colorScheme: "dark",
    serviceWorkers: "block",
  });
  await context.request.get(`${origin}/api/v1/auth/csrf`);
  const csrf = (await context.cookies(origin)).find(
    (c) => c.name === "XSRF-TOKEN",
  )?.value;
  const response = await context.request.post(`${origin}/api/v1/auth/login`, {
    headers: { Origin: origin, "X-XSRF-TOKEN": csrf ?? "" },
    data: { email, password },
  });
  expect(response.status()).toBe(200);
  return context.newPage();
}
async function capture(page, name, locator) {
  await expect(locator).toBeVisible();
  await locator.scrollIntoViewIfNeeded();
  await page.evaluate(
    () =>
      new Promise((done) =>
        requestAnimationFrame(() => requestAnimationFrame(done)),
      ),
  );
  const filename = `${String(++serial).padStart(2, "0")}-${name}.png`;
  await page.screenshot({ path: join(output, filename), fullPage: false });
  const geometry = await locator.boundingBox();
  result.screenshots.push({
    filename,
    sha256: createHash("sha256")
      .update(await readFile(join(output, filename)))
      .digest("hex"),
    url: new URL(page.url()).pathname,
    geometry,
  });
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth + 1,
    ),
  ).toBe(true);
}
async function api(page, method, path, data) {
  const context = page.context();
  const csrf = (await context.cookies(origin)).find(
    (c) => c.name === "XSRF-TOKEN",
  )?.value;
  const response = await context.request[method](`${origin}/api/v1${path}`, {
    headers: { Origin: origin, "X-XSRF-TOKEN": csrf ?? "" },
    ...(data === undefined ? {} : { data }),
  });
  expect(
    response.ok(),
    `${method} ${path}: ${response.status()} ${await response.text()}`,
  ).toBe(true);
  return response.status() === 204 ? null : response.json();
}
try {
  const page = await login(
    "r2b2c-reviewer@example.com",
    process.env.UAT_R2_PASSWORD,
  );
  await page.goto(`${origin}/en/items/335b633e-3914-4c7c-bc4b-7a3445da56ae`);
  await expect(
    page.getByRole("button", { name: "Edit", exact: true }),
  ).toBeEnabled();
  await page
    .getByRole("button", { name: "More item actions", exact: true })
    .click();
  await capture(
    page,
    "item-action-menu-en-dark-390",
    page.locator("#item-action-disclosure"),
  );
  for (const label of ["Add event", "Add valuation", "Remove"]) {
    if (!(await page.locator("#item-action-disclosure").count()))
      await page
        .getByRole("button", { name: "More item actions", exact: true })
        .click();
    await page
      .locator("#item-action-disclosure")
      .getByRole("button", { name: label, exact: true })
      .click();
    await capture(
      page,
      `${label.replaceAll(" ", "-").toLowerCase()}-dialog-en-dark-390`,
      page.getByRole("dialog"),
    );
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    result.assertions.push(`${label} opened and cancelled without submission`);
  }
  // These exact IDs were created by this package's successful real import journey.
  // No manual-development or production destination is accepted by this runner.
  expect(new URL(origin).hostname).toBe("127.0.0.1");
  const itemId = "335b633e-3914-4c7c-bc4b-7a3445da56ae";
  const collectionId = "72b2c000-0000-4000-8000-000000000007";
  const current = await api(page, "get", `/items/${itemId}`);
  expect(current.collection_id).toBe(collectionId);
  const metadata = {
    prototype_brand: "Synthetic UAT works",
    prototype_model: "Inspectable fixture",
    series: "Bounded review",
    vehicle_type: "car",
  };
  await api(page, "patch", `/items/${itemId}`, metadata);
  const definitions = await api(
    page,
    "get",
    `/collections/${collectionId}/characteristics`,
  );
  const definition =
    definitions.find((row) => row.name === "UAT inspected characteristic") ??
    (await api(page, "post", `/collections/${collectionId}/characteristics`, {
      name: "UAT inspected characteristic",
      value_type: "text",
      options: null,
      sort_order: 0,
    }));
  await api(page, "put", `/items/${itemId}/characteristics`, {
    values: [
      { definition_id: definition.id, value: "Synthetic visible value" },
    ],
  });
  result.fixtureSetup.push({
    itemId,
    collectionId,
    characteristicDefinitionId: definition.id,
    metadata,
    characteristicValue: "Synthetic visible value",
    cleanup:
      "exact package-created item and definition; isolated package database is disposed by root",
  });
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Edit", exact: true }),
  ).toBeEnabled();
  const additional = page.locator(".item-additional");
  await expect(additional).toBeVisible();
  await additional.locator("summary").click();
  await expect(additional).toContainText("Synthetic visible value");
  await capture(
    page,
    "readonly-additional-body-en-dark-390",
    additional.locator(".additional-details-content"),
  );
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const characteristics = page.locator("details.edit-disclosure").filter({
    has: page.locator("summary").filter({ hasText: "Characteristics" }),
  });
  await characteristics.locator("summary").click();
  await expect(characteristics.getByRole("textbox")).toHaveValue(
    "Synthetic visible value",
  );
  await capture(
    page,
    "characteristics-editor-en-dark-390",
    characteristics.locator("form"),
  );
  result.assertions.push(
    "Additional read view and Characteristics edit disclosure opened with exact package-created recorded data; no edit submitted",
  );
  const fixture = await readFile(
    "backend/scripts/r5b_unified_saved_fixture.py",
    "utf8",
  );
  const password = fixture.match(/^PASSWORD = "([^"]+)"/m)?.[1];
  const target = await login("r5b-target@example.com", password);
  const publicPath =
    "/public-profiles/r5b-target/items/75b00000-0000-4000-8000-000000000003/comments";
  const commentBody =
    "UAT dialog inspection: synthetic comment, no moderation submission.";
  const comments = await api(target, "get", publicPath);
  const comment =
    comments.comments.find((row) => row.body === commentBody) ??
    (await api(target, "post", publicPath, { body: commentBody }));
  result.fixtureSetup.push({
    commentId: comment.id,
    physicalItemId: "75b00000-0000-4000-8000-000000000003",
    cleanup: "exact comment ID or disposal of isolated fixture database",
  });
  const viewer = await login("r5b-viewer@example.com", password);
  await viewer.goto(
    `${origin}/en/u/r5b-target/items/75b00000-0000-4000-8000-000000000003`,
  );
  await expect(viewer.getByText(commentBody, { exact: true })).toBeVisible();
  await viewer
    .locator("article")
    .filter({ has: viewer.getByText(commentBody, { exact: true }) })
    .getByRole("button", { name: "Report", exact: true })
    .last()
    .click();
  await capture(
    viewer,
    "public-comment-report-en-dark-390",
    viewer.getByRole("dialog"),
  );
  await viewer
    .getByRole("dialog")
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(viewer.getByRole("dialog")).toHaveCount(0);
  result.assertions.push(
    "Public physical item comment Report dialog opened by a different participant and cancelled; no report submitted",
  );
  const socialFixture = await readFile(
    "backend/scripts/r5d_followers_messaging_fixture.py",
    "utf8",
  );
  const socialPassword = socialFixture.match(/^PASSWORD = "([^"]+)"/m)?.[1];
  const exchange = await login("r5d-exchange@example.com", socialPassword);
  await exchange.goto(
    `${origin}/en/u/r5d-owner/items/75d60000-0000-4000-8000-000000000014`,
  );
  await exchange
    .getByRole("button", { name: "Propose exchange", exact: true })
    .click();
  await capture(
    exchange,
    "exchange-compose-en-dark-390",
    exchange.getByRole("dialog"),
  );
  await exchange.keyboard.press("Escape");
  await expect(exchange.getByRole("dialog")).toHaveCount(0);
  result.assertions.push(
    "Exchange compose opened on a real existing fixture offer and cancelled without sending",
  );
  const sender = await login("r5d-sender@example.com", socialPassword);
  const message = await api(sender, "post", "/direct-conversations", {
    target_handle: "r5d-owner",
    body: "UAT dialog inspection: synthetic message, no report submission.",
    client_message_id: "3b91dca7-b219-4eac-9abc-c28b43ff71ad",
    context: {
      kind: "exchange_offer",
      offer_id: "75d60000-0000-4000-8000-000000000015",
    },
  });
  result.fixtureSetup.push({
    conversationId: message.conversation.id,
    messageId: message.message.id,
    clientMessageId: "3b91dca7-b219-4eac-9abc-c28b43ff71ad",
    cleanup:
      "exact message/conversation or disposal of isolated fixture database",
  });
  const recipient = await login("r5d-owner@example.com", socialPassword);
  await recipient.goto(`${origin}/en/messages/${message.conversation.id}`);
  await recipient.getByRole("button", { name: "Report", exact: true }).click();
  await capture(
    recipient,
    "message-report-en-dark-390",
    recipient.getByRole("dialog"),
  );
  await recipient.keyboard.press("Escape");
  await expect(recipient.getByRole("dialog")).toHaveCount(0);
  result.assertions.push(
    "Message Report opened on an actual synthetic incoming message and cancelled; no report submitted",
  );
  const sourceName = "UAT factual Sources inspection";
  const sourceItems = await api(
    page,
    "get",
    `/collections/${collectionId}/items?q=${encodeURIComponent(sourceName)}&page_size=20`,
  );
  const sourceItem =
    sourceItems.items.find((row) => row.name === sourceName) ??
    (await api(page, "post", `/collections/${collectionId}/items`, {
      name: sourceName,
      catalogue_item_id: "72d2c000-0000-4000-8000-000000000001",
    }));
  result.fixtureSetup.push({
    sourcePhysicalItemId: sourceItem.id,
    catalogueItemId: "72d2c000-0000-4000-8000-000000000001",
    cleanup:
      "exact synthetic physical item or isolated fixture database disposal",
  });
  await page.goto(`${origin}/en/items/${sourceItem.id}`);
  const sources = page.locator(".catalogue-provenance-summary details");
  await expect(sources.locator("summary")).toHaveText("Sources");
  await sources.locator("summary").click();
  await expect(sources.locator(".catalogue-provenance-facts")).toBeVisible();
  await capture(page, "linked-item-factual-sources-en-dark-390", sources);
  result.assertions.push(
    "Linked physical Item factual Sources disclosure opened on existing source-backed Catalogue fixture; image authoring provenance remains administrative",
  );
  await recipient.goto(`${origin}/en/u/r5d-active-follower`);
  await recipient.getByRole("button", { name: "Message", exact: true }).click();
  await capture(
    recipient,
    "public-profile-new-message-en-dark-390",
    recipient.getByRole("dialog"),
  );
  await recipient.keyboard.press("Escape");
  await expect(recipient.getByRole("dialog")).toHaveCount(0);
  result.assertions.push(
    "Public profile new-message dialog opened for existing naturally allowed peer (recipient already follows viewer) and cancelled without sending or policy changes",
  );
  result.status = "PASS";
} catch (error) {
  result.status = "FAIL";
  result.errors.push(String(error.stack ?? error));
  throw error;
} finally {
  await browser.close();
  await writeFile(
    join(output, "results.json"),
    JSON.stringify(result, null, 2),
  );
}
