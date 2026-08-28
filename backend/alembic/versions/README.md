# Migration Revisions

Phase 0 intentionally contained no schema revision. Phase 1 migration
`20260822_0001_phase1_identity.py` is the first reviewed application migration.

It creates only users, onboarding collections, sessions, verification/reset tokens,
background jobs, audit events, and auth rate limits. Its downgrade removes Phase 1 data
and is therefore a local/test rollback aid, not an approved production recovery action.

Phase 2 adds `20260823_0002_phase2_collections_items.py`. It preserves the Phase 1
revision and introduces multiple-collection metadata, physical personal items,
collection-scoped categories and characteristics, acquisition, and packaging.
Lifecycle disposition, archive, deletion, media, catalogue, and analytics tables are
deliberately absent.

Phase 3 adds `20260823_0003_phase3_history_lifecycle.py`. It preserves both earlier
revisions and introduces valuation, disposition, and custom-event history plus archive,
recoverable-delete, and purge scheduling state. It adds no media, wishlist, import/export,
analytics, global-catalogue, AI, billing, marketplace, or community persistence. Its
downgrade is a destructive local/test aid, not an approved production rollback action.

Phase 4 adds `20260823_0004_phase4_private_media.py`. It preserves all earlier revisions and
introduces private item-media/derivative metadata, processing state, quota/primary invariants,
and cleanup bookkeeping. Image bytes remain in private object storage. It adds no wishlist,
import/export execution, analytics, catalogue, AI, billing, marketplace, or community data.

Phase 5 adds `20260823_0005_phase5_wishlist.py`. It preserves all earlier revisions and adds
only the user-scoped wishlist aggregate, optional target collection, exact desired-price pair,
and one-to-one fulfilment provenance. It adds no import/export, analytics aggregates,
catalogue, AI, billing, marketplace, or community data.

Phase 6 adds `20260823_0006_phase6_import_export.py`. It preserves all earlier revisions and
adds owner-scoped import operations/frozen preview rows plus export artifact metadata. Source
workbooks, generated ZIP files, and original photos remain in private object storage.

Phase 7 adds `20260823_0007_phase7_analytics_indexes.py`. It adds only measured owner/date/state
indexes for canonical analytics queries. It adds no analytics table, cache, event store, catalogue,
AI, billing, marketplace, or community persistence.

Platform P2.1 adds `20260828_0009_p2_1_collection_domain.py`. It preserves every existing
collection/item identifier while backfilling persistent owner-scoped Unicode slugs, adding
collection archive timestamps and supporting indexes, and changing import/export collection
references from destructive cascades to restrictive history-preserving foreign keys.

Platform P2.3a adds `20260828_0010_p2_3a_item_persistence.py`. It preserves every existing
item/history identifier, allows fulfilled Wishlist provenance to survive final item purge, and
database-enforces the canonical historical-date and Acquisition/Packaging currency shapes.
