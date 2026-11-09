import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";

const evidenceRoot = process.env.R8B3_EVIDENCE_ROOT;
const stage = Number(process.env.R8B3_ZOOM_STAGE);
const cdpUrl = process.env.R8B3_CDP_URL ?? "http://127.0.0.1:19432";
if (!evidenceRoot || ![100, 200, 400].includes(stage)) {
  throw new Error(
    "R8B3_EVIDENCE_ROOT and R8B3_ZOOM_STAGE=100|200|400 are required",
  );
}
const resultsDirectory = join(evidenceRoot, "results");
const screenshots = join(evidenceRoot, "screenshots");
const resultPath = join(resultsDirectory, "browser-zoom-manual.json");
await mkdir(resultsDirectory, { recursive: true });
await mkdir(screenshots, { recursive: true });

const targets = await fetch(`${cdpUrl}/json/list`).then((response) =>
  response.json(),
);
const target = targets.find((entry) =>
  entry.url.endsWith("/support-rendered-zoom-snapshot.html"),
);
if (!target?.webSocketDebuggerUrl)
  throw new Error("Rendered Support snapshot target is unavailable");
const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});
let nextId = 0;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (!message.id || !pending.has(message.id)) return;
  const handlers = pending.get(message.id);
  pending.delete(message.id);
  if (message.error)
    handlers.reject(
      new Error(`${message.error.code}: ${message.error.message}`),
    );
  else handlers.resolve(message.result);
});
function cdp(method, params = {}) {
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
}

try {
  const evaluated = await cdp("Runtime.evaluate", {
    expression: `(() => {
      const scrolling = document.scrollingElement;
      scrolling.scrollLeft = 100000;
      const horizontalScrollRange = scrolling.scrollLeft;
      scrolling.scrollLeft = 0;
      const clientWidth = document.documentElement.clientWidth;
      const overflowElements = [...document.querySelectorAll("body *")]
        .map((element) => {
          const box = element.getBoundingClientRect();
          return {
            tag: element.tagName.toLowerCase(),
            id: element.id || null,
            className: typeof element.className === "string" ? element.className.slice(0, 120) : null,
            left: Math.round(box.left * 100) / 100,
            right: Math.round(box.right * 100) / 100,
            width: Math.round(box.width * 100) / 100
          };
        })
        .filter((entry) => entry.right > clientWidth + 1 || entry.left < -1)
        .slice(0, 12);
      return {
        devicePixelRatio: window.devicePixelRatio,
        innerWidth: window.innerWidth,
        innerHeight: window.innerHeight,
        outerWidth: window.outerWidth,
        outerHeight: window.outerHeight,
        visualViewportWidth: window.visualViewport?.width ?? null,
        visualViewportScale: window.visualViewport?.scale ?? null,
        clientWidth,
        scrollWidth: document.documentElement.scrollWidth,
        horizontalScrollRange,
        overflowElements,
        heading: document.querySelector("h1")?.textContent?.trim() ?? null
      };
    })()`,
    returnByValue: true,
  });
  const measurement = { stage, ...evaluated.result.value };
  if (measurement.heading !== "Support OMA VERSTAS")
    throw new Error("Rendered snapshot identity changed");
  measurement.horizontalOverflowPx = Math.max(
    0,
    measurement.scrollWidth - measurement.clientWidth,
  );

  const screenshotName = `12-support-chrome-real-zoom-${stage}.png`;
  const screenshotPath = join(screenshots, screenshotName);
  const captured = await cdp("Page.captureScreenshot", {
    format: "png",
    fromSurface: true,
  });
  await writeFile(screenshotPath, Buffer.from(captured.data, "base64"));
  const screenshot = {
    filename: screenshotName,
    sha256: createHash("sha256")
      .update(await readFile(screenshotPath))
      .digest("hex"),
  };

  let result = {
    runner: "R8B3-browser-zoom-measure.mjs",
    applicationSha: "081f41ea33e1694366652384b61279c0e219fff6",
    sourceSnapshot: "support-rendered-zoom-snapshot.html",
    method:
      "native Chrome for Testing zoom control operated through macOS accessibility UI; CDP used only to measure and capture the settled page",
    stages: [],
    screenshots: [],
  };
  try {
    result = JSON.parse(await readFile(resultPath, "utf8"));
  } catch {
    // First independently measured stage.
  }
  result.stages = [
    ...result.stages.filter((entry) => entry.stage !== stage),
    measurement,
  ].sort((left, right) => left.stage - right.stage);
  result.screenshots = [
    ...result.screenshots.filter((entry) => entry.filename !== screenshotName),
    screenshot,
  ].sort((left, right) => left.filename.localeCompare(right.filename));
  result.status =
    result.stages.length === 3
      ? result.stages.find((entry) => entry.stage === 400)
          ?.horizontalScrollRange > 1
        ? "FAIL_400_REFLOW"
        : result.stages.some((entry) => entry.horizontalScrollRange > 1)
          ? "PASS_WITH_NONBLOCKING_OVERFLOW_FINDING"
          : "PASS"
      : "IN_PROGRESS";
  await writeFile(resultPath, `${JSON.stringify(result, null, 2)}\n`);
} finally {
  socket.close();
}
