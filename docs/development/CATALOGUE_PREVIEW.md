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

Every catalogue API request fetches current public data anonymously from `https://omaverstas.com`.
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
exact production Yandex Storage host, bucket and catalogue derivative/logo prefixes. Remote
redirects are forbidden. Signed URLs remain in memory; they are neither logged nor written to disk.
Image bytes are cached in bounded process memory, and uncached grants older than 45 seconds refresh
from the public API before fetching. Upstream forbidden/expired grants trigger one refresh. No
persistent photo copies are created.

## Local English logos

An optional, explicit manifest can replace logos in the English preview without uploading or
changing anything in production. Prepare display copies with the backend's existing logo
normalization first; originals and the source manifest remain unchanged:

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

Both flags must be supplied together. The display assets use the existing production logo
processing pipeline so transparent margins do not make EN logos appear smaller than RU. Original
source files and their canonical checksums remain separate. The loader never edits an image.

Manifest schema is `OMA_LOCAL_EN_LOGO_OVERRIDES_V1`, with `items` containing `target_kind`
(`manufacturer`, `series`, `manufacturer_group`), `target_key` (exact UUID or supported group key),
`locale_scope: "en"`, relative PNG `filename`, and lowercase `sha256`. Optional `width`, `height`
and `size_bytes` must also match. Additional provenance fields may be retained. No
`asset_directory` is required or trusted for file access: only the explicit directory argument
sets the allowed root.

Startup rejects duplicate targets, unsupported scopes, absolute/traversing paths, symlink escapes,
checksum mismatches, oversized files and invalid PNG signature/IHDR/dimensions. This is a bounded
header check for separately reviewed, checksum-pinned static 8-bit RGB/RGBA PNG assets, not a
general-purpose image upload validator. Verified bytes stay in bounded memory; changing a file
after startup does not alter the served image. Restart after preparing a revised manifest.

Bindings are applied to the exact entity kind and ID in public manufacturer, series and group
lists/details, nested catalogue entities, and the same local discovery response. They apply only
to EN. RU, unlisted targets and missing EN assets retain the upstream logo; fallback artwork is
not automatically classified as English or language-neutral. The 10 December source manifest
covers all 45 targets after the Owner supplied the English Dosug original. Local logos use opaque
`/api/v1/preview/logos/<token>` URLs. This route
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
