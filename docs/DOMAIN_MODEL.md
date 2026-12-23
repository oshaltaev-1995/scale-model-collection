# Scale Model Collection — Domain Model

## 1. Authority and Core Rule

This document is authoritative for MVP domain names, relationships, invariants, and operations. One `CollectionItem` represents one physical collectible during one ownership episode. Similar items are distinct unless the user explicitly says otherwise. A personal item never depends on the future catalogue.

## 2. Aggregate Overview

```text
User
├── PublicProfile? -> PublicProfileFollow[] (incoming target)
├── PublicProfileFollow[] (outgoing private social preference)
├── SocialActivityLike[] (private reactions on eligible Feed Activities)
├── Tag[]
├── Collection[] (exactly one default)
│   └── CollectionItem[]
│       ├── Acquisition?          authoritative history source
│       ├── PackagingRecord[]     authoritative history source
│       ├── Valuation[]           authoritative history source
│       ├── Disposition[]         one active maximum
│       ├── CustomEvent[]         authoritative history source
│       ├── Media[]
│       ├── CollectionItemTag[]
│       └── ItemCharacteristicValue[]
│   ├── CollectionCategory[]
│   └── CharacteristicDefinition[]
├── WishlistItem[]
├── ImportJob[]
├── ExportJob[]
├── CatalogueContribution[]
└── Session[]

Global Catalogue (shared; no owner_id)
├── CatalogueManufacturer[]
├── CatalogueBrand[]
├── CatalogueSeries[]
├── CatalogueScale[]
├── CatalogueItem[]
│   ├── CatalogueAlias[]
│   ├── CatalogueVariant[]
│   ├── CatalogueArticleAssignment[] -> CatalogueArticleCode
│   ├── CataloguePriceEvidence[]
│   ├── CatalogueProductionAssignment[] -> CatalogueManufacturer
│   ├── CatalogueItemSourceLink[]
│   ├── CatalogueFactAssertion[]
│   └── CatalogueMerge[] (survivor or retained duplicate tombstone)
└── CatalogueSource[]
    └── CatalogueIngestionBatch[]
        └── CatalogueSourceRecord[]

Timeline = Acquisition + PackagingRecord + Valuation[] + Disposition + CustomEvent[]
```

All private aggregates are owner-scoped. Identifiers do not confer authorisation.

## 3. Shared Value Objects

### HistoricalDate

Use the same representation wherever collector-relevant dates may be imprecise:

```text
start         date/time boundary, nullable when unknown
end           date/time boundary, nullable unless range/approximation needs it
precision     exact_day | month | year | range | approximate | unknown
display_text  original or collector-friendly rendering
```

Rules:

- `exact_day` requires a single day.
- `month` and `year` use sortable boundaries without claiming narrower precision.
- `range` requires coherent ordered boundaries.
- `approximate` stores the best supported boundaries and qualifying display text.
- `unknown` may have no boundary.
- import preserves source display text and must not manufacture precision.

PostgreSQL enforces the same structural shapes as the API. Optional historical dates are either a
wholly absent four-field tuple or one complete valid shape; direct SQL cannot leave orphaned bounds,
precision, or display text. P2.3a added this protection without rewriting existing values.

Applicable concepts include production, acquisition, separately acquired packaging, disposition, valuation date when imprecise input is allowed, and custom events.

### Money

```text
amount    decimal
currency  ISO 4217 code where applicable
```

Money never uses binary floating point. Records without currency do not contribute to monetary totals until resolved. Different currencies are grouped separately; MVP has no automatic FX conversion.

## 4. User

```text
User
  id
  email
  account_name           private, optional; unrelated to PublicProfile
  password_hash
  preferred_locale       ru | en
  preferred_currency
  default_collection_id
  status                 pending_verification | active | disabled
  email_verified_at
  is_catalogue_reviewer
  is_community_moderator
  is_owner_admin
  closed_alpha_participant
  created_at
  updated_at
  deleted_at
```

Rules:

- canonical email uniqueness is enforced;
- onboarding creates one default collection;
- account disable and session revocation are auditable admin operations;
- self-service account deletion disables the account with a 30-day recovery period; final
  permanent erasure remains a separately reviewed, journaled operator operation.

`is_owner_admin` and `closed_alpha_participant` are independent default-false application
capabilities. Owner/Admin implies the existing Catalogue-review and Community-moderation
authorization checks, but grants no host, database, deployment or infrastructure privilege. An
active, non-deleted User must also be an explicit participant (or Owner/Admin) to use protected
Closed Alpha social operations. Existing accounts are never promoted from email, handle or
registration order.

`ClosedAlphaInvitation` is a single-use enrollment record containing only a domain-separated HMAC
of a normalized email, optional accepted User reference, acceptance/revocation timestamps and
ordinary creation/update timestamps. It stores neither the email nor an invitation secret.
Invite-only registration requires and transactionally consumes one active invitation. With
open admission, verification and ordinary participation still apply and a matching active
invitation is consumed when participation enforcement is enabled. Registration responses stay
generic. The default Collection is private and public-profile publication requires distinct
consent. Terms acceptance and privacy-policy acknowledgement use separate versioned records.

### Private account identity and recovery (local account-settings package)

`account_name` is optional private account data, not a public display name or publication
consent. A verified email change preserves User/Collection/Catalogue linkage UUIDs: the current
email remains authoritative until a single-use proof from the new inbox is accepted. A pending
request does not disclose whether the requested address is already occupied. Private Account
Data Export format `1.4` includes the owner's name, email and locale in `account_profile`.

Password changes retain the requesting session and revoke other sessions; verified email changes
and deletion requests revoke all sessions. Credential changes invalidate outstanding account
tokens. A self-service deletion request preserves collections, private items, favourites and
legal history while the account is unavailable. Recovery is limited to the exact pending request
generation before its deadline; it never restores old sessions or grants public-profile consent.
An operator status override invalidates self-service recovery. There is no automatic final-purge
scheduler in this package. See [the API contract](development/ACCOUNT_SETTINGS.md).

## 4.1 PublicProfile (Platform P4.1)

```text
PublicProfile
  id
  owner_user_id           unique -> User
  handle                  permanent public route label
  normalized_handle       globally unique case-insensitive identity
  display_name            Unicode, user-entered
  bio                     optional bounded plain text
  location                optional coarse user-entered text
  interests_json          ordered bounded list
  links_json              ordered bounded {label, safe URL} list
  directory_discoverable  explicit owner preference, default false
  incoming_message_policy people_i_follow | any_active_profile | nobody
  status                  active | inactive
  created_at
  updated_at
```

`User 1 -> 0..1 PublicProfile`. Absence is the default and means no public profile. No field is
derived automatically from account email, locale, roles, Collections or private Media. An active
profile resolves by exact normalized handle through a dedicated allowlisted public DTO; inactive
profiles and disabled/deleted owners do not resolve. Handles are immutable and remain reserved
through reversible deactivation. `created_at` means profile-created/public-community date, not
private account registration date. Generic Collection/Item/Wishlist visibility remains P4.2/P4.3
scope, and avatar awaits a dedicated public-profile media aggregate.

`directory_discoverable` is independent from profile activation and publication consent. It only
permits the active, currently consented identity to participate in the authenticated Collector
Directory. Account/profile/consent suppression or a symmetric viewer/target block still removes a
result. Opt-out does not hide an otherwise eligible exact profile route, delete Follow/message rows
or grant/revoke any Collection, Item, Exchange or contact permission.

`incoming_message_policy` is a separate owner-only preference for creating a new ordinary
conversation. It defaults to `people_i_follow`, meaning the recipient effectively follows the
sender; the inverse direction is not sufficient. It does not change an existing conversation,
Directory membership or exact Exchange invitation policy.

### PublicProfileFollow (Platform P5.1)

```text
PublicProfileFollow
  id
  follower_user_id             -> User
  followed_public_profile_id   -> PublicProfile
  created_at
```

The edge is one-way and unique per follower/target. The authenticated follower need not own a
PublicProfile; the target is an active public identity rather than a raw User. Self-follow is
invalid. Deactivation preserves stored intent but suppresses effective use, while permanent User or
PublicProfile deletion cascades the edge. Follow state does not grant visibility, create a
ShareLink, activate a profile, or publish either party. The graph and target-side identities/counts
remain non-public. The target profile owner may privately page retained incoming rows and see their
exact private total. A currently eligible follower profile contributes only safe handle/display
name and route; no eligible identity, including either block direction, produces a neutral
`Private follower` row. Exact owner removal deletes only that relationship and is neither Block nor
a notification.

### SocialActivityLike (Platform P5.4)

```text
SocialActivityLike
  id
  user_id              -> User
  social_activity_id   -> SocialActivity
  created_at
```

One unique row means one Like. The User need not have a PublicProfile, but mutation requires that
the target Activity is currently available through that User's effective followed-profile Feed.
The edge is private: Feed publishes only aggregate count and current-viewer state. User or Activity
deletion cascades the row; Follow/profile/subject suppression does not rewrite it or grant access.

## 5. Collection

```text
Collection
  id
  owner_user_id
  name
  slug
  is_default
  description
  archived_at
  created_at
  updated_at
```

Rules:

- a user may have multiple collections;
- each active user has exactly one default collection;
- `slug` is generated once, Unicode-normalized and case-normalized, unique per owner, and stable
  across collection renames; it is not user-editable in the current private API;
- onboarding persists the default as `My Collection` for EN or `Моя коллекция` for RU, based on the selected registration locale;
- setting another collection as default is atomic;
- a non-default collection may be archived without changing or hiding its items/history from its
  owner; restore clears `archived_at`;
- the default collection cannot be archived, and an archived collection cannot become default;
- archived collections cannot receive new items, imports, Wishlist conversions, or future inbound
  moves, but owner reads, exports, and historical corrections remain available;
- only an empty, non-default collection may be permanently deleted; any current, duplicate, former,
  archived, or recoverable soft-deleted item blocks deletion, and no item cascade is allowed;
- import/export operation history also blocks permanent deletion and is never cascade-deleted with a
  collection; Wishlist target preferences are cleared on deletion;
- Quick Add, import, and wishlist conversion use the active default unless another active target is explicit.

The exactly-one invariant uses authoritative `User.default_collection_id`, a deferrable composite
foreign key to a collection owned by that same user, plus a partial unique index on
`Collection.owner_user_id WHERE is_default`. Registration supplies both IDs atomically. Default
switching locks the owner row and updates the pointer and compatibility flag in one transaction; it
never relies on UI fallback behaviour.

## 6. CollectionItem

```text
CollectionItem
  id
  owner_user_id
  collection_id
  catalogue_item_id       nullable global reference
  name
  lifecycle_status       owned | sold | exchanged | gifted | lost | disposed
  holding_role           collection | duplicate
  vehicle_type
  prototype_brand
  prototype_model
  model_manufacturer
  model_number
  article_number
  series
  scale
  colour
  colour_hex
  condition_code
  category_id
  description
  private_notes
  production_start
  production_end
  production_precision
  production_display_text
  archived_at
  deleted_at
  purge_after
  created_at
  updated_at
```

Creation requires only:

- target collection;
- item name.

Defaults:

- `lifecycle_status = owned`;
- `holding_role = collection`.

Prototype identity, model manufacturer/number, series, arbitrary scale text, vehicle type, colour,
article number, production date, condition, and category are optional. `colour` remains arbitrary
collector text. The independent nullable `colour_hex` is only a visual rendering preference,
canonicalized as uppercase `#RRGGBB`; it does not replace, parse, or classify `colour`. When no
explicit shade exists, clients may use the conservative known-name map and then the neutral
fallback. `description` and `private_notes` are separate and private in MVP. `private_notes` can
never be included in future publication by default.

`owner_user_id` is retained as an explicit tenant key even though ownership can also be reached through collection. Composite foreign keys require it to agree with the collection owner.

A future move may keep this stable item ID only between collections owned by the same user. It may
proceed only when collection-scoped category and characteristic assignments are already compatible;
there is no automatic name-based mapping and no silent clearing. Incompatible metadata is an
explicit conflict. No move command exists yet.

`catalogue_item_id` is an optional, removable reference to one global `CatalogueItem`. `NULL` is a
complete valid state and remains the default for manual creation, Quick Add, Wishlist conversion,
and import. Linking never copies or replaces any personal field. Deleting the referenced Catalogue
item sets this column to `NULL` and never deletes the physical Item.

## 6.1 Global Catalogue (Platform P3.1)

`CatalogueManufacturer`, `CatalogueBrand`, `CatalogueSeries`, `CatalogueScale`, `CatalogueItem`, and
`CatalogueAlias` are shared reference entities without `owner_id`. A Catalogue item describes one
globally identifiable collectible release/variant, not a user's physical object. It requires a
manufacturer and display name; brand, Series, canonical scale, article, issue, prototype model,
colour name, and release date are optional. Series belongs to one manufacturer and an Item/Series
pair must agree on manufacturer. Publication issues and ordinary manufacturer/article catalogues
are both valid. Catalogue Scale is canonical `1:N`; personal Item scale remains arbitrary text.

Catalogue display names preserve Unicode spelling. Identity normalization uses Unicode whitespace
cleanup, NFKC, and casefold without transliteration or fuzzy equivalence. Manufacturer and Brand
identities are globally unique; Series identity is manufacturer-scoped; Catalogue Scale denominator
is unique; Alias identity is unique per Catalogue item. Series issue is unique only when both values
are present. Stable UUID remains the release identity, and P3.1 does not impose article or
manufacturer/name uniqueness that could destroy legitimate variants.

## 6.2 Catalogue ingestion and staging (Platform P3.2a)

`CatalogueSource` identifies one logical source by stable unique key; URL is mutable metadata and a
disabled source remains historical. `CatalogueIngestionBatch` records an idempotent request,
parser version, exact snapshot hash, deterministic record-set hash, completeness, counts, and
sanitized outcome. `CatalogueSourceRecord` contains both the immutable bounded source observation
and its typed normalized candidate. A composite foreign key prevents a record from claiming a
Source different from its Batch.

Source-record identity is source-scoped and is not CatalogueItem identity. `stable` identities may
advance one `CatalogueItemSourceLink`; `snapshot_only` identities never inherit a prior mapping.
One CatalogueItem may have links from many sources, while a `(source_id, source_record_key)` link
cannot silently move to another item. Review binds the candidate hash and apply changes one record
per transaction. Missing or null source fields never clear canonical facts. Absence from a complete
snapshot is derived only; absence, partial ingestion, and failure never delete, unlink, or clear.

## 6.3 Catalogue historical evidence (Platform P3.2c)

`CatalogueVariant` is a documented factory execution of one CatalogueItem without its own base
Catalogue identity. Its bounded execution type is general and does not make every decoration a
Variant. A dedicated documented model number remains a base Item; shade, wear, repair, restoration,
and specimen condition remain CollectionItem facts.

The local execution/colour foundation (migration `20261209_0082`) reuses that Variant identity.
Its presentation fields describe a localized name, livery, modification and characteristic equipment;
`confirmation_state` is `draft`, `confirmed`, `hold` or `excluded`. Existing evidence rows default to
`draft` and are not silently presented as confirmed selectable releases.

`CatalogueColourVariant` is one explicitly evidenced colour arrangement of one exact Variant and
base Item. The composite execution/Item foreign key prevents cross-Item combinations. A colour key
is unique only inside its execution; it is not a universal paint code. `colour_hex` is an optional
approximate UI swatch, not historical proof. There is no product of every execution by every colour:
only independently supported child rows exist. HOLD/research leads remain non-public evidence.

`CatalogueColourMediaReview` records an exact Owner decision separately from the base cover.
Its same-Item foreign keys, retained snapshot and fingerprint bind base facts, execution, colour,
reviewed SourceRecord candidates, raw evidence, canonical media checksum/rights and all derivative
metadata. The latest review must approve those current facts; stale or withdrawn decisions cannot
supply a public image or fall back to another colour/base cover. Reviews remain history. No review
changes the base UUID, base image publication or personal-item data.

Public execution reads require a published canonical Item/manufacturer and confirmed executions
and colours whose exact source facts still match a reviewed `approved`/`applied` SourceRecord
candidate hash. The 14 December 2026 Saratov extension adds a bounded, dry-run-first manifest
importer and a public browsing selector only for the Saratov presentation cohort. An import binds
explicit execution/colour pairs to preserved base UUIDs, reviewed source evidence and individually
approved media checksums. Its current CLI accepts only explicitly named isolated local test targets;
deploying application code does not transfer local catalogue data or artwork to production.
An independently confirmed execution may have no documented body-colour pairs. Such an execution
remains selectable with an empty colour list; it does not inherit colours or images from another
execution merely to fill the interface.

The selector starts with the existing base cover, labelled as an example when several executions
remain available. A sole execution or sole documented colour is selected automatically and shown
explicitly. Choosing an execution clears an incompatible colour; choosing an exact colour displays
only its currently eligible image, otherwise a placeholder. Valid Item-local `execution` and
`colour` URL parameters preserve a browsing choice across reloads, direct links and locale changes;
foreign, withdrawn or unsupported combinations cannot authorize an image. Expiring image grants
are refreshed without replacing the selected pair, and repeated failures show a retry placeholder
with enlargement unavailable. The selector does not invent combinations or fall back to another
colour. Other manufacturers retain the existing detail layout.

Browsing and Wishlist still use the base identity. On explicit creation from the catalogue,
a private physical copy can also record a validated `catalogue_selection` snapshot. The optional
generation, execution and colour labels are independent of the owner's description. Older copies
remain unchanged. The owner shelf and detail view resolve the saved colour and media IDs against
current evidence and review for the same base. A generation example does not set the body colour.
If the selected execution lacks artwork or its saved approval becomes invalid, the owner can add a
photo. A ready private photo always takes priority. Signed URLs and catalogue image bytes are
never persisted on the copy. Changing paint manually clears the colour and artwork reference.
Relinking clears the selection. Guide choices continue to require local or test preview mode.

`CatalogueArticleCode` is unique within a namespace after Unicode trim/NFKC/casefold normalization;
display script and punctuation are preserved without transliteration. `CatalogueArticleAssignment`
is many-to-many evidence between a code and Item/Item-local Variant. It permits relative sequence
without exact dates. Article alone is never CatalogueItem identity.

Public Saratov family-number and trade-article projections require current reviewed source facts.
A family designation such as A1, P1 or T1 is labelled as a family number, not proof of a numbered
stamp on every specimen. Commodity articles and their periods remain separately evidenced facts;
research keys and unverified code claims cannot supply them. Search includes current confirmed
execution names and characteristics, reviewed family numbers (including explicit Latin/Cyrillic
prefix equivalence), and verified commodity articles. Matched-execution links explain a result
without changing base Item identity. Known legacy imports whose EN title exactly duplicates the
source may use an explicitly reviewed English display projection; custom saved titles and raw
source facts remain unchanged.

`CataloguePriceEvidence` stores a positive exact Decimal, three-letter currency including historical
`SUR`, raw display text, optional Item-local Variant/ArticleAssignment, historical period, and
source fact. It is not a canonical Item price and is never inferred from article.

`CatalogueProductionAssignment` relates an Item/Item-local Variant to a real manufacturer using
`designed_by`, `tooling_owner`, `produced_by`, `assembled_by`, or `other`, with optional order/period.
The required `CatalogueItem.manufacturer_id` remains a primary/reference display manufacturer, not
an exhaustive immutable history. Series remains manufacturer-scoped and is not a Saratov umbrella.

A `CataloguePresentationGroup` uses persisted `CataloguePresentationGroupItem` rows for ordered
Item membership across manufacturers and production periods. The source-controlled Saratov cohort
records the initial reviewed 52 identities. An Owner may add, remove or reorder exact Item IDs in
the live presentation. Manufacturer and Series ownership, article evidence, production
assignments, provenance and media authorization remain separate. Membership never propagates by
shared prototype or media target.

The local navigation extension (`20261210_0083`) distinguishes the existing exact
`item_cohort` from `manufacturer_children`. The latter stores an explicit ordered
`CataloguePresentationGroupManufacturer` relation to existing manufacturers, including the
unchanged unified Soviet remakes catalogue. It never reassigns Items, personal links, source facts
or media. Only intentional navigation membership and the historical Saratov presentation suppress
a manufacturer's separate root entry; an arbitrary item cohort does not hide its manufacturer.
Public group counts use distinct Item UUIDs.

A manufacturer's public browse scope also includes existing `produced_by` and `assembled_by`
assignments when their exact source fact, target Item, maker, role, period and optional Variant
still match an `approved`/`applied` SourceRecord with a current reviewed candidate hash. Designer,
tooling-owner and unreviewed assertions do not expand that scope. The returned Item retains its
primary manufacturer and UUID. Owner statements staged for review are not persisted assignments.

Optional bilingual manufacturer navigation labels shorten menus without changing canonical
identity or the full heading. The exact imported Soviet-remakes Series may be flagged
`is_navigation_container`: public navigation omits that service layer and projects its Item
Series as absent, while the database Series FK, Owner history and media fingerprints remain
unchanged. This is a read projection, not a series merge, deletion or a generic flatten operation.

Owner logical removal of a Catalogue Item records the terminal editorial state and removal time.
Public Catalogue reads and new links require an eligible published record. Existing personal links
retain their UUID and expose the deleted reference state to the item owner. Catalogue dependencies,
including media, provenance and publication history, remain available to their authorized
administrative readers. The physical item's data and media stay under its own lifecycle.

All evidence rows retain SourceRecord/fact provenance. Composite foreign keys ensure referenced
Variants and ArticleAssignments belong to the same Item. `CollectionItem.catalogue_item_id` remains
nullable and independent of the entire evidence graph.

## 6.4 Advisory Catalogue matching (Platform P3.3)

P3.3 computes `CatalogueMatchCandidate` values on demand for an active, unlinked `CollectionItem`.
Candidates are not persisted domain records and never mutate the Item. Their bounded strength
vocabulary is `strong`, `possible`, and `weak`; reason codes state the exact structured evidence
used. Equal-tier candidates remain explicitly ambiguous. There is no confidence probability,
transliteration, approximate text distance, or automatic link.

Exact Saratov A-number is strong only with compatible primary/production manufacturer context.
Article is supporting evidence only: reused codes are marked as reused, and article alone cannot
produce a candidate. Explicit link/unlink changes only the nullable Catalogue FK.

`CatalogueMatchDismissal` is private owner state for exactly one CollectionItem/CatalogueItem pair.
Its evidence fingerprint suppresses only the rejected evidence version; relevant evidence changes
allow reconsideration. The composite Item/owner foreign key enforces tenant agreement. Dismissals
are not exported and do not belong to global Catalogue provenance.

## 6.5 Catalogue contributions (Platform P3.4; governance superseded by ADR-R1-001)

`CatalogueContribution` retains the historical authenticated proposal aggregate. It is either
`missing_item`, with no target, or `correction`, with one required target CatalogueItem and a
submission-time snapshot of every field proposed for change. States are `pending`, `approved`,
`rejected`, and `withdrawn`. Only pending proposals can be withdrawn or reviewed; rejected and
withdrawn proposals remain historical records. Ordinary users and Catalogue Reviewers cannot create
new proposals. The create endpoint is retained only as an Owner-administered compatibility path;
normal Owner authoring uses the canonical Catalogue authoring API.

The proposed JSON is validated through type-specific schemas on submission and again on approval.
Correction keys are allow-listed to basic Catalogue display metadata and optional alias creation;
P3.4 does not clear fields or mutate Variant, ArticleAssignment, PriceEvidence,
ProductionAssignment, source provenance, IDs, or audit fields. A correction snapshot is compared
field by field under a locked transaction, so a newer canonical value produces an explicit stale
conflict rather than being overwritten.

Owner/Admin approval locks the contribution and is repeat-safe. Missing-item approval resolves
ordinary Catalogue reference entities, checks exact duplicate identity without treating article as identity,
creates through `CatalogueMutationService`, and records the resulting Item. Correction approval
changes only proposed fields and records the target as its result. Submission/review audit events
carry identifiers; the contribution itself retains evidence, before/proposed values, reviewer, time,
and outcome. Approval never links or alters a `CollectionItem`.

`User.is_catalogue_reviewer` remains the narrow server-enforced capability for delegated queue
inspection and rejection. It is not a general RBAC system and grants no canonical mutation or
publication authority. A Reviewer cannot approve a proposal. Ordinary users can read only their own
contribution history and may withdraw only their own still-pending historical row. Pending and
terminal rows, reviewer references, evidence, resulting UUIDs, assertions and audit events are not
migrated, deleted or rewritten.

## 6.6 Catalogue duplicate merge (Platform P3.5)

`CatalogueItem.merged_into_id` and `merged_at` form an all-null or all-present tombstone state. An
active Item has neither value; a merged Item points to a different CatalogueItem. Domain resolution
follows the retained chain with cycle/depth protection, while each successful operation flattens
incoming tombstones to the selected active survivor.

`CatalogueMerge` is the immutable administrative decision: direct survivor, duplicate, deciding
Owner/Admin recorded in the historical reviewer field, required reason, reviewed plan SHA-256,
bounded relationship/action summary, and timestamp. The duplicate is
unique in this history so it cannot acquire conflicting destinations. This is identity
canonicalization, not deletion or ordinary field editing.

Preview is non-mutating and may be built by a Catalogue Reviewer or Owner/Admin. It includes
canonical differences, blocking conflicts, active references, historical references, dismissal
effects, deterministic actions and current public-image consequences. Its fingerprint covers the
Item snapshots and all merge-relevant relationships, including media/derivatives, explicit
selection, suitability, per-item publish/revoke events, cohort memberships, Quick Publish intents
and selective batch members. Only Owner/Admin may execute: execution locks both Items in UUID order,
rebuilds the preview, requires the exact fingerprint, and changes the graph in one transaction. An
active Quick Publish or unfinished active batch member blocks merge. It never chooses a survivor or
a canonical field value for the operator.

Active CollectionItem relationships, SourceLinks, unique Aliases, Variants, ArticleAssignments,
PriceEvidence, and ProductionAssignments move to the survivor. Historical SourceRecord and
Contribution references do not move. Pending corrections to a tombstone conflict. Obsolete-candidate
match dismissals are removed; survivor dismissals remain. CollectionItem personal fields and all
personal child aggregates are outside the merge operation.

Media rows may move to the survivor while retaining their immutable original target and rights
history. Selection, suitability, item/cohort publication, Quick Publish and batch event identities
remain attached to their original CatalogueItem UUIDs. A duplicate publication never grants the
survivor a public image; moved media needs a new explicit selection, current suitability and item
checkpoint. An unchanged valid survivor checkpoint remains eligible. Legacy `is_primary` is an
administrative fallback, not publication authorization. See ADR-R2-005.

## 6.7 Catalogue media (Platform P3.6)

`CatalogueMedia` is one deliberate, rights-documented shared-image submission for an active
canonical CatalogueItem. It is not `Media`, does not belong to a CollectionItem, and cannot be
created from a private photo through matching, linking, import, or export. Its immutable original
target retains historical submission intent when the current target is rewired by a Catalogue
merge.

Lifecycle states separate upload, processing, technical review, moderation, duplicate, and failure.
`approved` is technical approval of a public-eligible candidate, not public publication by itself.
Rights basis and its versioned declaration/evidence are required before processing can reach
review. `CatalogueMediaDerivative` owns deterministic thumbnail/gallery/detail display objects; the
non-public original is storage evidence, not a public DTO field. Public delivery additionally
requires the exact selection, matching suitability, and an Owner-authorized checkpoint. New
publication uses the append-only per-item event under ADR-R2-002; untouched legacy items may retain
a valid complete-cohort snapshot under ADR-R2-001.

At most one approved row has the legacy `is_primary` flag per Item. Owner/Admin owns technical
approval, hide/unhide, legacy primary and explicit active selection; `/primary` and `/select` are
not synonyms. Only Owner/Admin may mutate global media: upload/finalize, technical moderation,
rejection, illustration action, selection, suitability and publication/revocation. A Catalogue
Reviewer may inspect the queue, evidence, readiness and history only; historical Reviewer decisions
remain unchanged. The server-computed checksum detects exact same-Item bytes; duplicate rows retain
their separate rights evidence but cannot be independently published. P3.5 merge moves media to the
survivor, retains original targets, preserves a survivor primary, adopts a duplicate-side primary
only when needed, and consolidates exact collisions without erasing evidence. Publication history
does not transfer automatically between Catalogue UUIDs.

`CatalogueMediaItemPublication` is an append-only Owner event stream for one CatalogueItem. A
`published` event freezes the exact media, selection, suitable decision, checksum, current rights/
moderation and derivative fingerprints, item-facts fingerprint and optimistic request token; a
`revoked` event records a reason. Its latest event outranks an older cohort basis. A different newly
selected candidate may be staged without removing a still-valid frozen public candidate; changing
the published candidate's own facts, rights, suitability, bytes or derivatives fails closed. See
ADR-R2-002.

`CatalogueMediaQuickPublishIntent` is the durable, single-use Owner authorization for one manually
uploaded image and one exact CatalogueItem version under ADR-R2-003. It freezes the Owner, media
submission, rights/upload/facts fingerprints, prior selection/publication state and separate
permission to record suitability, publish the image and, for a visible draft opt-in, publish the
record itself. Append-only step rows reference the ordinary technical approval, selection,
suitability and per-item publication facts; they do not replace them. A stale item, selection,
publication, rights/review fingerprint or checksum terminates the intent without broadening it.
Only a final public-projection and derivative check marks the intent `published`. Reviewer, Guest
and Ordinary User cannot create, execute or retry it.

`CatalogueMediaBatchPublication` is the durable Owner authorization for one ordered selection of
1–20 exact CatalogueItem publication fingerprints under ADR-R2-004. Its per-item rows preserve
original order, expected fingerprint, independent execution/result, bounded attempt state and
links to the ordinary item-publication/derivative evidence. A batch does not create technical
approval, selection or suitability; each member rebuilds the ADR-R2-002 readiness contract under
the existing item/publication locks and terminates as `success`, `skipped`, `stale`, `blocked` or
`failed`. The aggregate never hides an individual result. A committed checkpoint remains
`verifying` until the real public projector and derivative object agree, so restart cannot blindly
publish it again. Reviewer can inspect sanitized status read-only; only Owner can authorize a
batch.

### Prototype illustration production (Platform P3.6B)

`CatalogueMedia.content_kind` durably distinguishes an ordinary `photograph` from a generated
`prototype_illustration`; the latter also requires `prototype_granularity` of
`exact_modification`, `base_vehicle`, or `vehicle_family`. `generated` is an internal rights basis,
not a collector-selectable upload declaration. Technical approval still uses P3.6 `approved`;
public publication remains the layered Owner checkpoint under ADR-R2-001/ADR-R2-002.

`CatalogueIllustrationJob` is one curated, reusable real-vehicle visual target, not canonical
Catalogue product identity. `CatalogueIllustrationItemPlan` maps distinct active CatalogueItems to
that target or records identity review as an explicit non-target. Reuse never merges CatalogueItems
or promotes a base/family fallback to exact. `CatalogueIllustrationReference` retains only a
licence-qualified `generation_input` source/licence/attribution/checksum and visual-QA record
without retaining third-party bytes. Ordinary `visual_verification_only` pages are lightweight
URL/title/factual-note metadata in the job's bounded prototype-research dossier; they cannot become
generation inputs or published assets by accident.
`CatalogueIllustrationAttempt` retains at most three provider/template/correction/candidate-QA
attempts and links only the selected candidate to P3.6 moderation.

Future staged-campaign processing may create candidates, record technical/visual QA and append an
`AuditEvent` carrying a stable campaign identifier, rule/model version, prototype/attempt, decision
or recommendation, confidence, factual-QA summary, covered Items and exact evidence fingerprint.
It uses narrow Owner-authorized operational tooling, not application Reviewer authority or an
ordinary account with Owner permissions. It cannot autonomously publish. Manual upload and factory
candidates converge in this same aggregate; Owner may replace either without rerunning the factory.

R7 formalizes that future boundary with durable versioned job, subject, source-rights, generation
packet, external/interactive handoff, attempt/result, QA, correction, candidate-registration,
Reviewer-recommendation and cleanup/rollback evidence. Provider/model/model version are provenance,
not a backend runtime dependency. A bounded service or worker may only execute an exact allowlisted
operation for an authorized job; it cannot impersonate Owner or mutate moderation, selection,
suitability or publication. Reviewer recommendations are append-only advice and never change
CatalogueMedia product state. Historical illustration-job status such as `published` remains
factory history and is not evidence that an image is currently public; only the layered
CatalogueMedia projector and publication events establish that fact. See the R7 controlled-media-
recovery contract.

R7B supplies this additive typed graph and its exact state/immutability/transition-audit foundation
without creating a second media or publication aggregate. The operation rows may reference the
existing downstream Owner decision, selection, suitability and item-publication identities, but do
not replace or synthesize them. No R7B state makes a candidate public, and no candidate-registration
executor or storage mutation exists until a separately accepted later package.

R7G adds exact compensation authorization and per-target evidence to that same graph. A cleanup or
rollback target is tied to one job/registration/event, ordinal, object reference, expected checksum,
size/type, processor/ownership fingerprint and bounded outcome. It never represents a publication
or deletes immutable job/evidence/recommendation/Owner-decision history. Missing objects are
idempotent absence; changed or current product-effect media are retained as residual/blocked state.
The normal CatalogueMedia aggregate and manual workflow remain authoritative.

A generated candidate is actionable in the normal moderation queue only while it is the selected
QA-pass attempt of a `needs_human_review` job with at least one current targeted Item plan. A
candidate whose plans move to a replacement target remains historical generation evidence and is
not deleted, rejected, or presented as a current owner decision.

An approved explicit primary Catalogue image outranks an approved reusable illustration fallback.
Private Item media always remains a separate physical-specimen record and is never copied into this
graph. R3B implements the authenticated personal-owner display projection: a ready private primary
or ordered photo wins; otherwise the authoritative eligible published Catalogue photograph or
prototype illustration is the fallback; otherwise the caller renders the placeholder. R3B.1 keeps
ordinary cards free of universal source captions and quietly identifies the fallback on item detail.
Only explicit `attribution_required=true` renders the allowlisted `public_attribution`; illustration
research/reference URLs, prompts, rights evidence and authoring workflow remain administrative.
Removing the last ready private photo restores the fallback. Selection/delivery truth and private
processing truth remain separate, so a known source that cannot be delivered is unavailable rather
than absent. The additive owner DTO exposes the selected source plus bounded private-media counts;
legacy primary fields remain private-primary-only. No Catalogue byte is copied into the
CollectionItem and no private photo enters a public Catalogue or share DTO. See ADR-R2-002 and
`PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`.

New illustration attempts require a completed factual research dossier. A selected, assessed,
licence-qualified generation input enables `licensed_visual_conditioning`, but is preferred rather
than mandatory. Without one, the dossier may produce a `research_grounded_text_only` packet only
when every fact needed for the target view is explicit; the packet has no selected image references
and records that no third-party pixels were supplied. Missing facts or geometry and unresolved
body/facelift/year identity remain review work; they are never inferred merely to permit generation.

R7H.1 implements this as an immutable versioned packet-evidence binding. Licensed visual mode keeps
one or more exact current rights-qualified memberships and the historical visual fingerprint.
Text-only mode has zero memberships and binds the packet, current subject/item facts, target and
required facts through a canonical dossier fingerprint. A separate
`owner_guided_visual_reconstruction` mode permits the Owner to use one or two scarce references in
an external interactive/manual session only: OMA VERSTAS transmits/retains no reference URL or
pixel, records an exact responsibility/no-retention/no-clearance/new-rendering attestation and does
not call that evidence licensed or qualified legal review. Every mode still requires the ordinary
result, QA, candidate, CatalogueMedia and explicit human-review boundaries; none implies approval,
selection, suitability or publication.

## 6.8 Catalogue fact provenance (Platform P3.7)

`CatalogueFactAssertion` binds one ordinary CatalogueItem fact/value snapshot to exactly one durable
reviewed evidence record: an applied ingestion SourceRecord or an approved CatalogueContribution.
Its current target may move through a P3.5 merge, while its immutable original target retains the
historical meaning. SHA-256 of canonical JSON binds evidence to the stated value; current support is
derived by comparing that snapshot with the live canonical projection, so later edits make old
evidence stale rather than silently transferable.

Origins are bounded source classifications and evidence status is `verified`, `strong`,
`supported`, `uncertain`, or `conflicting`; `unsupported` is derived when a populated fact has no
current supporting assertion. Source popularity and AI probability are not authority. Ordinary
collectors cannot mutate assertions. Saratov historical evidence, media rights provenance, and
illustration-generation provenance remain specialized authoritative structures.

## 7. Lifecycle, Holding Role, Archive, and Delete

These are independent dimensions:

| Dimension    | Meaning                                                | Values/state                                               |
| ------------ | ------------------------------------------------------ | ---------------------------------------------------------- |
| lifecycle    | ownership outcome                                      | `owned`, `sold`, `exchanged`, `gifted`, `lost`, `disposed` |
| holding role | whether an owned item counts in the curated collection | `collection`, `duplicate`                                  |
| archive      | normal visibility                                      | active or `archived_at` set                                |
| deletion     | recovery/purge state                                   | active, soft-deleted, purged                               |

Rules:

- `archived` is not a lifecycle value;
- a duplicate remains owned and belongs to a normal collection;
- only an owned item may change between `collection` and `duplicate`;
- role change does not create an acquisition or ownership episode;
- disposed items are historical and do not count as current curated/duplicate holdings;
- archive never deletes dependent records;
- disposition never sets `archived_at`; terminal items remain in Former Items until explicit archive;
- only terminal lifecycle states may be archived, and unarchive clears only `archived_at`;
- voiding the active disposition restores `owned`, restores its recorded prior holding role, and clears archive;
- removal after a real terminal outcome is archive-first; the only owned-state exception is an
  explicit `mistaken_entry` correction, which creates no disposition or archive;
- both paths use soft delete, 30-day recovery, then asynchronous purge;
- no automatic deletion occurs;

## 8. Reference Taxonomies

### Scale

Scale is optional user-entered text with bounded length. It supports ratios such as `1:18`, `1:43`, `1:64`, and `1:87` as well as railway conventions such as `H0`, `TT`, or `N`; it is not a fixed enum.

### VehicleType

Vehicle type is optional user-entered text in Phase 2. A future reviewed taxonomy may provide suggestions without changing item identity.

### Condition and collector category

Condition is optional and stores only `mint`, `excellent`, `good`, `fair`, `poor`, `damaged`, `unknown`, or `other`. `restored` is deliberately absent because restoration is orthogonal and belongs in later history or an explicit custom characteristic.

`CollectionCategory` is a user-defined rarity/value classification scoped to one collection:

```text
CollectionCategory
  id
  collection_id
  owner_user_id
  name
  sort_order
  is_active
  created_at
  updated_at
```

An item may reference zero or one category from its own collection. Deactivation keeps existing item references intact but prevents new assignment. Phase 2 has no category delete endpoint. This is the collector's classification, not an objective market rarity score.

## 9. Acquisition

```text
Acquisition
  id
  collection_item_id     unique
  acquisition_type       purchase | gift | exchange | inheritance | other
  date_start
  date_end
  date_precision
  date_display_text
  seller_name
  source
  price
  currency
  notes
  created_at
  updated_at
```

An item may have zero or one acquisition record in MVP. Missing acquisition data never blocks item creation.

## 10. PackagingRecord

```text
PackagingRecord
  id
  owner_user_id
  collection_item_id
  presence               present | none | unknown
  kind                   original | replacement | unknown
  condition              normal | damaged | unknown
  description
  acquired_start
  acquired_end
  acquired_precision
  acquired_display_text
  seller_name
  source
  acquisition_price
  currency
  notes
  voided_at
  void_reason
  created_at
  updated_at
```

Semantics:

- no record: packaging has not been recorded;
- `presence = none`: explicitly absent, with `kind = condition = unknown`;
- `presence = unknown`: the collector does not know, with `kind = condition = unknown`;
- `presence = present`: packaging is present or documented; kind and condition are independent.

Packaging is append-oriented history. A real state change creates another row; correction or
enrichment edits the same row. Wrong records are voided, never hard-deleted. Current packaging is
the non-void row with the greatest historical end/start boundary, then `created_at`, then ID.
Consequently, an unknown date cannot outrank a known date. A general `ItemComponent` model is
deferred.

## 11. Valuation

```text
Valuation
  id
  collection_item_id
  valued_start
  valued_end
  valued_precision
  valued_display_text
  amount
  currency
  source
  notes
  supersedes_valuation_id
  voided_at
  void_reason
  created_at
```

Rules:

- valuation history is append-oriented;
- an error is voided or superseded, not silently destroyed;
- a superseding valuation is a new record and retains the link to the earlier record;
- a superseded valuation is ineligible to be current even though its history remains visible;
- current valuation is selected independently per currency from the latest non-void, non-superseded record, ordered first by valuation date/boundary, then by deterministic creation order (`created_at`, then identifier if needed);
- values in different currencies are never combined without an explicit FX source.

## 12. Disposition

```text
Disposition
  id
  collection_item_id     one active disposition maximum
  kind                   sale | exchange | gift | lost | disposed | other
  occurred_start
  occurred_end
  occurred_precision
  occurred_display_text
  counterparty
  channel
  amount                  primarily sale proceeds; optional
  currency
  notes
  prior_holding_role      collection | duplicate
  voided_at
  void_reason
  correction_of_id
  created_at
```

A successful disposition atomically creates the authoritative record and changes lifecycle. `sale`,
`exchange`, `gift`, and `lost` map to `sold`, `exchanged`, `gifted`, and `lost`; both `disposed` and
`other` map to the broad `disposed` lifecycle while retaining their exact kind. `exchange` remains
the canonical stored trade value. The record stores the prior holding role and does not archive the
item. A wrong disposition uses explicit void/correction, restores `owned` plus the prior role,
clears archive, and preserves the voided record. At most one non-void disposition may exist.

One `CollectionItem` represents one ownership episode. Reacquisition may create a new item/episode in MVP; episode-linking is deferred.

## 13. CustomEvent and Timeline

```text
CustomEvent
  id
  collection_item_id
  event_type              restoration | repair | defect | replaced_part | provenance | note | other
  occurred_start
  occurred_end
  occurred_precision
  occurred_display_text
  title
  notes
  voided_at
  created_at
  updated_at
```

`CustomEvent` exists only for history without a specialised authoritative entity. It must not duplicate acquisition, packaging, valuation, or disposition facts.

The timeline is a query/read model assembled from `Acquisition`, `PackagingRecord`, `Valuation`, `Disposition`, and `CustomEvent`. It retains visible void/supersession status so corrections remain explainable, including voided CustomEvents that are omitted from the active editable event list. It may label source type and correction status, but it is never independently mutable business truth. There is no authoritative derived `ItemEvent` table in MVP.

## 14. Media

```text
Media
  id
  owner_user_id
  collection_item_id
  quarantine_storage_key
  original_storage_key     nullable until ready
  original_filename
  declared_media_type
  detected_media_type
  byte_size
  width
  height
  processing_status        awaiting_upload | quarantined | processing | ready | failed
  error_code
  photo_type               nullable; general | front | rear | side | bottom |
                           interior | packaging | marking | defect | other
  sort_order
  is_primary
  upload_expires_at
  deleted_at
  objects_deleted_at
  created_at
  updated_at

MediaDerivative
  id
  media_id
  kind                   thumbnail | gallery | detail
  storage_key
  media_type
  byte_size
  width
  height
  created_at
```

Rules:

- supported desired inputs: JPEG, PNG, WebP, HEIC, and HEIF;
- HEIC/HEIF ships only with a maintained decoder that passes security/integration tests; otherwise the API gives a clear temporary rejection;
- maximum input is 20 MiB, decoded image 50 megapixels, single dimension 12,000 px, and active photos per item 5;
- limits are enforced consistently at proxy, API, and worker boundaries where applicable;
- processing is quarantined; bytes are decoded and re-encoded rather than trusted by extension;
- the retained original is written from the exact in-memory byte buffer that passed decode and
  validation, never from a later provider-side read/copy of mutable quarantine state;
- EXIF orientation is normalised into pixels; derivatives strip metadata by default;
- accepted originals remain private and retained until explicit deletion or a future approved policy;
- portable export uses original accepted photos;
- canonical data stores internal keys, not permanent public URLs.
- upload and read grants default to 5 minutes and 60 seconds respectively and are never persisted;
- awaiting, quarantined, processing, and ready records count toward the race-safe 5-photo limit; failed, expired, and deleted records do not;
- photo type is optional; `general` is a real stable type rather than a substitute for unclassified;
- at most one active primary exists per item; deleting it promotes the first remaining ready photo by deterministic order;
- photo deletion is immediately inactive with durable object cleanup and no separate recovery bin;
- after upload-intent expiry, the quarantine key is removed for pending, processing, ready, failed,
  and deleted media; cleanup of settled ready media preserves its original and derivatives;
- item soft delete preserves media for its 30-day recovery period; permanent item purge deletes all required objects before the database aggregate;
- local/CI Garage validates the provider-neutral S3 contract but does not decide the production provider.

## 15. Custom Characteristics

```text
CharacteristicDefinition
  id
  collection_id
  owner_user_id
  name
  value_type             text | number | boolean | date | select | multi_select
  options
  sort_order
  is_active

ItemCharacteristicValue
  id
  collection_item_id
  definition_id
  collection_id
  owner_user_id
  value_json
```

Definitions belong to one collection and values must join an item and definition from that same collection. Composite foreign keys enforce the boundary and application validation enforces the declared type/options. Number values are canonical decimal strings in JSON rather than binary floating point. Custom characteristics preserve specialist variation without turning every spreadsheet column into a universal schema. Import/export later preserves definitions and values.

### Private personal Tags

```text
Tag
  id
  owner_user_id
  name                     cleaned display name, max 100 characters
  normalized_name          NFKC + casefold identity
  created_at
  updated_at

CollectionItemTag
  owner_user_id
  collection_item_id
  tag_id
  created_at
```

Tags are private, reusable, user-scoped organization metadata. They are not Collection-scoped
categories, typed characteristics, factual Catalogue taxonomy, or public hashtags. A Tag may be
assigned to physical Items in any Collection owned by the same user. Composite owner foreign keys
make a cross-owner assignment invalid in PostgreSQL; the pair `(collection_item_id, tag_id)` is
unique.

Display normalization trims Unicode whitespace, uses NFC, collapses whitespace runs, preserves
case/punctuation/Cyrillic, rejects control characters, and enforces 100 characters. Identity starts
from that display value and uses NFKC plus `casefold`; `(owner_user_id, normalized_name)` is unique.
Rename preserves UUID and assignments. Definition deletion is hard delete and cascades only
assignments, never Items. Assignments survive holding-role, lifecycle, archive, soft-delete and
restore changes; final Item purge removes them. Assignment changes do not create timeline or audit
events. Multi-Tag filtering has explicit AND semantics and Tag names are not part of free-text `q`.

## 16. WishlistItem

```text
WishlistItem
  id
  user_id
  name
  manufacturer
  model_number
  article_number
  scale
  desired_variant
  desired_condition
  maximum_price
  currency
  priority                 low | normal | high
  notes
  target_collection_id     nullable preference
  fulfilled_at
  fulfilled_collection_item_id
  dismissed_at
  deleted_at
  created_at
  updated_at
```

Only `name` is required; all other entry fields are optional and priority defaults to `normal`. Wishlist is user scoped rather than permanently collection scoped. `target_collection_id` means preferred collection if acquired. It may be absent and must reference an owned collection when supplied; deletion of that collection clears the preference rather than corrupting Wishlist history.

State is derived from timestamps: active has neither fulfilment nor dismissal timestamp; fulfilled
has `fulfilled_at`; dismissed has only `dismissed_at`. Fulfilled and dismissed are mutually
exclusive. While the resulting physical item exists, `fulfilled_collection_item_id` is a unique
same-owner link. Final item purge sets only that link to `NULL`; the Wishlist row and `fulfilled_at`
remain, so the entry stays fulfilled and cannot be reopened, reconverted, or removed through the
normal Wishlist API. Dismissed entries can reactivate.

`maximum_price` is a private desired ceiling, uses exact decimal plus required currency, and is never an acquisition price. Wishlist has no media or catalogue persistence in MVP.

Conversion is atomic and idempotent: lock the active Wishlist item, resolve an explicit/still-valid preferred/default owned collection, create one owned `CollectionItem` with selected `holding_role`, optionally create a user-confirmed `Acquisition`, record the fulfilment link, and commit. Safe automatic mapping is limited to name, manufacturer → model manufacturer, model number, article number, and scale. Desired variant, desired condition, and maximum price do not become actual item/acquisition facts automatically.

## 17. ImportJob

```text
ImportJob
  id                         immutable import-operation identifier
  user_id
  target_collection_id
  source_object_key
  source_hash
  mapping_snapshot
  preview_snapshot
  status                     uploaded | preview_ready | approved | applying | completed | failed
  approved_at
  applied_at
  created_at
  updated_at
```

Rules:

- preview and approval are explicit;
- Tags enter import only through one explicit Tags mapping target with one display name per line;
- preview freezes existing owner Tag ID/identity or a planned display/identity and creates no Tags;
- apply verifies reviewed existing identity, resolves each planned identity once, and creates Item
  assignments inside the same transaction as all other imported records;
- an approved immutable operation may be applied exactly once;
- MVP applies it atomically in one transaction where practical;
- retries observe `applied_at`/operation identity and cannot create a second application;
- similar rows remain separate items;
- future large resumable imports require an explicit per-row ledger before batching is introduced.

## 18. ExportJob

```text
ExportJob
  id
  user_id
  scope                    all_collections | selected_collections
  collection_ids_snapshot
  status
  result_storage_key
  expires_at
  created_at
  completed_at
```

Portable result `1.3` is a background-generated ZIP containing canonical lossless `data.json`, a convenience structured `collection.xlsx`, a versioned integrity manifest, and original accepted photos under `photos/`. Both structured files come from one frozen owner-scoped snapshot; the manifest hashes their exact archived bytes and every photo. It adds only stored `CollectionItemExchangeOffer` intent timestamps/Item linkage; public eligibility is never snapshotted. Scope supports all Collections plus Wishlist or one selected Collection without Wishlist. Expiry removes only the generated package, not source data. Exhausted generation retries move only a queued/running ExportJob to a sanitized failed state; they never overwrite READY or another terminal state.

## 19. Session and Account Tokens

```text
Session
  id
  user_id
  token_hash
  csrf_secret_or_hash
  idle_expires_at
  absolute_expires_at
  last_seen_at
  revoked_at
  created_at

EmailVerificationToken
  id
  user_id
  token_hash
  expires_at
  used_at
  invalidated_at
  created_at

PasswordResetToken
  id
  user_id
  token_hash
  expires_at
  used_at
  invalidated_at
  created_at

AccountEmailChange
  id
  user_id
  email                   private pending address
  original_email
  credential_digest       binds proof to the issuing credential
  token_hash
  created_at
  expires_at
  used_at
  invalidated_at

AccountDeletionRequest
  id
  user_id
  token_hash
  requested_at
  purge_after             requested_at + 30 days
  cancelled_at
  recovery_invalidated_at
```

Sessions are server-managed opaque PostgreSQL records. Idle lifetime is 14 days, absolute lifetime 30 days, and renewal never extends the absolute expiry. Account-token tables store only token hashes; raw verification/reset secrets exist transiently in encrypted durable email-job payloads until success, terminal failure, or token expiry handling. Tokens are high entropy, single-use, and invalidated after use. Verification lifetime is 24 hours; reset lifetime is 1 hour. Phase 1 resend/request logic invalidates every older unconsumed token of the same purpose before issuing the replacement.

The local account-settings package adds credential-bound new-email proof and deletion-recovery
capabilities. At most one uncancelled deletion request exists per User, and its grace period is
database-constrained to 30 days. A new-email proof expires under the existing verification TTL;
its original email and credential binding must still match. These rows are private account
evidence, not public-profile attributes or a public API lookup by User UUID.

## 20. AuditEvent

```text
AuditEvent
  id
  actor_user_id
  target_user_id
  action
  resource_type
  resource_id
  request_id
  metadata
  created_at
```

Important account, session, deletion, correction, import, export, and admin actions are audited. Audit metadata never contains secrets or unnecessary private content.

## 21. BackgroundJob

```text
BackgroundJob
  id
  kind
  payload
  idempotency_key
  status                   queued | running | retry_wait | succeeded | dead
  attempts
  max_attempts
  run_after
  lease_owner
  lease_token
  lease_expires_at
  last_error_summary
  created_at
  updated_at
  completed_at
```

MVP uses PostgreSQL-backed at-least-once processing. Workers claim eligible rows with a short transaction and `FOR UPDATE SKIP LOCKED`, assign a renewable lease and fencing token, then perform work outside the claim transaction. Completion/retry updates require matching ownership and fence. Expired leases are recoverable; retries are bounded with backoff; exhausted/permanent failures become `dead`. Handlers are idempotent and side effects have stable idempotency keys. Redis and RabbitMQ are not required.

## 22. Authoritative Operations

### Create item

Resolve an explicit target or the user's default collection, validate ownership, create the item with `owned` and `collection`, and commit atomically.

### Change default collection

Validate ownership and atomically leave exactly one collection marked/default-referenced.

### Change holding role

Require `owned`, change `collection` ↔ `duplicate`, optionally expose the audited change in history, and do not create acquisition/disposition records.

### Add or correct valuation

Append a valuation. Correction creates a superseding record or explicitly voids the erroneous record. Recompute current valuation independently per currency from non-void, non-superseded rows through the documented query order, not a mutable duplicate field.

### Dispose item

Require `owned`, preserve the current holding role on the disposition, create the disposition, change lifecycle, and audit in one transaction. Do not change archive state. Enqueue external follow-up with an outbox/job record in the same transaction where needed. Do not create a duplicate derived timeline row.

### Void/correct disposition

Lock the item and active disposition, record the explicit correction, restore `owned` plus the recorded prior holding role, clear archive, and audit atomically.

### Archive, restore, and delete

Archive requires a terminal lifecycle and changes only visibility state; unarchive clears only visibility state. A normal delete requires an archived terminal item, starts the recovery window, and schedules an idempotent purge after it expires. Restore cancels the matching pending purge generation and leaves the item archived. No automatic delete occurs.

### Convert wishlist

Lock the owner-scoped active wishlist item, resolve an explicit target, still-valid preferred target, or default owned collection, create one owned item with the confirmed `collection | duplicate` role, optionally create a confirmed actual acquisition, record the one fulfilment link, audit, and commit atomically. A repeated successful request returns the existing linked item. Dismissed entries cannot convert. A failure rolls back every inserted/updated record.

### Apply import

Lock the immutable approved operation, verify it is not already applied, create all approved records in one transaction where practical, mark applied, and enqueue post-processing idempotently.

## 23. Domain Invariants

1. Every private resource belongs to one user; every access path is owner-scoped.
2. Every active user has exactly one default collection.
3. A collection item belongs to one collection owned by the same user.
4. Item creation explicitly requires only collection and name.
5. Lifecycle is only `owned`, `sold`, `exchanged`, `gifted`, `lost`, or `disposed`.
6. Holding role is only `collection` or `duplicate` and is meaningful for owned items.
7. Archive is orthogonal; `archived` is never lifecycle.
8. There is at most one acquisition; packaging is multi-row, history-preserving, and has no hard delete.
9. An item has at most one active disposition per ownership episode.
10. Valuation and disposition corrections preserve history.
11. Timeline rows are assembled; no duplicate derived business-event table is authoritative.
12. Dates preserve precision/display meaning.
13. Money totals are separated by currency unless an explicit FX source exists.
14. Similar physical items and import rows are never globally deduplicated by descriptive fields.
15. An immutable approved import operation is applied at most once.
16. Portable export can cover multiple collections and includes original accepted photos.
17. Original media remains private and canonical storage uses internal keys.
18. Real-outcome removal is archive-first; explicit owned `mistaken_entry` correction alone may use
    recoverable deletion without disposition/archive, and nothing is automatically deleted.
19. Catalogue links are optional, removable and non-authoritative. The physical Item remains
    independent. Owner logical Catalogue removal preserves existing links with a deleted reference
    state. The foreign key's physical-deletion fallback remains `ON DELETE SET NULL`.
20. Disposition does not auto-archive; archive accepts only terminal lifecycle states.
21. Voiding the active disposition restores `owned`, the prior holding role, and clears archive.
22. Current valuation excludes voided and superseded rows and is selected per currency.
23. Wishlist is separate from ownership; its only required field is name and it has no lifecycle/catalogue/media dependency.
24. Wishlist maximum price always has currency and never becomes actual acquisition price automatically.
25. Wishlist fulfilment is mutually exclusive with dismissal and conversion creates at most one
    same-owner linked item under retry/concurrency; final item purge may clear the link but never the
    fulfilment timestamp or state.
26. A Catalogue contribution is inert while pending; only a distinct Owner/Admin may apply its
    typed, current-snapshot-valid proposal, and approval never changes personal Item linkage.
27. Collection, CollectionItem, and the owner-level Wishlist aggregate use only explicit
    `private | public` stored visibility; defaults and migrated rows are private.
28. Effective public eligibility additionally requires an active owner account and active
    PublicProfile, and fails closed for archive/deletion without rewriting stored intent.
29. Collection and Item visibility do not inherit: a private Item stays private in a public
    Collection, while a public Item does not disclose its private parent Collection.
30. Personal media originals and owner read grants remain private. An explicitly selected, ready
    personal derivative may appear only in the live public showcase for the same public parent
    Collection and public Item, with a current public profile. `catalogue_only` is the default.
    Public-photo cover and the personal primary photo are separate; approved Catalogue media is
    a separate shared aggregate.
31. A P4.3 public Collection/Item representation is a dedicated server-side allowlist; it is never
    an owner aggregate with fields hidden by the frontend.
32. Public Collection counts include only independently public active Items, and a standalone
    public Item discloses its parent only when that Collection is independently public.
33. Share-by-link is a bearer capability, never a third resource visibility value; creating,
    revoking, or regenerating it does not mutate public/private intent.
34. At most one active `ShareLink` exists per Collection or Item, only its high-entropy token digest
    is durable, and possession authorizes only an explicit safe read model.
35. A Collection capability is live over its active Items; an Item capability never discloses a
    private parent, and neither capability grants access to personal `Media` or ownership facts.
36. Public-profile content includes only independently public Collections and Items; ShareLink
    possession never makes a private target discoverable, and all displayed totals count public
    eligible rows only.
37. Owner privacy UX presents visibility and ShareLink access as independent dimensions; reducing
    one never silently mutates the other or child visibility.
38. Every Phase 4 public/share route is an explicit server-authorized allowlist: known route IDs,
    authenticated-owner UI state and bearer possession never grant access to owner DTOs or
    private originals. The canonical showcase derivative route revalidates the exact context.
39. A `PublicProfileFollow` is one-way, unique and private owner state from an authenticated User to
    a PublicProfile; it is never friendship, an audience grant or a visibility value.
40. Stored Follow intent survives temporary target suppression, while effective use requires active
    follower and target accounts plus an active target PublicProfile.
41. Following never creates PublicProfile, ShareLink, Activity, Feed, notification or private-content
    access, and no public follower identity list/count exists in P5.1.
42. `SocialActivity` is a trusted, append-oriented public-event candidate whose actor is a
    PublicProfile and whose subject/snapshot shape is database constrained; it is not domain truth,
    an audit event, notification or Feed row.
43. Visibility withdrawal retires the current subject publication epoch durably. Re-publication
    appends a new idempotent Activity and never makes a retired event eligible again.
44. Activity existence grants no access: current eligibility re-evaluates actor account/profile and
    subject public/archive/delete state, while private actions, Follow and ShareLink emit nothing.
45. Follow, Activity, Feed membership, Like and Saved state are never access-control evidence.
    Every social projection re-evaluates current effective Follow and/or Phase 4 public eligibility;
    privacy withdrawal hides Feed/reaction data and leaves an unavailable Saved row detail-free.
46. A retired publication Activity is permanently ineligible. Re-publication creates a distinct
    Activity and cannot inherit the earlier epoch's Likes, while a canonical Saved relationship may
    become available again only through the target's current Phase 4 public eligibility.
47. A block in either direction preserves stored Follow intent but suppresses new Follow and all
    effective pairwise Follow uses. It does not make canonical public Collection/Item resources
    private and never reveals block direction.

## 24. Platform P4.2 visibility

`PublicProfile` activation remains the public-identity gate from P4.1. `Collection.visibility`,
`CollectionItem.visibility`, and `User.wishlist_visibility` record separate owner intent. The
central privacy policy evaluates stored preference plus account/profile/resource lifecycle and
returns a bounded effective-access reason. P4.3 must use that policy and dedicated public DTO
allowlists; it must not serialize owner-private entities. Audience-scoped values and Activity
visibility are deferred until their enforceable domains exist. See `PLATFORM_P4_2_PRIVACY_MODEL.md`.

## 25. Platform P4.3 public read models

P4.3 adds no canonical entity. `PublicCollectionResponse` and `PublicCollectionItemResponse` are
ephemeral read models over `PublicProfile`, `Collection`, `CollectionItem`, optional Catalogue
identity and approved shared Catalogue media. Owner-scoped Collection slug and stable Item UUIDv4
form route identity with the immutable profile handle; neither identifier grants access. The P4.2
policy remains authoritative for eligibility and parent/child visibility remains independent.
Personal money, sellers, history, notes, Tags, custom characteristics and `Media` are outside these
read models. See `PLATFORM_P4_3_PUBLIC_COLLECTION_VIEWS.md`.

## 26. Platform P4.4 share capabilities

`ShareLink` belongs to one owner and exactly one `Collection` or `CollectionItem`. It stores a
SHA-256 digest and recognition hint for a cryptographically random token, lifecycle timestamps and
revocation state; the plaintext exists only in the create/regenerate response. Partial unique
indexes enforce one active link per target while preserving revoked history.

The share projection reuses the P4.3 safe Item facts and approved Catalogue media but evaluates the
bearer capability instead of stored visibility. Collection links project their live active
membership; Item links reveal an independently public parent only. Active PublicProfile identity
is optional and account/resource lifecycle always fails closed. See
`PLATFORM_P4_4_SHAREABLE_LINKS.md`.

## 27. Platform P4.5 public profile content

P4.5 adds no entity. `PublicProfileContentResponse` is an ephemeral read model composing bounded
pages of public Collection summaries and public Item cards. “Selected” means the existing explicit
`CollectionItem.visibility = public`; there is no FeaturedItem or recommendation domain.

Collection summaries count only public active Items and may use approved shared Catalogue media
from a public Item as a hero. Item summaries reuse P4.3 safe facts; a private parent is absent even
when its child Item is public. ShareLink rows and personal `Media` are outside the query. See
`PLATFORM_P4_5_PUBLIC_PROFILE_COLLECTIONS.md`.

## 28. Platform P4.6 privacy owner read model

P4.6 adds no entity. `PrivacyOverviewResponse` is an ephemeral, authenticated owner read model over
the existing PublicProfile, stored/effective resource visibility, active ShareLinks and Wishlist
preference. It lists only stored-public resources and active capabilities, never every private
resource, and exposes a link hint rather than its raw token or digest. All mutations remain the
P4.2/P4.4 commands. See `PLATFORM_P4_6_PRIVACY_CONTROLS_UX.md`.

## 29. Platform P5.1 follow relationship

`PublicProfileFollow` is the durable input boundary for later Phase 5 work. The application service
owns idempotent follow/unfollow, self-follow rejection, authenticated viewer state, bounded
outgoing and incoming owner lists, exact target-owner removal and the derived block-aware effective
target query. PublicProfile deactivation, account disable and either block direction do not rewrite
rows; permanent deletion uses foreign-key cleanup. See
`PLATFORM_P5_1_FOLLOW_MODEL.md`.

## 30. Platform P5.2 social Activity

`SocialActivity` stores one actor PublicProfile, one constrained Collection/CollectionItem or
Catalogue-contribution subject, an immutable bounded display title, optional safe contribution
kind, a unique source idempotency key, creation time and optional retirement time. Explicit foreign
keys and type/subject-shape constraints prevent arbitrary polymorphic payloads.

Only deliberate `private -> public` Collection/Item transitions and first successful approved
Catalogue contributions may emit. The visibility commands retire unretired subject Activities on
`public -> private`; a later publication creates a distinct epoch. The internal effective query
derives actor and subject eligibility without a stale visibility column and provides a bounded
chronological primitive for P5.3. See `PLATFORM_P5_2_ACTIVITY_MODEL.md`.

## 31. Platform P5.3 personalized Feed

P5.3 adds no canonical entity. `FeedResponse` is an ephemeral authenticated read model over the
viewer's P5.1 effective followed PublicProfiles and P5.2 effective SocialActivities. It is bounded,
chronological and public-safe; Activity existence never grants subject access. No Feed row,
fan-out, ranking state, unread state or viewer PublicProfile requirement exists. See
`PLATFORM_P5_3_FEED.md`.

## 32. Platform P5.4 Activity Likes

`SocialActivityLike` is the sole P5.4 reaction aggregate. A database-unique User/Activity edge
supports idempotent Like/Unlike and is authorized through the same effective Follow and Activity
policies as Feed. A bounded set-based summary adds count/viewer state to Feed without exposing
reactor identities or changing chronological ordering. Likes remain attached to their publication
epoch; privacy withdrawal hides the card and re-publication starts a distinct unliked Activity.
See `PLATFORM_P5_4_REACTIONS.md`.

## 33. Platform P5.5 saved public content

`SavedPublicContent` is a private, database-unique relationship from an authenticated User to
exactly one Collection or CollectionItem. Explicit nullable foreign keys plus a one-target check
avoid arbitrary polymorphism; cascading deletes prevent account/resource orphans. The row stores no
target snapshot and therefore cannot preserve a withdrawn title, owner, image or parent context.

Creation resolves a canonical P4 public route and applies current effective visibility. Owner list
projection resolves the same allowlisted public summaries live; an ineligible retained target is a
detail-free removable placeholder, while re-publication of the same canonical resource restores
availability. Saved is independent of Wishlist, Like, Follow, Activity and ShareLink and grants no
access. See `PLATFORM_P5_5_SAVED_PUBLIC_CONTENT.md`.

## 34. Remaining Domain Decisions

Provider/topology and public-launch legal/privacy decisions remain in `OPEN_QUESTIONS.md`. P4.8
closed all seven Phase 4 exit criteria. P5.1 adds the private one-way follow edge, P5.2 adds trusted
social Activity candidates, P5.3 composes them without new persistence, and P5.4 adds the private
Activity-scoped Like edge. Deferred
avatar, public Wishlist, audience and advanced sharing work does not alter current privacy
invariants. P5.5 adds private canonical-resource bookmarks without changing those domains. See
`PLATFORM_P4_8_PROFILES_PRIVACY_CLOSURE.md`.

P5.6 adds no entity. It closes the integrated social privacy-enforcement boundary by verifying that
current Follow, actor, subject and lifecycle eligibility is applied before Feed projection and
before Like/Saved enrichment. See `PLATFORM_P5_6_FEED_PRIVACY_ENFORCEMENT.md`.

P5.7 adds no entity. It closes Platform Phase 5 after verifying that Follow, Activity, Feed, Like
and Saved form a coherent, bounded social layer without becoming access-control evidence or a
generic social network. All six roadmap exit criteria pass; P5.7 did not start Platform Phase 6.
See `PLATFORM_P5_7_SOCIAL_LAYER_CLOSURE.md`.

## 35. Platform P6.1 public Item comments

`PublicItemComment` is the first discussion aggregate. It belongs to exactly one
`CollectionItem`, is authored by exactly one `PublicProfile`, and stores bounded plain text,
creation time and optional author-deletion time. Item or author-profile permanent deletion cascades
the row; no orphan discussion has independent meaning.

The canonical P4 public Item policy remains the discussion target authority. Private,
ShareLink-only, archived, deleted or lifecycle-ineligible Items cannot expose or accept comments.
Target privacy withdrawal retains rows but suppresses the whole discussion; later eligibility may
restore it. Inactive/disabled authors are omitted until their public identity is eligible again.
Anonymous users may read, while creation requires a session User with an active PublicProfile.

P6.1 began flat. P6.2 adds exactly one reply level through a nullable parent that must reference a
root on the same Item, plus a nullable edit timestamp. Root and reply order remains creation time
plus UUID; edits never reorder and retain no revision history. Root and reply pages are independently
bounded, and a root page uses batched visible-reply counts and previews.

Author deletion remains a soft lifecycle marker, not owner moderation. A deleted or unavailable
root is a detail-free tombstone only while visible foreign replies require it; an unavailable reply
is omitted. Permanent author erasure sets the author reference null so deleting a root author never
destroys another author's reply, while permanent Item deletion cascades the whole discussion.
Before P6.3, replies, edits and deletes created no notification; P6.3 now adds a notification only
for a newly created foreign root or reply. P6.5 adds durable explicit Mention metadata on trusted
create/edit while the body remains plain text. P6.6 adds a separate private Report relation without
placing report or moderation state on the Comment itself. Comments still create no Activity or
reaction. See `PLATFORM_P6_1_COMMENTS_DISCUSSIONS.md`,
`PLATFORM_P6_2_DISCUSSION_STRUCTURE.md` and `PLATFORM_P6_5_MENTIONS.md`.

## 36. Platform P6.3 private notifications

`Notification` is a durable private relationship from one recipient `User` to an explicit
discussion event. Its constrained types are `item_comment_created`, `comment_reply_created` and,
from P6.5, `mention_created`; all reference one source `PublicItemComment` and its
`CollectionItem`, while the visible actor is a nullable `PublicProfile`. Mention Notifications also
reference the exact durable `CommentMention`. A unique idempotency key permits exactly one logical
row per type/source/recipient without introducing an arbitrary payload or event bus.

The row stores no comment body, Item/actor snapshot, email or delivery state. Current P4 Item and
P6 author eligibility determine whether it projects as a normal safe card or a detail-free
unavailable card. `read_at` is owner-private state; source/actor suppression does not rewrite it.
Recipient deletion cascades, Item/source deletion cascades, and actor-profile deletion sets the
actor reference null. Notification is never authorization. See
`PLATFORM_P6_3_NOTIFICATIONS_DOMAIN.md`.

P6.10 adds separate `NotificationEmailPreference` and `NotificationEmailDelivery` records without
changing Notification meaning. The one-row-per-User channel preference is absent/default-off. A
delivery is unique per Notification and stores only sent/suppressed terminal state; recipient
email and message content are never snapshotted. Its encrypted background job contains only the
delivery UUID. Notification deletion cascades its delivery, User deletion cascades the channel
preference, and missing work settles safely. See
`PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.

## 37. Platform P6.4 notification preferences

`NotificationPreference` is private account state owned by one `User`. Its allowlisted type is
`item_comment_created`, `comment_reply_created` or, from P6.5, `mention_created`; its value is an
enabled boolean, and the database permits one row per User/type. No row means enabled, so defaults
require no backfill or read-time row creation. Permanent User deletion cascades explicit settings;
there is no PublicProfile or individual-Notification relationship.

The type preference is evaluated only when trusted discussion emission would create a new
Notification.
It never filters historical inbox rows or changes their read/source lifecycle. Disabled-period
events are not backfilled after re-enable. The domain has no global switch, delivery channel,
frequency, Item/actor mute or future-event placeholder. See
`PLATFORM_P6_4_NOTIFICATION_PREFERENCES.md` and `PLATFORM_P6_5_MENTIONS.md`.

## 38. Platform P6.5 discussion mentions

`CommentMention` is durable metadata connecting one `PublicItemComment` with one nullable mentioned
`PublicProfile`. One Comment/Profile pair is unique. `removed_at` distinguishes active from removed
relations so edit/re-add restores the same logical Mention and cannot produce repeated
notifications. Profile deletion sets the identity reference null without retaining a snapshot;
Comment/Item deletion cascades the relation.

One bounded parser reuses the canonical P4.1 handle grammar at create/reply/edit time. Only current
active profiles/accounts resolve; unknown/inactive tokens remain plain text and never resolve
later automatically. The original normalized body remains authoritative plain text. At most ten
distinct syntactic handles are accepted, duplicate occurrences represent one relation, and Mention
never authorizes any private resource or changes Follow/Feed state. See
`PLATFORM_P6_5_MENTIONS.md`.

## 39. Platform P6.6 discussion reports

`DiscussionReport` is private moderation input owned initially by one authenticated reporter
`User`. It can target only a currently renderable normal root/reply `PublicItemComment`; no
PublicProfile is required for the reporter, and a User cannot report content authored by their own
PublicProfile. One non-deleted User/Comment pair is unique. Report creation never changes the
Comment, Item, author, Activity, Notification, Mention or other social state.

The constrained reason is `spam`, `harassment_or_abuse`, `hate_or_discrimination`,
`privacy_or_personal_information` or `other`. Optional normalized plain-text details are bounded to
1,000 characters, and `other` requires details. The row preserves the exact current normalized
Comment body as immutable private moderation evidence. It deliberately snapshots no Item fields,
Media, account identity or broad PublicProfile data.

Reporter, reported author, source Comment and source Item references use nullable lifecycle-safe
relationships. Permanent erasure nulls the corresponding identity/target reference rather than
destroying the Report; the private evidence and creation time remain for the later P6.8 moderation
workflow. There is no report status/action taxonomy, queue, reader API, author notification,
automatic content action, withdrawal or public count in P6.6. See `PLATFORM_P6_6_REPORTING.md`.

## 40. Platform P6.7 community moderation capability

Community moderation is one narrow private capability on `User`: `is_community_moderator`. It is
independent from `is_catalogue_reviewer`, requires no `PublicProfile`, defaults to false for every
existing/new account and introduces no generic Role/Permission graph. The stored flag is effective
only while the User remains active and not deleted; disable suppresses it without rewriting the
assignment, reactivation restores it, revocation sets it false and permanent User erasure removes
it with the account row.

The capability is authorization metadata only. It is absent from public identity/social DTOs and
does not authorize private Items, Media, ShareLinks, another User's private state, foreign Comment
mutation or Report evidence. P6.7 provides a reusable server-side requirement and a self-only
effective-capability projection, but no role-management API, moderator directory, queue or content
action. See `PLATFORM_P6_7_MODERATION_ROLES.md`.

## 41. Platform P6.8 moderation resolutions

`DiscussionReportResolution` is the single terminal private decision for one P6.6
`DiscussionReport`. Its constrained outcome is `no_action` or `content_removed`; it also stores an
optional bounded private note, creation time and nullable internal moderator `User` reference. A
database-unique Report relationship makes resolution immutable and retry-safe. Moderator erasure
sets the reference null while preserving the decision. Resolution creates no notification, email,
SocialActivity or public moderator identity.

`PublicItemComment` gains an independent moderation-removal lifecycle marker and nullable source
resolution reference. Moderation removal is distinct from author soft deletion: an affected reply
is omitted, while an affected root becomes the same detail-free tombstone only when visible replies
require thread continuity. Author deletion remains available and retains both lifecycle facts.
Report evidence and resolution survive target deletion through the existing nullable Report
references; Notification/Mention projections become unavailable rather than leaking removed text.
See `PLATFORM_P6_8_MODERATION_QUEUE.md`.

## 42. Platform P6.9 community abuse controls

`CommunityPostingRestriction` is private temporary state for one target `User`. It records a
bounded private reason, server-controlled start/expiry, nullable imposing/revoking moderator User
references, nullable source `DiscussionReport`, and optional revocation time. Duration is chosen
from 24 hours, 7 days or 30 days. Target deletion cascades the record; moderator or Report deletion
nulls attribution/source without rewriting history. Effective state is derived from time and
revocation, not a public profile flag.

The restriction affects only public Item root/reply creation and editing. It is neither account
status nor authorization, and it leaves reading, author deletion, reporting and every Phase 4/5
domain unchanged.

`CommunityAbuseEvent` is a narrow operational ledger owned by one `User`. P6.9 introduced
`discussion_post_created`, `discussion_comment_edited` and `discussion_report_created`; M2 extends
the same privacy-safe ledger with `direct_message_sent`, `new_direct_conversation` and
`direct_message_report_created`. Same-User checks serialize on the User row and event insertion
shares the authoritative mutation transaction. It stores no body, target, IP, device, report reason
or identity snapshot. See `PLATFORM_P6_9_ABUSE_CONTROLS.md` and
`PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md`.

## 43. Platform P6.11 community-management closure

P6.11 adds no entity. It closes Platform Phase 6 after verifying that P6.1–P6.10 form one coherent,
privacy-safe community-management layer: public Item discussions with shallow structure; private
Notifications, preferences and Mentions; immutable private Report evidence; narrow community
moderator authorization; bounded terminal resolutions and audit; proportionate posting/rate
controls; and optional provider-neutral notification-email delivery.

Phase 4 effective visibility remains authoritative for current discussion and Notification
context. A Report preserves only its approved immutable evidence, moderator capability is not a
general privacy bypass, restrictions are not account bans, and delivery state is not Notification
truth. No Platform Phase 7 domain or migration was introduced. See
`PLATFORM_P6_11_DISCUSSIONS_NOTIFICATIONS_MODERATION_CLOSURE.md`.

## 44. Approved pre-production messaging and exchange model

I1 implements the optional Message-level Exchange context with `DirectMessage.context_kind` and
`DirectMessage.exchange_offer_id`. The reference uses `ON DELETE SET NULL`, so
`exchange_offer` plus a null reference is the durable historical-unavailable state. Context is
immutable, contains no copied Item/Catalogue/profile fields, and is projected from current X1
eligibility through the X2 allowlist. `DirectMessageReport` retains only context kind/state and
clears both at evidence purge; a moderation tombstone clears Message context completely. See
[`PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md`](PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md).

The 2026-10-05 owner-approved extension defines the following domain boundaries. M1 implements
the `DirectConversation` / `DirectMessage` persistence and internal operations. M2 implements the
messaging-only Block, dedicated Report/Resolution, bounded evidence-retention and account abuse
controls. M3 implements the participant-scoped HTTP and current-profile authorization boundary;
M4 implements the messaging UI; X1 implements ExchangeOffer persistence, owner control, and the
effective-eligibility policy; X2 implements contextual public Exchange projection; X3b implements
the contextual owner/Catalogue/PublicProfile/PublicItem Exchange UI. Typed message context remains
a later package:

- `DirectConversation` is one canonical unordered pair with exactly two immutable participant
  slots, not a generic participant/group model;
- `DirectMessage` is immutable required plaintext, ordered by a conversation-local sequence,
  authored through `sender_slot`, and idempotent by sender plus `client_message_id`;
- per-participant read-through sequence is monotonic; message/conversation edit, unsend and user
  delete do not exist in this extension;
- `UserBlock` is directed, but an edge in either direction prevents conversation creation and send
  in both directions. R5D also suppresses new/effective Follow, legacy Feed, Community follower
  audiences, pairwise Directory results and contact actions without deleting the Follow row; it
  remains outside canonical public Collection/Item, ShareLink, comment, Notification and Exchange
  resource-eligibility policy;
- `DirectMessageReport` owns only the approved minimal immutable evidence and
  `DirectMessageReportResolution` records its separate terminal result; evidence expires 90 days
  after resolution unless a documented legal/safety hold applies;
- `CollectionItemExchangeOffer` is an owner-controlled one-to-one row on a physical
  `CollectionItem`; row existence is intent and no price, status, note, reservation, transaction,
  or duplicate Catalogue link exists;
- public offer eligibility is derived from the live offer, owned/public/active/non-archived/
  non-deleted Item, current active canonical Catalogue link, active/non-deleted owner, and active
  public profile; parent Collection privacy is allowed and Follow/ShareLink never grants
  eligibility;
- a message has a required body and at most one optional immutable typed exchange-offer context;
  current context projection fails closed to a detail-free unavailable marker without hiding the
  conversation or message body.

R5D adds an owner-only `PublicProfile.incoming_message_policy` for **new ordinary** conversations.
`people_i_follow` requires the recipient's current effective Follow of the sender;
`any_active_profile` keeps the live-profile rule; `nobody` disables ordinary initiation. A
non-mutating lookup resolves an existing canonical conversation before reporting new-conversation
eligibility. Send rechecks live profiles, pair block, direction-specific Follow and preference under
the existing canonical User-pair transaction, so denial rolls back both conversation and first
Message. Existing participant history and send policy remain unchanged. A live exact Exchange offer
is an independently authorized contextual invitation under every ordinary preference and is still
rechecked at Send without ordinary fallback.

Permanent account erasure deletes owned offer rows and all involving block edges, nullifies live
identity/profile linkage, prevents future send, and preserves surviving-participant history through
the immutable participant/sender slots. The exact tombstones are `Deleted collector` and
`Удалённый коллекционер`; no erased handle, display name, email, or account metadata remains
reachable. Backups expire under P7.13 retention rather than per-object rewriting.

The complete invariants, evidence boundary, Wishlist deferral, OFF-by-default capability, and
implementation sequence are canonical in
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).
The implemented M1 schema, locking, idempotency, unread, erasure-slot and body-shape decisions are
recorded in
[`PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md`](PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md).
The implemented M2 directed-edge, recipient-only evidence, terminal moderation, 90-day purge/hold,
minimal audit, lifecycle-safe FK and PostgreSQL account-budget decisions are recorded in
[`PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md`](PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md).
The implemented M3 endpoint, DTO, non-disclosure, profile eligibility, pagination and transactional
rate-reservation contracts are recorded in
[`PREPRODUCTION_M3_MESSAGING_API.md`](PREPRODUCTION_M3_MESSAGING_API.md).
The implemented X1 composite ownership FK, durable stored-intent lifecycle, owner-only API,
Catalogue merge-safe behavior and canonical owner reason vocabulary are recorded in
[`PREPRODUCTION_X1_EXCHANGE_DOMAIN.md`](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md).
The implemented X2 public Offer DTO, current-state contextual endpoints, eligible-only counts,
approved Catalogue-image boundary, keyset pagination and measured query shape are recorded in
[`PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md`](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md).

## 47. C1 data lifecycle closure

Permanent User erasure is a host-authorized lifecycle operation. It nulls and timestamps every
affected `DirectConversation` participant slot before deleting the User, so immutable
`DirectMessage.sender_slot` authorship and the surviving participant's history remain valid without
a live identity link. Owned `CollectionItemExchangeOffer` rows and every involving `UserBlock` are
deleted. The private collection graph and stored objects are removed; historical Catalogue
contributor/reviewer attribution becomes nullable rather than blocking erasure. Direct-message
report identity is minimized while bounded report evidence continues under the M2 retention policy.

`ExportJob.output_kind = account_data` produces the separate private Account Data Export 1.0. It
does not broaden the Collection portable model. Portable Collection format `1.3` additively includes
`CollectionItemExchangeOffers` as physical Item ID plus intent timestamps only; all public
eligibility remains derived. See
[`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`](PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md).

## 48. COMMUNITY-4 derived Interest Graph

`InterestTerm` is a neutral stable identity `(namespace, kind, stable_key)`. `PostInterestTerm`
assigns versioned derived terms to one Post; `UserInterestSignal` assigns source-attributed derived
evidence to one User and term. Valid sources are current Collection ownership, private saved Posts,
positive reaction, authored comment/reply, and authored Post. The stored strength is an internal
bounded aggregate and is never Post/user-owned source truth.

The scale-model extractor owns Catalogue manufacturer/series/scale and prototype marque/model
knowledge, emitting only normalized terms. Community core, candidate retrieval and ranking contain
no Catalogue or vehicle fields. All derived rows may be deleted and deterministically rebuilt;
Collection/Post source data never depends on them. User erasure cascades private signals, while
Post deletion cascades Post terms. See
[`COMMUNITY_RECOMMENDATION_V1.md`](COMMUNITY_RECOMMENDATION_V1.md).

## 49. Catalogue logo operations

`CatalogueLogo` is an append-only rights/provenance-bearing asset for exactly one manufacturer,
series or configured public manufacturer-group key. It is not `CatalogueMedia`, a personal photo,
or a publication checkpoint. At most one row is active for one `(target_kind, target_key, locale_scope)`; disabled,
failed and superseded rows and their evidence remain history. Missing or unavailable artwork
never blocks Catalogue publication; visible artwork follows the locale/default rules below.

`CatalogueLogoOperation` is the durable Owner command/result for one exact activation, disable
or explicit scope clear. It binds Owner, idempotency key, command fingerprint, target, explicitly
expected active logo and (for activation) the exact expected content checksum. Activation and
disable require a logo UUID. Clear retains the observed exact-slot logo UUID when present, or
`NULL` when clearing a missing slot/default-only public preview; it never invents an asset.
An operation and any referenced logo share the same
`locale_scope` (`default`, `ru` or `en`), enforced by composite foreign keys. `default` preserves
historical language-unspecified artwork and does not assert that it contains neutral lettering.
Public RU/EN projections prefer their exact language and then `default`; they never substitute
the opposite language. Old requests without a scope remain `default`, including their command
fingerprints and default-history cursors. Activation/disable CAS operates within the exact scope.
Downgrade refuses to discard any localized asset or command history. Operation states distinguish upload,
processing, database activation, verified success, verified success with unavailable preview,
bounded failure and stale precondition. Repeating the same Owner/key/fingerprint returns the same
operation; changing the command conflicts. A stale operation never extends authorization to a
newer active logo or different bytes.

Activation validates rights and bytes, writes safe original/display objects, then atomically
disables the observed old active row and activates the new row under target serialization. Failure
before commit preserves the old active row. Preview availability is not the source of truth for
activation. Quarantine remains referenced by its `CatalogueLogo`; original/display keys are owned
by the operation and reconciliation can remove only its exact unreferenced partial writes.

The Owner-authorized 13 December 2026 clear command independently expresses “show the placeholder
for this slot”. It serializes and checks the exact active UUID (including explicit `NULL`),
disables only that active asset if present, records a completed idempotent command and an audit
event, and retains all bytes, rights evidence and prior history. Legacy disable is unchanged and
can still fall back to `default`. Clear of RU/EN blocks that language's default fallback; the
opposite language is untouched. Clear of `default` preserves exact RU/EN artwork. A newly active
exact asset wins over prior clears; a new default activation restores default fallback except
where an explicit RU/EN clear remains. No clear can authorize different bytes or bypass the
normal upload, rights and activation checks.

Activation authorization additionally snapshots the latest successful exact-slot clear UUID
under the target lock. Final cutover compares that internal snapshot as well as the expected
active asset, so a newer clear invalidates even a pending activation with expected active `NULL`.
Only a fresh upload authorization after the clear can restore artwork. Clear markers use a
database-clock timestamp strictly above the prior marker under the same lock, rather than a
transaction-start timestamp, so waiting transactions and clock changes cannot reorder generations.
Pre-snapshot authorizations retain `NULL`; an existing clear makes them stale. The snapshot is
not a client-selected authorization or public operation field, and does not change fingerprints.

Public projection retains clear tombstones even when no asset exists. An explicit clear of a
single-manufacturer overview group stops fallback to its manufacturer mark in both the overview
and manufacturer landing page. Ordinary absence and legacy disable preserve that fallback.
The target-detail `cleared` flag exposes only the exact empty-slot visibility effect, including a
clear by another Owner; another Owner's private durable command is not exposed as `latest_operation`.
Downgrade from the clear schema refuses while any clear operation history exists rather than
silently dropping the Owner's instruction or fabricating an asset UUID.
Downgrade of the activation-snapshot schema likewise refuses to discard nonempty authorization
snapshots without an explicit recovery plan.
