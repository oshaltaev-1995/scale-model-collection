import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B1_APP_ROOT;
const evidenceRoot = process.env.R8B1_EVIDENCE_ROOT;
const origin = process.env.R8B1_ORIGIN ?? "http://127.0.0.1:14358";
const backend = process.env.R8B1_BACKEND ?? "http://127.0.0.1:18158";
if (!appRoot || !evidenceRoot)
  throw new Error("R8B1_APP_ROOT and R8B1_EVIDENCE_ROOT are required");

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots");
await mkdir(screenshots, { recursive: true });
const results = {
  runner: "R8B1-local-portable-journey.mjs",
  checks: [],
  source: null,
  target: null,
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  results.checks.push(label);
}

async function waitForHttp(url) {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function waitForInstalledShell(page, locale = "en") {
  await page.waitForFunction(async () => {
    if (!("serviceWorker" in navigator)) return false;
    return Boolean((await navigator.serviceWorker.ready).active);
  });
  if (!(await page.evaluate(() => Boolean(navigator.serviceWorker.controller))))
    await page.reload();
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await page.reload();
  await page.waitForFunction(async (language) => {
    const state = await fetch(`/${language}/ngsw/state`).then((response) =>
      response.text(),
    );
    return !state.includes("Latest manifest hash: none");
  }, locale);
}

async function localState(page) {
  return page.evaluate(async () => {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open("oma-verstas-local");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const all = (store) =>
      new Promise((resolve, reject) => {
        const request = db.transaction(store).objectStore(store).getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    const items = await all("items");
    const photos = await all("photos");
    db.close();
    return {
      items: items.map((row) => ({
        id: row.id,
        name: row.name,
        portableSource: row.portableSource ?? null,
      })),
      photos: photos
        .map((row) => ({
          id: row.id,
          itemId: row.itemId,
          filename: row.filename,
          sortOrder: row.sortOrder,
          isPrimary: row.isPrimary,
        }))
        .sort((a, b) => a.sortOrder - b.sortOrder),
    };
  });
}

async function expectImageLoaded(locator) {
  await locator.waitFor({ state: "visible" });
  check(
    await locator.evaluate((node) => node.complete && node.naturalWidth > 0),
    "local photo bytes render successfully",
  );
}

const png = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
  "base64",
);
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
  await waitForHttp(`${origin}/en/collections/local`);
  browser = await chromium.launch({ headless: true });
  const sourceContext = await browser.newContext({
    serviceWorkers: "allow",
    viewport: { width: 390, height: 844 },
  });
  const source = await sourceContext.newPage();
  await source.goto(`${origin}/en/collections/local`);
  await waitForInstalledShell(source);
  await source
    .getByPlaceholder("New local collection")
    .fill("R8B1 Portable shelf");
  await source.getByRole("button", { name: "Create collection" }).click();
  await source.getByRole("button", { name: "Add local item" }).click();
  await source.locator("#local-name").fill("R8B1 offline model");
  await source.getByRole("button", { name: "Save item" }).click();
  await source.locator(".photo-editor input[type=file]").setInputFiles([
    { name: "first.png", mimeType: "image/png", buffer: png },
    { name: "second.png", mimeType: "image/png", buffer: png },
    { name: "third-primary.png", mimeType: "image/png", buffer: png },
  ]);
  const figures = source.locator(".photo-grid figure");
  await figures
    .nth(2)
    .getByRole("button", { name: "Make third-primary.png the primary photo" })
    .click();
  await figures.nth(2).getByText("Primary photo", { exact: true }).waitFor();
  check(
    (await figures.nth(0).textContent()).includes("first.png"),
    "source photo order starts with first.png",
  );
  check(
    (await figures.nth(2).textContent()).includes("third-primary.png"),
    "source primary remains third in order",
  );
  const sourceState = await localState(source);
  results.source = sourceState;
  check(
    sourceState.photos.map((row) => row.filename).join(",") ===
      "first.png,second.png,third-primary.png",
    "source IndexedDB preserves exact three-photo order",
  );
  check(
    sourceState.photos[2].isPrimary === true &&
      sourceState.photos[0].isPrimary === false,
    "source IndexedDB primary is not first by order",
  );

  await source.getByRole("button", { name: "Close", exact: true }).click();
  await sourceContext.setOffline(true);
  await source.reload();
  await source.getByRole("button", { name: /R8B1 offline model/u }).click();
  const offlineFigures = source.locator(".photo-grid figure");
  await offlineFigures
    .nth(2)
    .getByText("Primary photo", { exact: true })
    .waitFor();
  await expectImageLoaded(offlineFigures.nth(2).locator("img"));
  check(
    (await offlineFigures.nth(0).textContent()).includes("first.png"),
    "actual offline reload preserves first photo",
  );
  check(
    (await offlineFigures.nth(2).textContent()).includes("third-primary.png"),
    "actual offline reload preserves non-first primary",
  );
  await source.evaluate(() => {
    localStorage.setItem("oma-verstas.theme", "dark");
    document.documentElement.setAttribute("data-theme", "dark");
  });
  await offlineFigures.nth(0).scrollIntoViewIfNeeded();
  await source.screenshot({
    path: join(
      screenshots,
      "20-local-offline-non-first-primary-en-dark-390.png",
    ),
    fullPage: false,
  });
  await source.getByRole("button", { name: "Close", exact: true }).click();
  const downloadPromise = source.waitForEvent("download");
  await source.getByRole("button", { name: "Export Portable ZIP" }).click();
  const archivePath = await (await downloadPromise).path();
  check(
    Boolean(archivePath),
    "Portable ZIP exported while the browser is actually offline",
  );

  const targetContext = await browser.newContext({
    serviceWorkers: "allow",
    viewport: { width: 320, height: 760 },
  });
  const target = await targetContext.newPage();
  await target.goto(`${origin}/en/collections/local`);
  await waitForInstalledShell(target);
  await targetContext.setOffline(true);
  await target.reload();
  await target
    .getByText("Restore Portable ZIP on this device", { exact: true })
    .click();
  await target
    .locator('input[type=file][accept*="zip"]')
    .setInputFiles(archivePath);
  await target.getByText("Verified preview").waitFor();
  await target
    .getByRole("button", { name: "Create these local collections" })
    .click();
  await target.getByRole("button", { name: /R8B1 offline model/u }).click();
  const restoredFigures = target.locator(".photo-grid figure");
  await restoredFigures
    .nth(2)
    .getByText("Primary photo", { exact: true })
    .waitFor();
  check(
    (await restoredFigures.nth(0).textContent()).includes("first.png"),
    "restored Portable order starts with first.png",
  );
  check(
    (await restoredFigures.nth(1).textContent()).includes("second.png"),
    "restored Portable order keeps second.png",
  );
  check(
    (await restoredFigures.nth(2).textContent()).includes("third-primary.png"),
    "restored Portable primary remains third",
  );
  await expectImageLoaded(restoredFigures.nth(2).locator("img"));
  const targetState = await localState(target);
  results.target = targetState;
  check(
    targetState.photos.map((row) => row.filename).join(",") ===
      "first.png,second.png,third-primary.png",
    "restored IndexedDB preserves photo order",
  );
  check(
    targetState.photos[2].isPrimary === true,
    "restored IndexedDB preserves non-first primary",
  );
  check(
    targetState.items[0].id !== sourceState.items[0].id,
    "restore creates a new technical item ID as documented",
  );
  check(
    targetState.items[0].portableSource?.id === sourceState.items[0].id,
    "restore retains original item identity in Portable source metadata",
  );
  await restoredFigures.nth(0).scrollIntoViewIfNeeded();
  await target.screenshot({
    path: join(
      screenshots,
      "21-portable-restored-non-first-primary-en-light-320.png",
    ),
    fullPage: false,
  });
  const overflow = await target.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    overflow.scroll <= overflow.client + 1,
    "restored 320px view has no horizontal page overflow",
  );
  await targetContext.close();
  await sourceContext.close();
  results.status = "PASS";
} catch (error) {
  results.status = "FAIL";
  results.error = error instanceof Error ? error.stack : String(error);
  throw error;
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
  await writeFile(
    join(evidenceRoot, "results", "story-f-local-portable.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  await writeFile(
    join(evidenceRoot, "logs", "16-local-portable-server.log"),
    serverLog.join(""),
  );
}
