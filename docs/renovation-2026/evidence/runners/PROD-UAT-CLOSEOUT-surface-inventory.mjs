import { readFile, readdir, writeFile } from "node:fs/promises";
import { resolve, relative, join } from "node:path";

const repository = resolve(process.argv[2] ?? ".");
const destination = resolve(
  repository,
  "artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/source-surface-inventory.json",
);
const app = resolve(repository, "frontend/src/app");
const routeSource = await readFile(join(app, "app.routes.ts"), "utf8");
const routes = [...routeSource.matchAll(/\bpath:\s*'([^']*)'/g)].map(
  (match, index) => ({
    id: `route-${String(index + 1).padStart(2, "0")}`,
    path: match[1],
    source: "frontend/src/app/app.routes.ts",
    line: routeSource.slice(0, match.index).split("\n").length,
    status: "SOURCE_INVENTORY_ONLY_NOT_INSPECTED",
    screenshot: null,
  }),
);

async function templates(directory) {
  const result = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    if (entry.isDirectory())
      result.push(...(await templates(join(directory, entry.name))));
    else if (entry.name.endsWith(".html"))
      result.push(join(directory, entry.name));
  }
  return result;
}
const surfaces = [];
for (const file of (await templates(app)).sort()) {
  const source = await readFile(file, "utf8");
  const matcher =
    /<(?:details|dialog)\b[^>]*>|<[a-z][^>]*\b(?:role="(?:dialog|tablist|menu)"|aria-haspopup="[^"]+"|aria-controls="[^"]+")[^>]*>/g;
  for (const match of source.matchAll(matcher)) {
    const line = source.slice(0, match.index).split("\n").length;
    surfaces.push({
      id: `surface-${String(surfaces.length + 1).padStart(3, "0")}`,
      source: relative(repository, file),
      line,
      element: match[0].replace(/\s+/g, " ").trim(),
      status: "SOURCE_INVENTORY_ONLY_NOT_INSPECTED",
      screenshot: null,
    });
  }
}
await writeFile(
  destination,
  JSON.stringify(
    {
      note: "Source-derived checklist. This inventory is not evidence of opening or visual inspection. A route may expose more than one state; controls shared by templates require applicable role/fixture coverage.",
      routes,
      callableSurfaces: surfaces,
    },
    null,
    2,
  ) + "\n",
);
console.log(
  JSON.stringify({
    destination,
    routes: routes.length,
    callableSurfaces: surfaces.length,
  }),
);
