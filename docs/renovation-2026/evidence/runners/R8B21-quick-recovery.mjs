import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const itemId = process.env.SMC_R8B21_ITEM_ID;
const evidenceDir = process.env.SMC_R8B21_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B21_RESULT_PATH;
if (!appRoot || !origin || !itemId || !evidenceDir || !resultPath) {
  throw new Error("R8B2.1 Quick recovery runner environment is incomplete");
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

const states = [
  {
    file: "01-upload-interrupted-en-light-390.png",
    status: "awaiting_upload",
    errorCode: null,
    heading: "File transfer incomplete",
    body: "The file was not fully uploaded",
    action: "Refresh",
  },
  {
    file: "02-stale-item-changed-en-light-390.png",
    status: "stale",
    errorCode: "CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED",
    heading: "Model data changed",
    body: "model details changed",
    action: "Refresh",
  },
  {
    file: "03-blocked-not-ready-en-light-390.png",
    status: "blocked",
    errorCode: "CATALOGUE_ILLUSTRATION_ITEM_NOT_READY",
    heading: "Publication blocked",
    body: "not ready for image publication",
    action: "Refresh",
  },
  {
    file: "04-failed-storage-en-light-390.png",
    status: "failed",
    errorCode: "MEDIA_STORAGE_UNAVAILABLE",
    heading: "Image processing failed",
    body: "storage is temporarily unavailable",
    action: "Refresh",
  },
  {
    file: "05-verification-failed-en-light-390.png",
    status: "verification_failed",
    errorCode: "CATALOGUE_QUICK_PUBLISH_VERIFICATION_FAILED",
    heading: "Publication verification failed",
    body: "could not confirm that it loads",
    action: "Check published image",
  },
];

const browser = await chromium.launch({ headless: true });
const result = {
  status: "RUNNING",
  presentation_only: true,
  item_id: itemId,
  states: [],
};
try {
  const context = await browser.newContext({ serviceWorkers: "block" });
  await login(context);
  const intentUrl = `${gateway}/api/v1/catalogue/media/items/${itemId}/quick-publish-intent`;
  const actualResponse = await context.request.get(intentUrl);
  check(
    actualResponse.status() === 200,
    `actual intent ${actualResponse.status()}`,
  );
  const current = await actualResponse.json();
  const page = await context.newPage();
  await page.setViewportSize({ width: 390, height: 844 });
  await mkdir(evidenceDir, { recursive: true });

  let presented = current;
  await page.route(intentUrl, (route) => route.fulfill({ json: presented }));

  for (const state of states) {
    presented = {
      ...current,
      status: state.status,
      current_step: state.status,
      error_code: state.errorCode,
      can_retry_verification: state.status === "verification_failed",
    };
    await page.goto(
      `${origin}/catalogue/manage/items/${itemId}?r8b21_state=${state.status}`,
    );
    const heading = page.getByRole("heading", {
      name: state.heading,
      exact: true,
    });
    try {
      await heading.waitFor({ timeout: 10_000 });
    } catch (error) {
      const text = await page.locator("main").innerText();
      throw new Error(
        `${state.status} did not render ${state.heading}; main=${text}`,
        {
          cause: error,
        },
      );
    }
    await page.getByText(state.body, { exact: false }).waitFor();
    const action = page.getByRole("button", {
      name: state.action,
      exact: true,
    });
    await action.waitFor();
    const widths = await page.evaluate(() => ({
      client: document.documentElement.clientWidth,
      scroll: document.documentElement.scrollWidth,
    }));
    check(
      widths.scroll <= widths.client + 1,
      `${state.status} overflow ${JSON.stringify(widths)}`,
    );
    await page.screenshot({
      path: join(evidenceDir, state.file),
      fullPage: false,
    });

    let actionResult = "action_present_not_invoked";
    if (state.status === "verification_failed") {
      let retryRequests = 0;
      await page.route("**/retry-verification", async (route) => {
        retryRequests += 1;
        await route.fulfill({
          json: {
            ...current,
            status: "advancing",
            current_step: "public_verification",
          },
        });
      });
      await action.click();
      await page
        .getByRole("heading", { name: "Publishing image", exact: true })
        .waitFor();
      check(
        retryRequests === 1,
        `expected one mocked verification retry, got ${retryRequests}`,
      );
      actionResult =
        "one mocked retry response advanced presentation to Publishing image";
      await page.unroute("**/retry-verification");
    }

    result.states.push({
      status: state.status,
      error_code: state.errorCode,
      observed_heading: state.heading,
      observed_body_fragment: state.body,
      available_action: state.action,
      action_result: actionResult,
      horizontal_overflow: false,
      screenshot: state.file,
    });
  }

  await page.unroute(intentUrl);

  result.status = "PASS";
  result.actual_intent_status_before_presentation_checks = current.status;
  await context.close();
} finally {
  await browser.close();
}

await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(
  `PASS R8B2.1 Quick recovery presentations: ${result.states.length} states`,
);
