# P7.13A — Backup / Restore Preparation

**Status:** REAL OFF-HOST PRE-PRODUCTION DRILL VERIFIED / LIVE SCHEDULE PREPARED BUT DISABLED

**Evidence date:** 2026-10-09 (Europe/Helsinki)
**Scope:** encrypted, coherent backup tooling plus an actual isolated restore drill against the
independent Cloud.ru repository. No live production PostgreSQL backup or host timer is claimed.

## 1. Authoritative requirement

The roadmap says:

> P7.13 — Backup / restore
>
> Production backup requirements:
>
> - encrypted PostgreSQL backups;
> - off-host storage;
> - media protection/versioning as appropriate;
> - documented retention;
> - automated verification;
> - actual restore drill.
>
> Initial private/closed-alpha targets may remain approximately:
>
> - RPO <= 24h
> - RTO <= 8h
>
> Final targets should be reviewed before broader public launch.

The offline implementation and a real independent Cloud.ru restore drill are complete. No
production database exists yet, so the reviewed live unit is installed only during external
activation and remains disabled until the deployment step rather than falsely claiming a live
backup.

## 2. Reconciliation

| Requirement | Before | P7.13A result |
| --- | --- | --- |
| PostgreSQL logical dump/restore | PARTIAL (P7.6) | COMPLETE offline; PG 18 custom dump, list validation, restore |
| Encrypted backup set | MISSING | COMPLETE offline; restic repository encryption and wrong-key test |
| Media protection | PARTIAL (primary storage only) | COMPLETE offline contract; referenced bytes included with checksums |
| Independent off-host storage | MISSING | VERIFIED by INFRA-2B against a real private Cloud.ru repository |
| Retention/scheduling | MISSING | IMPLEMENTATION READY; policy and timer template, not activated |
| Automated verification | MISSING | COMPLETE offline; manifest, checksums, `restic check --read-data` |
| Actual restore drill | MISSING | COMPLETE against fresh isolated DB and bucket |
| Real post-activation restore proof | MISSING | COMPLETE for the authoritative pre-production checkpoint; live scheduling deferred |

No conflict was found with P7.6, P7.7, P7.9, or P7.12. Their role and credential boundaries are
preserved.

## 3. Data classification and protection

Included in every coherent set:

- PostgreSQL application data, including users, collections, Catalogue state, moderation state,
  BackgroundJobs and delivery state;
- retained private `Media` originals and current derivatives referenced by PostgreSQL;
- retained `CatalogueMedia` originals and current derivatives referenced by PostgreSQL.

Irreplaceable data are PostgreSQL state and accepted user/Catalogue originals. Derivatives are
reproducible, but the initial closed-alpha set includes them to reduce recovery time; the drill also
proves a representative derivative can be regenerated from its restored original. Quarantine,
abandoned uploads, expired import sources, expired export archives, caches, logs, container images,
and temporary work files are excluded. Their existing lifecycle/expiry jobs remain authoritative.

P7.7 production bucket versioning remains OFF. Backups do not silently defeat normal application
deletion: a deleted object may exist in time-limited encrypted historical snapshots until retention
expires. Any future legal erasure request needs an operator assessment of applicable backup
retention; immutable Object Lock is not enabled.

## 4. Format, coherence and integrity

`infra/backup/backup_tool.py` opens a PostgreSQL repeatable-read, read-only transaction, exports its
snapshot, reads schema revision/counts/object references from that snapshot, and runs PG 18
`pg_dump --format=custom --snapshot`. Referenced immutable/server-controlled S3 keys are copied into
the same staging set. A versioned JSON manifest records:

- format version and backup ID;
- UTC creation time, application commit, and Alembic revision;
- database dump path, byte size, SHA-256 and aggregate logical counts;
- each object's logical class, opaque source key, byte size, SHA-256, content type and backup path.

A `COMPLETE` marker is written only after staging succeeds. Restic then encrypts and uploads the set,
`restic check --read-data` reads the repository data, and only then is a protected freshness-status
file atomically updated. A failed or partial attempt is never reported as verified. The backup uses
an exclusive non-blocking lock, restrictive temporary paths, bounded secret reads and cleanup on
exit. Crash-left tool staging is removed under the exclusive lock before the next backup/restore;
operators must also clear the protected work volume during incident recovery if the scheduler never
runs again. No passwords appear in command arguments; PostgreSQL uses a temporary mode-0600
passfile.

This is not a transactionally atomic snapshot across PostgreSQL and S3. The database snapshot is
authoritative: objects referenced by it are copied afterward, and a deletion race fails the set
instead of publishing success. Objects created after the snapshot wait for the next daily set.
Retained keys are server-controlled and treated as immutable for their logical version; restore
reconciliation catches missing/extra inventory and checksum differences. This bounded model is
appropriate to closed alpha without adding write downtime or a distributed snapshot protocol.

The implementation uses restic 0.19.1, pinned by image digest. Its official documentation covers
[S3-compatible repositories](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html),
[backup](https://restic.readthedocs.io/en/stable/040_backup.html),
[repository checking](https://restic.readthedocs.io/en/stable/045_working_with_repos.html),
[restore](https://restic.readthedocs.io/en/stable/050_restore.html),
[retention](https://restic.readthedocs.io/en/stable/060_forget.html), and
[repository encryption](https://restic.readthedocs.io/en/stable/070_encryption.html) (accessed
2026-09-25). The repository password is separate from all provider credentials.

## 5. Storage and failure domains

Cloud.ru Evolution Object Storage now supplies the S3-compatible restic repository in an
account/provider and operational failure domain independent of the primary Yandex Object Storage
bucket and production VPS. A second bucket in the same primary account would not have been
sufficient. `compose.backup.contract.yaml` accepts the destination endpoint/region/repository and
separate credentials without vendor coupling. The maintenance container joins the private database
network plus a dedicated egress-capable backup network; PostgreSQL remains only on the private
database network.

The original offline proof used three real Garage 2.3 HTTP/S3 servers with independent volumes:

1. source primary media;
2. backup destination (**OFF-HOST SIMULATION**, not actual off-host protection);
3. empty restore target.

That simulated destination denied anonymous list, read, and write. INFRA-2B subsequently verified
the same private-destination contract and real encrypted recovery against Cloud.ru. Production
backup-destination credentials need only repository-prefix read/write/list/delete required by
restic retention; source credentials should be read-only for protected object keys. Neither
credential is an application runtime/admin key.
Ordinary provider durability is not backup immutability. Object Lock/WORM is not selected for closed
alpha because it complicates privacy deletion and retention; activation should instead use a separate
account/security boundary, narrowly scoped credentials, provider deletion protection/versioning if
compatible with tested pruning, and an independently escrowed repository password. A compromised
destination credential is rotated with overlap and verified repository access; suspected deletion or
tampering triggers `check --read-data` and restore from another retained independent copy if one exists.

## 6. Encryption and secrets

Restic supplies client-side authenticated repository encryption; the destination does not receive
plaintext dumps or media. Transport to future external endpoints must use verified HTTPS. P7.9's
host-file model adds these mode-0600 values under `/etc/omaverstas/secrets/`:

- `backup_repository_password` (locally generated, independently escrowed);
- `backup_source_s3_access_key` / `backup_source_s3_secret_key` (provider-issued read scope);
- `backup_destination_s3_access_key` / `backup_destination_s3_secret_key` (provider-issued backup scope);
- the existing migration password, mounted only into migration/backup tooling.

Losing the repository password makes every snapshot unrecoverable. Before activation, the operator
must store a second protected recovery copy outside the production VPS and outside the backup
repository. Routine password rotation uses `restic key add`, records the nonsecret restic key ID and
rotation date in the operator record, verifies access with the new password, stores/escrows it, then
removes the old key. Retained snapshots remain readable through the new password because this replaces
a password-wrapped access key to the same repository master key; it does **not** re-encrypt already
stored data under a new master key. If a repository password and a repository copy may both have been
compromised, the safe response is a newly initialized repository with a new master key, a verified new
backup/restore, and retirement of the old repository after its retention/legal need is resolved.
Provider credentials rotate independently with overlap, verified read/write/check access, and
old-credential revocation. Neither procedure is automated here.

## 7. Schedule, retention and capacity

The activation-ready timer runs once daily at 02:15 local host time with up to 15 minutes jitter and
`Persistent=true`. One verified set per 24 hours supports the approximate `RPO <= 24h` target. The
tool applies one policy group by host (the per-set backup-ID tag must not split retention groups):

- 7 daily snapshots;
- 4 weekly snapshots;
- 6 monthly snapshots;
- prune only after a successful new backup and full repository check.

Restic can retain both the oldest and newest snapshot while those calendar rules cover only one
current period. The offline test verifies that documented behavior and grouping, rather than adding
an unsafe custom deletion rule merely to force one same-day snapshot.

The latest verified timestamp is written to `/state/latest.json`; `status` exits unsuccessfully when
it is missing, invalid, unverified, or older than 24 hours. P7.12 should alert on that result, command
failure, repository-check failure, backup volume growth and destination capacity/billing signals.

The initial set is a full logical database/object inventory, while restic deduplicates unchanged
bytes. Operators must measure real database size, referenced-object bytes, repository growth and
backup duration after activation. Schedule and retention do not guarantee RPO if the command is not
running or verification is failing.

## 8. Restore runbook and fail-closed rules

Restores are operator actions, never application/API actions.

1. Put the deployment in a declared recovery/maintenance state; stop API and worker writers.
2. Identify a verified snapshot using `snapshots` and run `repository-check`.
3. Provision a **new empty** database and **new empty** private object bucket.
4. Supply independent restore credentials and an exact confirmation string
   `RESTORE:<database>:<bucket>`.
5. Run `backup restore --snapshot <id>`; source and restore names must differ.
6. The tool verifies format, completion marker, all SHA-256 values, dump readability and supported
   Alembic revision before writing.
7. It restores PostgreSQL, uploads objects, re-reads every restored object, compares counts/revision,
   and reconciles DB object references with the manifest.
8. Start API and worker against the isolated targets; run health and representative media checks.
9. Only after approval may P7.14/P7.18 switch traffic. Preserve the failed source for investigation.

The tool refuses a nonempty database or bucket, same source/target resources, mismatched confirmation,
wrong repository key, missing object, checksum mismatch, unsupported manifest/revision, or repository
corruption. It never drops, truncates, migrates, or resets a target automatically. Restore credentials
are explicit and are not normal API/worker secrets.

## 9. Offline restore-drill evidence

Command:

```bash
python3 scripts/p7_13_backup_restore_smoke.py
```

The disposable drill migrates a source PostgreSQL 18 database to the current `20261006_0046`, creates synthetic
private/Catalogue records and eight real PNG/WebP objects, produces an encrypted set, and restores to
a separately named empty PostgreSQL database and empty Garage bucket. It verifies:

- anonymous backup list/read/write denial;
- successful backup, full repository data check and <=24-hour freshness;
- wrong encryption key failure;
- database schema/counts and DB↔object inventory reconciliation;
- byte-for-byte restored object SHA-256/size;
- backend readiness and current worker availability on restored state;
- application-level original retrieval and actual image-pipeline derivative regeneration;
- missing-object and unsupported-manifest rejection;
- daily retention grouping; and
- deliberate encrypted-pack corruption detection.

The final local run completed in 227.298 seconds. Its first verified set took 5.656 seconds and held a
310,668-byte PostgreSQL dump plus eight referenced objects totalling 954 bytes; the encrypted restic
repository occupied 46,856 bytes across six S3 objects at that point. Restore and complete DB/object
reconciliation took 3.211 seconds: 3.080 seconds for PostgreSQL and 0.086 seconds for media transfer,
with the remainder spent validating the set. Those fixture measurements prove the mechanism, not an
eight-hour production RTO: real data volume, network throughput, provider behavior, operator response
and DNS/traffic cutover are absent. A real post-activation drill must remeasure DB restore, media
restore, validation and service-recovery phases independently.

## 10. Activation checklist

Do not activate until the owner authorizes provider resources and cost:

1. provision an independent private S3-compatible repository/bucket;
2. block public access and create least-privilege source-read/destination-backup credentials;
3. generate and independently escrow the restic repository password;
4. install protected P7.9 host files and nonsecret `/etc/omaverstas/backup.env` settings;
5. validate Compose and run one manual backup plus `repository-check`;
6. restore that snapshot into empty isolated DB/bucket targets and complete app/worker/media smoke;
7. enable and inspect the systemd timer;
8. connect freshness/failure/capacity signals to activated P7.12 transport;
9. record repository, region, retention, measured sizes/times, operator and drill date without secrets;
10. repeat a real isolated restore at least quarterly and after material backup/tool/provider changes.

The included service/timer files are examples and are not enabled by this package. Both the tool's
external-command timeout and the systemd unit bound a run to four hours; S3 connections/reads use
bounded SDK timeouts/retries. A timeout fails the run, removes normal staging in `finally`, and does
not advance freshness.

## 11. Operator commands

Production-style backup (after activation):

```bash
docker compose -f compose.secrets.contract.yaml -f compose.postgres.contract.yaml \
  -f compose.backup.contract.yaml --profile maintenance run --rm backup backup
```

Replace the final command with `status`, `snapshots`, or `repository-check` for read-only checks.
Restore requires the restore-only variables/secrets described above and an explicit snapshot/target;
those are intentionally absent from the routine production contract.

## 12. Boundaries and handoff

- P7.13A itself created no production/off-host provider, account, bucket, secret, timer or
  scheduler. INFRA-2B later activated the independent Cloud.ru repository for the authoritative
  pre-production recovery set; the live-production timer remains disabled.
- No schema migration was added by P7.13; the current repository Alembic head is `20261006_0046`.
- Manual development database and media storage are never referenced by the smoke harness.
- P7.14 now requires a verified backup for every deploy, at most one hour old for schema changes,
  and requires independent off-host evidence, which INFRA-2B now supplies for the authoritative
  pre-production set. It treats restore as a reviewed last resort, never an arbitrary destructive
  schema downgrade.
- P7.18A now supplies deployment/cutover/rollback orchestration and consumes this restore drill;
  only the deployed-host rollback rehearsal remains activation pending.
- P7.12 owns activated monitoring/alert delivery.
- P7.8 remains external-activation pending; P7.14 is now closed without activating this repository.

This package now has real independent pre-production recovery evidence; it is not evidence that a
nonexistent production database already has scheduled backups.

## INFRA-2B activation delta (2026-10-09)

Cloud.ru Evolution Object Storage is the verified independent destination. Real host evidence covers
private list/write/read/delete, encrypted snapshot import, wrong-key rejection, retention dry-run,
`restic check --read-data`, corruption detection and deletion, exact 4,556-object restore, schema
0041→0046 migration, and isolated backend/worker smoke without Yandex or Garage. See
[INFRA-2B — Independent off-host backup activation](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md).

The final INFRA-2 freshness closure extends the same format with an explicit `full_bucket` scope.
It backed up and independently restored the current 5,978-object / 4,504,476,548-byte corpus with
no exclusions, including all illustration candidates, while retaining the historical Cloud
snapshot. The restored 0041 data migrated to current head 0046 and passed isolated backend/worker
smoke with Messaging/Exchange OFF.

## C2 schema/privacy delta (2026-10-06)

A representative 0046 dataset was dumped and independently restored with identical Conversation,
Message/context, Block, DM Report/Resolution, ExchangeOffer and export-job counts; Alembic remained
0046 and the I1/C1 checks/FKs survived. Account Data Export bundles under `exports/...` are
regenerable 24-hour artifacts and are intentionally outside durable object inventory; PostgreSQL
job metadata, owner authorization, READY/storage-key and expiry checks remain authoritative, so an
old byte cannot become newly downloadable after restore.

Because no independent post-snapshot erasure record exists, off-host activation now also requires
an append-only separate-failure-domain journal containing only erased User UUID, time and operation
ID. Any historical restore stays non-public with feature/email/jobs OFF until journal replay,
expired-export cleanup and privacy validation complete. The verified Cloud.ru drill does not claim
live production scheduling for a database that does not yet exist.
