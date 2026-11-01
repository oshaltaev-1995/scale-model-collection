# Catalogue owner workspace

> **R1C governance update — 2026-10-27.** The deployed status, release SHA, schema, and production
> counts below describe the historical 2026-10-21 checkpoint. The Owner-only approval/publication
> wording in this document is the ADR-R1-001 contract implemented on the unmerged, undeployed R1C
> work branch; it is not a claim that R1C is live in production.
>
> **R2B.2A contract update — 2026-10-27.** The unmerged, undeployed Renovation branch adds
> independent per-item media checkpoints and makes Catalogue Reviewer read-only for global media.
> Historical complete-cohort snapshots remain compatible. The compact create/upload/publish UI is
> deferred to R2B.2B; none of this wording claims production availability.
>
> **R2D.1 contract update — 2026-10-28.** The unmerged, undeployed Renovation branch binds
> duplicate-merge preview to the current selection/suitability/publication/Quick/batch state and
> provides a readable Reviewer/Owner comparison. Publication history never transfers between
> Catalogue UUIDs. This is not a claim that R2D.1 is live in production.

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
- `/ru/catalogue/media-review` — the existing item-centric Owner workspace and
  read-only Reviewer preview; R2B.2A adds per-item publication APIs but not the
  final R2B.2B guided UI;
- `/ru/catalogue/logos` and `/en/catalogue/logos` — append-only logo source,
  rights and activation management;
- `/ru/catalogue/duplicates` and `/en/catalogue/duplicates` — readable Reviewer/Owner duplicate
  comparison; Owner alone may execute the exact reviewed plan;
- `/api/v1/catalogue/exports/materials` — bounded Owner-only ZIP export for a
  series, manufacturer, or persistent presentation group.

Backend authorization is authoritative. Owner/Admin alone can author records,
upload shared Catalogue candidates, approve/reject/hide/restore/select media,
record suitability, publish/revoke item or legacy cohort checkpoints, use
factory operations and download source-material archives. A Catalogue Reviewer
can inspect evidence, queues, readiness and history but cannot mutate global
media or canonical records.
Community Moderator alone gains no Catalogue permission. Personal
`CollectionItem` photographs continue to use their separate private-media
workflow.

## Requirement checkpoint

| Requirement                                                           | State in Wave A                                  | Notes                                                                                                                                                                                                                                           |
| --------------------------------------------------------------------- | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Owner creates manufacturers, series and models                        | `COMPLETE`                                       | New records always begin as drafts.                                                                                                                                                                                                             |
| RU/EN descriptions, series lifecycle/completeness, evidence and dates | `COMPLETE`                                       | Dates support unknown, year and exact-day precision; no import timestamp is presented as a release date.                                                                                                                                        |
| Stable identity and aliases                                           | `COMPLETE`                                       | Canonical source name and UUID stay immutable; display names and additive aliases are editable.                                                                                                                                                 |
| Optimistic concurrency and audit                                      | `COMPLETE`                                       | Every mutation requires `expected_lock_version`; conflicts return 409 and all actions emit an audit event.                                                                                                                                      |
| Draft/published/archived content                                      | `COMPLETE`                                       | Publication is an explicit Owner action and creates a new immutable membership revision.                                                                                                                                                        |
| Continuing-series safety                                              | `COMPLETE`                                       | New drafts are excluded from the active revision and do not invalidate the already published media cohort.                                                                                                                                      |
| Persistent Saratov historical presentation                            | `COMPLETE`                                       | The exact 52 UUIDs and their order are migrated into a presentation group without rewriting manufacturers or provenance.                                                                                                                        |
| Manual Catalogue image upload                                         | `COMPLETE`                                       | Owner-only PNG/JPEG/WebP uses quarantine, validation, derivatives, rights evidence and idempotent request IDs. Draft items are resolved through the owner authoring endpoint rather than the published read surface.                            |
| Review and independent publication                                    | `COMPLETE in R2B.2A backend; guided UI deferred` | Owner technical approval, selection, suitability and publication are separate. One ready item can receive an exact append-only checkpoint without waiting for its cohort. Historical cohort snapshots remain compatible; Reviewer is read-only. |
| Source/derivative export                                              | `COMPLETE`                                       | Real original and selected derivative bytes plus a manifest and integrity hashes; scopes over 500 records are divided into bounded numbered parts with total/part metadata.                                                                     |
| Manufacturer/series logo workflow                                     | `COMPLETE mechanism / per-file fallback`         | Owner upload, validation, immutable history, disable, public projection and attribution are implemented. None of the 13 current external candidates has sufficient file-specific evidence for activation; see `CATALOGUE_LOGO_SOURCES.md`.      |
| Account-backed onboarding                                             | `COMPLETE`                                       | Home never forces navigation; completed/skipped state follows the account across browsers with local fallback.                                                                                                                                  |
| Wishlist, progress and daily Home aggregates                          | `COMPLETE`                                       | Wave B is deployed; this candidate closes cross-surface Add actions, payload fields and formerly bounded selectors.                                                                                                                             |
| Better Stack heartbeat delivery from Selectel                         | `CONFLICT` outside application                   | App health is normal; Selectel reaches TCP/443 but the external TLS exchange times out. See `BETTER_STACK_HEARTBEAT_SELECTEL_2026-10-21.md`.                                                                                                    |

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
   technical approval, explicitly selects which approved candidate represents
   the item and records the separate item-suitability decision. A Catalogue
   Reviewer may inspect the same evidence and readiness but cannot mutate it.
   Selection appends a new row and retires the prior active administrative
   selection and suitability decision.
6. Technical approval or upload alone does not replace the currently published
   image. The exact selected bytes then receive a separate item-suitability
   decision. A decision request carries both the selection fingerprint and the
   item's current lock version, so a stale card cannot approve changed
   prototype/colour facts.
7. Owner publishes one ready item using the exact readiness token just inspected.
   The server locks/rechecks the item and appends a checkpoint containing the
   exact media, checksum, selection, decision, rights/review, derivatives and
   image-significant facts. Stale state conflicts without a partial event. A
   different replacement candidate can be staged while the still-valid frozen
   public candidate remains visible; the new bytes cut over only after their own
   approval, suitability and explicit checkpoint.

For an image personally prepared and checked by Owner, the same editor also offers
**Save and publish** beside **Save as candidate**. The candidate option follows the
separate workflow above and makes no automatic editorial decision. Quick Publish
stores one exact durable Owner intent before upload; after ordinary processing, a
narrow worker records the same technical approval, selection, Owner suitability
and per-item checkpoint as separate auditable facts. A draft requires a separate
visible opt-in bound to its current lock version before the record itself may be
published. Changed item/rights/selection/publication state stops the intent, and a
replacement does not displace the old eligible public image until its own
checkpoint and public derivative verification succeed. Closing the tab does not
stop accepted work; reloading restores its sanitized durable status.

Manual upload never depends on the illustration factory. Manual and future
factory candidates converge in the same `CatalogueMedia`, processing, rights,
selection, suitability and publication history. The R2B.2B workspace combines
**Save draft**, **Add/replace image**, and **Review and publish** in one guided
Owner flow while truthfully displaying asynchronous processing and separate
record/image results. R2B.2C adds the bounded one-action Quick Publish alternative
without changing the five underlying states or invoking the factory.

The generated visual standard remains 1536×1024, 3:2, `#F3EAD8`, full vehicle,
consistent perspective and natural proportions. A 4:3 UI frame uses
`object-fit: contain`; it does not crop or stretch the canonical canvas.

## Duplicate merge workflow

1. Search active Catalogue records by readable name/manufacturer/series/article/issue and choose
   the record to keep and the record to merge. UUID entry remains an advanced option.
2. Preview compares both records and images and reports real relationship counts, current public
   image outcomes, retained history, re-review needs and blockers.
3. The preview SHA-256 binds media/derivatives, explicit selection, suitability, per-item and cohort
   publication, Quick Publish and selective batch state as well as the older canonical graph.
4. Active Quick Publish or unfinished active batch membership blocks execution. Owner resolves that
   workflow and obtains a new preview; no changed plan is accepted automatically.
5. Owner supplies a reason and confirms. The server locks both CatalogueItems in UUID order,
   rebuilds the plan, requires the exact hash and commits all rewiring/tombstone/audit changes
   atomically. Reviewer remains read-only.
6. Moved media retains its original target, rights and provenance. Selection, suitability,
   publication/revocation, cohort, Quick Publish and batch event IDs stay on their original UUIDs.
   The duplicate's image is not published for the survivor; a moved candidate requires a new
   selection, suitability and checkpoint. An unchanged valid survivor image remains eligible.

Personal CollectionItem links and Wishlist history are reconciled transactionally without loading
private fields into the plan or response. Protected preview thumbnails are short-lived derivative
grants and expose no original/storage key. See ADR-R2-005.

## Storage and browser delivery

- Originals and derivatives live in the existing private object-storage
  boundary under Catalogue-specific keys, never in Git.
- Originals are retained and are not public application URLs.
- Authorized Owner/Reviewer inspection receives short-lived signed grants for
  the exact object; the grant does not confer mutation authority.
- Public Catalogue cards use eligible thumbnail/gallery/detail WebP derivatives
  from an explicit immutable checkpoint. A latest per-item event has priority;
  untouched legacy items may still use a valid cohort snapshot. Item/parent
  eligibility, exact selection/suitability, checksum, rights/review and
  derivatives are revalidated per requested item; ineligible items receive the
  OMA placeholder.
- Personal photo keys and Catalogue keys are disjoint, and their cleanup jobs
  cannot cross that boundary.
- Previously issued signed grants can remain usable until their short expiry;
  the application cannot revoke bytes already delivered to a client cache.

Existing factory artefacts remain optional inputs for an individual Owner action, while R7 itself
is included in the next accumulated release. R7 is not restarted automatically and does not make
mass generation or a provider key a dependency of this workspace. It may prepare/register a
rights-qualified candidate and append a Reviewer recommendation through narrow, provenance-recorded
operations, but only Owner may approve, select, mark suitable or publish. Manual upload remains a
complete equal fallback and needs no provider or factory rerun.

R7B changes no Owner/Reviewer screen or manual CatalogueMedia action. It adds only the durable
state/evidence/authority foundation behind future bounded integration. Reviewer remains read-only
for product-effect media operations, Owner retains every moderation/selection/suitability/
publication action, and manual upload remains independent of the R7 state graph.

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

The supported targets are exactly manufacturer, series and the existing
`PUBLIC_MANUFACTURER_GROUPS` keys. Protected target search (20 default, 50
maximum) and per-target history (10 default, 25 maximum) use opaque,
filter-bound cursors; no browser preload of all records/history is required.
Logo administration reads, evidence, status and writes are Owner-only.

Migration `20261028_0065_catalogue_logo_operations` records an exact durable
activate or disable command. Owner-scoped idempotency binds the target, logo,
checksum, rights request and explicitly observed active logo; `null` means an
observed empty target. A PostgreSQL target advisory lock serializes first
activation, replacement and disable, with the partial unique active-logo index
retained as a second invariant. Authoritative success does not depend on
creating a preview grant. Quarantine remains owned by its historical logo row;
reconciliation may touch only deterministic original/display keys owned by the
specific failed operation and never active/historical, vehicle or private media.

## Rollback and preservation

Migrations `20261021_0057`, `20261021_0058`, repository-only
`20261027_0062_catalogue_item_media_publication` and
`20261028_0063_catalogue_media_quick_publish`, plus
`20261028_0064_catalogue_media_batch_publication` and
`20261028_0065_catalogue_logo_operations`, are additive. They expand cohort
scope, add isolated logo history, append-only per-item publication events and durable exact Owner
intents/step/batch evidence; they do not
rewrite Catalogue UUIDs, aliases, source links, media bytes, factory attempts,
selection/decision history or cohort publications. Reconciliation is
conflict-preserving: it adds a missing historical decision but never overwrites
an existing later human decision and never publishes a cohort as a side effect.
Production rollout still requires the normal independent backup, schema
preflight, immutable image digests and P7.18 rollback evidence.
