import { readFile, writeFile } from "node:fs/promises";

const inputPath = process.argv[2];
const outputPath = process.argv[3];
if (!inputPath || !outputPath) {
  throw new Error("usage: R8B21-dto-contract.mjs INPUT.json OUTPUT.json");
}

const fixture = JSON.parse(await readFile(inputPath, "utf8"));
const privateMarker = fixture.privateMarker;

// These allowlists are transcribed from the frozen RC1 Pydantic response models,
// not inferred from the runtime payload under validation:
// PublicProfileResponse, PublicCollectionItemResponse, ItemResponse and their
// explicitly typed nested response models.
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
    "production_date.start",
    "production_date.end",
    "production_date.precision",
    "production_date.display_text",
    "condition",
    "catalogue",
    "catalogue.name",
    "catalogue.manufacturer",
    "catalogue.brand",
    "catalogue.series",
    "catalogue.scale",
    "catalogue.primary_image",
    "catalogue.primary_image.media_id",
    "catalogue.primary_image.url",
    "catalogue.primary_image.url_expires_at",
    "catalogue.primary_image.media_type",
    "catalogue.primary_image.width",
    "catalogue.primary_image.height",
    "catalogue.primary_image.view_type",
    "catalogue.primary_image.content_kind",
    "catalogue.primary_image.prototype_granularity",
    "catalogue.primary_image.alt_text",
    "catalogue.primary_image.attribution_required",
    "catalogue.primary_image.public_attribution",
    "public_id",
    "owner",
    "owner.handle",
    "owner.display_name",
    "collection",
    "collection.name",
    "collection.slug",
  ]),
  ownerItem: new Set([
    "id",
    "collection_id",
    "catalogue_item_id",
    "name",
    "lifecycle_status",
    "holding_role",
    "visibility",
    "vehicle_type",
    "prototype_brand",
    "prototype_model",
    "model_manufacturer",
    "model_number",
    "issue_number",
    "article_number",
    "series",
    "scale",
    "colour",
    "colour_hex",
    "production_date",
    "production_date.start",
    "production_date.end",
    "production_date.precision",
    "production_date.display_text",
    "condition",
    "category_id",
    "description",
    "private_notes",
    "archived_at",
    "deleted_at",
    "purge_after",
    "deletion_generation_id",
    "updated_at",
    "primary_media_id",
    "primary_thumbnail_url",
    "primary_thumbnail_expires_at",
    "display_image",
    "display_image.source",
    "display_image.media_id",
    "display_image.content_kind",
    "display_image.url",
    "display_image.url_expires_at",
    "display_image.media_type",
    "display_image.width",
    "display_image.height",
    "display_image.alt_text",
    "display_image.public_attribution",
    "display_image.attribution_required",
    "display_image.is_primary",
    "display_delivery_state",
    "personal_media_state",
    "personal_media_summary",
    "personal_media_summary.ready_count",
    "personal_media_summary.processing_count",
    "personal_media_summary.failed_count",
  ]),
};

function paths(value, prefix = "", into = []) {
  if (Array.isArray(value)) {
    const arrayPath = `${prefix}[]`;
    if (prefix) into.push(arrayPath);
    for (const nested of value) paths(nested, arrayPath, into);
  } else if (value !== null && typeof value === "object") {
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

function expectedFailure(name, payload, exactPathOrMessage) {
  try {
    validate(name, payload);
  } catch (error) {
    const reason = String(error);
    if (!reason.includes(exactPathOrMessage)) {
      throw new Error(`wrong rejection for ${name}: ${reason}`);
    }
    return reason;
  }
  throw new Error(
    `${name} mutation was unexpectedly accepted: ${exactPathOrMessage}`,
  );
}

const positive = [
  validate("publicProfile", fixture.real.publicProfile),
  validate("publicItem", fixture.real.publicItem),
  validate("ownerItem", fixture.real.ownerItem),
];
if (!JSON.stringify(fixture.real.ownerItem).includes(privateMarker)) {
  throw new Error("owner positive marker control is absent");
}

const ownerObject = fixture.real.publicItem.owner ?? {
  handle: "r5b-target",
  display_name: "R5B Target Collector",
};
const negativeControls = {
  public_existing_object: expectedFailure(
    "publicItem",
    {
      ...structuredClone(fixture.real.publicItem),
      owner: { ...ownerObject, acceptance_probe: true },
    },
    "owner.acceptance_probe",
  ),
  public_existing_array_element: expectedFailure(
    "publicProfile",
    {
      ...structuredClone(fixture.real.publicProfile),
      links: [
        {
          label: "bounded",
          url: "https://example.invalid",
          acceptance_probe: true,
        },
      ],
    },
    "links[].acceptance_probe",
  ),
  owner_nested_field: expectedFailure(
    "ownerItem",
    {
      ...structuredClone(fixture.real.ownerItem),
      personal_media_summary: {
        ...fixture.real.ownerItem.personal_media_summary,
        acceptance_probe: true,
      },
    },
    "personal_media_summary.acceptance_probe",
  ),
  owner_top_level_field: expectedFailure(
    "ownerItem",
    { ...structuredClone(fixture.real.ownerItem), acceptance_probe: true },
    "acceptance_probe",
  ),
  marker_inside_string: expectedFailure(
    "publicProfile",
    {
      ...structuredClone(fixture.real.publicProfile),
      bio: `ordinary prefix ${privateMarker} ordinary suffix`,
    },
    "private marker substring disclosed",
  ),
};

const generationControl = validate("publicProfile", {
  ...structuredClone(fixture.real.publicProfile),
  bio: "My generation of collectors enjoys scale models.",
});

await writeFile(
  outputPath,
  `${JSON.stringify(
    {
      status: "PASS",
      contract_source: [
        "api/public_profiles.py:PublicProfileResponse",
        "api/public_collection_views.py:PublicCollectionItemResponse",
        "api/collections.py:ItemResponse",
        "personal_image_projection.py:OwnerImageProjectionResponse",
      ],
      positive_runtime_responses: positive,
      owner_private_marker_control: "present",
      negative_controls: negativeControls,
      ordinary_generation_text: {
        status: "accepted",
        schema: generationControl,
      },
    },
    null,
    2,
  )}\n`,
);

console.log("PASS R8B2.1 independent DTO contract");
