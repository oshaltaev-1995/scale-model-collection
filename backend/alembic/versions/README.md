# Migration Revisions

Phase 0 intentionally contained no schema revision. Phase 1 migration
`20260822_0001_phase1_identity.py` is the first reviewed application migration.

It creates only users, onboarding collections, sessions, verification/reset tokens,
background jobs, audit events, and auth rate limits. Its downgrade removes Phase 1 data
and is therefore a local/test rollback aid, not an approved production recovery action.
