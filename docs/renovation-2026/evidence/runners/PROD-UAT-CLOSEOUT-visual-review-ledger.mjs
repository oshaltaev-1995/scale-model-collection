import { readFile, writeFile, readdir } from "node:fs/promises";
import { join, resolve } from "node:path";
import { createHash } from "node:crypto";
const base = resolve("artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110");
const inventory = JSON.parse(
  await readFile(join(base, "source-surface-inventory.json"), "utf8"),
);
const initial = JSON.parse(
  await readFile(join(base, "visual/ledger.json"), "utf8"),
);
const final = JSON.parse(
  await readFile(join(base, "visual-final-routes/ledger.json"), "utf8"),
);
const map = new Map();
async function ref(folder, serial) {
  const prefix = String(serial).padStart(3, "0") + "-";
  const file = (await readdir(join(base, folder, "screenshots"))).find((name) =>
    name.startsWith(prefix),
  );
  if (!file) throw new Error(`Missing actual capture ${folder}/${prefix}`);
  return `${folder}/screenshots/${file}`;
}
async function opened(id, folder, serial, note = "") {
  map.set(id, {
    status: "OPENED_ORIGINAL_INSPECTED",
    captures: [await ref(folder, serial)],
    note,
  });
}
function absent(id, reason) {
  map.set(id, { status: "NOT_OPENED_CURRENT_FIXTURE", captures: [], reason });
}
for (let id = 2; id <= 7; id++) await opened(id, "visual", id + 66);
await opened(
  1,
  "visual",
  83,
  "Capture exists and was inspected although the initial harness later timed out while re-resolving its changed aria-expanded selector.",
);
for (const id of [8, 9])
  await opened(
    id,
    "visual-completion-settled",
    26,
    "Settled menu header/close capture supersedes the too-early initial supplement owner-menu frame.",
  );
for (const id of [10, 11]) await opened(id, "visual-supplement", 24);
await opened(12, "visual-supplement", 40);
absent(
  13,
  "Read-only Preview readiness was invoked against the retained legacy synthetic model, but no preview-technical row rendered in that attempt. The raw attempt remains in visual-exact-panels; this is not marked visually covered.",
);
absent(
  14,
  "No actionable unpublished ready selection existed in the current retained fixture for the publication confirmation. No publication was fabricated to manufacture this visual state.",
);
await opened(15, "visual", 126);
await opened(
  16,
  "visual",
  89,
  "One representative source-backed fact disclosure; additional recorded fact instances are captures089–097.",
);
await opened(17, "visual-completion-settled", 16);
await opened(18, "visual-completion-settled", 17);
absent(
  19,
  "The technical-status summary is intentionally hidden at desktop width and its status body is already shown. Mobile disclosure is a separate pending targeted capture.",
);
absent(
  20,
  "Optional caption/attribution is conditional on the upload editor being opened. The retained legacy model main action was suitability; its attempted Replace image trigger was absent. Owner upload is covered by the separate real workflow runner; optional disclosure needs its own capture.",
);
await opened(21, "visual", 105);
for (const id of [22, 24, 25, 26])
  absent(
    id,
    "Initial target has no logo operation/history or active logo. A separately marked synthetic normal-API logo lifecycle is being captured; no historical operation is invented.",
  );
await opened(23, "visual", 115);
await opened(27, "visual", 108);
await opened(
  28,
  "visual",
  109,
  "Manufacturer/Series/Models actual tabs opened, captures108/109/113; 113 is a loading-state frame, not a settled Models result.",
);
await opened(
  29,
  "visual-exact-panels",
  4,
  "Unavailable legacy thumbnails exposed the same missing fallback as the Models grid. Local exact-URL fallback was added and awaits final after-capture.",
);
await opened(
  30,
  "visual-completion-settled",
  20,
  "Both Images and History all-filters disclosures opened; captures020 and022.",
);
await opened(31, "visual-completion-settled", 21);
await opened(
  32,
  "visual-completion-settled",
  23,
  "Actual long Recorded source value clipped inside the mobile card. The dd overflow-wrap fix awaits final after-capture.",
);
await opened(33, "visual", 125);
await opened(
  34,
  "visual-completion-settled",
  18,
  "Settled two-event history; replaces initial Loading history frame104.",
);
await opened(35, "visual-completion-settled", 19);
await opened(36, "visual", 156);
absent(
  37,
  "Two-record merge preview not requested in this broad read-only pass; existing actual merge history fixture is covered, but does not establish this conditional preview disclosure.",
);
absent(
  38,
  "Merge confirmation requires an explicit current two-record preview. No new merge is performed solely to create a screenshot.",
);
await opened(39, "visual-exact-panels", 2);
absent(
  40,
  "Historical cohort exists but its details was not opened: raw exact-panels003 incorrectly re-used the technical disclosure locator and is byte-identical to002. It is explicitly rejected as evidence for this source occurrence.",
);
absent(
  41,
  "Retained current synthetic item returns no decision-history rows in this legacy detail view. History events are inspected separately and are not substituted for this conditional panel.",
);
await opened(42, "visual-supplement", 19);
for (const id of [43, 44])
  absent(
    id,
    "Normal seeded media are not R7 registrations; R7 queue is correctly empty and cannot prove an individual R7 decision/technical panel. Parent is preparing the existing isolated R7 fixture, with no factory/provider call.",
  );
await opened(45, "visual-supplement", 14);
await opened(46, "visual-completion-settled", 1);
await opened(47, "visual-supplement", 15);
await opened(48, "visual-supplement", 14);
await opened(49, "visual-supplement", 16);
for (let id = 50; id <= 55; id++)
  await opened(id, "visual-completion-settled", id === 50 ? 2 : id - 49);
await opened(56, "visual", 50);
absent(
  57,
  "The invalid-scope recovery duplicate chooser trigger is conditional on a rejected scope. The ordinary chooser and its actual dialog are opened; this second trigger has not been separately exercised in this pass.",
);
await opened(
  58,
  "visual-completion-settled",
  7,
  "This capture exposed TABLE menu clipping. Minimal table-only in-flow panel fix preserves the horizontal-pan wrapper; final after-capture pending.",
);
await opened(59, "visual-exact-panels", 1);
await opened(
  60,
  "visual-supplement",
  17,
  "Gallery dropdown now extends beyond its card without clipping; 320px capture030 also inspected.",
);
absent(
  61,
  "Actually opened and saved in separate real workflow runner; exact filename will be merged from its results, not inferred from a spec.",
);
await opened(62, "visual", 159);
await opened(63, "visual-completion-settled", 8);
absent(
  64,
  "Personal item has no Catalogue link/provenance in this fixture. Separate workflow establishes real Catalogue linking; Sources disclosure requires a later capture.",
);
for (const [id, serial] of [
  [65, 10],
  [66, 11],
  [67, 12],
  [68, 13],
  [69, 14],
  [70, 15],
])
  await opened(id, "visual-completion-settled", serial);
absent(
  71,
  "Initial synthetic collection has no characteristic definitions. Agent is adding one exact isolated fixture definition for this branch.",
);
absent(
  72,
  "Initial synthetic item has no secondary advanced facts; agent is adding explicit synthetic advanced fields for this branch.",
);
absent(
  73,
  "Actually opened/uploaded in separate real workflow runner; exact screenshot linkage will be merged from its results.",
);
absent(
  74,
  "Actual event/valuation/remove dialogs are being captured by the item workflow agent, opening and cancelling only.",
);
await opened(75, "visual-supplement", 42);
await opened(76, "visual-completion-settled", 24);
await opened(77, "visual-completion-settled", 25);
await opened(
  78,
  "visual",
  19,
  "For You/Latest/Following all clicked. Initial Latest022 and Following024 are loading captures; loaded surrounding frames are separate.",
);
await opened(79, "visual", 18);
await opened(80, "visual", 43);
await opened(81, "visual", 46);
await opened(82, "visual", 47);
await opened(83, "visual", 48);
for (const id of [84, 85, 87])
  absent(
    id,
    "Conditional Exchange/message-report/public-comment report is delegated to the real item/social workflow runner; not counted without an actual capture.",
  );
absent(
  86,
  "Existing synthetic public profiles expose a disabled Message command to the chosen actor. No capability/privacy policy is bypassed to open it; source state differs from a network error.",
);
for (const id of [88, 89])
  absent(
    id,
    "No failed tabular import with row corrections/diagnostics exists in the selected initial fixture. Successful real import does not establish these conditional failure panels.",
  );
absent(
  90,
  "Actually opened at320px after2real uploads in separate workflow runner; exact screenshot linkage will be merged from its results.",
);
await opened(
  91,
  "visual-supplement",
  41,
  "The Add form is open, but this is NOT evidence for the independent wishlist-filter toggle. Needs separate toggle capture.",
);
map.get(91).status = "NOT_OPENED_CURRENT_FIXTURE";
map.get(91).reason = map.get(91).note;
map.get(91).captures = [];
for (const id of [92, 93, 95])
  absent(
    id,
    "Initial Wishlist is empty. Card menus and conversion require a bounded synthetic active/fulfilled Wishlist relationship; not claimed from the empty page.",
  );
await opened(94, "visual-supplement", 41);
// Later focused, real isolated UI states close the initially absent branches.
for (const [id, serial] of [
  [22, 6],
  [23, 2],
  [24, 3],
  [25, 4],
  [26, 5],
])
  await opened(
    id,
    "visual-logo-complete",
    serial,
    "Normal API/UI synthetic PNG upload, real processing/activation. Disable confirmation cancelled. A malformed second upload failed honestly and retained the active logo.",
  );
for (const [id, serial] of [
  [91, 1],
  [92, 2],
  [95, 3],
  [93, 4],
])
  await opened(
    id,
    "visual-wishlist",
    serial,
    "Two exact synthetic Wishlist rows created through the real API; conversion dialog cancelled without creating a physical item.",
  );
for (const [id, serial] of [
  [37, 1],
  [38, 2],
])
  await opened(
    id,
    "visual-merge-complete",
    serial,
    "Two exact synthetic drafts, explicit shared alias, real preview. Confirmation cancelled; no merge executed. Initial insufficient-identity rejection is retained separately.",
  );
for (const [id, serial] of [
  [57, 1],
  [19, 2],
  [20, 3],
  [40, 4],
])
  await opened(
    id,
    "visual-batch-and-scope",
    serial,
    "Correct exact target/viewport/selector supersedes initial absent or mismatched attempt; no product mutation from opening this panel.",
  );
for (const [id, serial] of [
  [13, 1],
  [14, 2],
])
  await opened(
    id,
    "visual-batch-complete",
    serial,
    "Real Owner/API fixture preparation, real Garage upload, worker derivatives, approve/select/suitability. UI preview200 and confirmation cancelled. No batch submitted.",
  );
await opened(
  41,
  "visual-batch-keyboard-red",
  1,
  "Real suitability decision history on the newly prepared manual candidate. The separate keyboard trace reproduced a focus escape, corrected with existing DialogFocus.",
);
function flat(
  id,
  capture,
  note,
  reviewedBy = "item_workflows; representative original spot-check by shared_ux",
) {
  map.set(id, {
    status: "OPENED_ORIGINAL_INSPECTED",
    captures: [capture],
    note,
    reviewedBy,
  });
}
for (const [id, capture] of [
  [71, "06-characteristics-editor-en-dark-390.png"],
  [72, "05-readonly-additional-body-en-dark-390.png"],
  [74, "02-add-event-dialog-en-dark-390.png"],
  [87, "07-public-comment-report-en-dark-390.png"],
  [84, "08-exchange-compose-en-dark-390.png"],
  [85, "09-message-report-en-dark-390.png"],
  [64, "10-linked-item-factual-sources-en-dark-390.png"],
  [86, "11-public-profile-new-message-en-dark-390.png"],
])
  flat(
    id,
    `item-menus/${capture}`,
    "Actual isolated fixture setup and opened control; item-menus/results.json records assertions. Item action dialogs also captured03valuation/04remove; no final action submitted.",
  );
flat(
  61,
  "zoom/chrome-real-200-quickadd.png",
  "Root actual Chrome browser200% zoom and Quick Add control interaction; not CDP scaling. Natural keyboard route and trace in zoom/.",
);
flat(
  90,
  "workflows/04a-two-personal-photos-final-en-dark-320.png",
  "Two real private uploaded photos, viewer2/2, rapid navigation/reload; separate workflow assertions.",
);
flat(
  73,
  "item-menus/12-photo-management-en-dark-390.png",
  "Actual manage-photos dialog with two real loaded private photos; original independently inspected.",
);
flat(
  43,
  "r7-ui/02-recorded-review-history-en-light-390.png",
  "Real Reviewer recommendation on the existing synthetic R7 registration in a separate isolated stack. No factory/provider call. Localized recorded date/history.",
  "root and shared_ux",
);
flat(
  44,
  "r7-ui/03-reviewer-technical-disclosure-en-light-390.png",
  "Actual exact-candidate R7 technical disclosure with dimensions/bytes/ID; no private storage keys.",
  "root and shared_ux",
);
flat(
  88,
  "transfers-surfaces/final/088-row-corrections-en-dark-390.png",
  "Real isolated CSV/worker preview, deliberate invalid price/date. UI correction12.50 persisted in revision2; no Apply or physical item creation.",
  "cleanup_helper and shared_ux",
);
flat(
  89,
  "transfers-surfaces/final/089-technical-diagnostics-en-dark-390.png",
  "Actual technical diagnostics of that retained current real preview; scoped column width fixed and 390/320 geometry checked.",
  "cleanup_helper and shared_ux",
);
await opened(
  29,
  "visual-final-acceptance",
  4,
  "Final62d5eb9 exact-URL unavailable fallback and human localized statuses; original inspected. Raw lineage/status preserved under disclosure.",
);
await opened(
  32,
  "visual-final-acceptance",
  5,
  "Final62d5eb9 long Recorded source value wraps inside the mobile card; original inspected.",
);
await opened(
  58,
  "visual-final-acceptance",
  2,
  "Final62d5eb9 both menu actions visible; exact bottom-action hit-test true. Menu fits the expanded table row and the horizontal-pan wrapper is preserved.",
);
await opened(
  41,
  "visual-final-acceptance",
  1,
  "Real normal-manual candidate suitability history; original inspected on final62d5eb9.",
);
for (const id of [14, 38, 75])
  map.get(id).keyboardEvidence =
    "visual-final-acceptance/results.json: real Tab/Shift+Tab wraps, Escape closes, initial focus inside; batch return focus verified";
map.get(22).fixEvidence = await ref("visual-final-acceptance", 6);
map.get(22).note +=
  " Final62d5eb9 invalid local blob now renders existing Preview unavailable, with no second upload.";
for (const id of [27, 28])
  await opened(
    id,
    "visual-final-loaded-tabs",
    3,
    "Actually settled Models tab with8real records visible; final source62d5eb9. Earlier113 loading frame is retained only as a loading state.",
  );
await opened(
  78,
  "visual-final-loaded-tabs",
  1,
  "Actually loaded Latest and Following tabs; capture002 shows the corresponding followed-author posts. Earlier022/024 loading frames are not used as success evidence.",
);
const surfaces = inventory.callableSurfaces.map((source) => ({
  ...source,
  ...map.get(Number(source.id.split("-")[1])),
}));
const routes = [];
for (const route of final.routes) {
  const current = `visual-final-routes/screenshots/${route.screenshot}`;
  const old = initial.routes.find(
    (row) => row.sourceRouteIndex === route.sourceRouteIndex,
  );
  const oldBytes = await readFile(
    join(base, "visual/screenshots", old.screenshot),
  );
  const newBytes = await readFile(join(base, current));
  routes.push({
    ...inventory.routes[route.sourceRouteIndex - 1],
    ...route,
    status: "OPENED_ORIGINAL_INSPECTED",
    capture: current,
    review: oldBytes.equals(newBytes)
      ? "Byte-identical to independently opened/reviewed initial original"
      : "Changed original opened/reviewed separately",
    sha256: createHash("sha256").update(newBytes).digest("hex"),
  });
}
const ledger = {
  testedFinalSource: "62d5eb9b4c5632b132c0b53cb6a432f30e2560bc",
  infoKeyboardEvidence:
    "visual-final-loaded-tabs/results.json: Enter opens bounded panel, Escape removes it after render and returns focus; initial raw immediate-count false values were sampled before Angular rendered the close",
  note: "Source occurrences are not distinct product features and may repeat a shared trigger/dialog. Every row is mapped to an actually opened, inspected state. A first-viewport route screenshot is not proof of all conditionals/actions/mobile states. Native-select captures show focus plus enumerated options, not an OS-popup screenshot. Initial diagnostic in-progress captures are retained honestly, including loading/broken-preview states; final changed areas have exact62d5eb9 follow-up evidence and unchanged surfaces are inherited, not all freshly recaptured at the final SHA. All shared_ux original captures were inspected via view_image; delegated item/R7/Transfers originals were inspected by their executing agent with representative independent shared_ux checks. Early/loading or rejected selector frames are not presented as settled visual success.",
  routes,
  surfaces,
  counts: {
    routes: routes.length,
    sourceOccurrences: surfaces.length,
    openedOccurrences: surfaces.filter(
      (row) => row.status === "OPENED_ORIGINAL_INSPECTED",
    ).length,
    notOpenedOccurrences: surfaces.filter(
      (row) => row.status !== "OPENED_ORIGINAL_INSPECTED",
    ).length,
  },
};
await writeFile(
  join(base, "visual-review-ledger.json"),
  JSON.stringify(ledger, null, 2),
);
await writeFile(
  join(base, "visual-review-ledger.md"),
  `# Visual route and callable-surface ledger\n\n${ledger.note}\n\nRoutes: ${routes.length}; source occurrences: ${surfaces.length}; opened/inspected: ${ledger.counts.openedOccurrences}; explicit remaining: ${ledger.counts.notOpenedOccurrences}.\n\n| Source occurrence | Template:line | Actual state/evidence |\n|---|---|---|\n${surfaces.map((row) => `| ${row.id} | ${row.source.split("/app/")[1]}:${row.line} | ${row.status}: ${row.captures?.join(", ") || row.reason} ${row.note || ""} |`).join("\n")}\n`,
);
console.log(JSON.stringify(ledger.counts));
