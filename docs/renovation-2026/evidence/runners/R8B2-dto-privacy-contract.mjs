import { readFile, writeFile } from "node:fs/promises";

const inputPath = process.argv[2];
const outputPath = process.argv[3];
if (!inputPath || !outputPath) {
  throw new Error(
    "usage: R8B2-dto-privacy-contract.mjs INPUT.json OUTPUT.json",
  );
}

const fixture = JSON.parse(await readFile(inputPath, "utf8"));
const privateMarker = fixture.privateMarker;

const schemas = {
  publicProfile: new Set([
    "handle",
    "display_name",
    "bio",
    "location",
    "interests",
    "interests[]",
    "links",
    "links[]",
    "links[].label",
    "links[].url",
    "joined_at",
  ]),
  publicItem: new Set([
    "name",
    "description",
    "vehicle_type",
    "prototype_brand",
    "prototype_model",
    "model_manufacturer",
    "model_number",
    "article_number",
    "series",
    "scale",
    "colour",
    "colour_hex",
    "production_date",
    "condition",
    "catalogue",
    "public_id",
    "owner",
    "owner.handle",
    "owner.display_name",
    "collection",
    "collection.name",
    "collection.slug",
  ]),
  ownerItem: new Set(fixture.ownerItemAllowedPaths),
};

function paths(value, prefix = "", into = []) {
  if (Array.isArray(value)) {
    const arrayPath = `${prefix}[]`;
    if (prefix) into.push(arrayPath);
    for (const nested of value) paths(nested, arrayPath, into);
    return into;
  }
  if (value !== null && typeof value === "object") {
    for (const [key, nested] of Object.entries(value)) {
      const path = prefix ? `${prefix}.${key}` : key;
      into.push(path);
      paths(nested, path, into);
    }
  }
  return into;
}

function strings(value, into = []) {
  if (Array.isArray(value)) {
    for (const nested of value) strings(nested, into);
  } else if (value !== null && typeof value === "object") {
    for (const nested of Object.values(value)) strings(nested, into);
  } else if (typeof value === "string") {
    into.push(value);
  }
  return into;
}

function validate(name, payload) {
  const allowed = schemas[name];
  if (!allowed) throw new Error(`unknown schema ${name}`);
  const unexpected = paths(payload).filter((path) => !allowed.has(path));
  if (unexpected.length) {
    throw new Error(
      `${name}: unannounced nested paths: ${unexpected.join(", ")}`,
    );
  }
  if (
    name !== "ownerItem" &&
    strings(payload).some((value) => value.includes(privateMarker))
  ) {
    throw new Error(`${name}: private marker substring disclosed`);
  }
  return {
    name,
    paths: paths(payload).length,
    strings: strings(payload).length,
  };
}

const checks = [];
checks.push(validate("publicProfile", fixture.real.publicProfile));
checks.push(validate("publicItem", fixture.real.publicItem));
checks.push(validate("ownerItem", fixture.real.ownerItem));

let nestedControl = false;
try {
  validate("publicProfile", {
    ...fixture.real.publicProfile,
    safe: { unannounced: "value" },
  });
} catch (error) {
  nestedControl = String(error).includes("unannounced nested paths");
}
if (!nestedControl)
  throw new Error("negative nested-path control did not fail");

let markerControl = false;
try {
  validate("publicProfile", {
    ...fixture.real.publicProfile,
    bio: `ordinary prefix ${privateMarker} ordinary suffix`,
  });
} catch (error) {
  markerControl = String(error).includes("private marker substring");
}
if (!markerControl)
  throw new Error("negative marker-substring control did not fail");

const generationText = {
  ...fixture.real.publicProfile,
  bio: "My generation of collectors enjoys scale models.",
};
checks.push(validate("publicProfile", generationText));

await writeFile(
  outputPath,
  `${JSON.stringify(
    {
      status: "PASS",
      schemas: checks,
      negative_controls: {
        unannounced_nested_key: "failed_as_expected",
        marker_inside_string: "failed_as_expected",
      },
      ordinary_generation_text: "accepted",
    },
    null,
    2,
  )}\n`,
);
