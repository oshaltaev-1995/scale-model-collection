import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B11_APP_ROOT;
const evidenceRoot = process.env.R8B11_EVIDENCE_ROOT;
const origin = process.env.R8B11_ORIGIN ?? "http://127.0.0.1:14359";
const backend = process.env.R8B11_BACKEND ?? "http://127.0.0.1:18159";
if (!appRoot || !evidenceRoot) {
  throw new Error("R8B11_APP_ROOT and R8B11_EVIDENCE_ROOT are required");
}

const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);
const screenshots = join(evidenceRoot, "screenshots");
const resultsDirectory = join(evidenceRoot, "results");
await mkdir(screenshots, { recursive: true });
await mkdir(resultsDirectory, { recursive: true });

const results = {
  runner: "R8B11-local-portable-byte-journey.mjs",
  applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
  checks: [],
  expectedFiles: [],
  source: null,
  offline: null,
  restored: null,
  status: "RUNNING",
};

function check(condition, label) {
  if (!condition) throw new Error(`FAILED: ${label}`);
  results.checks.push(label);
}

function nodeSha256(value) {
  return createHash("sha256").update(value).digest("hex");
}

async function waitForHttp(url) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Timed out waiting for ${new URL(url).origin}`);
}

async function waitForInstalledShell(page, locale = "en") {
  await page.waitForFunction(async () => {
    if (!("serviceWorker" in navigator)) return false;
    return Boolean((await navigator.serviceWorker.ready).active);
  });
  if (
    !(await page.evaluate(() => Boolean(navigator.serviceWorker.controller)))
  ) {
    await page.reload();
  }
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await page.reload();
  await page.waitForFunction(async (language) => {
    const state = await fetch(`/${language}/ngsw/state`).then((response) =>
      response.text(),
    );
    return !state.includes("Latest manifest hash: none");
  }, locale);
}

async function visualPng(page, label, background, accent) {
  const dataUrl = await page.evaluate(
    ({ imageLabel, backgroundColour, accentColour }) => {
      const canvas = document.createElement("canvas");
      canvas.width = 720;
      canvas.height = 480;
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Canvas unavailable");
      context.fillStyle = backgroundColour;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = accentColour;
      context.fillRect(54, 58, 612, 250);
      context.fillStyle = "#fffaf0";
      context.font = "bold 54px sans-serif";
      context.textAlign = "center";
      context.fillText(imageLabel, 360, 205);
      context.fillStyle = "#171717";
      context.font = "28px sans-serif";
      context.fillText("R8B1.1 byte identity", 360, 382);
      return canvas.toDataURL("image/png");
    },
    {
      imageLabel: label,
      backgroundColour: background,
      accentColour: accent,
    },
  );
  return Buffer.from(dataUrl.split(",")[1] ?? "", "base64");
}

async function localState(page) {
  return page.evaluate(async () => {
    const toHex = (bytes) =>
      [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
    const digest = async (bytes) =>
      toHex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
    const database = await new Promise((resolve, reject) => {
      const request = indexedDB.open("oma-verstas-local");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const all = (store) =>
      new Promise((resolve, reject) => {
        const request = database.transaction(store).objectStore(store).getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    const items = await all("items");
    const photos = await all("photos");
    const root = navigator.storage.getDirectory
      ? await navigator.storage.getDirectory()
      : null;
    const photoRows = [];
    for (const row of photos.sort(
      (left, right) => left.sortOrder - right.sortOrder,
    )) {
      let bytes;
      if (row.storage === "indexeddb" && row.body) {
        bytes = row.body;
      } else {
        if (!root) throw new Error("OPFS root unavailable");
        const handle = await root.getFileHandle(row.id);
        bytes = await (await handle.getFile()).arrayBuffer();
      }
      const blob = new Blob([bytes], { type: row.mediaType });
      const bitmap = await createImageBitmap(blob);
      photoRows.push({
        id: row.id,
        itemId: row.itemId,
        filename: row.filename,
        sortOrder: row.sortOrder,
        isPrimary: row.isPrimary,
        storage: row.storage,
        byteSize: bytes.byteLength,
        sha256: await digest(bytes),
        decodedWidth: bitmap.width,
        decodedHeight: bitmap.height,
      });
      bitmap.close();
    }
    database.close();
    return {
      items: items.map((row) => ({
        id: row.id,
        name: row.name,
        portableSourceId: row.portableSource?.id ?? null,
      })),
      photos: photoRows,
    };
  });
}

async function assertGallery(page, expected, label) {
  const figures = page.locator(".photo-grid figure");
  await figures.first().waitFor({ state: "visible", timeout: 30_000 });
  check(
    (await figures.count()) === 3,
    `${label}: all three photo figures are visible`,
  );
  for (let index = 0; index < expected.length; index += 1) {
    const figure = figures.nth(index);
    check(
      (await figure.textContent()).includes(expected[index].filename),
      `${label}: filename ${expected[index].filename} remains at position ${index + 1}`,
    );
    const image = figure.locator("img");
    await image.waitFor({ state: "visible" });
    check(
      await image.evaluate(
        (node) =>
          node instanceof HTMLImageElement &&
          node.complete &&
          node.naturalWidth === 720 &&
          node.naturalHeight === 480,
      ),
      `${label}: ${expected[index].filename} decodes at 720x480`,
    );
  }
  await figures.nth(2).getByText("Primary photo", { exact: true }).waitFor();
  results.checks.push(`${label}: primary remains on the third photo`);
  return figures;
}

function assertState(state, expected, label) {
  check(state.photos.length === 3, `${label}: state contains three photos`);
  for (let index = 0; index < expected.length; index += 1) {
    const actual = state.photos[index];
    check(
      actual.filename === expected[index].filename,
      `${label}: filename ${index + 1}`,
    );
    check(
      actual.sha256 === expected[index].sha256,
      `${label}: SHA-256 ${index + 1}`,
    );
    check(
      actual.decodedWidth === 720 && actual.decodedHeight === 480,
      `${label}: decode ${index + 1}`,
    );
    check(actual.sortOrder === index, `${label}: sort order ${index + 1}`);
  }
  check(
    state.photos[0].isPrimary === false &&
      state.photos[1].isPrimary === false &&
      state.photos[2].isPrimary === true,
    `${label}: only the third photo is primary`,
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
  await waitForHttp(`${origin}/en/collections/local`);
  browser = await chromium.launch({ headless: true });
  const sourceContext = await browser.newContext({
    serviceWorkers: "allow",
    viewport: { width: 390, height: 844 },
  });
  const source = await sourceContext.newPage();
  await source.goto(`${origin}/en/collections/local`);
  await waitForInstalledShell(source);

  const files = [
    {
      filename: "r8b11-blue-first.png",
      buffer: await visualPng(source, "BLUE FIRST", "#0f3348", "#287eb2"),
    },
    {
      filename: "r8b11-green-second.png",
      buffer: await visualPng(source, "GREEN SECOND", "#163e2e", "#3a9d68"),
    },
    {
      filename: "r8b11-red-third-primary.png",
      buffer: await visualPng(source, "RED THIRD", "#54201f", "#c0574f"),
    },
  ].map((row) => ({ ...row, sha256: nodeSha256(row.buffer) }));
  check(
    new Set(files.map((row) => row.sha256)).size === 3,
    "F: input SHA-256 values are distinct",
  );
  results.expectedFiles = files.map(({ filename, sha256 }) => ({
    filename,
    sha256,
  }));

  await source
    .getByPlaceholder("New local collection")
    .fill("R8B1.1 Portable shelf");
  await source.getByRole("button", { name: "Create collection" }).click();
  await source.getByRole("button", { name: "Add local item" }).click();
  await source.locator("#local-name").fill("R8B1.1 offline byte model");
  await source.getByRole("button", { name: "Save item" }).click();
  await source.locator('.photo-editor input[type="file"]').setInputFiles(
    files.map((row) => ({
      name: row.filename,
      mimeType: "image/png",
      buffer: row.buffer,
    })),
  );
  const sourceFigures = source.locator(".photo-grid figure");
  await sourceFigures
    .nth(2)
    .getByRole("button", {
      name: /Make r8b11-red-third-primary.png the primary photo/u,
    })
    .click();
  await assertGallery(source, files, "F source online");
  const sourceState = await localState(source);
  assertState(sourceState, files, "F source IndexedDB/OPFS");
  results.source = sourceState;

  await source.getByRole("button", { name: "Close", exact: true }).click();
  await sourceContext.setOffline(true);
  await source.reload();
  await source
    .getByRole("button", { name: /R8B1.1 offline byte model/u })
    .click();
  const offlineFigures = await assertGallery(
    source,
    files,
    "F actual offline reload",
  );
  const offlineState = await localState(source);
  assertState(offlineState, files, "F offline IndexedDB/OPFS");
  results.offline = offlineState;
  await source.evaluate(() => {
    localStorage.setItem("oma-verstas.theme", "dark");
    document.documentElement.setAttribute("data-theme", "dark");
  });
  await offlineFigures.nth(0).scrollIntoViewIfNeeded();
  await source.screenshot({
    path: join(
      screenshots,
      "10-f-offline-three-distinct-photos-en-dark-390.png",
    ),
    fullPage: false,
  });
  await source.getByRole("button", { name: "Close", exact: true }).click();
  const downloadPromise = source.waitForEvent("download");
  await source.getByRole("button", { name: "Export Portable ZIP" }).click();
  const archivePath = await (await downloadPromise).path();
  check(
    Boolean(archivePath),
    "F: Portable ZIP exports while browser is actually offline",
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
    .locator('input[type="file"][accept*="zip"]')
    .setInputFiles(archivePath);
  await target.getByText("Verified preview").waitFor();
  await target
    .getByRole("button", { name: "Create these local collections" })
    .click();
  await target
    .getByRole("button", { name: /R8B1.1 offline byte model/u })
    .click();
  const restoredFigures = await assertGallery(
    target,
    files,
    "F clean-context restore",
  );
  const restoredState = await localState(target);
  assertState(restoredState, files, "F restored IndexedDB/OPFS");
  check(
    restoredState.items[0].id !== sourceState.items[0].id,
    "F: restore creates a new local technical item ID",
  );
  check(
    restoredState.items[0].portableSourceId === sourceState.items[0].id,
    "F: portableSource.id retains the original local identity",
  );
  results.restored = restoredState;
  await restoredFigures.nth(0).scrollIntoViewIfNeeded();
  await target.screenshot({
    path: join(
      screenshots,
      "11-f-restored-three-distinct-photos-en-light-320.png",
    ),
    fullPage: false,
  });
  const width = await target.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  check(
    width.scroll <= width.client + 1,
    "F: restored 320px page has no horizontal overflow",
  );
  await targetContext.close();
  await sourceContext.close();
  results.status = "PASS";
} catch (error) {
  results.status = "FAIL";
  results.error = String(error instanceof Error ? error.stack : error).replace(
    /token=[^&\s]+/gu,
    "token=[REDACTED]",
  );
  throw error;
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
  await writeFile(
    join(resultsDirectory, "story-f-byte-identity.json"),
    `${JSON.stringify(results, null, 2)}\n`,
  );
  await writeFile(
    join(evidenceRoot, "logs", "local-portable-localized-server.log"),
    serverLog.join(""),
  );
}
