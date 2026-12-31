# P7.6 — Production PostgreSQL

Status: **CLOSED** (offline contract; no production database has been provisioned).

## Purpose and authority

The authoritative roadmap says:

> Configure:
>
> - dedicated credentials;
> - backup strategy;
> - migration procedure;
> - connection limits;
> - reasonable PostgreSQL memory settings;
> - storage monitoring.
>
> Do not expose PostgreSQL publicly.

P7.1 defines one private PostgreSQL authority for the modular monolith, including durable jobs.
P7.2 recommends initial colocation on a 4-vCPU/8-GiB/80-GB host, with a 1.5-GiB database memory
budget, one backend process and one worker. P7.3 supplies fail-closed environment identity. P7.5
leaves the edge as sole public ingress. P7.6 defines and tests the database unit; it does not
provision a host, create real credentials, perform live migrations or implement off-host backups.

## Reconciliation and decision

| Concern | Before P7.6 | P7.6 contract |
| --- | --- | --- |
| PostgreSQL | 18.6 Alpine local/automation, loopback published for development | 18.6 Alpine production-style unit, private internal-only network, no host port |
| Roles | development role owns schema and application traffic | separate fixed `smc_runtime`, `smc_migration`, local-only `postgres` administrator |
| SQLAlchemy | default pool with pre-ping | API 5+5, worker 3+2, five-second pool wait, pre-ping |
| Migrations | explicit Alembic command, runtime URL | one explicit migration runner with dedicated URL, NullPool |
| Backup | strategy in deployment docs, no tested P7.6 mechanism | private custom-format `pg_dump`, structural check and isolated restore smoke |
| Monitoring | P7.2 sizing only | aggregate size query and operating thresholds; alerts deferred to P7.12 |

The physical PostgreSQL placement remains the P7.2 **initial colocation recommendation**, not a
purchase. It accepts one host failure domain. A remote/managed DB would require verified PostgreSQL
TLS and a placement re-review; internal Docker networking here is private but not encrypted. No
Redis, broker, DB split, replication cluster or public DB admin UI is added.

## Deployment unit, storage and access

`compose.postgres.contract.yaml` is a source-controlled, secret-free production-style contract,
not a complete deployable production Compose. It pins the official `postgres:18.6-alpine` image
and persists PG18 data under `/var/lib/postgresql` in a dedicated named volume. It publishes no
ports and attaches only to an `internal: true` database network. Backend/worker/migration clients
must join that private network; a container's `localhost` is not the DB service. The normal
production URL must name the internal DB service, not a host-published loopback port. P7.9 supplies
real role credentials and P7.14 composes the complete deployment.

`infra/postgres/pg_hba.conf` permits peer-authenticated local `postgres` administration, SCRAM-SHA-256
for the two application roles from directly attached network peers, and rejects all remaining
connections. It contains no trust rule. The bootstrap revokes PUBLIC access to the dedicated DB
and to the `postgres`/`template1` databases; the runtime role receives only CONNECT on the dedicated
DB, schema USAGE, table CRUD and sequence use. It cannot create a database, role, extension or
schema object, and cannot bypass RLS or become a superuser. The migration role owns the DB/schema
and creates objects. Its default privileges grant runtime access to future tables/sequences. New
objects created by a *different* owner require an explicit grant review. No application path uses
the `postgres` administrator. A separate backup role is deferred: the initial logical dump uses
the migration owner in an operator-only context. A monitoring role is deferred to P7.12.

The bootstrap hook is non-destructive and rerunnable: it creates missing roles/DB, reasserts
ownership/grants, and never drops the database or rewrites existing role passwords. Credential
rotation is P7.9 work. Password files are supplied externally; bootstrap and backup do not put
passwords in CLI arguments, SQL files or logs. URLs for special-character passwords are built
with SQLAlchemy's `URL.create`, not string concatenation. The offline wrapper is test tooling;
production API/worker now construct **only** the runtime URL from the runtime password file, while
the sole migration runner constructs its URL from `SMC_DB_MIGRATION_PASSWORD_FILE`. The old URL
compatibility wrapper is restricted to isolated P7.6 test databases.

P7.9 resolved Linux file-backed Compose mount ownership: host role-password files remain 0600
inside a 0700 host directory. The root-stage entrypoint copies them into a container-only tmpfs,
sets 0400/postgres ownership, then runs the official entrypoint. The offline P7.6 smoke now passes
with 0600 host fixtures. See [P7.9](PLATFORM_P7_9_PRODUCTION_SECRETS.md).

## Connection, memory and durability budget

| Component | Pool size | Overflow | Maximum physical connections |
| --- | ---: | ---: | ---: |
| One backend process | 5 | 5 | 10 |
| One worker process | 3 | 2 | 5 |
| One Alembic runner | NullPool | — | 1 |
| Operator/backup allowance | — | — | 6 |
| Safety margin | — | — | 25 |
| PostgreSQL superuser-reserved slots | — | — | 3 |
| PostgreSQL ceiling | — | — | **50** |

The December 2026 web release uses two 10-connection API pools. With the same
worker, migration, operator and reserved slots, the margin becomes 15 connections.
Its production Compose overlay allows ten seconds for API pool checkout during
bursts. The five-second default remains in effect for the background worker and
environments without that override.

The backend and worker default separately to these values; settings can be overridden within
validated small bounds (`SMC_DB_POOL_SIZE` 1–10, `SMC_DB_MAX_OVERFLOW` 0–10,
`SMC_DB_POOL_TIMEOUT_SECONDS` 1–30). Any extra process multiplies the pool budget and needs
recalculation before deployment. Five-second pool timeout bounds local exhaustion. Existing
`pool_pre_ping` lets a pooled client reconnect after DB restart. Alembic uses NullPool and never
shares web/worker credentials. No pool-recycle churn is added. The offline smoke both exhausts a
1-slot SQLAlchemy pool in one second and reaches the PostgreSQL connection cap, then recovers.

The 1.5-GiB PostgreSQL container cap has `shared_buffers=256MB`, `work_mem=4MB` per operation,
`maintenance_work_mem=128MB`, `effective_cache_size=768MB` (planner hint, not allocation), and
`shm_size=256m`. These are conservative starting values under P7.2's 8-GiB shared host budget;
they are not a general tuning prescription. `max_connections=50`; PostgreSQL's default WAL/checkpoint
and durability behavior is retained (`fsync=on`, `full_page_writes=on`, autovacuum on). The
dedicated DB is UTF-8 and server timezone UTC. No extension is required by current Alembic
migrations, and no collation redesign is attempted. `log_statement=none` and
`log_min_error_statement=panic` avoid recording sensitive SQL literals during bootstrap; P7.12
must design safe operational/slow-query telemetry. A low global statement timeout is intentionally
not imposed on imports, exports or migrations; transaction/session hygiene stays with the existing
service layer. P7.14 should review a migration lock timeout per release.

## Controlled migrations and failure behavior

1. Verify private DB reachability, expected current revision and exactly one repository head.
2. Confirm the pre-migration backup prerequisite and independent storage protection.
3. Run **one** Alembic invocation as `smc_migration`, never from web/worker startup.
4. Verify final head (`20261003_0040`) and `alembic check` before rolling out compatible web/worker
   artifacts.
5. On nonzero migration exit, stop deployment and diagnose; do not reset the DB or pretend success.

For a deployed environment Alembic refuses a missing migration URL or one that does not use
`smc_migration` on the same host/database as the runtime URL. The offline smoke upgrades a fresh
database and a populated database from previous head `20261002_0039`. It checks data preservation.
PostgreSQL transactional DDL is used where migrations permit it, but historical downgrades may be
data-destructive. Application rollback is distinct from reviewed DB downgrade or backup restore.
P7.14 owns deployment ordering and rollback automation.

## Backup, restore and storage monitoring

`infra/postgres/backup.sh` makes a timestamped, owner-only custom-format logical dump using
`pg_dump`, refuses overwrite, validates nonempty output and runs `pg_restore --list`. Its artifact
contains private user data: never commit, publish or place it in a public CI artifact. The offline
smoke restores into a separate, disposable DB, checks Alembic head and synthetic data. This
proves the mechanism, **not** the P7.13 production restore drill. The test deletes its dump and
unique Compose volume when complete. P7.13A now supplies encrypted scheduling/retention tooling and
an actual isolated database/media/application restore drill. Its separate Garage destination was
only an off-host simulation: independent repository activation and recurring real drills remain
required; a volume or same-host snapshot is not a backup. See
`PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`.

`infra/postgres/size.sql` reports only aggregate DB and top relation/index bytes. P7.2 measured
the manual DB at 31,504,063 bytes (30.0 MiB) and budgeted 15 GB host disk for PostgreSQL/WAL/growth
inside an 80-GB starting host. Operating review triggers: local disk above 70%, DB connections
above 70% of 50, sustained host RAM above 70%, repeated swap, or WAL/DB growth that threatens
backup duration or the 15-GB budget. P7.12 must wire alerts for DB availability, connections,
autovacuum lag, transaction age, volume free space, WAL growth, backup freshness and job queue
health. P7.6 does not install monitoring. Do not store irreplaceable PGDATA in a disposable
container layer or treat a retained Docker volume as off-host recovery.

## Reproducible offline verification

From the repository root with Docker available:

```sh
python3 scripts/p7_6_postgres_smoke.py
```

The script generates unique high-entropy temporary credentials (including URL-reserved
characters), a unique `smc-p76-*` Compose project, an internal network, three test-only DBs and a
private temporary backup directory. It inspects Compose for absent published DB ports; checks
SCRAM/no-trust, wrong-password refusal, restricted roles, UTF-8/UTC, active memory/connection and
durability settings; runs fresh/populated migrations, Alembic drift, default privileges, CRUD/DDL
denial, pool and server connection exhaustion, backup/restore, aggregate size reporting, named
volume recreation and a live pooled reconnection after restart. It always tears down **only** its
generated project/volume. It never touches the normal manual DB, Garage, Mailpit or media store.

Unit tests cover special-character URL encoding, role rejection and bounded pool settings. Full
backend/frontend/Playwright and security gates remain closure regressions. No application schema
migration or manual data write is part of P7.6; one Alembic head remains `20261003_0040`.

## Activation and ownership boundary

Before any real use: provision the chosen host/volume (P7.2/P7.14), inject separate real DB
secrets (P7.9), confirm private network and no external `5432` reachability (P7.16), initialize
roles/DB, verify an off-host-backup path (P7.13), run one controlled migration (P7.14), confirm
head and backend/worker connectivity, then wire readiness (P7.11) and disk/DB alerts (P7.12).
P7.7 object storage, P7.8 email, P7.10 worker reliability and later production smoke remain
separate packages. No P7.7 work was started here.

PostgreSQL behavior references (accessed 2026-09-19): [official PostgreSQL 18 resource
settings](https://www.postgresql.org/docs/18/runtime-config-resource.html), [host authentication
rules](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html), [password
authentication](https://www.postgresql.org/docs/18/auth-password.html), and the [official Docker
image documentation](https://github.com/docker-library/docs/blob/master/postgres/README.md).
