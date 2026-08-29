# Platform P2.10b — Explicit Tag Import

## Closure status and boundary

P2.10b is complete. It adds private personal Tags to the P2.10a shared XLSX/CSV pipeline without a
second parser, preview store, apply engine, migration, Tag-domain change, search redesign, or export
version change. Platform P2.10 is therefore closed; P2.11 has not begun.

## Source grammar and normalization

One explicitly selected source column maps to `Tags`. Each nonblank line in the cell is one Tag
display name. Commas and semicolons are ordinary name content and are never separators. XLSX line
breaks and quoted multiline CSV fields feed the identical format-neutral normalizer. Import calls
the P2.9 `normalize_tag_name` helper: NFC display cleanup remains case/punctuation preserving, while
NFKC plus casefold supplies owner identity. Blank lines are ignored, equivalent identities within a
row collapse with an advisory issue, invalid names block, and more than 50 unique Tags blocks the
Item. No field can imply Tags; Category and Characteristics remain separate concepts.

## Frozen preview and decision summary

Preview performs no Tag writes. Each accepted row freezes either:

- `existing`: reviewed Tag UUID plus normalized identity and owner-visible display; or
- `planned_new`: the first deterministic imported display spelling plus normalized identity.

The owner-scoped complete summary, independent of row pagination, lists existing definitions to
reuse, planned definitions to create, invalid names, normalized duplicates, counts, and affected
source rows. At most 10,000 distinct Tag decisions may be summarized in one import; this high
service-level bound prevents a permitted tabular source from producing unbounded review metadata.
The Tag plan is part of `ImportRow.normalized_json` and therefore the approved preview hash. Apply
never reparses the raw cell.

## Atomic apply, races, and stale review

Apply builds one transaction-local resolution map per normalized identity. Reviewed existing Tags
are owner-locked by UUID and must retain their normalized identity; deletion or identity-changing
rename returns `IMPORT_TAG_PREVIEW_STALE`, rolls back everything, clears approval, and requires a new
preview. A display-only/case change with the same identity is safe. Planned definitions are inserted
with PostgreSQL owner/normalized conflict protection; if another transaction created the identity
after preview, apply locks and reuses that winner. The first reviewed import spelling is used only
when this apply creates the definition.

Tag definitions, CollectionItems, Acquisition, Packaging, Categories, Characteristics, and
CollectionItemTag assignments commit or roll back together. Same-job repeat apply creates nothing.
Result counts mean:

- `tags_created`: distinct definitions inserted by this apply;
- `tags_reused`: distinct reviewed-existing or concurrently resolved definitions referenced;
- `tag_assignments_created`: CollectionItemTag rows inserted.

Imported assignments immediately participate in the existing Collection and owner-wide Tag filters
and dynamic usage counts. Portable export stays `1.1` and readable export remains display-oriented;
both naturally include committed imported definitions/assignments.

## UX, privacy, and verification

The existing Transfer workspace exposes Tags for XLSX and CSV, compact complete decision counts and
lists, per-row reuse/create text, Tag-specific blocking/advisory issues, actionable stale-review
recovery, and completion counts. Text states do not rely on colour, multiline/Unicode content wraps,
and the P2.10a narrow mapping layout remains usable at phone widths. EN/RU system copy is synchronized;
user Tag names are unchanged across locales.

Preview metadata is private to the authenticated owner. Owner-safe composite foreign keys protect
assignments, and import audit events contain counts/identifiers rather than Tag names. Focused tests
cover shared grammar, Unicode normalization, punctuation, limits, dry-run preview/regeneration,
XLSX/CSV parity, reuse/create, multi-row reuse, idempotency, atomic rollback, concurrent creation,
stale delete/rename, same-identity display changes, search, export, frontend review, localization,
and phone overflow.

Tag inference, existing-Item merge, fuzzy deduplication, Tag colors/hierarchy/merge, portable restore,
photo import, presets, and P2.11 remain deferred.
