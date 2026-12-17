# Local public catalogue preview

The redesign can be viewed against the current public production catalogue without importing
production data into any development database. The temporary development adapter is
`scripts/dev/catalogue_preview.py`. It listens only on `127.0.0.1:28100` and is intended for the
localized frontend at `http://127.0.0.1:24300/ru/` or `/en/`.

```sh
python3 scripts/dev/catalogue_preview.py --port 28100
SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=24300 SMC_BACKEND_PROXY_TARGET=http://127.0.0.1:28100 npm --prefix frontend start
```

Use the existing localized build/watch workflow if the frontend is already running. The adapter
requires only Python's standard library. Stop it with Ctrl+C, or terminate its recorded PID when
started in the background. Restarting clears all media grants and cached image bytes.

For a lightweight review stand, build once with `npm --prefix frontend run build`, then start
the frontend with `SMC_LOCALIZED_WATCH=false` and the same host/port/proxy variables. This keeps
the ready RU/EN build available without an Angular watcher. Refresh the browser after rebuilding.

Catalogue data is fetched anonymously from `https://omaverstas.com`. The optional navigation
projection below uses a bounded 30-second cache for its aggregate source reads.
Language follows the frontend and public API contract: the normalized `X-OMA-Locale` header is
limited to `ru` or `en`, with English as the anonymous fallback. `Accept-Language` does not replace
this explicit bundle locale.
Only the explicit public catalogue lists, overview, and UUID detail routes are permitted. All write
methods and private/account routes are blocked; `/api/v1/auth/me` returns anonymous 401. Messaging
and community capabilities are disabled. Incoming cookies, authorization and other client headers
are never forwarded. No database or media bucket is opened or changed. This adapter cannot preview
login, saving favourites, personal collections, authoring, or the new backend's actual ranking.

The local `/api/v1/catalogue/discovery` response combines live public manufacturers and 12 curated
public item UUIDs. Its `selection` is always `curated`; it is an editorial preview, not measured
production favourites popularity. IDs are documented in the ignored research report
`work/mila-redesign-20261209/featured-models-research.json`. Optionally pass `--curated-research`
with that file to load its IDs explicitly.

Images and logos receive opaque local media paths, allowing the existing same-origin content
security policy. The adapter accepts image URLs only from its own public API responses, with the
exact production Yandex Storage host, bucket and catalogue derivative/logo prefixes. A stable
public logo path in an upstream `logo_url` field can be resolved through one HTTP 307 response from
the pinned production site. The preview validates the response location and fetches only the
canonical `display.webp` for that logo. General redirects and additional hops are blocked. Signed
URLs stay in memory and are excluded from logs and disk. Stable logos are fetched anew for each media
request so replacements remain visible. Other image bytes use bounded process memory. Uncached
grants older than 45 seconds and forbidden or expired grants refresh from the public API before
fetching. No persistent photo copies are created.

## Local catalogue logos (RU and EN)

An optional, explicit manifest can replace catalogue logos independently in RU and EN without
uploading or changing anything in production. The existing EN manifest remains supported. Prepare
display copies from originals with the backend's existing logo normalization when required; originals
and the source manifest remain unchanged:

```sh
backend/.venv/bin/python3.14 scripts/dev/prepare_catalogue_logo_preview.py \
  --manifest reference/catalogue/catalogue-english-logos-v1.json \
  --logo-directory '/Users/olegshaltaev/Desktop/Каталог/Новые датасеты с лого/Лого/en' \
  --output-directory work/english-logos-20261210/display
```

Start the anonymous adapter with those generated assets:

```sh
python3 -B scripts/dev/catalogue_preview.py --port 28100 \
  --logo-manifest work/english-logos-20261210/display/preview-manifest.json \
  --logo-directory work/english-logos-20261210/display
```

Both flags must be supplied together. By default, preparation uses the existing production logo
processing pipeline, including its WebP intermediate, so transparent margins do not make EN logos
appear smaller than RU. Original source files and their canonical checksums remain separate. The
loader never edits an image.

For newly rendered flat-colour vector artwork, add `--lossless-vector` to the preparation command.
This opt-in **local preview** mode requires a single-frame transparent RGBA PNG with visible artwork.
It fully decodes the original, crops to alpha bounds with 4% optical padding (minimum 8px, clipped to
the source canvas), applies a 960×640 LANCZOS thumbnail bound, and writes PNG at compression level 9.
There is no WebP intermediate, avoiding lossy shifts of solid navy/cream colours; resampling may
still introduce antialiased edge colours. Original bytes and source hashes remain unchanged.
The output manifest records `preview_preparation_mode: "lossless_vector"` and the actual processing
steps. This mode does not change the production logo processor or its activation workflow. Without
the flag, the legacy processing path and metadata remain unchanged.

For consistent wordmark scale, add `--shared-frame` **together with** `--lossless-vector`.
This additive mode requires a 1536×1024 transparent RGBA master and uses the fixed central
1320×760 crop `(108,132,1428,892)`, then writes every display PNG at 960×553. Any nonzero alpha
outside that crop is rejected before output is written, so artwork cannot be silently cut off.
The shared frame retains transparent space around short initials instead of enlarging their
individual alpha bounds. Palette and alpha are preserved through the lossless PNG path, with
LANCZOS resampling as above; original masters remain unchanged.

The manifest records `preview_preparation_mode: "lossless_vector_shared_frame"` and
`preview_shared_frame` containing the master size, crop and display size. The CLI and Python
function reject shared-frame mode without lossless-vector mode. Omitting `--shared-frame`
retains individual alpha trimming; omitting both flags retains legacy backend normalization.
This is a local display preparation contract, not a production processor change.

Two manifest versions are supported:

- `OMA_LOCAL_EN_LOGO_OVERRIDES_V1`: the unchanged legacy contract, accepting only `locale_scope: "en"`.
- `OMA_LOCAL_LOGO_OVERRIDES_V2`: independent `locale_scope: "ru"` or `"en"` entries. Bindings are keyed
  by `(target_kind, target_key, locale_scope)`, so one target can have distinct RU/EN artwork.

Each `items` entry contains `target_kind` (`manufacturer`, `series`, `manufacturer_group`),
`target_key` (exact UUID or supported group key), `locale_scope`, relative PNG `filename` and
lowercase `sha256`. Optional `width`, `height` and `size_bytes` must also match. A duplicate exact
locale/target binding is rejected; multiple exact targets may intentionally reuse one checked file.
Manufacturer and series UUIDs remain separate kinds. Supported group keys are `deagostini`,
`nash-avtoprom`, `saratov-lineage` and `soviet-factory-models`.

Additional provenance fields may be retained as metadata; they do not prove review, grant file
access or activate production artwork. Record original hashes and rights evidence under the existing
[logo-source workflow](../CATALOGUE_LOGO_SOURCES.md). No `asset_directory` is required or trusted for
file access: only the explicit directory argument sets the allowed root. Preparation requires PNG
basenames; use distinct names such as `maker.ru.png` and `maker.en.png` for different artwork. Do not
feed already-normalized display copies through the original-to-display pipeline again merely to
merge manifests. Use the generated V2 manifest with the same `--logo-manifest`/`--logo-directory`
flags; restarting the adapter loads its checked bytes.

Startup rejects duplicate locale/target bindings, unsupported scopes, absolute/traversing paths,
symlink escapes, checksum mismatches, oversized files and invalid PNG signature/IHDR/dimensions.
Limits remain 1 MiB per manifest, 512 entries, 8 MiB per file and 128 MiB of unique file bytes. This is a bounded
header check for separately reviewed, checksum-pinned static 8-bit RGB/RGBA PNG assets, not a
general-purpose image upload validator. Verified bytes stay in bounded memory; changing a file
after startup does not alter the served image. Restart after preparing a revised manifest.

Bindings are applied to the exact entity kind, ID and locale in public manufacturer, series and
group lists/details, nested catalogue entities, overview presentation groups and the same local
discovery response. The Soviet factory group prefers an explicit local override to its static
`group_logo_paths`, including its group banner and home projection; child manufacturer details use
their own bindings. Names, UUIDs, counts and navigation roles are unchanged.

Unlisted targets and missing locale entries retain the upstream logo; the opposite locale is never
substituted. Legacy EN-only manifests still leave RU unchanged. Fallback artwork is not automatically
classified as English or language-neutral. The original 10 December source manifest covers 45 EN
targets after the Owner supplied the English Dosug original; later working manifests may add exact
targets separately. That historical inventory is not a completeness claim for a new logo package.
Local logos use opaque `/api/v1/preview/logos/<token>` URLs. This route
serves only verified in-memory PNGs, not arbitrary filenames or remote URLs. No account session,
production upload, owner API call or additional write route is introduced.

## Local editorial descriptions

Add `--editorial-manifest reference/catalogue/catalogue-editorial-descriptions-v1.json` to project
the reviewed RU/EN copy into the existing public `description` fields. The manifest is the single
editorial source for a later explicit import into manufacturer/series `description_ru` and
`description_en` fields; no generated frontend text map or database change is needed for preview.
Virtual manufacturer groups currently have no production DTO description field: their text is
a local projection until a later backend read-model change and reviewed content application.

Schema is `OMA_CATALOGUE_EDITORIAL_DESCRIPTIONS_V1`, with `items` containing exact `target_kind`,
`target_key`, `ru`, `en`, and optional provenance such as `sources`. Both texts must be nonempty
and at most 1,000 characters. Duplicate or malformed identities are rejected at startup. Existing
entity-kind boundaries are preserved in lists/details/nested entities and discovery; unlisted
targets keep the upstream description. Text is plain editorial content, not HTML or a system
translation key. The frontend displays it as a normal header paragraph without an information
popover; existing logo attribution remains a separate normal link.

Security checks run without live services:

```sh
python3 -B -m unittest discover -s scripts/dev -p 'test_catalogue_preview.py' -v
```

## Local navigation presentation

Opt in explicitly; omitting this flag preserves the existing preview contract:

```sh
python3 -B scripts/dev/catalogue_preview.py --port 28100 \
  --navigation-manifest reference/catalogue/catalogue-navigation-presentation-v1.json
```

This projects the reviewed Soviet factory group over the older anonymous production API.
It does not deploy the new backend, import a database, edit production metadata or create IDs.
The ten exact manufacturer members move from the root manufacturer list to
`GET /api/v1/catalogue/manufacturer-groups/soviet-factory-models/manufacturers`.
Real upstream manufacturer details supply their names and metadata, including a real empty
manufacturer. The group also appears in manufacturer groups and overview presentation groups.
When a legacy group omits `series_count`, the adapter reads the real anonymous
`/catalogue/series?manufacturer_group=<key>&page=1&page_size=1` total through the same bounded
cache. Existing explicit counts, including zero, remain authoritative. The same missing-field
projection applies to matching legacy groups in overview; no group is made expandable by a
hardcoded name or count.
Root manufacturer pagination happens after excluding those children; global item totals remain
unchanged. Direct manufacturer pages remain available. Kyiv uses a short `navigation_label`
and the full reviewed heading through `display_name`.

The exact historical Remakes container series is hidden from public series lists, counts and
manufacturer detail. Item DTOs project its `series` to null, retaining the actual item and media
UUIDs. This is a read projection: the production series FK, publication fingerprints, original
images, personal references and history are untouched. Its direct local series-detail route
returns 404; the upstream series and its stored history remain intact.

`GET /catalogue/items?manufacturer_group=soviet-factory-models` supports normal pagination,
search, brand, scale and series filters. Upstream queries perform filtering before aggregation;
staged extra listings are intersected with the filtered results of their actual primary maker.
Merged rows are unique by item UUID. Local `catalogue`/`title` ordering uses the localized title
and UUID; `article` and `newest` use their corresponding public values. This adapter cannot
recover unexposed production display-order ranks. Requests for other existing groups retain
their upstream behavior.

The manifest schema is `OMA_CATALOGUE_NAVIGATION_PRESENTATION_V1`. It contains a slug key,
group UUID, bilingual names/descriptions, `navigation_kind: "manufacturer_children"`, up to
64 unique manufacturer UUIDs, optional exact localized labels/headings, and explicit
`navigation_container_series` pairs. An optional `group_logo_paths` maps RU/EN to exactly
`/ru/assets/catalogue-groups/<key>-ru.png` and `/en/assets/catalogue-groups/<key>-en.png`.
Those versioned frontend assets are served by the localized frontend, never fetched by the
adapter. Optional logo provenance is metadata; it never grants filesystem access. An explicitly
configured EN logo override for the group remains supported.

`staged_production_listings` may contain at most 256 explicit item/manufacturer pairs with
`produced_by` or `assembled_by`, bounded `source_kind`, relative `evidence_ref` and a lowercase
`statement_sha256`. These entries only display already-public base items under an additional
manufacturer in this local stand. They do not rewrite primary manufacturer IDs, fabricate
SourceRecord/assignment IDs or assert that owner statements have been ingested and approved in
production. The current three reviewed historical links and two separately recorded owner
statements remain distinguishable in their source metadata. Restart to load a revised manifest.

Startup rejects malformed UUIDs, duplicate identities/JSON keys, traversal references, remote
URLs, unexpected static-logo paths and manifests over 256 KiB. No field supplies an upstream
origin or arbitrary route. Unknown/private child routes and every write method remain blocked.
Only real, allowlisted anonymous upstream paths are used for source reads.

Navigation JSON caching is single-flight by exact locale/path/query, lasts at most 30 seconds,
and is bounded to 256 entries / 32 MiB with at most four concurrent upstream navigation reads.
Failures are not cached. Source data is copied before projection. Aggregated media grants retain
the real upstream API path and original JSON pointer, rather than a synthetic group route or
re-paginated local index. Expired media refresh bypasses the navigation cache and reads that
real source directly; the existing signed-media host/prefix/redirect boundaries still apply.
No signed URLs, catalogue snapshots or credentials are written to disk by this projection.

## Isolated account review alongside the public catalogue

The anonymous Python bridge above stays read-only. The localized frontend server can separately
route account review requests to the fixed loopback API `http://127.0.0.1:18139` through
`SMC_ISOLATED_ACCOUNT_PROXY_TARGET`. It requires a loopback frontend host and rejects remote,
credential-bearing and path-bearing targets. Only auth/account/Wishlist/collection/item/legal/
notification/moderation namespaces use that API. Catalogue and preview media still use the
anonymous bridge. Raw network-path/absolute-form request URLs are rejected before forwarding.

Use only a documented isolated visual `*_test` database and `*-test` bucket. This is a genuine
backend with synthetic private records, cookie sessions, exact Origin and CSRF checks; it is not
a fake signed-in state or a route to production account APIs. Email must go to local Mailpit.
The 11 December review fixture additionally projects already-public images of matching Catalogue
UUIDs into its private Wishlist DTO; it changes no private state or publication evidence.

For this local review, set `SMC_LOCALIZED_DISABLE_SERVICE_WORKER=true`. The server returns 404
for locale `ngsw.json` and serves Angular's bundled official safety worker in place of
`ngsw-worker.js`, retiring an older cached local application. This affects the development
server only; production PWA files and normal default server behaviour are unchanged.

## Rebuilding the unified typographic artwork

The bilingual lettering, hierarchy and exact target bindings live in
`reference/catalogue/catalogue-navigation-artwork-russo-v1.json`. The offline renderer requires
FontTools/Pillow, `hb-shape`, ImageMagick and the pinned frontend Russo One files. It writes
path-only SVG and transparent PNG originals; no system-font fallback or old-logo raster editing
is used. The font subsets merge only in memory, and the original OFL font is not redistributed.

```sh
backend/.venv/bin/python3.14 scripts/dev/build_catalogue_navigation_artwork.py \
  --manifest reference/catalogue/catalogue-navigation-artwork-russo-v1.json \
  --font-directory frontend/node_modules/@fontsource/russo-one/files \
  --output-directory work/navigation-artwork-russo/originals

backend/.venv/bin/python3.14 scripts/dev/prepare_catalogue_logo_preview.py \
  --manifest work/navigation-artwork-russo/originals/preview-manifest.json \
  --logo-directory work/navigation-artwork-russo/originals \
  --output-directory work/navigation-artwork-russo/display \
  --lossless-vector
```

Use the prepared display manifest/directory with the adapter flags above. Original and display
roots must remain separate. This offline/local process does not activate production logos; the
existing Owner/Admin upload and exact locale-slot workflow remains separate.
