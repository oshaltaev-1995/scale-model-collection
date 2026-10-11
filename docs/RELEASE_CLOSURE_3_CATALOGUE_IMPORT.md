# RELEASE-CLOSURE-3 Catalogue Import

This runbook closes the Catalogue-content tail of P7.17 without replacing the production database
or manufacturing Catalogue rows. It is intentionally a one-time, fail-closed projection of the
verified prepared Catalogue checkpoint into an otherwise empty production Catalogue domain.

## Authoritative source

The source is the independently verified `final-1042` checkpoint created on 2026-10-04:

- backup ID: `20261004T181009Z-db66d3f6`;
- application commit: `fc441a16cb75443adb3564fb913c330be8d31d48`;
- source Alembic revision: `20261004_0041`;
- PostgreSQL custom archive size: 5,455,731 bytes;
- archive SHA-256: `e3ca56ec336d45084850c9db0629176a746328a07ceeb4f147b5ce4f615376b9`;
- restic snapshot: `6202566934b573d19a09e3c4e3caded300909961aa7346b5e9a75ecf5be2fe37`.

Its retained verification evidence proves an independent PostgreSQL restore, a full restic
`check --read-data`, 1,042 Catalogue items, 1,271 Catalogue media rows, 3,393 derivatives, 1,042
covered illustration plans and 798 active approved prototype illustrations. Those values are
derived from the checkpoint; the importer does not insert or pad to a hard-coded product target.

## Bounded projection

Run `scripts/release_closure_catalogue_import.py export` against the checkpoint's `database.dump`
and `manifest.json`. The exporter invokes `pg_restore` in data-only, one-table-at-a-time mode and
accepts only its fixed Catalogue allowlist. It writes owner-only tab-delimited COPY files plus a
checksummed manifest.

The projection preserves the stable UUIDs, source-record identities, provenance, item/media
relationships, illustration plans, jobs, attempts and references from the canonical corpus. It
does not include accounts, sessions, Collections, collection items, user Catalogue workflows,
audit events or background jobs. Historical submitter/reviewer IDs on Catalogue media and
illustration jobs are changed to `NULL`; current schema FKs explicitly allow that historical
attribution to disappear without deleting shared Catalogue content.

The projected active media set is 4,524 object keys: 1,131 active originals and 3,393 derivatives.
Before database import, `verify-storage` must find every one of those exact keys in the verified
current Yandex production-bucket inventory. It performs no storage writes and does not copy or
delete Yandex or Garage objects.

## Production safety contract

Before import:

1. require clean, digest-pinned release state and both feature flags explicitly false;
2. require production Alembic revision `20261010_0051`;
3. require every allowlisted target table to be empty;
4. retain a successful pre-import production PostgreSQL/object backup status;
5. validate bundle hashes, owner-only permissions, table order, source backup identity and media
   inventory coverage.

Import uses the migration role, `SERIALIZABLE` isolation, a transaction-scoped advisory lock,
bounded lock/statement timeouts and PostgreSQL COPY. The whole Catalogue projection either commits
or rolls back. It refuses an occupied Catalogue, an unexpected schema revision, missing columns,
broken constraints, mismatched row counts, incomplete illustration coverage or duplicate source
identities. It compares `users`, `public_profiles`, `collections`, `collection_items`, `sessions`
and `export_jobs` before and after the transaction and fails if any count changes. Evidence is
written root-only and contains counts and stable release/checkpoint identities, not credentials or
private payloads.

After import, keep the canonical Catalogue in production, take a fresh off-host backup, and retain
the prior live snapshot. Never restore this historical full database over production.

## P7.17 acceptance

Database reconciliation must prove the imported counts, all FKs, no duplicate canonical source
identities, no unexpected orphan rows, representative manufacturers/models/scales, approved
illustration links and unchanged unrelated production counts. Live acceptance then covers EN/RU
browse, pagination/filter/search, representative detail, public illustration rendering,
Catalogue-linked Quick Add and backlink for a controlled account, the existing manual-item path,
mobile/desktop rendering and relevant backend/edge logs. Only disposable smoke-created Collection
data may be cleaned up; the shared Catalogue remains.

P7.18 is independent of this data import. Its previously completed deployed edge rollback remains
valid because this procedure neither changes an application image nor downgrades/restores the
production schema.
