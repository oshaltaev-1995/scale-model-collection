import { randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const batchId = process.env.SMC_R8B21_BATCH_ID;
const readyItemId = process.env.SMC_R8B21_READY_ITEM_ID;
const resultPath = process.env.SMC_R8B21_RESULT_PATH;
if (!appRoot || !origin || !batchId || !readyItemId || !resultPath) {
  throw new Error("R8B2.1 batch Reviewer runner environment is incomplete");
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
  check(token, "Reviewer CSRF cookie missing");
  return { Origin: gateway, "X-XSRF-TOKEN": token };
}

const browser = await chromium.launch({ headless: true });
const result = {
  status: "RUNNING",
  batch_id: batchId,
  ready_item_id: readyItemId,
};
try {
  const context = await browser.newContext();
  check(
    (await context.request.get(`${gateway}/api/v1/auth/csrf`)).status() === 200,
    "csrf",
  );
  const login = await context.request.post(`${gateway}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: {
      email: "r2b2c-reviewer@example.com",
      password: "bounded R2B2C browser passphrase",
    },
  });
  check(login.status() === 200, `Reviewer login ${login.status()}`);

  const historyUrl = `${gateway}/api/v1/catalogue/review/illustrations/items/batch-publications/${batchId}`;
  const historyBeforeResponse = await context.request.get(historyUrl);
  check(
    historyBeforeResponse.status() === 200,
    `history before ${historyBeforeResponse.status()}`,
  );
  const historyBefore = await historyBeforeResponse.json();
  const publicBeforeResponse = await context.request.get(
    `${gateway}/api/v1/catalogue/items/${readyItemId}`,
  );
  check(
    publicBeforeResponse.status() === 200,
    `public before ${publicBeforeResponse.status()}`,
  );
  const publicBefore = await publicBeforeResponse.json();

  const preview = await context.request.post(
    `${gateway}/api/v1/catalogue/review/illustrations/items/batch-preview`,
    {
      headers: await unsafeHeaders(context),
      data: { item_ids: [readyItemId] },
    },
  );
  check(preview.status() === 200, `valid Reviewer preview ${preview.status()}`);
  const previewBody = await preview.json();
  const previewItem = previewBody.items?.[0];
  check(
    previewItem?.item_id === readyItemId && previewItem?.readiness_fingerprint,
    "valid preview item/fingerprint missing",
  );

  const attemptedIdempotencyKey = randomUUID();
  const forbidden = await context.request.post(
    `${gateway}/api/v1/catalogue/review/illustrations/items/batch-publications`,
    {
      headers: await unsafeHeaders(context),
      data: {
        idempotency_key: attemptedIdempotencyKey,
        items: [
          {
            item_id: readyItemId,
            expected_publication_fingerprint: previewItem.readiness_fingerprint,
          },
        ],
      },
    },
  );
  check(
    forbidden.status() === 403,
    `Reviewer command status ${forbidden.status()} != 403`,
  );

  const historyAfterResponse = await context.request.get(historyUrl);
  check(
    historyAfterResponse.status() === 200,
    `history after ${historyAfterResponse.status()}`,
  );
  const historyAfter = await historyAfterResponse.json();
  const publicAfterResponse = await context.request.get(
    `${gateway}/api/v1/catalogue/items/${readyItemId}`,
  );
  check(
    publicAfterResponse.status() === 200,
    `public after ${publicAfterResponse.status()}`,
  );
  const publicAfter = await publicAfterResponse.json();
  check(
    JSON.stringify(historyAfter) === JSON.stringify(historyBefore),
    "existing batch history changed after forbidden POST",
  );
  check(
    publicAfter.primary_image?.media_id ===
      publicBefore.primary_image?.media_id,
    "public media changed after forbidden POST",
  );

  Object.assign(result, {
    status: "PASS",
    reviewer_history_status: historyBeforeResponse.status(),
    reviewer_preview_status: preview.status(),
    preview_item_id: previewItem.item_id,
    preview_fingerprint_present: true,
    reviewer_batch_post_status: forbidden.status(),
    existing_batch_history_unchanged: true,
    exact_public_media_unchanged: true,
    public_media_id: publicAfter.primary_image?.media_id ?? null,
    attempted_idempotency_key_sha256: await crypto.subtle
      .digest("SHA-256", new TextEncoder().encode(attemptedIdempotencyKey))
      .then((bytes) => Buffer.from(bytes).toString("hex")),
  });
  await context.close();
} finally {
  await browser.close();
}

await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2.1 Reviewer batch denial: ${JSON.stringify(result)}`);
