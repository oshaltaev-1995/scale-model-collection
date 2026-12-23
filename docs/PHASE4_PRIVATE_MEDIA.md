# Phase 4 — Private Media

## Status and Scope

Phase 4 was implemented on 2026-08-23. It adds private `CollectionItem` photos, durable image processing, and responsive EN/RU gallery UI. It does not add wishlist, import/export execution, analytics, catalogue, AI, billing, public sharing, marketplace, or community features.

The production S3-compatible provider remains open. Garage is a local/CI compatibility target, not a production-provider decision.

## Migration and Persistence

Alembic revision `20260823_0004_phase4_private_media.py` follows Phase 3 without changing earlier migrations. It adds:

- `media`: tenant and item ownership, server-generated quarantine/original keys, safe filename metadata, declared/detected media type, byte and decoded dimensions, processing state/error code, optional photo type, deterministic ordering, primary flag, upload expiry, and deletion/object-cleanup timestamps;
- `media_derivatives`: one row per `thumbnail`, `gallery`, or `detail` derivative with an internal key, WebP type, byte size, and dimensions.

Image bytes are never stored in PostgreSQL. Composite ownership constraints keep media on its owner's item. Internal object keys are unique. A partial unique index enforces at most one non-deleted primary photo per item; primary selection and deterministic promotion lock the item aggregate. The 5-photo check uses the same item lock, making concurrent upload intents serial and race-safe.

`photo_type` is optional (`NULL` means unclassified). Stable non-null codes are `general`, `front`, `rear`, `side`, `bottom`, `interior`, `packaging`, `marking`, `defect`, and `other`.

## Storage Adapter and Local Compatibility Service

`ObjectStorage` is the application boundary. It exposes only bucket readiness/CORS setup, exact-key upload grants, object inspection/read/write/copy/delete, and read grants. API/domain code never handles provider response objects. `S3ObjectStorage` implements that boundary with SigV4 and path-style addressing. PostgreSQL stores keys, never signed URLs or provider-specific identifiers.

Local development and CI use the official `dxflrs/garage:v2.3.0` image configured as a single-node private S3-compatible service. The selection was checked against the [Garage quick start](https://garagehq.deuxfleurs.fr/documentation/quick-start/) and supported S3 API documentation. Garage is maintained, starts without a hosted-service account, supports the required POST/GET/HEAD/COPY/PUT/DELETE and CORS subset, and is exercised through real signed requests in integration tests. The service binds only to host loopback. Its checked-in credentials are conspicuous local-only values.

`SMC_S3_MANAGE_BUCKET=true` is permitted only in local/test so Compose can establish exact-origin CORS. Staging/production reject it: the private bucket, CORS, encryption/protection, and least-privilege application policy must be provisioned operationally, while application startup performs a readiness check only. Non-local storage endpoints must use HTTPS and placeholder credentials are rejected.

The bucket is private. Unsigned listing is denied in the real-service contract test. Application credentials cannot be treated as browser credentials: browsers receive only a short-lived operation/key-specific grant.

## Upload and Quarantine Flow

```text
owner-scoped upload intent
  -> lock active item and enforce quota
  -> create awaiting_upload Media + 24-hour expiry job
  -> 5-minute exact-quarantine-key signed POST
  -> client uploads directly to private storage
  -> owner-scoped idempotent finalisation HEADs the exact key
  -> reject an object over 20 MiB or enqueue process_media
  -> quarantined -> processing
  -> fetch once and decode/validate/orient/re-encode in worker
  -> write the exact validated byte buffer to the retained original key
  -> write deterministic derivatives
  -> ready
```

The server generates `quarantine/{owner_id}/{media_id}/upload`; user filenames never form paths. Signed POST policy binds the exact key and a 1-byte to 20-MiB range. The worker still treats MIME, filename, object metadata, and bytes as untrusted. Upload grants default to 300 seconds and are configurable. After fetching quarantine once, the worker retains that exact validated byte buffer as the original; provider-side copy of a potentially mutable quarantine object is not the authoritative promotion step.

Finalisation is safe to retry: it creates one idempotent `process_media` job and returns the current state after the first transition. Image work never runs in the API request or FastAPI background tasks.

Quota-counting states are `awaiting_upload`, `quarantined`, `processing`, and `ready`. `failed`, expired, and deleted rows do not consume the 5-photo quota. The private upload ceiling is five per physical item. Previously saved photos remain readable, selectable, removable and exportable even if the item is already over this limit. Catalogue media uses its own quota and does not occupy a private slot.

## State Machine and Durable Jobs

```text
awaiting_upload -> quarantined -> processing -> ready
       |               |             |
       +---------------+-------------+-> failed

any active state -> deleted_at set -> durable object cleanup
```

Only `ready` media receives normal display grants or appears as trusted gallery content. Failed rows retain only a safe code so the user can understand/remove/retry them. Controlled transitions are owner scoped and item locked.

Phase 4 extends the PostgreSQL queue with:

- `process_media` — renewable fenced lease, deterministic keys, bounded retries, and overwrite-safe/idempotent output;
- `expire_media_upload` — scheduled at the 24-hour upload deadline; always removes the quarantine key, including a late object recreated after media became ready, failed, or deleted. Pending or terminally failed processing also removes deterministic partial outputs and releases quota; recoverable quarantined/processing work is not raced;
- `delete_media_objects` — idempotently removes all objects after immediate logical photo deletion.

The existing queue continues to use `FOR UPDATE SKIP LOCKED`, database-clock leases, ownership tokens/fencing, bounded retry/backoff, and `dead` status. A processing retry after partial derivative writes converges on one deterministic original and three deterministic derivatives. Safe logs identify media IDs and stable outcomes only; they never include image bytes, signed URLs, keys, credentials, EXIF, or provider authorisation.

## Validation and HEIC/HEIF Gate

Accepted declared/decoded source types are JPEG, PNG, WebP, HEIC, and HEIF. Validation performs a complete decode and rejects:

- unsupported or mismatched actual formats;
- corrupted data and Pillow decompression-bomb failures;
- animated/multi-frame inputs;
- files over 20 MiB;
- decoded images over 50 megapixels;
- either dimension over 12,000 pixels.

The API performs object-size enforcement at finalisation; the worker repeats byte enforcement and owns decoded pixel/dimension/type checks. Browser uploads go directly to the signed S3 endpoint, so application reverse-proxy body limits are not involved. A future controlled/proxy-upload fallback must use the same 20-MiB ceiling.

The HEIC/HEIF gate passed for this phase. `pillow-heif` 1.5.0 and its maintained `libheif` 1.23.1 runtime provide current Python 3.14 Linux/macOS wheels and integrate with Pillow 12.3.0. Tests cover a real HEIF encode/decode round trip, decoder orientation normalisation, malformed HEIF rejection, the feature-off response, and common resource limits. The pinned Linux container builds the dependency. If this decoder later fails maintenance, security, build, architecture, or corpus checks, `SMC_MEDIA_HEIF_ENABLED=false` closes the gate and the API/UI clearly reject HEIC/HEIF; an unsafe fallback is not permitted. See the [pillow-heif documentation](https://pillow-heif.readthedocs.io/) for the adapter's upstream boundary.

## Orientation, Metadata, Originals, and Derivatives

Pillow applies EXIF orientation before rendering. HEIF container/orientation transforms are normalised by the registered decoder. Derivatives are physically rendered after orientation, converted to sRGB where a usable ICC profile is available, and written without EXIF, GPS, camera/device, ICC, or other source metadata.

The accepted original is uploaded from the exact validated in-memory bytes to `originals/{owner_id}/{media_id}/original` and remains private until explicit photo deletion or final item purge. A still-valid client grant can therefore no longer change the bytes promoted after validation. The original is not served to the normal gallery and is reserved for future portable export/reprocessing. It is not replaced by an optimised derivative.

All derivatives are WebP, quality 82, encoder method 6, aspect-ratio preserving, and never upscaled:

| Kind | Maximum box | Use |
| --- | ---: | --- |
| `thumbnail` | 320 × 320 | collection cards and item thumbnail strip |
| `gallery` | 960 × 960 | normal gallery presentation |
| `detail` | 1600 × 1600 | large item hero/detail view |

Keys include derivative version `v1`, so future regeneration can be explicit without overwriting the original.

## Private Reads, Gallery Operations, and Deletion

The API authorises by application media/item IDs, obtains keys only from trusted database state, and returns configurable 60-second signed GET grants. Grants are never persisted or logged. A still-valid URL can be copied during that short window, which is an inherent signed-URL property; it confers no listing or arbitrary-object access.

Tenant-scoped endpoints support list, upload intent, finalise, read grant, set primary, reorder, optional type update, and delete. Setting primary clears the prior primary atomically. Deleting the primary promotes the first remaining ready photo by `(sort_order, created_at, id)`; no ready remainder means no primary. Reorder requires exactly the current active media ID set and writes deterministic integer positions under the item lock.

An item-media response is bounded to 50 rows and orders all quota-counting rows before retained failure messages, so all possible active photos remain visible while an unbounded failure history cannot expand one response. Reordering covers only the active rows, including older collections above the current upload limit; failed rows can be removed/retried independently.

Photo deletion has no invented recovery bin. It hides the media immediately, promotes primary if necessary, and enqueues remote cleanup; retrying the delete is a successful no-op for the owner. Remote cleanup is retryable/idempotent.

Upload-intent expiry owns the final quarantine sweep even after the media row has settled. For ready
media it deletes only quarantine and preserves the original, derivatives, primary, order, and type.
For failed media it does not reprocess or change the failure. For logically deleted media it removes
late quarantine while `delete_media_objects` continues to own retained-artifact cleanup. Repeated
sweeps are harmless.

Item soft delete remains different: its photos and database rows survive the Phase 3 30-day recovery window, and restore recovers access. At final item purge, the existing deletion-generation job refuses to race unsettled awaiting/quarantined/processing media, inventories and deletes every quarantine/original/derivative object, then re-locks and purges the item. Any storage failure retries the job; the item is not considered fully purged first. A fenced processing retry also deletes deterministic outputs if its media/item was deleted during an earlier partial write, closing the purge/delete race without cross-user content addressing.

## EN/RU, Mobile, Accessibility, and UI Direction

The item page now uses the approved visual direction: restrained desktop navigation, a large primary photo beside real item identity, a compact thumbnail/control strip, and existing information panels below. Collection gallery cards use a primary ready thumbnail through a single joined media query; missing/not-ready media uses the neutral placeholder, avoiding N+1 media queries.

At phone width the hero and summary stack, thumbnails scroll horizontally, the native multi-file input accepts phone library/camera formats, processing state is polled, and accessible left/right buttons provide reordering without drag-and-drop. Primary/type/delete controls are keyboard controls with visible focus inherited from the shell. Alt text combines the user-entered item name with the selected stable photo type; no AI description is implied.

Platform P2.7 completes this frontend contract without changing storage or APIs. Initial loading no
longer appears as an empty gallery, media feedback remains inside the management dialog, and serial
multi-file failures identify the stopped file plus completed/skipped counts. Processing polling uses
bounded backoff and then offers manual status refresh. An `awaiting_upload` row can retry idempotent
finalisation by media ID without another upload intent or object upload. Primary, reorder, type, and
delete actions have overlap guards and reconcile with authoritative responses; delete restores focus
to the next, previous, or stable dialog control. Thumbnail and detail failures request one fresh
short-lived grant per derivative before using a neutral unavailable-photo fallback.

Selected thumbnails expose `aria-pressed`, scoped progress and errors use live status/alert roles,
and photo action targets retain an effective 44 by 44 pixel minimum at narrow phone widths. This is
photo-specific completion only; P2.13 continues to own broader application accessibility and
responsive reconciliation.

Every system label and safe failure state has EN/RU text, including unsupported/corrupt/animated, bytes/pixels/dimensions, processing, type, primary, ordering, and deletion. Filenames and user content remain untranslated. No public, sharing, financial, provenance, or seller fields were added to media presentation.

The generated UI references were used only for composition cues: left desktop navigation, large hero, thumbnails, restrained summary, and responsive stacking. No unsupported dimensions, shelf widgets, actions, or fields were copied.

## Validation Boundary and Deferred Work

Backend integration tests exercise the complete API → signed Garage POST → durable worker → private signed read → cleanup flow with real PostgreSQL and Garage. Memory storage supplements this with deterministic tenant, concurrency, partial-write, failure, recovery, and purge tests. Playwright exercises the phone UI/direct-upload contract with controlled API responses; HEIF decoder behavior remains a backend/container integration concern because Chromium does not provide a representative iPhone HEIC chooser/decoder boundary.

Deferred to later approved phases are portable export execution (the original/key model is ready), wishlist, imports, analytics, AI/OCR/classification, public/shared media, videos/live photos, arbitrary components/accessories, and production provider selection. Arbitrary per-photo captions and content-hash/checksum duplicate detection are intentionally absent: current alpha workflows use stable photo type, order, primary state, and private original filename, while either addition would require unproven schema/API/export scope. P7 owns production storage operations.

Platform P3.6 later adds shared, moderated Catalogue images through the separate `CatalogueMedia`
aggregate and `catalogue-media/...` object namespace. It does not promote, reuse, expose, checksum
against, delete, or export these private `Media` rows. See `PLATFORM_P3_6_CATALOGUE_MEDIA.md`.
