# Platform P2.9 — Private User Tags

## Status and boundary

Complete on 2026-08-29. P2.9 adds one durable private user-Tag vertical slice without changing the
CollectionItem identity/lifecycle model, Category, Characteristics, history/timeline, frozen
Collector Cabinet language, photo architecture, or import grammar. Tags are personal organization
metadata, not Catalogue facts, public hashtags, or social discovery.

## Persistence and normalization

`tags` stores UUID, owner, display name, normalized identity and timestamps. Display names are NFC,
trimmed, whitespace-collapsed, case-preserving, punctuation-preserving, Unicode/Cyrillic-safe,
control-character-free, and limited to 100 characters. The persisted identity applies NFKC and
Unicode `casefold`; pathological expansion beyond 400 characters is rejected. PostgreSQL uniquely
constrains `(owner_user_id, normalized_name)`, so concurrent equivalent creation settles as one
success and one stable `TAG_NAME_CONFLICT`.

`collection_item_tags` stores owner, Item UUID, Tag UUID and assignment timestamp. Its primary key is
the Item/Tag pair. Composite cascading foreign keys to `(CollectionItem.id, owner)` and `(Tag.id,
owner)` prohibit cross-tenant assignments. Item purge or Tag hard delete removes assignments only;
Tag definitions survive Item purge, while Items survive Tag deletion. Assignments otherwise survive
role, disposition, archive, soft delete and restore changes and create no history/audit events.

## Private API and search

`GET|POST /api/v1/tags` and `PATCH|DELETE /api/v1/tags/{tag_id}` provide deterministic owner-scoped
definition CRUD and grouped live `usage_count`. `GET|PUT /api/v1/items/{item_id}/tags` reads or
atomically replaces at most 50 unique assignments. The command locks the owned Item, validates and
locks every owned Tag, diffs rows so retained assignment timestamps survive, and returns the
authoritative ordered set. Foreign and guessed identifiers remain non-disclosing.

Collection and owner-wide search accept at most 20 repeated `tag_ids`. One correlated,
owner-qualified `EXISTS` predicate per distinct ID gives AND semantics without joins, duplicate
Items, inflated totals, or changed P2.8 ordering/pagination. Unknown or foreign Tags match zero.
Tags are deliberately excluded from free-text `q`.

## Cabinet UX, privacy, and localization

Item View shows assigned display names as wrapping text chips. The existing Edit workspace contains
a separately saved progressive disclosure for semantic checkbox selection, explicit inline Tag
creation, authoritative Save/Cancel, and compact personal definition management with usage counts,
rename, and hard delete. Used-Tag deletion confirms that assignments—not Items—will be removed.
Errors and pending/success states stay local to Tags and do not block Overview, Acquisition,
Packaging, Characteristics, photos, or history.

Collection and Home reuse the P2.8 filter surfaces. Draft/applied state resets pagination, Collection
switching retains the user-scoped selection, and multiple selections are labelled as AND. Result
cards remain compact. Controls use native checkboxes/buttons, labelled inputs, alerts/polite status,
keyboard/touch operation and wrapping for 360 px and long Cyrillic content. EN/RU system strings are
synchronized; user Tag content is never translated.

## Export, tests, and deferrals

Portable export advances from `1.0` to `1.1`. All-data scope exports every Tag including unused
definitions plus assignments for exported Items. Selected-Collection scope exports only referenced
Tags and assignments. The existing sheets, photos, manifest protections and `1.0` meaning remain
intact. Readable EN/RU XLSX adds a display-only Tags column and retains formula safety.

Focused integration coverage exercises normalization/collisions, concurrency, CRUD, usage,
assignment replacement/timestamp retention, tenant isolation, lifecycle persistence, search AND
composition, migration constraints/round-trip, and export scope/formula safety. Angular coverage
exercises Item assignment/create/Cancel, Collection/Home request shaping, reset and Collection
continuity; localized production and responsive mocked checks cover the user surfaces.

P2.10 owns explicit Tag import. Colors, hierarchy, aliases, merge, Tag archive, bulk selection,
public Tags, Catalogue taxonomy, and result-card Tag inflation remain deliberately absent. P2.3a and
P2.3b semantics are unchanged.
