# Catalogue owner workspace

Status: Wave A release candidate, 2026-10-21. This document describes schema
`20261021_0055`; the production checkpoint is appended only after the protected
release procedure has completed.

## Scope and entry points

The owner workspace makes normal Catalogue maintenance an application workflow
rather than a database/import/deployment operation:

- `/ru/catalogue/manage` and `/en/catalogue/manage` — manufacturers/publishers,
  series and Catalogue records;
- `/ru/catalogue/media?catalogueItemId=<uuid>` — owner-only manual image upload
  for one stable Catalogue item;
- `/ru/catalogue/media-review` — the existing item-centric Owner/Reviewer
  workspace and complete-cohort publication;
- `/api/v1/catalogue/exports/materials` — bounded Owner-only ZIP export for a
  series, manufacturer, or persistent presentation group.

Backend authorization is authoritative. Owner/Admin alone can author records,
upload shared Catalogue candidates, select publication lifecycle actions and
download source-material archives. A Catalogue Reviewer can review exact
item/media relationships but cannot author records or publish a cohort.
Community Moderator alone gains no Catalogue permission. Personal
`CollectionItem` photographs continue to use their separate private-media
workflow.

## Requirement checkpoint

| Requirement | State in Wave A | Notes |
|---|---|---|
| Owner creates manufacturers, series and models | `COMPLETE` | New records always begin as drafts. |
| RU/EN descriptions, series lifecycle/completeness, evidence and dates | `COMPLETE` | Dates support unknown, year and exact-day precision; no import timestamp is presented as a release date. |
| Stable identity and aliases | `COMPLETE` | Canonical source name and UUID stay immutable; display names and additive aliases are editable. |
| Optimistic concurrency and audit | `COMPLETE` | Every mutation requires `expected_lock_version`; conflicts return 409 and all actions emit an audit event. |
| Draft/published/archived content | `COMPLETE` | Publication is an explicit Owner action and creates a new immutable membership revision. |
| Continuing-series safety | `COMPLETE` | New drafts are excluded from the active revision and do not invalidate the already published media cohort. |
| Persistent Saratov historical presentation | `COMPLETE` | The exact 52 UUIDs and their order are migrated into a presentation group without rewriting manufacturers or provenance. |
| Manual Catalogue image upload | `COMPLETE` | Owner-only PNG/JPEG/WebP uses quarantine, validation, derivatives, rights evidence and idempotent request IDs. |
| Review and cohort publication | `COMPLETE` | Exact selection fingerprints and immutable publication membership are retained; image-significant factual edits fail closed. |
| Source/derivative export | `COMPLETE` | Real original and selected derivative bytes plus a manifest and integrity hashes; no object keys or signed URLs. |
| Manufacturer/series logo publication | `PARTIAL` | UI has intentional text fallback. No candidate in the current external folder has a recorded reusable rights grant, and no unsafe third-party binary is published. A dedicated rights-cleared logo upload contract remains a later bounded package. |
| Account-backed onboarding | `COMPLETE` | Home never forces navigation; completed/skipped state follows the account across browsers with local fallback. |
| Wishlist, progress and daily Home aggregates | `MISSING` in Wave A | Deliberately owned by Wave B of the same approved package. |
| Better Stack heartbeat delivery from Selectel | `CONFLICT` outside application | App health is normal; Selectel reaches TCP/443 but the external TLS exchange times out. See `BETTER_STACK_HEARTBEAT_SELECTEL_2026-10-21.md`. |

## Authoring workflow

1. Open Catalogue management as Owner/Admin.
2. Create or select a manufacturer/publisher. A new canonical name creates a
   stable source identity; subsequent editorial naming belongs in EN/RU display
   fields.
3. Optionally create a series. Record release state separately from Catalogue
   completeness. Use an expected count only when an evidence source supports it.
4. Create a Catalogue item. Series is optional. Article and issue are scoped
   facts, not global identifiers. Select the scale-model manufacturer/publisher,
   real prototype marque, scale and optional series independently.
5. Save as draft. **Save and add next** retains manufacturer, series and scale
   for a continuing run without publishing the prior form values accidentally.
6. Add aliases explicitly; existing aliases are append-only through this UI.
7. Publish the item only when the facts are ready. Publication creates a fresh
   scope membership revision. Archiving is non-destructive and is blocked for a
   parent that still has published children.

Draft items are visible in the owner workspace but absent from ordinary
Catalogue search, filters, navigation, progress denominators and cohort
readiness. Editing a published title or description does not turn it into a new
publication date. Changing prototype or colour/execution retires the active
image-suitability decision and withholds that item's public Catalogue image
until it is reviewed and explicitly republished.

## Media workflow

1. Open the selected item from Catalogue management and choose **Review or
   upload images**.
2. Choose PNG, JPEG or WebP. Declare photograph versus generated prototype
   illustration; a generated illustration also requires its review granularity
   and a durable evidence note.
3. The browser obtains a short-lived direct upload grant. The object first lands
   below `catalogue-media/quarantine/<owner>/<media>/upload`.
4. Finalization is CSRF/origin protected and repeat-safe. The durable worker
   decodes the real bytes, enforces the existing size/pixel/format limits,
   strips metadata, preserves a private original and produces WebP derivatives.
5. The candidate appears in the existing review workspace. Technical media
   approval and exact release suitability remain separate decisions.
6. Selecting or uploading a newer candidate does not replace the currently
   published image. Owner publishes only a fully reviewed cohort. The
   publication snapshots exact item, media, checksum, selection and decision
   rows.

The generated visual standard remains 1536×1024, 3:2, `#F3EAD8`, full vehicle,
consistent perspective and natural proportions. A 4:3 UI frame uses
`object-fit: contain`; it does not crop or stretch the canonical canvas.

## Storage and browser delivery

- Originals and derivatives live in the existing private object-storage
  boundary under Catalogue-specific keys, never in Git.
- Originals are retained and are not public application URLs.
- Reviewers receive short-lived signed grants for the exact authorized object.
- Public Catalogue cards use eligible thumbnail/gallery/detail WebP derivatives
  from an explicit immutable publication snapshot. Ineligible items receive the
  OMA placeholder.
- Personal photo keys and Catalogue keys are disjoint, and their cleanup jobs
  cannot cross that boundary.
- Previously issued signed grants can remain usable until their short expiry;
  the application cannot revoke bytes already delivered to a client cache.

Factory artefacts remain external preparation inputs. The factory is not
restarted automatically, no mass generation is performed, and owner upload
does not require a provider API key.

## Material export

The Owner can export a series or manufacturer from the management screen. The
API also accepts a stable persistent presentation-group key. Each archive is
bounded to 500 Catalogue items and contains:

- `manifest.json` with Catalogue item UUID, article/issue, publisher/series,
  exact selected media and decision IDs, checksum, versioned rights evidence,
  attribution fields and illustration provenance when present;
- the verified original bytes;
- one requested derivative (`thumbnail`, `gallery`, or `detail`);
- SHA-256 and byte length for every file.

The server downloads each object and verifies stored size/checksum before
writing it to the ZIP. Temporary files are removed after delivery or on error.
Storage keys, credentials and expiring signed URLs are excluded.

## Logo boundary

The inventory in `CATALOGUE_LOGO_SOURCES.md` is a provenance checkpoint, not an
asset bundle. No current candidate is `SAFE`; official identity pages do not by
themselves grant republication rights. Catalogue navigation therefore uses the
localized entity name and the OMA card treatment. A future logo package must
store a grant/license against the exact checksum and use an isolated validated
image pipeline. Missing logos never block entity creation or publication.

## Rollback and preservation

Migration `20261021_0055` is additive. It preserves all existing Catalogue UUIDs,
aliases, source links, media originals/derivatives, factory attempts, 64 active
suitability decisions and the 52-item Saratov public cohort. Its backfill fails
instead of accepting a partial Saratov registry or incomplete active media
publication. Production rollout still requires the normal independent backup,
schema preflight, immutable image digests and P7.18 rollback evidence.
