# Scale Model Collection — Open Questions

**Status:** Owner decision register

**Rule:** A recommendation below is not a final decision. The owner must approve
or replace it before the affected milestone exits.

This file contains only unresolved product, security and operational decisions.
AI, billing, marketplace and community/social design are excluded because they
are not MVP.

## Decisions Needed Before the Affected MVP Feature

### OQ-01 — How many collections may an MVP user have?

**Why it matters:** Ownership queries, navigation, onboarding, import targets and
wishlist conversion all need an unambiguous collection target.

Options:

1. Exactly one collection per user in MVP.
2. Multiple collections, with one required default collection.
3. Multiple collections, and every operation always asks for a target.

**Recommendation (not a decision):** Option 2. It matches the existing
one-to-many model while keeping quick-add, import and wishlist conversion usable.

**Gate:** Collection, wishlist and import API design.

### OQ-02 — Which item fields are required, and which controlled taxonomies ship?

**Why it matters:** The quick-add flow, imports, validation, filters and database
nullability cannot be implemented consistently until required fields and the
`condition`/`value_category` vocabularies are known.

Options:

1. Require only collection, item name and lifecycle; make specialist fields
   optional and allow `vehicle_type=other`.
2. Also require vehicle type, manufacturer, scale and condition.
3. Use a draft item state that can be incomplete, then require more fields before
   it becomes active.

**Recommendation (not a decision):** Option 1, with short stable taxonomies for
condition and value category that include `unknown`/`other`. This best supports
fast mobile entry and imperfect spreadsheet data.

**Gate:** Collection item schema and forms.

### OQ-02A — What is the distinction between description and notes?

**Why it matters:** Both fields appear throughout the drafts, but their intended
content, search behavior, import mapping and future publication rules are not
defined.

Options:

1. Keep both: description contains item-facing descriptive facts; notes contain
   the collector's private working/provenance text. Both remain private in MVP.
2. Merge them into one notes field for MVP.
3. Keep both as identical free-text fields with user-defined meaning.

**Recommendation (not a decision):** Option 1, with separate import/export columns
and clear form help. Any future public collection must require an explicit choice
before description is published; notes never become public automatically.

**Gate:** Collection item schema, forms, search and export mapping.

### OQ-03 — What date precision model applies outside production periods?

**Why it matters:** Acquisition, separately acquired packaging, disposition and
legacy imports may contain a day, month, year, range, approximation or only
verbatim text. A single SQL date would discard information.

Options:

1. Reuse `start`, `end`, `precision`, and `display_text` for all historical domain
   dates.
2. Use exact dates for transactions and keep approximate values only in notes.
3. Store verbatim strings only for imported dates.

**Recommendation (not a decision):** Option 1, with validation rules per
precision and ISO dates when an exact boundary is known.

**Gate:** Acquisition, packaging, disposition and import schemas.

### OQ-04 — What is the MVP ownership lifecycle and disposition policy?

**Why it matters:** The current drafts do not define allowed transitions,
reacquisition, correction of a mistaken disposition, or the meaning of an amount
for exchange/gift/lost. Those gaps can create contradictory item and history
states.

Options:

1. One ownership episode per `CollectionItem`: `owned` may transition once to a
   terminal disposition; a dedicated correction command can void an erroneous
   disposition; reacquisition creates a new personal item linked only by notes.
2. Model multiple ownership episodes so the same physical item can leave and
   later re-enter the collection.
3. Allow arbitrary lifecycle edits and rely on audit history.

**Recommendation (not a decision):** Option 1 for MVP. Map sale/exchange/gift/lost
to the matching lifecycle code, use `Disposition` as the sole exit record, allow
amount only where its meaning is explicit, and keep archive/deletion orthogonal.

**Gate:** Disposition commands, lifecycle constraints and history tests.

### OQ-05 — Is packaging singular in MVP, and what does absence mean?

**Why it matters:** Zero records, `status=none`, and `status=unknown` must not mean
the same thing. Multiple boxes/components would change forms, constraints and
future migration cost.

Options:

1. Zero-or-one `PackagingRecord`; no record means “not recorded,” `none` means
   confirmed absent, and `unknown` means the user cannot determine status.
2. One required `PackagingRecord` for every item.
3. Multiple component/packaging records from the start.

**Recommendation (not a decision):** Option 1. Defer the general `ItemComponent`
model until real collection data proves it is needed.

**Gate:** Packaging migration, API and import mapping.

### OQ-06 — Is `ItemEvent` stored, derived, or both?

**Why it matters:** Acquisition, valuation, packaging and disposition already
have authoritative records. Duplicating their values in editable timeline rows
can drift; deriving everything at query time complicates ordering and custom
events.

Options:

1. Store automatic timeline rows linked uniquely to their source record; source
   records remain authoritative, and source-less rows represent user custom events.
2. Build the timeline dynamically from source tables plus a custom-event table.
3. Store free-standing events as the authoritative history and remove specialised
   source records.

**Recommendation (not a decision):** Option 1. Enforce uniqueness of
`(source_entity_type, source_entity_id, event_type)` for derived rows and never
use a derived event as the source of business truth.

**Gate:** Timeline/event schema and transactional commands.

### OQ-07 — How are valuation corrections and “current value” selected?

**Why it matters:** “Latest valid valuation” is currently undefined when dates
tie, an entry is wrong, or valuations use different currencies.

Options:

1. Immutable valuations with an explicit supersedes/void mechanism; current value
   is the latest non-superseded valuation per currency by valuation date, then
   creation order.
2. Allow edits/deletes and treat the latest date as current.
3. Let the user explicitly select a current valuation.

**Recommendation (not a decision):** Option 1. Do not aggregate or compare
currencies without an explicit exchange-rate source.

**Gate:** Valuation schema, UI and analytics.

### OQ-08 — What makes spreadsheet import safe to retry?

**Why it matters:** Identical-looking physical items are valid duplicates, so
generic row deduplication could lose real collectibles, while retrying a partially
applied import could create accidental duplicates.

Options:

1. Apply each approved preview exactly once using an immutable import-operation
   key and one transaction (or resumable committed batches with a row ledger).
2. Deduplicate globally by selected item fields.
3. Allow every retry to reinsert rows and require manual cleanup.

**Recommendation (not a decision):** Option 1. Do not infer that two similar rows
are the same physical item; report duplicates for user review instead.

**Gate:** Import persistence and worker behavior.

### OQ-09 — What does the MVP export portability promise include?

**Why it matters:** CSV/XLSX can carry structured records and media metadata but
not the private photo binaries. “Leave without losing collection data” is
ambiguous unless photo portability is explicit.

Options:

1. MVP CSV/XLSX exports structured data and media metadata; authenticated bulk
   photo export is a separate post-MVP feature.
2. MVP also produces a downloadable archive containing originals plus a manifest.
3. Export only the currently selected table columns.

**Recommendation (not a decision):** Option 2 if operational limits permit;
otherwise approve Option 1 explicitly and expose a documented per-photo download
route. Option 3 does not meet the stated portability principle.

**Gate:** Export scope, storage cost and acceptance tests.

### OQ-10 — Which analytics are required for MVP?

**Why it matters:** “Basic analytics” currently lists more measures than the
acceptance tests define, and valuation statistics are unsafe across currencies.

Options:

1. Counts and distributions for active/lifecycle, manufacturer, scale, and
   acquisition/sale periods; valuation trends only per currency.
2. Add production-period and value-category distributions.
3. Defer all analytics until after MVP validation.

**Recommendation (not a decision):** Option 1, with no exchange-rate conversion
and no manually maintained aggregate tables initially.

**Gate:** Analytics milestone.

### OQ-11 — Which session and CSRF policy should be approved?

**Why it matters:** Cookie `SameSite`, CSRF defenses, session idle/absolute
lifetimes and reset-time revocation must be designed together and tested as one
security boundary.

Options:

1. Same-origin cookies with `SameSite=Lax`, Origin/Referer validation and a
   session-bound CSRF token required in a custom header for unsafe methods.
2. `SameSite=Strict` plus the same explicit token defense.
3. Cross-origin API cookies with a credentialed CORS allowlist and explicit token
   defense.

**Recommendation (not a decision):** Option 1. Start with a 30-day idle and
90-day absolute session lifetime for a consumer collection app, rotate on login,
and revoke all sessions after password reset; the owner may choose shorter limits.

**Gate:** Authentication implementation.

### OQ-11A — What password and verification/reset-token policy is approved?

**Why it matters:** Minimum/maximum password length, compromised-password checks,
token lifetimes and resend behavior affect account security and user experience.
The drafts currently specify only Argon2id and single-use, time-limited tokens.

Options:

1. Long passphrases: minimum 15 characters while MFA is absent, support at least
   64, no composition
   rules or forced periodic rotation, and check against known-compromised values.
2. Minimum 8 characters with upper/lower/number composition rules.
3. Delegate identity to an external provider, which conflicts with the approved
   app-managed-auth baseline.

**Recommendation (not a decision):** Option 1. Approve verification and reset
token lifetimes before implementation (a 24-hour verification token and one-hour
reset token are proposed starting values), with rate-limited resend that
invalidates or safely coexists with earlier tokens by explicit rule.

**Gate:** Registration, verification and password reset implementation.

### OQ-12 — Which image formats and limits are supported?

**Why it matters:** Mobile uploads—especially HEIC—must be balanced against decoder
support, decompression-bomb risk, storage cost and the ten-photo limit.

Options:

1. JPEG, PNG and WebP initially; reject other formats with a clear client message.
2. Also accept HEIC/HEIF and convert it in the quarantined processing pipeline.
3. Accept any format the image library can decode.

**Recommendation (not a decision):** Option 2 only if the selected decoder is
maintained and covered by security tests; otherwise Option 1. Approve explicit
byte and pixel limits before media coding.

**Gate:** Media API, worker and reverse-proxy limits.

### OQ-13 — What admin capability is actually part of MVP?

**Why it matters:** Security requires explicit, audited admin authorization, but
MVP scope defines no admin UI or support workflow. Building a broad admin panel
would leak scope and increase risk.

Options:

1. Admin role and audited narrow backend operations only; no general admin UI.
2. A minimal admin UI for account disable/session revoke/job inspection.
3. No admin role until post-MVP; operate only through database access.

**Recommendation (not a decision):** Option 1, with documented operational
commands and no direct production database editing.

**Gate:** Auth role model and production runbooks.

## Decisions Needed Before Public Launch

### OQ-14 — What are deletion, retention and account-closure rules?

**Why it matters:** Soft deletion without a purge/restore policy conflicts with
user expectations, privacy obligations, backups and audit retention.

Options:

1. Restorable soft deletion for a fixed window, followed by asynchronous purge;
   retain only legally/security-required minimal audit data.
2. Immediate purge from the live system, with normal backup expiry.
3. Indefinite soft deletion.

**Recommendation (not a decision):** Option 1, with the exact window approved
after legal review and with user-visible consequences for photos, exports and
backups.

**Gate:** Controlled delete, account closure and production launch.

### OQ-15 — Which initial production services and deployment target are approved?

**Why it matters:** The existing-VPS capacity is unknown, and reverse proxy,
object storage, backup destination, registry, monitoring and email transport
remain provider choices with geography, privacy and recovery implications. Brand,
application domain and authenticated email-sending domain also remain unset.

Options for compute:

1. Share the existing VPS only after the documented capacity/isolation audit.
2. Use a dedicated VPS from the start.
3. Use a managed application platform, which would require an architecture change.

**Recommendation (not a decision):** Choose between Options 1 and 2 only after
measuring the real VPS. Keep S3/email adapters provider-neutral, prefer a simple
reverse proxy and manual production promotion initially, and approve providers
after current availability, legal fit and restore testing are verified.

The final brand/application domain and sending domain must be approved before
production email/TLS configuration, but must not be hardcoded into persistence.

**Gate:** Staging/production deployment. Phase 0 local Docker is not blocked.

### OQ-16 — What legal/privacy baseline applies to launch markets?

**Why it matters:** The operator location, Russia/CIS audience, private photos,
seller/financial data, cookies, deletion and international providers may create
jurisdiction-specific obligations that architecture drafts cannot decide.

Options:

1. Obtain qualified legal review before external beta.
2. Limit beta to invited internal testers while review is completed.
3. Launch publicly using generic templates without review.

**Recommendation (not a decision):** Option 1; Option 2 is acceptable only for a
strictly limited non-public test. Do not use Option 3.

**Gate:** External beta/public launch.

## Deferred Post-MVP Decision

### OQ-F1 — How will a future catalogue relate to personal items?

**Why it matters:** A shared release can improve entry, but treating catalogue
fields as authoritative could overwrite personal observations or make personal
items depend on a shared record.

Options:

1. Each personal item may reference at most one `CatalogRelease`; copied fields
   are personal snapshots/overrides and never update silently.
2. Personal items inherit live catalogue fields unless explicitly overridden.
3. Use a many-to-many relationship between personal items and releases.

**Recommendation (not a decision):** Option 1. One catalogue release may be
referenced by many personal items, but the reference remains nullable and
removable; deleting/merging a catalogue record must not delete or invalidate a
personal item.

**Gate:** Post-MVP catalogue design only. No catalogue table, foreign key, API or
UI belongs in the MVP.
