# Reviewed Technopark/Bauer records append

This fixed, Owner-authorized snapshot import adds reviewed records from the 15 December 2026 Technopark/Bauer intake. It does not broaden the separate AVD new-maker or existing-Item media append contracts. It introduces no migration, deployment, account/session route or collection entry point.

## Identity and permitted rows

`RecordsAppendBundle.schema_version = technopark-bauer-records-append-v1` identifies one bounded package. The supported source is schema0086; targets are schema0080 or0086. The package contains at most129 individually approved new Items, at most186 source observations, one new Bauer manufacturer, the new ordinary Bauer Series Autobahn and Cararama, and their new provenance. Every row UUID is explicit. An article is optional, can repeat and never establishes Item identity by itself. A source-record key plus its reviewed candidate hash and approved new UUID establishes the import mapping. Held/excluded observations receive no Item, link or assertion.

The existing Technopark manufacturer UUID `c3cac1d9-86c5-4620-a5a0-d87fc82f6661` is an immutable dependency. The source's historical name Technopark and target's current name Технопарк are separately pinned; both refer to that UUID. Its full target row hash must match. Neither its raw name nor its existing Items, aliases, logos, images or publication decisions is imported from local state. Source assertions retain the actual original candidate value/status; the bridge does not rewrite provenance or claim that all historical name assertions support the current spelling.

Permitted insert tables, in reservation order:

1. `catalogue_manufacturers` — exactly the new Bauer.
2. `catalogue_brands` — at most11 exact reviewed names: Audi, BMW, Cadillac, Chevrolet, Haval, Infiniti, LADA, Land Rover, Lexus, Mercedes-Benz, Mercedes-Maybach.
3. `catalogue_scales` — at most one new1:50 dictionary row.
4. `catalogue_series` — exactly new Autobahn and Cararama under Bauer.
5. `catalogue_sources` and `catalogue_ingestion_batches` — only the intake's enabled sources and settled batches.
6. `catalogue_items` — only approved new UUIDs.
7. `catalogue_source_records`, `catalogue_aliases`, `catalogue_item_source_links`, `catalogue_fact_assertions` — only the reviewed source closure/new Items.
8. `catalogue_logos` — zero to three active shared-default logos for the new Bauer/Series.

Existing Brands and Scales are pinned by UUID and semantic values, not shared creation timestamps. Existing1:43 must retain UUID `88ea0fcf-d443-4247-8a78-26f20e11fbf4`. Scale may be NULL,43 or50; length estimates do not justify43. Bauer articles remain NULL because the supplied intake contains no verified factory SKU. Shop/UR/EAN observations stay in raw source metadata. An identical complete existing product fact tuple fails for identity review; no fuzzy match or update is attempted. The preexisting Aurus family Items cannot receive new product effects through this contract.

## Normal local preparation and review

Local authoring uses the real Owner HTTP session/CSRF. Create new Technopark Items as drafts with their explicit existing maker UUID; do not resolve a Russian historical maker string into a second local manufacturer. Normal SourceRecord approval with action LINK may target only those newly authored drafts; normal apply records their actual provenance without changing Item facts/state. Normal `/publish` follows. A disposable integration test proves this sequence. Bauer normal ingestion can resolve the explicitly approved Series and1:50 Scale.

`ensure_source_record_brands` is a separate source-only dictionary preparation helper. It requires the exact test database name, schema0086, a real active Owner, the exact approved names and root-review hash; it calls the existing domain resolver and records a fresh audit event. It never renames or reassigns an existing dictionary row. It is not a production import option or an authentication bypass.

Supplier REVIEW/allow_import flags are observations, not Owner approval. The reviewed source candidate and the raw source/intake hashes remain distinct. The package's `record_scope` explicitly records source UUID, record UUID, source key, candidate SHA256, create/hold/exclude disposition and optional new Item UUID. `approved_record_scope_sha256` must equal the deterministic hash of the complete typed mapping sorted by source/key. The offline builder and target operator additionally verify the exact external root-review file bytes and all approved mappings/authored RU/EN fields before pinning the bundle. A64-hex string alone is not evidence of approval.

Each applied source record must have its current candidate checksum, reviewed checksum, applied state/times and exact new target. Its canonical fact projection must match the new Item and references. Source manufacturer association must match the target Item's maker. Source links bind first/latest/applied record, source key and new Item exactly. Assertions may reference only the same approved create record and its original/current Item UUID; their value must be an actual normalized source fact or alias with its exact checksum. Existing supported/conflicting assertions retain their historical status; this import cannot manufacture verified assertions or attach held-record evidence to another Item.

## Read-only export and schema projection

`export_records_append` requires a repeatable-read or serializable read-only transaction. It selects only explicit new UUIDs and the full supplied source scope. Any product media, selection, suitability decision, publication or quick-publish intent on a selected new Item stops this records-only export. The future photos require a separately reviewed existing-Item media append package.

The exporter removes nullable source actor foreign keys and private operator references. It does not invent a target session or backdate a target review. The target gets a fresh audit event attributed to its real active Owner. Source raw facts, candidate checksums and public credits remain intact. Private photos/chats, credentials, absolute local paths and work scripts are excluded.

Schema0086→0080 projection permits only documented semantically empty extensions: NULL manufacturer navigation labels, shared-default logo locale and false `CatalogueSeries.is_navigation_container`. Unknown/nonempty unsupported columns fail closed. No migration or existing-row rewrite occurs.

## Logo objects, reservation and recovery

There are at most six objects: original plus display WebP for each new default logo. Normal rights evidence is revalidated with the existing logo upload contract. Exact original checksum, byte size, detected MIME and actual raster dimensions must agree. Each original/display pair comes from one reviewed source logo operation. The explicit relocation maps its source operation path to `catalogue-logos/{reserved-new-logo-UUID}/original.{ext}` and `/display.webp`. Source and target bytes remain identical. No old Technopark logo is included.

Actual Garage capability testing showed that `IfNoneMatch='*'` does not enforce atomic creation. This contract does not assume otherwise or fall back from a failed capability gate. Its supported path reserves every new row UUID/unique key in one SQL transaction before any object-store write. Normal application writers cannot concurrently allocate those same UUIDs. Privileged writers using direct storage credentials are outside this application concurrency boundary.

All destination keys must be absent; even equal bytes without this package's committed receipt stop the operation. Before every PUT, an exclusive0600 durable journal records the exact package, plan, target identity, reserved row UUIDs, key and byte hash; journal and directory creation are fsynced. GET readback must match exact bytes. Existing keys are never overwritten. Only a matching committed database audit permits idempotent retry; retry verifies all imported rows and objects and does not add another audit.

SQL rollback cannot remove newly written storage objects after a late failure. The journal and all old objects are preserved. Recovery requires separate explicit operator review proving no imported rows/committed receipt and exact journal/key/body bindings before any manual cleanup. This contract performs no automatic deletion, adoption or overwrite of orphan objects. The production wrapper must retain/copy the durable journal on success, error or timeout and report ambiguous outcomes honestly.

## Protected state and operator gates

`records_protected_hashes` hashes every reflected target table, excluding only the explicitly imported UUIDs in this contract's12 tables. It intentionally does not reuse the AVD table list: new Brands, Scales and Series must be excluded while all old rows in those same tables remain protected. Operational exclusions are limited to audit_events, background_jobs, auth_rate_limits, alembic_version and worker_instances. Users, sessions, collections, wishlist, private media, all old Catalogue facts and old media graph rows remain protected.

The preview plan binds exact bundle/Owner/schema and target-state hash. Apply requires that exact plan, read-committed isolation, an active real Owner, exact current Technopark dependency, all existing semantic references, no UUID/semantic collisions and all foreign-key/rights/source guards. It reserves new rows, installs only the new objects, rechecks all protected old rows and appends the fresh Owner audit inside the transaction. Concurrent private/canonical edits require a fresh read-only plan; no backup restore or overwrite resolves them.

The separately pinned production operator must require the actual fixed environment/database/bucket identity, exact reviewed module bytes, exact bundle/assets/root-review hashes and a fresh verified backup bound to that production target. A read-only preflight and independent package review precede any apply. Target publication is followed by all-new-row projection comparison, all-old protected hashes, old public-media map verification and RU/EN public readback. The source export is a new bounded package, not a local database sync or full restore.
