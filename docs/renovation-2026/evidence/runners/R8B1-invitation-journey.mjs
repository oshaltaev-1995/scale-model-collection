import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B1_APP_ROOT;
const evidenceRoot = process.env.R8B1_EVIDENCE_ROOT;
const origin = process.env.R8B1_ORIGIN ?? "http://127.0.0.1:14358";
const backend = process.env.R8B1_BACKEND ?? "http://127.0.0.1:18158";
const mailpit = process.env.R8B1_MAILPIT ?? "http://127.0.0.1:18058";

if (!appRoot || !evidenceRoot)
  throw new Error("R8B1_APP_ROOT and R8B1_EVIDENCE_ROOT are required");

const playwright = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots");
await mkdir(screenshots, { recursive: true });

const invitedEmail = "r8b1-invited-final@example.com";
const uninvitedEmail = "r8b1-uninvited-final@example.com";
const password = "bounded R8B1 browser passphrase";
const adminEmail = "r3b-admin@example.com";
const adminPassword = "bounded R3B browser passphrase";
const results = {
  runner: "R8B1-invitation-journey.mjs",
  applicationOrigin: origin,
  backendOrigin: backend,
  mailpitOrigin: mailpit,
  checks: [],
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  results.checks.push(label);
}

async function visible(locator, label) {
  await locator.waitFor({ state: "visible", timeout: 20_000 });
  results.checks.push(label);
}

async function waitForHttp(url) {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function latestMail(recipient, expectPresent) {
  const url = `${mailpit}/view/latest.txt?query=${encodeURIComponent(`to:${recipient}`)}`;
  for (let attempt = 0; attempt < 80; attempt += 1) {
    const response = await fetch(url);
    if (response.ok) return await response.text();
    if (!expectPresent && attempt >= 5) return null;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  if (expectPresent)
    throw new Error(`Mailpit did not receive verification for ${recipient}`);
  return null;
}

async function login(page, email, userPassword) {
  await page.goto(`${origin}/en/login`);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(userPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
}

async function register(page, email) {
  await page.goto(`${origin}/en/register`);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.locator("#accept-terms").check();
  await page.locator("#acknowledge-privacy").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await visible(
    page.getByText("Check your email to finish registration."),
    `${email}: generic registration result visible`,
  );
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
  await waitForHttp(`${origin}/en/login`);
  browser = await playwright.chromium.launch({ headless: true });

  const adminContext = await browser.newContext({
    viewport: { width: 1440, height: 900 },
  });
  const adminPage = await adminContext.newPage();
  await login(adminPage, adminEmail, adminPassword);
  await adminPage.waitForURL(/\/en\/home$/u, { timeout: 20_000 });
  await adminPage.goto(`${origin}/en/admin`);
  await visible(
    adminPage.getByRole("heading", { name: "Administration" }),
    "Owner fixture administration opened",
  );
  await adminPage.getByLabel("Invite email").fill(invitedEmail);
  await adminPage.getByRole("button", { name: "Invite", exact: true }).click();
  await visible(
    adminPage.getByText("The invitation is active."),
    "Owner created exact synthetic invitation",
  );
  await adminPage.screenshot({
    path: join(screenshots, "01-owner-invitation-fixture-en-light-1440.png"),
    fullPage: false,
  });
  await adminContext.close();

  const uninvitedContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const uninvitedPage = await uninvitedContext.newPage();
  await register(uninvitedPage, uninvitedEmail);
  await uninvitedPage.screenshot({
    path: join(screenshots, "02-uninvited-generic-refusal-en-light-390.png"),
    fullPage: false,
  });
  check(
    (await latestMail(uninvitedEmail, false)) === null,
    "uninvited registration produced no local email",
  );
  await login(uninvitedPage, uninvitedEmail, password);
  await visible(
    uninvitedPage.getByRole("alert"),
    "uninvited account cannot sign in",
  );
  check(
    (await uninvitedPage.request.get(`${origin}/api/v1/auth/me`)).status() ===
      401,
    "uninvited browser remains unauthenticated",
  );
  await uninvitedContext.close();

  const invitedContext = await browser.newContext({
    viewport: { width: 768, height: 900 },
  });
  const invitedPage = await invitedContext.newPage();
  await register(invitedPage, invitedEmail);
  const mail = await latestMail(invitedEmail, true);
  check(Boolean(mail), "Mailpit received invitation-bound verification email");
  const verificationLink = mail?.match(
    /http:\/\/127\.0\.0\.1:\d+\/en\/verify-email\?token=[^\s]+/u,
  )?.[0];
  check(
    Boolean(verificationLink),
    "Mailpit verification link is localized and local",
  );
  await invitedPage.goto(verificationLink);
  await invitedPage.getByRole("button", { name: "Verify email" }).click();
  await visible(
    invitedPage.getByText("Email verified. You can now sign in."),
    "verification completed through visible UI",
  );
  await invitedPage.screenshot({
    path: join(screenshots, "03-mail-verification-en-light-768.png"),
    fullPage: false,
  });
  await invitedPage
    .getByRole("link", { name: "Already registered? Sign in" })
    .click();
  await invitedPage.getByLabel("Email").fill(invitedEmail);
  await invitedPage.getByLabel("Password").fill(password);
  await invitedPage.getByRole("button", { name: "Sign in" }).click();
  await invitedPage.waitForURL(/\/en\/home$/u, { timeout: 20_000 });
  await invitedPage.setViewportSize({ width: 1440, height: 900 });
  await visible(
    invitedPage.getByRole("link", { name: "Collections", exact: true }).first(),
    "authenticated collector navigation is visible",
  );
  await invitedPage
    .getByRole("link", { name: "Collections", exact: true })
    .first()
    .click();
  await visible(
    invitedPage.getByText("My Collection", { exact: true }).first(),
    "new collector default Collection is visible",
  );
  const collections = await invitedPage.request.get(
    `${origin}/api/v1/collections`,
  );
  check(
    collections.status() === 200,
    "new collector Collection API is authorized",
  );
  const collectionRows = await collections.json();
  check(
    collectionRows.length === 1 && collectionRows[0].item_count === 0,
    "new account starts with exactly one empty private Collection",
  );
  await invitedPage.setViewportSize({ width: 390, height: 844 });
  await invitedPage.evaluate(() => {
    localStorage.setItem("oma-verstas.theme", "dark");
    document.documentElement.setAttribute("data-theme", "dark");
  });
  await invitedPage.goto(`${origin}/ru/collections`);
  await visible(
    invitedPage.getByRole("heading", { name: "Коллекции" }),
    "empty Collection is reachable in Russian",
  );
  await invitedPage.screenshot({
    path: join(screenshots, "04-first-empty-collection-ru-dark-390.png"),
    fullPage: false,
  });
  const overflow = await invitedPage.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    overflow.scroll <= overflow.client + 1,
    "first Collection has no horizontal page overflow at 390px",
  );
  await invitedContext.close();

  results.status = "PASS";
} catch (error) {
  results.status = "FAIL";
  results.error = error instanceof Error ? error.stack : String(error);
  throw error;
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
  await writeFile(
    join(evidenceRoot, "results", "story-a-invitation.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  await writeFile(
    join(evidenceRoot, "logs", "04-invitation-localized-server.log"),
    serverLog.join(""),
  );
}
