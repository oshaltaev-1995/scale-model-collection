import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const evidenceDir = process.env.SMC_R8B21_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B21_RESULT_PATH;
if (!appRoot || !origin || !evidenceDir || !resultPath) {
  throw new Error("R8B2.1 Community-OFF runner environment is incomplete");
}

const { chromium } = createRequire(join(appRoot, "frontend", "package.json"))(
  "playwright",
);
const gateway = new URL(origin).origin;
const forbiddenFragments = ["R5B Community Post", "R5B Target Collector"];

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
      email: "r5b-viewer@example.com",
      password: "bounded R5B browser passphrase",
    },
  });
  check(response.status() === 200, `login ${response.status()}`);
}

async function postAggregate(context) {
  const response = await context.request.get(
    `${gateway}/api/v1/saved/unified?kind=posts&limit=48`,
  );
  check(response.status() === 200, `aggregate ${response.status()}`);
  return { status: response.status(), body: await response.json() };
}

const browser = await chromium.launch({ headless: true });
const result = { status: "RUNNING" };
try {
  const context = await browser.newContext();
  await login(context);
  const source = await context.request.get(`${gateway}/api/v1/community/saved`);
  check(source.status() === 404, `Community source ${source.status()} != 404`);

  const before = await postAggregate(context);
  check(
    before.body.items.length === 1,
    `expected one post relation, got ${before.body.items.length}`,
  );
  const row = before.body.items[0];
  check(
    row.source === "post" && row.target_kind === "community_post",
    "wrong neutral relation identity",
  );
  check(
    row.available === false && row.can_remove === true,
    "neutral relation state is not removable",
  );
  for (const key of ["owner", "collection", "item", "post"]) {
    check(row[key] === null, `neutral relation leaked ${key}`);
  }
  check(!("target_id" in row), "neutral relation leaked target_id");
  for (const fragment of forbiddenFragments) {
    check(
      !JSON.stringify(row).includes(fragment),
      `aggregate leaked ${fragment}`,
    );
  }

  const page = await context.newPage();
  await page.setViewportSize({ width: 320, height: 760 });
  const uiResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/api/v1/saved/unified") &&
      response.status() === 200,
  );
  await page.goto(`${origin}/saved?kind=posts`);
  check(
    (await uiResponse).status() === 200,
    "Saved UI response was not successful",
  );
  await page
    .getByText("This content is currently unavailable.", { exact: true })
    .waitFor();
  for (const fragment of forbiddenFragments) {
    check(
      (await page.getByText(fragment, { exact: false }).count()) === 0,
      `UI leaked ${fragment}`,
    );
  }
  check(
    (await page.locator('a[href*="community/posts"]').count()) === 0,
    "UI leaked Post link",
  );
  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({
    path: join(
      evidenceDir,
      "01-exact-community-off-neutral-post-en-light-320.png",
    ),
    fullPage: false,
  });

  await page
    .getByRole("button", { name: "Remove from Saved", exact: true })
    .click();
  await page.getByRole("heading", { name: "Nothing saved here yet" }).waitFor();
  await page.reload();
  await page.getByRole("heading", { name: "Nothing saved here yet" }).waitFor();
  const after = await postAggregate(context);
  check(
    after.body.total === 0 && after.body.items.length === 0,
    "neutral relation survived removal",
  );

  Object.assign(result, {
    status: "PASS",
    community_source_status: source.status(),
    aggregate_before_status: before.status,
    exact_relationship: {
      source: row.source,
      saved_id: row.saved_id,
      target_kind: row.target_kind,
      available: row.available,
      can_remove: row.can_remove,
      content_fields_null: true,
      target_id_absent: true,
    },
    ui_content_absent: true,
    ui_post_link_absent: true,
    removed_and_reload_empty: true,
    aggregate_after: {
      status: after.status,
      total: after.body.total,
      items: after.body.items.length,
    },
  });
  await context.close();
} finally {
  await browser.close();
}

await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2.1 Community OFF Saved: ${JSON.stringify(result)}`);
