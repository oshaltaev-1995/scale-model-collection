# Platform P3.6 — Catalogue Media

> **R1C governance supersession — 2026-10-27.** This document retains the historical P3.6
> implementation record. ADR-R1-001 is the current authority: Owner/Admin controls upload, approval,
> hide/restore, primary selection and publication. Catalogue Reviewers retain delegated inspection,
> rejection, the bounded non-publishing review action and illustration-suitability decisions. All
> existing media, rights, provenance and moderation history remain retained.
>
> **R2B.2A amendment — 2026-10-27.** ADR-R1-001 now makes Catalogue Reviewer read-only for global
> media; Owner/Admin alone rejects, routes illustration actions, records suitability, selects and
> publishes/revokes. ADR-R2-002 makes an independent per-item checkpoint the normal publication
> basis while preserving historical complete-cohort snapshots. The original lifecycle and metrics
> below remain historical evidence, not current role/publication authority.

## Closure status

P3.6 is closed as a rights-documented, reviewer-moderated shared-image workflow for active
`CatalogueItem` records. It deliberately does not create the withdrawn Catalogue browse/detail
product and does not begin P3.7, P3.8, or Phase 4.

> A private CollectionItem photo and a shared Catalogue image are separate records with separate
> storage, authorization, rights declarations, moderation, and lifecycle. Linking a CollectionItem
> to a CatalogueItem never publishes the private photo.

## Boundary and lifecycle

`CatalogueMedia` and `CatalogueMediaDerivative` form a dedicated global aggregate. They do not use
the private `Media` table, private object-key namespace, personal export, CollectionItem deletion,
or private-gallery authorization. The initial target is one active canonical CatalogueItem; Variant,
Series, manufacturer, profile, discussion, marketplace, and public-site media were out of scope for
the original P3.6 package. Later public consumers now share the Recovery 1 eligibility gate.

```text
explicit shared submission
  -> signed upload into Catalogue quarantine
  -> server-side decode and validation
  -> deterministic private original + metadata-free derivatives
  -> rights-complete pending review
  -> approved | rejected | withdrawn | duplicate | failed
  -> reviewer-selected primary
  -> hidden/unpublished when later moderation requires it
```

The state vocabulary is `awaiting_upload`, `quarantined`, `processing`, `pending_review`,
`approved`, `rejected`, `withdrawn`, `hidden`, `duplicate`, and `failed`. Approval remains a
necessary review state, but Catalogue Recovery 1 supersedes the earlier approval-only public rule:
public gallery/primary projections additionally require explicit complete-series-cohort
verification. Catalogue Recovery 2 adds the first registry for the completed 52-record historical
Saratov cohort. Because those records have no shared `series_id`, the registry is intentionally
item-specific and checksum-pinned; no other item inherits eligibility through an illustration
target or prototype match. Upload intent and an individual approval still do not constitute public
publication.
Ordinary collectors cannot submit shared Catalogue bytes. Owner/Admin may upload a prepared
candidate for an exact Catalogue item through the same quarantine and processing pipeline. The
narrow Catalogue Reviewer capability controls review operations but does not grant upload or
publication rights; a reviewer cannot approve their own submission. Owner self-review is allowed
only for this explicit owner-authoring path and remains separately audited. Cohort publication is
still a distinct Owner action.

## Rights and provenance

Every finalized submission captures an immutable versioned declaration with submitter identity,
timestamp, rights basis, confirmation, and the evidence appropriate to that basis:

- `own_work`: affirmative shared-use confirmation;
- `licensed`: original source URL, licence name, and licence URL;
- `rights_holder_permission`: permission reference;
- `public_domain`: original source URL and a concise basis.

An attribution-required declaration also requires explicit public-attribution text. `unknown`,
“official”, “found online”, possession of an object, and reviewer status are not rights bases.
Evidence URLs are retained as untrusted review references and are never fetched. Internal evidence,
submitter/reviewer identity, filename, storage keys, and review-only notes are absent from normal
Catalogue DTOs. Public output contains only the approved derivative, technical display data,
caption, and required public attribution.

Approval requires a reason and the exact SHA-256 review fingerprint of the processed bytes,
technical metadata, target, declaration version, and declaration snapshot. Changed bytes, rights
evidence, or target state make an earlier review stale. Reviewer approval records evidence and a
moderation decision; it is not a claim that copyright ownership has been legally verified.

Production activation remains gated on owner/legal review of the final declaration and media terms.
This document is an engineering policy, not legal advice. The product policy for approved own-work
media after account deletion or a later withdrawal request also remains a legal/privacy decision.
The conservative schema retains submitter/reviewer/evidence history with restrictive FKs and lets a
reviewer hide the asset without irreversible deletion.

## Storage, validation, and cleanup

Catalogue media reuses the existing replaceable object-storage and image-processing components but
uses only `catalogue-media/...` keys. Originals remain non-public. Eligible normal views receive
short-lived signed derivative grants; neither raw originals nor bucket keys are API fields.
Recovery 1 stopped minting new public grants for all existing Catalogue media. Recovery 2 resumes
grants only for a registry member whose selected immutable attempt and approved media both match
the pinned SHA-256. A grant issued before a later quarantine cannot be revoked by this application
boundary and may remain usable until its signed expiry (the configured default is 60 seconds and
the enforced range is 15–300 seconds);
ordinary client or intermediary caching may also outlive the API response that contained it.
Generated
thumbnail/gallery/detail WebP derivatives have normalized orientation and no EXIF, GPS, camera, or
source metadata.

The existing 20 MiB, 50-megapixel, 12,000-pixel, full-decode, actual-format, animation, and
HEIC/HEIF feature-gate rules apply. Client checks are convenience only. The server verifies object
size and the worker verifies actual bytes. No remote-URL import endpoint exists.

One submitter may have at most the configured private-media per-item limit of active submissions for
one Catalogue item and at most 50 new Catalogue upload intents in a rolling 24-hour window. Reviewer
and collector lists are paginated. Upload expiry and processing use
the durable job queue. An expiry sweep retries while the processing job remains recoverable; once
unsettled work is irrecoverable it deletes only that row's Catalogue quarantine/original/derivative
keys and marks the row failed. Retries converge on deterministic keys and one database row.
Catalogue cleanup cannot target private keys, and private cleanup cannot target Catalogue keys.
Hiding is non-destructive so moderation and rights history remain available.

## Primary, ordering, and duplicates

PostgreSQL permits at most one primary row per CatalogueItem and requires it to be approved. Primary
selection is reviewer-controlled. Changing primary atomically clears the prior selection. Hiding a
primary promotes the first remaining approved row by `(sort_order, created_at, id)`; if none exists,
the Item has no primary. Unhiding does not silently take primary status.

SHA-256 is computed by the server from accepted original bytes. Exact bytes already retained for
the same Item become a `duplicate` record referencing the earlier row. The new rights declaration
and evidence remain retained, while the duplicate is not independently publishable. This is exact
byte detection, not perceptual similarity or copyright inference. Gallery order is primary first,
then stable reviewed order, and reads are bounded. Existing P3.3 list/suggestion surfaces receive a
single batched primary-thumbnail projection rather than a gallery query per candidate; pending,
private, rejected, withdrawn, duplicate, failed, and hidden media are never fallback images.

## P3.5 merge integration

P3.5 preview/fingerprint/execution now includes Catalogue media and derivatives. A merge rewires all
media to the selected survivor while retaining each immutable original target and rights record.
Pending work stays pending. A survivor primary wins; a duplicate-side approved primary is adopted
only if the survivor has none, and otherwise remains approved non-primary. Exact cross-side checksum
collisions retain both evidence records while marking the duplicate image non-publishable. Media
mutation invalidates a preview. Old IDs resolve to the canonical survivor for upload and gallery
operations, and tombstones never receive an independent new media graph. Merge audit summaries are
bounded counts/actions and contain no object keys or private fields.

## Collector and reviewer experience

The Item page may display a cohort-verified Catalogue primary independently of its private photo
gallery. The 2026-10-20 owner policy closes new shared Catalogue image submissions by ordinary
collectors: the navigation, linked-item CTA and collector upload/finalize APIs are unavailable.
Historic submissions and their evidence remain retained. Collectors may still submit text-only
missing-item, missing-series and correction proposals, while private CollectionItem photo upload
is unchanged.
Outside a verified cohort, normal Catalogue surfaces display the branded placeholder.
Authorized internal preparation may still use the rights-documented media lifecycle; old collector
history remains readable and pending historic work may be withdrawn according to its original
lifecycle.

The capability-gated reviewer workspace remains outside the public projection gate. Its primary
view is now one tile per Catalogue release, including no-image releases, with an exact selected
media/version suitability decision and separate complete-cohort public state. Legacy approve,
hide, QA and attempt evidence remain available in the detailed history; replacement-required is
non-destructive and never reuses old Reject. Backend authorization is authoritative, and only
Owner/Admin may publish a complete ready cohort. See
`CATALOGUE_ILLUSTRATION_REVIEW_WORKSPACE.md`.

## Migration and data boundary

Alembic `20260905_0020` additively creates `catalogue_media` and
`catalogue_media_derivatives`, with explicit restrictive/CASCADE foreign keys, lifecycle and rights
checks, technical-metadata checks, exact-checksum and queue indexes, deterministic derivative
identity, and a partial unique primary index. It seeds no data and backfills no private photo.

The manual development database receives only the schema migration. Existing Catalogue,
SourceLink, CollectionItem, contribution, reviewer, merge, and private-media rows are not changed.
No uploaded image, signed URL, private workbook material, external page, or generated binary is
committed.

## Integration boundaries and deferred work

P3.4 remains the typed factual-contribution workflow; media uses the same narrow reviewer authority
and audit conventions but a dedicated binary lifecycle. Personal portable export continues to omit
the shared Catalogue library. Private Item deletion/unlinking cannot delete Catalogue media, and
Catalogue moderation cannot edit a personal CollectionItem or photo.

Closure verification on 2026-09-02 passed 271 backend tests (with the separately gated Mailpit
test skipped), 161 frontend tests, 70 Playwright tests, strict MyPy, Ruff format/lint, frontend
format/lint/localized production build, and 1,290/1,290 EN/RU message parity. Migration verification
covered `0019 -> 0020`, fresh base, downgrade/re-upgrade, one head, and Alembic autogenerate check.
The manual development database received schema only and remained 990 CatalogueItems, 990
SourceLinks, 161 CollectionItems, 0 contributions, 0 reviewers, 0 merges, and 9 private Media rows;
both new Catalogue-media tables remained empty.

Deferred: perceptual duplicate detection, cross-Item asset deduplication, private-photo promotion,
Variant/Series/manufacturer galleries, public profiles, comments/voting/reputation, notifications,
anonymous/public Catalogue pages, Catalogue browse/search/detail, broad media reorder tooling,
irreversible account-deletion policy, P3.7 provenance completion, P3.8 closure, and Phase 4.

## P3.6B additive integration

P3.6 remains closed and authoritative. The later P3.6B production factory additively distinguishes
ordinary photographs from exact/base/family prototype illustrations, retains source/generation/QA
provenance in a narrow work graph, and sends selected candidates through this same storage,
processing, moderation, and projection lifecycle. It does not weaken collector publication rights,
primary constraints, private-media separation, or merge history. See
`PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`.
