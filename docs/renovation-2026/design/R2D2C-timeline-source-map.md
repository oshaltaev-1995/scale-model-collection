# R2D.2C Catalogue Timeline Source Map

**Status:** corrected implementation contract after R2D.2C.1 and R2D.2C.2 acceptance

**Date:** 2026-10-29

This projection reads existing records; it is not a new event store. An event is emitted only when
an authoritative row records both an item correlation and a supported timestamp. Mutable
`updated_at` values are never treated as historical edits. Raw JSON payloads are never copied into
the response.

## Source-to-event mapping

| Family | Event type | Authoritative row and timestamp | Item correlation | Actor evidence | Safe display fields |
| --- | --- | --- | --- | --- | --- |
| record | `record.created` | `CatalogueItem.created_at` | `CatalogueItem.id` | none unless the separate authoring event exists | editorial state, lock version |
| record | `record.authoring_created`, `record.authoring_updated`, `record.published`, `record.archived` | allowlisted `AuditEvent.created_at` for `catalogue.authoring.item_created`, `catalogue.authoring.item_updated`, `catalogue.authoring.catalogueitem_published`, and `catalogue.authoring.catalogueitem_archived` | `resource_type = CatalogueItem`, `resource_id` | `actor_user_id` | action code only; no audit metadata passthrough |
| provenance | `provenance.source_observed`, `provenance.source_reviewed`, `provenance.source_applied` | `CatalogueSourceRecord.created_at`, `reviewed_at`, `applied_at` | `target_catalogue_item_id` | no actor is recorded on the row | source record ID, status, proposed action; no source URL or payload |
| provenance | `provenance.source_linked` | `CatalogueItemSourceLink.created_at` | the target recorded by `first_seen_record_id -> CatalogueSourceRecord.target_catalogue_item_id`; current link attachment is not treated as event identity | none recorded | source-link, source and first-seen record IDs |
| provenance | `provenance.fact_asserted` | `CatalogueFactAssertion.created_at` | authoritative `original_catalogue_item_id` | none recorded | fact key, evidence origin/status, original-item ID; no asserted value body |
| media | `media.submitted` | `CatalogueMedia.created_at` | authoritative `original_target_catalogue_item_id` | `submitter_user_id` | media ID, content kind/type, rights basis/completeness and original-item context; no filename, evidence, original or key |
| media | `media.approved`, `media.rejected`, `media.hidden`, `media.unhidden`, `media.withdrawn` | immutable allowlisted `AuditEvent.created_at` for the exact `CatalogueMedia` resource | exact `metadata_json.catalogue_item_id` recorded by current handlers | `actor_user_id` | action and media ID only; no review reason or raw metadata |
| media | legacy audit `media.approved`, `media.rejected`, `media.hidden`, `media.unhidden`, `media.withdrawn` | immutable allowlisted `AuditEvent.created_at` without recorded item metadata | current `CatalogueMedia.catalogue_item_id` only while current and original item identity still agree; suppressed after a move | `actor_user_id` | action/media ID and explicit `legacy_unmoved_audit` basis; no inferred historical attachment |
| media | legacy `media.approved` or `media.rejected` fallback | `CatalogueMedia.reviewed_at` only when no allowlisted moderation audit exists | `original_target_catalogue_item_id`, but only while unmoved or when the review timestamp demonstrably precedes its merge | `reviewer_user_id` | current approved/rejected row state, media ID and explicit `legacy_current_state` basis; no inferred transitions |
| media | `media.selected` | `CatalogueItemMediaSelection.created_at` | `catalogue_item_id` | `selected_by_user_id` | selection/media IDs, source, superseded flag |
| media | `media.suitability_recorded` | `CatalogueItemMediaDecision.created_at` | `catalogue_item_id` | `reviewer_user_id` | decision/media IDs, decision source, superseded flag; no comment/source reference |
| publication | `publication.item_published`, `publication.item_revoked` | `CatalogueMediaItemPublication.created_at` | `catalogue_item_id` | `actor_user_id` | event number/type, media/selection/decision IDs, policy version; no fingerprints unless explicitly named in the technical disclosure |
| publication | `publication.cohort_published`, `publication.cohort_revoked` | `CatalogueMediaCohortPublication.published_at`, `revoked_at`, joined through `CatalogueMediaCohortPublicationItem` | snapshot `catalogue_item_id` | `published_by_user_id`, `revoked_by_user_id` | publication/media/selection/decision IDs, scope kind/key, policy version; no revocation reason |
| automation | `automation.quick_authorized` | `CatalogueMediaQuickPublishIntent.created_at` | `catalogue_item_id` | `owner_user_id` | intent/media IDs, initial state, record-publication authorization, current bounded status |
| automation | `automation.quick_step` | `CatalogueMediaQuickPublishStep.created_at`, joined through its intent | intent `catalogue_item_id` | parent `owner_user_id` is labelled `authorized_by`; no worker/executor is invented | step name/status/outcome and allowlisted domain resource identity; no `evidence_json` |
| automation | `automation.batch_authorized` | `CatalogueMediaBatchPublication.created_at`, joined through `CatalogueMediaBatchPublicationItem` | item row `catalogue_item_id` | parent `owner_user_id` | batch/item IDs, ordinal and parent status |
| automation | `automation.batch_result` | item `completed_at` (only when present) | item row `catalogue_item_id` | parent `owner_user_id` is labelled `authorized_by`, not an asserted executor | result/outcome, media/publication IDs; no blockers JSON |
| merge | `merge.completed` | `CatalogueMerge.created_at` | emitted once in both `duplicate_item_id` and `survivor_item_id` histories | `reviewer_user_id` | merge, duplicate and survivor IDs, whether the viewed item is the original duplicate or survivor; no reason/plan payload |

## Duplicate suppression and historical limits

- Domain rows win over corresponding audit rows for submission, candidate selection, suitability,
  item/cohort publication, Quick Publish step, batch result and merge. Moderation is the deliberate
  exception: immutable allowlisted approval/rejection/hide/unhide/withdraw audits win over the
  mutable media review columns.
- Authoring audit rows are retained because `CatalogueItem` itself cannot prove historical updates
  or state transitions. A matching `catalogue.authoring.item_created` audit suppresses the generic
  row-level `record.created`; that row fallback remains only for legacy records without the audit.
- Each moderation audit keeps its own ID, timestamp and recorded actor. A later hide/unhide neither
  rewrites nor duplicates an earlier approval. The legacy media-row fallback is suppressed whenever
  an allowlisted moderation audit exists and never manufactures a missing transition.
- A `CatalogueSourceRecord` can prove more than one timestamped event, so its stable ID receives a
  `:observed`, `:reviewed`, or `:applied` sub-key. A cohort row similarly receives `:published` or
  `:revoked`.
- The merge event is emitted once in each related history. Immutable selection, suitability,
  publication, Quick Publish and batch rows remain attributed to their own recorded item UUID even
  after `D -> S -> T`; current media/source/fact attachment changes do not rewrite those rows.
- A legacy source link without a resolvable `first_seen_record_id -> CatalogueSourceRecord` target
  has no authoritative event-time item identity and is omitted from every item history, whether or
  not a later merge is known. A legacy moderation audit without recorded item metadata is accepted
  only while media current/original identity is unchanged. Unknown identity is never silently
  claimed as a survivor action.
- Historical rows predating these sources can therefore remain incomplete. Current selection,
  mutable review status, `updated_at`, and a present-day user role are never expanded into
  unsupported history.

## Actor and privacy policy

An actor label is returned only when the recorded user still has an active, display-safe
`PublicProfile`; the label is that profile's display name. Otherwise the API returns no actor label
and the UI says that historical actor evidence is unavailable. It never falls back to email, never
invents “System”, and never assigns the user's current Owner/Reviewer role to a historic action.

Technical details are fixed allowlists of IDs, state codes and selected policy metadata. Excluded
data includes source/audit/raw/evidence JSON, source payloads and URLs, filenames, object keys,
upload grants, checksums not explicitly approved for display, legal notes, permission references,
comments, worker/session/request tokens, private collection data, personal media and finances.

Image previews use a separate Reviewer/Owner-protected route bound to the exact Catalogue item and
media UUID. Both projection enrichment and proxy authorization use the same bounded recorded
relationship: current/original media attachment or an immutable selection, suitability,
item/cohort publication, Quick Publish, batch result, or exact item-tagged media audit. This keeps a
historical `D/media` URL valid after `D -> S -> T` while unrelated UUID pairs remain `404`. The
timeline checks that the thumbnail object exists, then returns only that opaque API path. The proxy
returns the processed thumbnail with `private, no-store` and `nosniff`, and never exposes the object
key or an S3 presigned URL. A storage failure leaves the textual event intact; the frontend replaces
a failed image with a local non-retrying unavailable fallback.

## Ordering and pagination

Every source projects the same tuple and the database orders descending by
`(occurred_at, source_rank, event_id)`. Cursor comparison uses the identical tuple and binds the
cursor to the exact item plus sorted family set. A request is stable for the records that already
exist, but no cross-request snapshot is claimed: newly recorded events may appear before an older
cursor and require a refresh to see. Cursor decoding accepts only JSON integer version/rank values,
an allowlisted source rank, a timezone-aware timestamp, the exact item/filter context and a bounded
non-empty event ID; exponent floats, oversized/unrecognized ranks and context reuse return the
existing predictable `422`.
