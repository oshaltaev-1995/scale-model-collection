import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const appRoot = process.env.R8B3_APP_ROOT;
const evidenceRoot = process.env.R8B3_EVIDENCE_ROOT;
const origin = process.env.R8B3_ORIGIN ?? "http://127.0.0.1:14362";
if (!appRoot || !evidenceRoot)
  throw new Error("R8B3_APP_ROOT and R8B3_EVIDENCE_ROOT are required");
const { chromium } = await import(
  pathToFileURL(join(appRoot, "frontend/node_modules/playwright/index.mjs"))
    .href
);

const resultsDirectory = join(evidenceRoot, "results");
await mkdir(resultsDirectory, { recursive: true });
const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    locale: "en-US",
  });
  await page.goto(`${origin}/en/support-project`);
  await page.locator("h1").waitFor({ state: "visible" });
  const snapshot = await page.evaluate(async () => {
    await Promise.all(
      [...document.images].map(async (image) => {
        if (!image.src || image.src.startsWith("data:")) return;
        const blob = await fetch(image.src).then((response) => response.blob());
        image.src = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.addEventListener(
            "load",
            () => resolve(String(reader.result)),
            { once: true },
          );
          reader.addEventListener("error", reject, { once: true });
          reader.readAsDataURL(blob);
        });
      }),
    );
    const css = [...document.styleSheets]
      .flatMap((sheet) => {
        try {
          return [...sheet.cssRules].map((rule) => rule.cssText);
        } catch {
          return [];
        }
      })
      .join("\n");
    const root = document.documentElement.cloneNode(true);
    root
      .querySelectorAll("script, link[rel='stylesheet']")
      .forEach((node) => node.remove());
    root
      .querySelector("head")
      ?.insertAdjacentHTML(
        "beforeend",
        `<meta name="viewport" content="width=device-width, initial-scale=1"><style>${css}</style>`,
      );
    return `<!doctype html>${root.outerHTML}`;
  });
  await writeFile(
    join(resultsDirectory, "support-rendered-zoom-snapshot.html"),
    snapshot,
  );
} finally {
  await browser.close();
}
