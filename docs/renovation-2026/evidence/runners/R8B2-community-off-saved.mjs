import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";

const appRoot = process.env.SMC_APP_ROOT;
const origin = process.env.SMC_E2E_ORIGIN;
const evidenceDir = process.env.SMC_R8B2_EVIDENCE_DIR;
const resultPath = process.env.SMC_R8B2_RESULT_PATH;
if (!appRoot || !origin || !evidenceDir || !resultPath)
  throw new Error("R8B2 env incomplete");
const { chromium } = createRequire(join(appRoot, "frontend", "package.json"))(
  "playwright",
);
const gateway = new URL(origin).origin;

function check(value, message) {
  if (!value) throw new Error(message);
}
async function login(context) {
  check(
    (await context.request.get(`${gateway}/api/v1/auth/csrf`)).status() === 200,
    "csrf failed",
  );
  const token = (await context.cookies(gateway)).find(
    (cookie) => cookie.name === "XSRF-TOKEN",
  )?.value;
  const response = await context.request.post(`${gateway}/api/v1/auth/login`, {
    headers: { Origin: gateway, "X-XSRF-TOKEN": token ?? "" },
    data: {
      email: "r5b-viewer@example.com",
      password: "bounded R5B browser passphrase",
    },
  });
  check(response.status() === 200, `login ${response.status()}`);
}

const browser = await chromium.launch({ headless: true });
const result = {};
try {
  const context = await browser.newContext();
  await login(context);
  const capability = await context.request.get(
    `${gateway}/api/v1/community/saved`,
  );
  result.communitySourceStatus = capability.status();
  check(
    capability.status() === 404,
    `Community OFF source status ${capability.status()} != 404`,
  );
  const page = await context.newPage();
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${origin}/saved?kind=posts`);
  await page
    .getByText(/content is currently unavailable/u)
    .waitFor({ timeout: 30_000 });
  check(
    (await page.getByText("R5B Community Post").count()) === 0,
    "Post content leaked while Community OFF",
  );
  check(
    (await page.locator('a[href*="community/posts"]').count()) === 0,
    "Post route leaked while Community OFF",
  );
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    widths.scroll <= widths.client + 1,
    `horizontal overflow ${JSON.stringify(widths)}`,
  );
  await mkdir(evidenceDir, { recursive: true });
  await page.screenshot({
    path: join(evidenceDir, "01-community-off-neutral-post-en-light-320.png"),
    fullPage: false,
  });
  await page
    .getByRole("button", { name: "Remove from Saved", exact: true })
    .click();
  await page.getByRole("heading", { name: "Nothing saved here yet" }).waitFor();
  result.neutralWithoutContent = true;
  result.removed = true;
  await context.close();
} finally {
  await browser.close();
}
await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
console.log(`PASS R8B2 Community OFF Saved: ${JSON.stringify(result)}`);
