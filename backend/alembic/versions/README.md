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
