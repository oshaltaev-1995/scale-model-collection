# Catalogue owner workspace

> **R1C governance update — 2026-10-27.** The deployed status, release SHA, schema, and production
> counts below describe the historical 2026-10-21 checkpoint. The Owner-only approval/publication
> wording in this document is the ADR-R1-001 contract implemented on the unmerged, undeployed R1C
> work branch; it is not a claim that R1C is live in production.

Status: **DEPLOYED**, 2026-10-21. Application release
`49a768351c862372c0e69c24b9ba96b135f207d6` and schema `20261021_0058`
are live. Protected release evidence is recorded in
`CATALOGUE_COMPLETION_CHECKPOINT.md`.

## Scope and entry points

The owner workspace makes normal Catalogue maintenance an application workflow
rather than a database/import/deployment operation:

- `/ru/catalogue/manage` and `/en/catalogue/manage` — manufacturers/publishers,
  series and Catalogue records;
- `/ru/catalogue/media?catalogueItemId=<uuid>` — owner-only manual image upload
  for one stable Catalogue item;
- `/ru/catalogue/media-review` — the existing item-centric Owner/Reviewer
  workspace and complete-cohort publication;
- `/ru/catalogue/logos` and `/en/catalogue/logos` — append-only logo source,
  rights and activation management;
- `/api/v1/catalogue/exports/materials` — bounded Owner-only ZIP export for a
  series, manufacturer, or persistent presentation group.

Backend authorization is authoritative. Owner/Admin alone can author records,
upload shared Catalogue candidates, approve/hide/restore/select primary media,
select publication lifecycle actions and download source-material archives. A
Catalogue Reviewer can inspect evidence, reject unsuitable work, use the bounded
non-publishing review action and review exact item/media suitability, but cannot
author records or publish media or a cohort.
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
| Manual Catalogue image upload | `COMPLETE` | Owner-only PNG/JPEG/WebP uses quarantine, validation, derivatives, rights evidence and idempotent request IDs. Draft items are resolved through the owner authoring endpoint rather than the published read surface. |
| Review and cohort publication | `COMPLETE` | Owner technical approval, Owner candidate selection, delegated item suitability and Owner cohort publication are separate. Exact selection fingerprints, item lock versions and immutable publication membership fail closed for stale bytes or image-significant facts. Manufacturer scope covers catalogues without `series_id`. |
| Source/derivative export | `COMPLETE` | Real original and selected derivative bytes plus a manifest and integrity hashes; scopes over 500 records are divided into bounded numbered parts with total/part metadata. |
| Manufacturer/series logo workflow | `COMPLETE mechanism / per-file fallback` | Owner upload, validation, immutable history, disable, public projection and attribution are implemented. None of the 13 current external candidates has sufficient file-specific evidence for activation; see `CATALOGUE_LOGO_SOURCES.md`. |
| Account-backed onboarding | `COMPLETE` | Home never forces navigation; completed/skipped state follows the account across browsers with local fallback. |
| Wishlist, progress and daily Home aggregates | `COMPLETE` | Wave B is deployed; this candidate closes cross-surface Add actions, payload fields and formerly bounded selectors. |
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
5. The candidate appears in the existing review workspace. Owner/Admin grants
   technical approval and explicitly selects which approved candidate represents
   the item. A Catalogue Reviewer may inspect or reject unsuitable evidence and
   record the separate item-suitability decision. Selection appends a new row and
   retires the prior active selection and suitability decision.
6. Technical approval or upload alone does not replace the currently published
   image. The exact selected bytes then receive a separate item-suitability
   decision. A decision request carries both the selection fingerprint and the
   item's current lock version, so a stale card cannot approve changed
   prototype/colour facts.
7. Owner publishes only a fully reviewed cohort. The
   publication snapshots exact item, media, checksum, selection and decision
   rows. The Owner submits the exact readiness fingerprint just inspected; the
   server locks/rechecks the scope and members and rejects stale state without a
   partial snapshot. Series require published Series and Manufacturer parents;
   manufacturer scope covers every published non-merged item including series
   members; presentation groups retain only members with a current public parent
   scope. No fake series is created.

The generated visual standard remains 1536×1024, 3:2, `#F3EAD8`, full vehicle,
consistent perspective and natural proportions. A 4:3 UI frame uses
`object-fit: contain`; it does not crop or stretch the canonical canvas.

## Storage and browser delivery

- Originals and derivatives live in the existing private object-storage
  boundary under Catalogue-specific keys, never in Git.
- Originals are retained and are not public application URLs.
- Reviewers receive short-lived signed grants for the exact authorized object.
- Public Catalogue cards use eligible thumbnail/gallery/detail WebP derivatives
  from an explicit immutable publication snapshot. Current scope membership,
  active selection/suitability and checksum are revalidated per requested item;
  ineligible items receive the OMA placeholder. A cohort may be
  `update_required` while unchanged members of its previous snapshot remain
  visible; new, changed or removed members fail closed.
- Personal photo keys and Catalogue keys are disjoint, and their cleanup jobs
  cannot cross that boundary.
- Previously issued signed grants can remain usable until their short expiry;
  the application cannot revoke bytes already delivered to a client cache.

Factory artefacts remain external preparation inputs. The factory is not
restarted automatically, no mass generation is performed, and owner upload
does not require a provider API key.

## Material export

The Owner can export a series or manufacturer from the management screen. The
API also accepts a stable persistent presentation-group key. The plan endpoint
reports the total and number of parts. Each archive is bounded to 500 Catalogue
items, so the 505-record «Наш автопром» scope downloads as two deterministic
parts and contains:

- `manifest.json` with Catalogue item UUID, article/issue, publisher/series,
  exact selected media and decision IDs, checksum, versioned rights evidence,
  attribution fields and illustration provenance when present;
- the verified original bytes;
- one requested derivative (`thumbnail`, `gallery`, or `detail`);
- SHA-256 and byte length for every file.

Each part records the complete scope count, part number/count, stable slice
range and the item UUIDs it contains. The union therefore proves that no record
was omitted. The server downloads each object and verifies stored size/checksum
before writing it to the ZIP. Temporary files are removed after delivery or on
error. Storage keys, credentials and expiring signed URLs are excluded.

## Logo boundary

Logos have their own model, object prefix and owner route. They never become
vehicle illustrations or confer media/cohort approval. Activation is
append-only and stores the exact checksum, source, author/rightsholder, rights
basis, allowed display context, legal note and public attribution. The server
requires identified author plus visible attribution for a documented statutory
exception, and identified rightsholder for licence/permission bases. Current
external files remain per-entity text fallbacks for the reasons recorded in
`CATALOGUE_LOGO_SOURCES.md`; missing logos never block publication.

## Rollback and preservation

Migrations `20261021_0057` and `20261021_0058` are additive. They expand cohort
scope to real manufacturers and add the isolated logo history; they do not
rewrite Catalogue UUIDs, aliases, source links, media bytes, factory attempts,
selection/decision history or active publications. Reconciliation is now
conflict-preserving: it adds a missing historical decision but never overwrites
an existing later human decision and never publishes a cohort as a side effect.
Production rollout still requires the normal independent backup, schema
preflight, immutable image digests and P7.18 rollback evidence.
