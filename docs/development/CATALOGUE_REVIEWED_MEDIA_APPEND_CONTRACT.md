# Reviewed Technopark/Bauer image append

This fixed Owner-authorized media-only boundary fills accepted empty image slots of the122 records published from the reviewed15 December Technopark/Bauer intake:57 new Technopark and65 Bauer Items. It does not expand the existing AVD new-maker/media importers or the records importer. It adds no migration, deployment, account/session route or collection entry point. Extra illustration-archive rows, held/noncanonical products and separately investigated Cararama1:72 records are outside this scope.

## Identity and immutable dependencies

`ReviewedMediaScope.schema_version = technopark-bauer-media-append-v1` enumerates all122 accepted source-key→Item dependencies, even when only a smaller independently accepted image subset is ready. Scope has exactly57 Technopark and65 Bauer identities, the existing two maker UUIDs and the Bauer Series Autobahn and Cararama. SourceRecord UUID/source/key/current candidate SHA and applied/reviewed state must still bind each exact Item. Sources must remain enabled under the right manufacturer, with settled batches. A filename, prototype family or article string cannot establish identity. Bauer's missing articles and repeated observed Technopark articles remain unchanged.

Each Item dependency pins its lock version, image-significant-facts fingerprint and separate complete source/target row checksums. The exporter checks the explicitly supported canonical source→target projection; unknown differences fail closed. Current schema0086 CatalogueItem rows have no actor FK columns, so no Item actor difference is invented or ignored. Known nullable source actors in the new media/checkpoint rows are scrubbed, as in the established snapshot contracts. Separate maker/Series source and target complete-row hashes preserve the existing Technopark name bridge and documented schema projection without syncing old rows.

The full existing maker membership is124 Items: the122 accepted new records plus the two earlier Technopark Aurus cards. The old two cannot become image targets. Their exact production public media UUID/checksum pairs must remain explicit preserved dependencies. A later accepted subset may also preserve media already transferred to other members of the122 scope. Image targets must be unique, inside the accepted122 mapping and disjoint from all preserved media targets. Each target has an explicit independently accepted upload-master SHA256; supplier QA flags alone are not acceptance.

The local source's old Technopark facts and public image slots differ from production. Source export takes a separate exact `preserved_source_media_by_item` map; the package carries the target-preserved map. Neither source old Item rows nor its old media are transferred or used to overwrite production. All actual target fields and histories remain unchanged, not merely image-significant fields.

The external frozen root review, original accepted record mapping and final accepted image registry must be byte-pinned by the builder/operator and checked against the exact UUID/key/candidate/imageSHA mapping. Typed digest fields in a package do not independently prove approval. Any held, excluded, ambiguous or mismatched illustration is left unpublished until a separately reviewed package exists.

## Normal local image preparation

Use the existing normal authenticated Owner HTTP upload-intent, signed upload, finalize, worker processing, exact technical/rights approval, explicit selection, suitability decision and per-Item publication. Keep the existing Item/maker/Series/source rows unchanged. Reuse a legitimate Owner session/credentials only through a supported client; never extract browser cookies, mint/reset a session or construct a fake AuthContext.

The accepted source registry uses source_record_key, catalogue_item_id, exact master SHA, accepted decision, provenance note, reference URLs and any required attribution/license/permission evidence. Full SKU is not a universal join key. Native and normalized upload masters must be described honestly; missing raw generation evidence is not asserted present. Model geometry, colour, livery, body and equipment remain per-target independent visual acceptance requirements.

The AVD part2 HTTP driver provides the established normal workflow/resume template, but its AVD maker/SKU scope must not be changed in place. The separate reviewed-record driver pins this122 scope, baseline and original source keys, and preserves all previous local canonical/private/media data. It cannot call ingestion, authoring/PATCH, logos, quick-publish, collections or private-media endpoints.

## Five-table graph and read-only export

The package may insert only:

- `catalogue_media`: one new approved generated prototype illustration for each selected target;
- `catalogue_media_derivatives`: exactly thumbnail, gallery and detail for that media;
- `catalogue_item_media_selections`: one exact active explicit selection;
- `catalogue_item_media_decisions`: one exact active suitable decision;
- `catalogue_media_item_publications`: the target's first published event.

Every selection, decision and publication must bind its media's own Item and exact checksum. Each publication's selection/decision UUIDs must resolve to that same `(Item, media)` tuple; an inside-package FK or rewritten self-consistent fingerprint cannot substitute another target's checkpoints.

No Item, maker, Series, Brand/Scale, SourceRecord, assertion, logo, account, personal item/media or existing history row is inserted, changed or deleted. Before import, each target's entire media/selection/decision/publication/quick-publish graph must be empty; pending, rejected, historical or published rows block this boundary. No superseding or replacement is silently attempted.

`export_reviewed_media_append` requires one REPEATABLE READ or SERIALIZABLE read-only source snapshot. It validates all canonical/source/taxonomy dependencies and the source's exact current public scope, then selects the accepted media and current selection/decision/publication rows. It checks the real reverse IllustrationAttempt→Media FK; a manual selection's empty attempt field alone does not prove absence of factory provenance. Factory/duplicate media are excluded.

There are exactly four new media-UUID-bound objects per accepted target: original plus three WebP derivatives. Every byte checksum, MIME, size and actual raster dimension must agree with reviewed metadata. Derivatives must not contain EXIF, XMP or comments. Quarantine files, raw research photographs, chats, credentials, local paths and source user FKs are excluded. Objects are not renamed to an old media UUID.

## Target checks, reservation and recovery

Target preview checks schema0080/0086, the real active Owner, all124 canonical members, all122 source bindings and full Item pins, exact maker/Series dependencies, preserved public media, empty target slots, all UUID/FK closures and current rights/review fingerprints. The plan binds package, Owner, schema and the actual server-side protected-state checksum. Source and target hashes are not treated as interchangeable evidence.

Apply uses one READ COMMITTED transaction. It locks selected Items in UUID order, rechecks the exact plan, reserves every new media/derivative/checkpoint UUID under existing constraints and invokes the normal public projector on the uncommitted graph. Every accepted target must resolve to its exact newly reviewed media/checksum; imported approval flags alone are insufficient.

Only then may it inspect and install the new objects. Actual Garage conditional-put enforcement previously failed capability testing; this path does not assume `If-None-Match` is atomic. Normal application writers cannot allocate the already reserved UUIDs. Privileged arbitrary storage writers are outside this application concurrency boundary. Any existing destination key aborts, including equal orphan bytes. An exclusive0600 durable journal is fsynced before each PUT and byte-exact readback follows it.

All reflected old target rows, including complete canonical and personal rows and all old media history, are protected by before/after hashes. Only the exact inserted five-table UUIDs are excluded. Operational exclusions remain audit_events, background_jobs, auth_rate_limits, alembic_version and worker_instances. Intervening canonical or private changes require a fresh read-only plan; no backup restore overwrites them. A fresh audit attributed to the actual active target Owner commits atomically with the new rows; historical review actor identities are not fabricated.

SQL rollback cannot remove newly written objects after a late failure. Only new journal-bound unpublished objects may remain; old objects stay untouched. Read-only orphan assessment requires exact package/target/journal binding, absent new rows/committed receipt and exact current bytes. It never adopts or deletes objects automatically. Cleanup requires separate explicit operator review. Only an exact committed audit plus unchanged imported graph, public projection and bytes permits idempotent retry without another event.

## Production and verification

A separately frozen target operator must enforce actual production environment/database/bucket identity, exact reviewed module/package/assets/review bytes and a fresh verified target-bound full-bucket backup (under24hours at apply). No application deploy or migration is part of image publication. Read-only preflight, exact plan and independent final package review precede apply.

Disposable `*_test` checks cover the full122 scope, optional/repeated articles, both makers, old two image preservation, source/target compatibility and separate legacy maps, real schema0080, changed source/canonical/private dependencies, occupied slots/keys, stale rights/review/publication, real factory reverse FK, same-UUID concurrency, rollback/orphan retention and committed idempotency. Actual post-transfer verification must compare all new rows and object bytes, every protected old target hash, the old public-media map and anonymous RU/EN readback. Local staging account/session observations must be reported with their actual evidence limits, not promoted to stronger preservation claims.
