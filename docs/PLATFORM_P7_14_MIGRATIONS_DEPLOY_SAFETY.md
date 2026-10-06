# P7.14 — Migrations and Deploy Safety

**Status:** CLOSED (offline mechanism; no production deployment was performed)

**Evidence date:** 2026-09-25 (Europe/Helsinki)
**Next package:** P7.15 — Admin recovery

## 1. Purpose and authoritative requirement

P7.14 defines and rehearses the deployment safety contract for the initial one-host Docker Compose
topology. It is not the final P7.18 production deployment runbook and does not activate any host,
domain, provider, credential, monitoring transport, or off-host backup repository.

The roadmap says exactly:

> P7.14 — Migrations and deploy safety
>
> Define safe deployment procedure:
>
> 1. predeploy backup;
> 2. migration review;
> 3. deploy;
> 4. health checks;
> 5. smoke tests;
> 6. rollback procedure.
>
> Avoid irreversible migration patterns without explicit review.

## 2. Reconciliation

| Requirement | Starting state | P7.14 result |
| --- | --- | --- |
| Controlled migration | PARTIAL (P7.6) | One migrator, dedicated credential and explicit preflight retained |
| Verified backup gate | PARTIAL (P7.13A) | Freshness/verification/independence policy integrated |
| Migration review | MISSING | Upgrade-only operation scanner plus mandatory human checklist |
| Worker drain | COMPLETE (P7.10) | Reused; no second shutdown system |
| Health gates | COMPLETE/PARTIAL (P7.11) | Readiness and exact worker heartbeat are success gates |
| Functional smoke | MISSING | Bounded synthetic authenticated/API smoke added |
| Rollback policy | PARTIAL | Explicit code/downgrade/restore decision tree |
| Deploy exclusion | MISSING | Host-local non-blocking lock spanning every phase |
| Production activation | MISSING by design | Strict mode remains non-ready until independent backup activation |

No conflict was found. The implementation composes existing contracts rather than adding a remote
deployment platform, migration table, maintenance UI, broker, service mesh, or new application
schema.

## 3. Candidate and immutable release identity

A candidate is one locally available Git commit SHA. `deploy_ops` rejects non-SHA input, an
unresolvable commit, and a dirty checkout. Build/CI eligibility still requires the repository's
locked backend/frontend dependencies, clean lint/type/test/build/audit gates, Compose parsing, one
Alembic head, `alembic check`, and deployed configuration validation. Production images/static
assets are built before cutover and identified by the commit (preferably an immutable registry
digest plus commit metadata); mutable `latest` alone is not a release or rollback identity.

The protected host-side deployment record should contain release SHA/digest, from/to schema,
phase timings, migration review class, backup ID/status, safe result category and operator. It must
not contain secrets, database URLs, private data, signed URLs, backup keys, or environment dumps.
Retain the immediately previous known-good image/metadata for bounded rollback; do not retain an
unbounded image archive.

## 4. Predeploy backup policy

Every application deployment requires verified backup evidence. A code/frontend/edge-only release
may use a fully verified set no older than 24 hours. A schema-changing deployment requires a newly
verified set no older than one hour. Failure, invalid JSON, incomplete verification, future/stale
timestamp, failed encryption/repository verification, or `within_rpo != true` blocks deployment.

Strict production mode additionally requires `independent_off_host == true`. P7.13A's isolated
Garage destination is accepted only in offline rehearsal and is reported as
`verified_offline_simulation`; it can never make strict production green. Any irreversible change
also requires restore tooling/key availability through the P7.13 bounded verification plus an
explicit restore-plan reference. The tool does not decrypt an entire set merely to test a key.

Therefore the deploy procedure is implemented, but **real off-host predeploy backup activation is
pending**. No production schema-risking deploy is authorized today.

## 5. Migration review and current audit

`scale_model_collection.deploy_safety` parses the `upgrade()` body only. Downgrade bodies are
audited separately as rollback evidence; their deliberate drops must not falsely classify a safe
forward addition as destructive. The scanner records operation names and conservative flags:

- `REVERSIBLE`: additive tables/columns/indexes/constraints with no suspicious operation;
- `CONDITIONALLY_REVERSIBLE`: raw SQL, binds/backfills, constraint/index removal, rename, non-null
  transition, or other operation requiring human review;
- `IRREVERSIBLE`: table/column drop or type rewrite/data-loss pattern.

Heuristics never replace review. Every migration review covers upgrade and downgrade code, locking,
row/table rewrite, index build, defaults/backfills, nullable transitions, constraint validation,
foreign keys, raw SQL, measured table size/duration, compatibility with old API/worker and queued
payloads, and the rollback target. A long or blocking change needs a release-specific plan and
migration-session `lock_timeout`/`statement_timeout`; the tool does not impose unsafe global values.

At closure, the 41 historical upgrades classify as 33 reversible and 8 conditionally reversible;
none contains an upgrade-time table/column drop or type rewrite under the scanner. Conditional
cases use constraint replacement, data/backfill/raw SQL, bind access, or non-null transitions.
Historical downgrades commonly drop feature structures and are not assumed production-safe.
History was not rewritten.

An irreversible candidate cannot pass ordinary preflight. It requires both explicit operator
approval and a named verified restore plan. The review artifact is operator JSON, mode 0600, and
contains no credentials or application rows.

## 6. Compatibility and expand/contract

Prefer expand/contract:

1. expand with nullable/additive schema understood during old/new process overlap;
2. deploy compatible code and run bounded backfill separately where needed;
3. observe the compatibility window;
4. contract only in a later explicitly reviewed release.

P7.10 allows an old worker to finish a claimed job while a new worker starts, so schema and payload
review must include that overlap. Incompatible worker changes stop claims and use the existing
60-second application drain/70-second container grace before migration. API traffic may remain for
short backward-compatible changes; incompatible changes require an explicit bounded maintenance
cutover. Closed alpha prioritizes correctness over elaborate zero-downtime machinery.

P7.11 currently requires an image's exact Alembic head. Consequently, a code-only rollback is the
reliable immediate path when schema is unchanged. After a schema migration, the prior image is not
presumed ready merely because SQL appears additive; review must prove its readiness/schema contract
accepts the new revision. Otherwise the rollback class is restore/redeploy, not blind old-image
startup. P7.18 may formalize a future one-release compatibility range, but P7.14 does not weaken the
exact-head gate.

## 7. Preflight, locking, and credentials

Run from the candidate backend environment:

```bash
uv run python -m scale_model_collection.deploy_ops \
  --release <COMMIT_SHA> \
  --current-revision <DATABASE_REVISION> \
  --backup-status <PROTECTED_LATEST_JSON> \
  --output <PROTECTED_REVIEW_JSON>
```

Add `--strict-production` only for real production admission. It is correctly non-green until the
off-host P7.13 gate is active. The command resolves the single repository head, rejects unknown,
ahead, branched or disconnected database revisions, derives the exact forward path, audits only
those migrations, validates backup evidence and reports approvals, gates, and rollback class. It
does not connect to or mutate the database, migrate, restart a service, or accept arbitrary shell,
Compose, migration, or backup commands.

One operator deploy holds a mode-0600 host-local `flock` from precheck through success/rollback
decision. Contention fails immediately. A stale file is harmless after process exit because the
kernel lock, not file existence/PID guessing, is authoritative. Only a trusted operator may remove
an unused file after confirming no lock holder.

Exactly one explicit migration container receives P7.9's migration password file. API/worker never
receive it, and the migrator never receives runtime/provider/admin credentials. Alembic is not
called by API/worker startup and `stamp` is not an ordinary deploy operation. Release, backup and
file paths are validated/passed as argument arrays; there is no shell `eval`, secret argv, `set -x`,
or config dump.

## 8. Deployment sequence and success gates

The explicit state machine is:

```text
PRECHECK -> BACKUP -> DRAIN (when required) -> MIGRATE
 -> START NEW RELEASE -> API READINESS -> WORKER (when changed)
 -> BOUNDED SMOKE -> COMMITTED
```

Any failed phase becomes `FAILED`; it cannot skip forward to committed. Component change review
determines necessary replacements: frontend-only does not restart worker or run Alembic; code-only
still validates schema; backend/worker changes replace those components; edge changes revalidate
real routing. A schema-changing release runs one migrator before new incompatible processes.

New backend traffic waits for `/health/ready`, not liveness. A changed worker must have its own
fresh P7.10 `running` heartbeat and be eligible to claim. Frontend publication happens only with a
compatible API. Nginx must reach the actual backend and preserve failure; an internally healthy but
edge-unreachable candidate fails.

The bounded P7.14 smoke uses synthetic data only and checks edge/root, liveness/readiness, current
worker heartbeat, login/session, collection read and Catalogue read. Existing storage/media suites
cover private grants; P7.17 owns the complete deployed registration/profile/feed/discussion/
notification/media matrix. A health pass cannot compensate for a failed functional smoke.

## 9. Rollback decision tree

- **A — code failure, unchanged/backward-compatible schema:** restore previous immutable code,
  then rerun readiness, worker gate when applicable, edge and functional smoke.
- **B — migration fails transactionally before completion:** halt; keep/reinstate old release;
  inspect actual revision and data. Never stamp success.
- **C — migration succeeds and previous image is explicitly compatible with that revision:** code
  rollback may proceed, followed by all gates.
- **D — destructive/incompatible schema or data damage:** stop writers and follow the verified
  P7.13 restore decision. Never auto-downgrade.
- **E — external provider incident unrelated to release:** keep core DB/code state and handle the
  provider incident; do not destroy good application data.

Schema downgrade is used only after explicit proof it is safe and necessary. Restore is a last
resort, not the response to every smoke failure. P7.18 owns exact production incident/cutover/
restore commands and a real rollback rehearsal.

## 10. Offline rehearsal and evidence

`python3 scripts/p7_14_deploy_safety_smoke.py` uses a uniquely named disposable PostgreSQL/Garage/
Mailpit/API/worker/Nginx project. It upgrades the real previous head `20261003_0040` to
`20261004_0041`, preserves a synthetic row, proves PostgreSQL transactional DDL removes a deliberate
failed fixture, starts the actual application/worker/edge, checks readiness and heartbeat, performs
synthetic registration/activation/login plus collection/Catalogue reads, proves DB-outage failure
and recovery, and gracefully replaces the worker. It tears down only its own volumes and writes
sanitized evidence under ignored `.artifacts/`.

Unit fixtures prove additive/destructive/raw-SQL/non-null classification, stale/unverified backup
rejection, strict independent-backup rejection, irreversible approval/restore requirements,
ordered success, health/smoke failure blocking, and concurrent lock exclusion. A review-only
destructive fixture is never added to Alembic history. The real P7.13 drill already proves bounded
restore; P7.14 consumes its contract rather than duplicating the full corruption drill inside every
deploy rehearsal.

## 11. Closure verification

The focused deploy-safety suite passed, including the real `0040 -> 0041` path and P7.13
`verified_at` status contract. The isolated deployment rehearsal passed every recorded gate. The
P7.13 encrypted backup/restore/corruption drill passed again in 222.788 seconds. Backend regression
passed 625 tests with two expected Mailpit-gated skips; the opt-in Mailpit pair passed. Frontend
format, i18n (1804/1804), lint, 249 unit tests under the bounded one-worker setting, both sequential
localized builds, and 108 Playwright responsive/accessibility cases passed. Ruff, strict MyPy,
Compose parsing, Markdown links, secret hygiene, `git diff --check`, one Alembic head, isolated
`alembic check`, npm production audit and Python audit passed. Python audit found no known
vulnerability; the local project itself is expectedly not a PyPI package.

The normal developer stack was read only. Its counts remained 2 Users, 4 Collections, 162
CollectionItems, 990 CatalogueItems, 9 Media, 260 CatalogueMedia, 311 succeeded BackgroundJobs,
zero other job states and zero NotificationEmailDeliveries. Its intentionally unmodified local
database remains at `20261003_0040`; the repository and every isolated candidate deployment have
the sole supported head `20261004_0041`. P7.14 never upgraded/downgraded the manual database.

## 12. Security, boundaries, and activation

Operator artifacts/logs are owner-only and allowlist release, revision, phase, timing and safe
category. They exclude secrets, private data and exception payloads. Release IDs are Git SHAs;
database revisions come from Alembic; no user-controlled migration path, Compose file, endpoint or
shell fragment is accepted. Images and releases contain no `.env.production`, backup password,
provider key, TLS key or DB password.

P7.8 and P7.12 remain external-activation pending. P7.13 remains off-host-activation pending.
P7.15 now supplies a separate host-only audited recovery CLI; it does not run inside deploy
preflight or bypass the migration state machine. P7.17 production smoke and P7.18 final
deploy/rollback were not started by P7.14.
No production host, provider, domain, DNS, secret, database, bucket, certificate or email service
was created or changed. No Alembic migration was added; the head remains `20261004_0041`.

## 13. P7.18 handoff

P7.18A now binds these gates to exact host paths, digest-pinned artifacts, Compose files, cutover
commands, protected deployment history and an offline two-release rollback rehearsal while
preserving the one-migrator, P7.9 least-secret, P7.10 drain, P7.11 readiness and P7.13 restore
contracts. Independent backup, the public host, P7.17 and the deployed-environment rollback drill
remain activation gates. See `PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md`.

## 14. C2 real historical path (2026-10-06)

The read-only 0041 final-1042 checkpoint was restored to an isolated database and migrated through
0042, 0043, 0044, 0045 and 0046 in 1.71 seconds with transactional DDL and no observed competing
blocker. CatalogueItems stayed 1,042, illustration-plan coverage 1,042/1,042 and active approved
prototype illustrations 798; new feature tables were empty and `alembic check` was clean. Future
deployment is backup -> one migrator -> current code/schema with the feature OFF -> smoke -> later
explicit activation. Downgrade remains a development test, not routine post-activation rollback.
