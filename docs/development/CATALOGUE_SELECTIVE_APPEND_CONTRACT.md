# Selective append of a reviewed new Catalogue manufacturer

This contract is for the Owner-authorized AVD Models package of 14 December 2026. It is an additive operator transfer of reviewed Catalogue data, following the bounded snapshot-import authority of `scripts/release_closure_catalogue_import.py`. It is not a full restore, merge, ordinary account import, or a deploy. Production application remains a separate explicit operator step after local review.

## Authority and scope

The source is the exact isolated local database/bucket. The first target is the already populated production schema `20261117_0080`; the source is `20261213_0086`. The package preserves new Catalogue UUIDs. A named active target Owner authorizes the exact package SHA and target preflight SHA. No HTTP session is manufactured and no existing target User is reset or changed.

Only one new `AVD Models` manufacturer, its explicitly enumerated 1:43 kit Items, their new source/provenance rows, reviewed media/derivatives/selections/decisions/per-item publications and the shared default logo are eligible. Full SKU suffixes remain significant. No factory model number, production date or finished factory colour is inferred from an SKU, kit painting example, retail observation or generation filename.

The 625-card scope is Owner-authorized. The 315 provided illustrations and the 310 temporary placeholders are separate coverage facts. A supplier's `REVIEW` or `PASS` is not approval. Unresolved identity HOLDs remain explicit until separately reviewed; they are not silently published or discarded.

## Package and closure

A package declares its format version, source/target schema revisions, exact manufacturer UUID, exact Item UUID/full-SKU list, per-table row counts and SHA-256, original and derivative object keys/SHA-256/sizes, local review registry SHA and final source publication evidence. Paths inside the package are portable and traversal-free. No source account rows, session tokens, passwords, private Item/media rows, raw third-party reference photos, chats or absolute local paths are permitted.

The relational closure must be complete and manufacturer-local. Required existing Brand and Scale references are read-only dependencies: their UUID and relevant canonical values must match the target. Brand dependencies carry exactly `id`, `name`, `normalized_name`; Scale dependencies carry exactly `id`, `denominator`, `display_name`. Source database creation/update timestamps are not reference identity and are not exported as dependency assertions. Actual target reference rows, including their timestamps, remain covered by the target-state and before/after invariant digests; no target history is replaced. An unknown reference, outside-manufacturer relationship or missing dependency fails closed. No unrelated manufacturer, presentation group, Collection, Wishlist, account, job or erasure-journal row enters the package.

Historical nullable account foreign keys in imported Catalogue history are scrubbed, as in the existing snapshot importer; source synthetic users are never copied. The target records a new import audit with the real authorizing Owner and package SHA. It must not pretend that the production Owner performed the source review at an old timestamp. Source review acceptance and byte fingerprints remain verifiable independently of actor IDs.

Only settled, approved and exactly published media are eligible. Originals and all three metadata-free derivatives retain their media UUID-based keys and checksums. Quarantine objects, unfinished Quick Publish intents, background jobs and failed/pending media are excluded. A later image addition uses the existing normal Owner media workflow.

## Schema projection

The importer uses a fixed table/column allowlist derived from the actual source and target schemas. It never silently drops arbitrary unknown fields or invents target defaults. All required target fields must be provided or have an explicitly reviewed compatible default.

The known default-logo extension may project `locale_scope=default` to the older target's shared logo slot. A separate RU/EN asset, explicit clear, pending operation or unknown extension is refused. New navigation-only values may be omitted only when empty and explicitly covered by the projection contract. Unsupported material values require a reviewed forward change, not automatic coercion.

Image-significant Item facts, rights declarations, media review fingerprints, exact selections, suitability and publication checks are recomputed against the projected target rows before commit. No stale readiness or blanket `is_primary` flag grants publication.

## Append behavior

Preflight reads the actual target and proves that every new UUID, full manufacturer SKU identity and object key is unclaimed. Existing data are never updated, deleted, reassigned or replaced. Conflicting IDs, equal SKUs under an unexpected maker, incompatible references or object checksum conflicts abort the transfer.

Rows are appended in dependency order in one transaction. Normal constraints remain enabled. Object installation is append-only and must refuse overwriting an existing different object. The package's exact target Owner audit receipt is created atomically with the database rows. Retry may skip byte-identical already imported rows only when the matching prior package receipt proves that they belong to the same transfer; arbitrary pre-existing equal rows are not adopted.

Before and after, hash all pre-existing canonical identities/rows and protected personal tables. Verify all transferred foreign keys and exact SKU→UUID bindings, source candidate hashes, published media projections, logo projection and RU/EN readback. A failure retains the old target data and existing objects; recovery must never restore an older full database over newer user history.

## Required verification

A dedicated disposable `*_test` database must cover: adding into a non-empty Catalogue while preserving unrelated and personal rows; UUID/SKU collision rejection; missing/mismatched reference and cross-maker closure rejection; default-logo projection and non-default/clear rejection; actor scrubbing without User creation; stale source/rights/selection/publication rejection; exact object byte checks and overwrite rejection; atomic rollback on a late failure; and idempotent retry only with the same package receipt.

The actual AVD package is built only after local facts, identities, titles, images and logo are reviewed. This document does not claim that a finished export/import implementation or production application already exists.

## Provider capability and reservation-first object installation

A real isolated Garage probe on 14 December 2026 showed that `If-None-Match: *` was ignored: the second different body replaced the fresh probe object. The disposable key and bucket were removed. The conditional S3 path therefore requires its own live capability probe and fails closed on Garage; a mocked header assertion is insufficient. Yandex documents conditional creation, but documentation alone is not a successful live capability receipt. See [PutObject](https://yandex.cloud/en/docs/storage/s3/api-ref/object/upload).

The supported application reservation path first inserts **all** new relational rows and uniqueness claims in one uncommitted database transaction, including Media, Derivative and Logo UUIDs. It validates complete closure, projected current publication and the exact preflight plan before reading or writing target object keys. Every owned object key must be absent; any pre-existing key aborts, even if its bytes are equal. Normal application writers cannot allocate or process the same reserved UUIDs, and new Items remain invisible before commit. Privileged writers that bypass the application and write arbitrary object-store keys are outside this concurrency boundary.

Only then may ordinary object PUTs install these newly reserved keys. A new exclusive `0600` local journal records the package SHA, source/target revisions, exact target database/bucket identity, transaction ID and complete reserved row IDs. Each key/checksum/size intent is durably fsynced **before** its PUT. Exact byte readback follows every write. Existing-row server-side digests are rechecked before the real Owner audit and commit. The plan includes the actual target-state digest, so an intervening personal or Catalogue change requires a fresh plan. Invariant digests cover every reflected target table except `audit_events`, `background_jobs`, `auth_rate_limits`, `alembic_version` and the operational `worker_instances` heartbeat table; imported new row UUIDs are excluded from the comparison. Private row contents remain inside PostgreSQL.

Database rollback is atomic for rows, not for object storage. A failed transfer can leave new unpublished orphan objects, recorded in its journal. The implementation never automatically adopts equal orphan bytes, overwrites an existing key, or deletes an unknown object. Read-only orphan assessment requires the exact package/journal/target binding, absence of every imported row and commit receipt, and exact current bytes for every journaled write. Any later cleanup is a separate explicitly inspected operator action; it must not be presented as an automatic rollback or full restore. An incomplete/truncated journal or changed object blocks cleanup.

The frozen final research scope contains 625 SourceRecords. One unresolved `1376AVD` source stays `needs_review` with NULL target, reviewed hash, review time and apply time, without an Item or media. `1075KIT` was separately resolved and reviewed as the earlier full kit; the final approved canonical scope is 624 Items. The append bundle explicitly declares unpublished source SKUs so staged research cannot leak into public Items or falsely appear applied.

The shared default logo is explicitly relocated from its source operation object keys to the established canonical target namespace `catalogue-logos/{new_logo_UUID}/original.{actual_extension}` and `/display.webp`. Its bytes and SHA remain unchanged. The package and new import audit record each source→target key mapping. The complete new Logo row/UUID and its unique storage keys are reserved before target object access; no imported asset writes into an existing or unreserved LogoOperation namespace. Media original and derivative keys retain their exact media UUID binding.
