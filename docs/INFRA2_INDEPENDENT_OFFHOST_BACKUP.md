# INFRA-2B — Independent off-host backup activation

**Status:** CURRENT FULL-CORPUS CLOUD.RU DRILL VERIFIED / LIVE PRODUCTION SCHEDULING DEFERRED

**Evidence date:** 2026-10-09 (Europe/Helsinki)
**Scope:** activate the existing P7.13 encrypted backup/restore contract against a private Cloud.ru
Evolution Object Storage bucket. This package does not deploy the application, start the public
edge, or enable Messaging/Exchange.

## 1. Reconciliation and failure domains

The existing P7.13 backup format remains authoritative: one PostgreSQL custom dump, an explicit
object scope, SHA-256 and content-type metadata, a completion marker, and a client-side-encrypted
restic snapshot. The normal scope remains the complete set of retained objects referenced by the
database snapshot. The final INFRA-2 freshness closure uses the same format with the explicit
`full_bucket` scope so the independently recoverable set also includes every current non-DB object.
INFRA-2B does not introduce a second backup format.

The intended failure domains are now:

```text
Selectel production VPS
    != Yandex Object Storage primary media
    != Cloud.ru Evolution Object Storage encrypted restic backup
```

Cloud.ru recovery is tested into new local isolated PostgreSQL and Garage containers. The restore
does not contact Yandex, the original Garage service, an original PostgreSQL service, or the
original extracted source directory.

## 2. Cloud.ru contract

The official Cloud.ru documentation defines the S3 endpoint as `https://s3.cloud.ru`, the region as
`ru-central-1`, and the API access identifier as `<tenant_id>:<key_id>` (the documented dot separator
is also provider-supported, but this package uses the colon form). See Cloud.ru's
[API-key contract](https://cloud.ru/docs/s3e/ug/topics/api__api-key) and
[AWS CLI / endpoint configuration](https://cloud.ru/docs/s3e/ug/topics/tools__aws-cli).

The nonsecret repository form is:

```text
s3:https://s3.cloud.ru/<private-backup-bucket>/restic
```

The actual bucket name is host configuration rather than source-controlled policy. SigV4 and
path-style addressing are used by the connectivity verifier, matching the existing provider-neutral
S3 posture.

## 3. Secret and configuration installation

`scripts/infra2b_install_backup_credentials.py` is the only credential installer for this package.
It requires root and a real TTY, accepts Tenant ID, Key ID, Key Secret and a new restic password
without echo, confirms both sensitive values, and never accepts them on argv. It atomically creates:

```text
/etc/omaverstas/secrets/backup_destination_s3_access_key  root:root 0600
/etc/omaverstas/secrets/backup_destination_s3_secret_key  root:root 0600
/etc/omaverstas/secrets/backup_repository_password        root:root 0600
/etc/omaverstas/backup.env                                root:omaverstas 0640
```

The parent secret directory remains root:root 0700. The nonsecret configuration contains endpoint,
region, bucket, repository URL and protected file paths only. Existing Yandex
`s3_access_key`/`s3_secret_key` files are reused as the future P7.13 source-read mount; no duplicate
credential copy is made. The installer refuses replacement so rotation remains a separately
reviewed operation. A second protected copy of the restic password must be escrowed outside the VPS
and outside Cloud.ru before production reliance.

## 4. Destination and repository verification

`scripts/infra2b_backup_destination.py smoke` proves authenticated bucket metadata/list, create-only
write to a cryptographically random temporary key, full-byte read and SHA-256 equality,
delete/absence, and anonymous list/read denial. Cloud.ru's documented `PutObject` header set does
not include `If-None-Match`, so collision avoidance relies on the 128-bit random key rather than an
unsupported conditional header. Its unique `infra2b-smoke/` object is removed even after a failure.
An anonymous operation is considered denied only after a definitive HTTP 4xx response. A successful
anonymous operation fails activation, while transport errors and 5xx responses remain inconclusive
and also fail activation rather than being mistaken for privacy evidence.
The bounded `cleanup-smoke` operation deletes and verifies only the dedicated
`infra2b-smoke/` prefix, allowing residue from an interrupted smoke attempt to be removed without
touching the canonical `restic/` repository.

The existing `infra/backup/backup_tool.py` initializes restic repository version 2 idempotently. It
now reports the exact snapshot ID after every backup, supports a bounded `import-snapshot` operation,
and exposes a nondestructive retention dry-run. Import reads a selected, already verified local
restic snapshot and copies it through restic into the new repository, re-encrypted by the Cloud.ru
repository key. Because restic creates repository lock files even for snapshot discovery, the
read-only checkpoint repository is first copied to disposable local work storage. Restic locks only
that writable staging copy; the source checkpoint remains mounted read-only and is never altered.
The staging copy is removed after import. The operation does not upload a restic repository
directory as opaque files.

Intentional corruption is proved only against a unique temporary
`restic/infra2b-corruption-*` repository. One temporary pack is changed, `restic check --read-data`
must fail, and the exact temporary prefix is deleted. The canonical `restic/` repository is never
corrupted for a test.

## 5. Historical activation drill source

No production PostgreSQL service is deployed on the VPS, so INFRA-2B must not claim a live
production database backup. The strongest coherent pre-production source is the durable verified
`final-1042` P7.13 checkpoint, with Backup ID `20261004T181009Z-db66d3f6`, source snapshot
`6202566934b573d19a09e3c4e3caded300909961aa7346b5e9a75ecf5be2fe37`, 4,556 referenced objects and
2,128,470,643 object bytes. Before import, the drill verifies the checkpoint's full
`CHECKSUMS.sha256`; it never modifies or deletes the checkpoint.

That snapshot contains schema `20261004_0041`. The isolated drill first proves a faithful 0041
restore and exact manifest reconciliation, then runs the current candidate's normal Alembic chain
to `20261006_0046` before starting isolated backend and worker smoke. This preserves historical
truth while proving current-code recovery.

## 6. Restore drill and retained evidence

`scripts/infra2b_cloud_restore_drill.py` performs one bounded root-run orchestration:

1. full checkpoint checksum validation;
2. Cloud.ru private read/write/list/delete smoke;
3. idempotent import and `restic check --read-data`;
4. wrong-repository-password rejection;
5. restore to a fresh internal-only PostgreSQL database and Garage bucket;
6. PostgreSQL count and referenced-object size/SHA-256/content-type reconciliation;
7. Alembic migration from restored 0041 to current 0046;
8. isolated backend readiness and worker availability smoke with
   `SMC_MESSAGING_EXCHANGE_ENABLED=false`;
9. nondestructive retention-policy dry-run;
10. temporary-repository corruption detection and exact-prefix cleanup.

The compose project publishes no ports. The drill deletes its isolated containers, networks,
volumes and disposable secrets. A root-only aggregate result is retained under
`/var/lib/omaverstas/backup-activation/evidence`; credentials, object keys and private rows are not
included.

## 7. Retention, privacy and production boundary

The accepted retention policy remains 7 daily, 4 weekly and 6 monthly snapshots, grouped by host.
Activation first uses a dry-run; it does not prune the only verified Cloud.ru snapshot. Normal
scheduled backups may enable the existing post-success `forget --prune` only after the production
database/application exists and monitoring is active.

Historical snapshot bytes remain time-bounded rather than rewritten per erasure. Cloud.ru activation
does not complete the separate append-only, integrity-authenticated, independent-failure-domain
erasure journal. Every post-erasure restore stays privacy-quarantined with public traffic, email,
jobs and Messaging/Exchange OFF until journal replay, expired-export cleanup and privacy validation
have passed.

The backend/worker production-image CVE gate also remains separate and uncleared. Domain, DNS, TLS,
Brevo, public edge, Closed Alpha and Community Network work are outside INFRA-2B.

## 8. Later live-production handoff

After PostgreSQL and the application are deployed, the normal provider-neutral maintenance service
will create coherent live sets directly from the private database and Yandex source using
`compose.backup.contract.yaml`. Before relying on its schedule, operators must independently escrow
the restic password, activate monitoring, run a fresh real backup and restore drill, and preserve
the erasure-journal gate. The current pre-production import is real off-host disaster-recovery
evidence; it is not a claim that a nonexistent production database is already scheduled.

## 9. Verified Cloud.ru activation evidence

The operator installed the real credentials directly on `omaverstas-prod`; no credential value was
returned to Codex. The private destination smoke passed authenticated list/write/read/delete,
round-trip SHA-256, anonymous denial and exact temporary-object cleanup. A residue from one failed
permission-propagation smoke was subsequently deleted by the bounded `infra2b-smoke/` cleanup, which
reported one deletion and an empty prefix.

The verified source was Backup ID `20261004T181009Z-db66d3f6`, original snapshot
`6202566934b573d19a09e3c4e3caded300909961aa7346b5e9a75ecf5be2fe37`. Restic copied and
re-encrypted it as Cloud.ru snapshot
`ee05084ba587ec5ba5e45da4e7834465a8fb43f2bbac353297f903ea1a39113f`. The complete drill took
311.457 seconds. Wrong-key access failed, the retention policy dry-run made no destructive changes,
`restic check --read-data` passed, and corruption of a temporary repository was detected before its
prefix was deleted.

Independent restore used no source dependency and recovered schema `20261004_0041`, 1,042
CatalogueItems, 4,556 referenced objects and 2,128,470,643 object bytes. Exact size, SHA-256 and
content-type reconciliation passed. The normal Alembic chain reached `20261006_0046`; isolated
backend readiness and worker availability passed with Messaging/Exchange OFF. Database restore took
71.63 seconds, media restore 67.619 seconds and full restore verification 169.96 seconds.

Root-only aggregate evidence is retained at
`/var/lib/omaverstas/backup-activation/evidence/infra2b-restore-drill.json` as root:root 0600 beneath
a root:root 0700 directory. Post-drill cleanup left zero containers, no failed systemd units and no
application listener; only loopback DNS and SSH 22 remained. UFW, key-only/root-disabled SSH,
Docker/containerd and swap remained healthy. This verified the historical checkpoint and Cloud.ru
mechanism; the full-corpus freshness closure below supersedes it as the current authoritative
pre-production recovery set.

## 10. Full-corpus freshness closure

The final pre-deployment source is the current coherent local PostgreSQL state plus the complete
current Garage bucket. PostgreSQL contains 1,042 CatalogueItems at schema `20261004_0041`; the
normal recovery migration chain is expected to reach repository head `20261006_0046`. The object
scope is explicitly `full_bucket`: **5,978 objects / 4,504,476,548 bytes**. There are no exclusions.
In particular, all 1,349 objects beneath `catalogue-illustration/candidates/` are protected; the
closure neither declares them rebuildable nor silently drops them.

Backup ID `20261009T170459Z-3b83e150` was created in a new durable checkpoint at
`/Users/olegshaltaev/Backups/oma-verstas/current-full-corpus/checkpoint-20261009T170441Z`. Its local
source snapshot is
`badcb93f4b63eb54492bc6517f8aa905a9d3507c1a9feb507864238703b58f25`. Backup creation completed
full object size/SHA-256/content-type verification and `restic check --read-data`; the final host
`CHECKSUMS.sha256` also passed locally and again after transfer to the VPS. The historical
`final-1042` checkpoint was not modified or deleted.

The operator-run root-only Cloud drill imported and re-encrypted that snapshot as
`cc2acdf3897dae66e817164e8a6bdbc9f0c8f40b42ee01da573e369e16172116`. A fresh isolated restore
recovered exactly 5,978 objects / 4,504,476,548 bytes with `object_scope=full_bucket`; exact manifest
size, SHA-256 and content-type reconciliation passed. PostgreSQL restored at `20261004_0041` with
1,042 CatalogueItems and then migrated through the normal chain to `20261006_0046`. Isolated backend
readiness and worker availability passed with Messaging/Exchange OFF. The drill used no source
dependencies, rejected the wrong repository key, performed a nondestructive retention dry-run,
detected corruption in a disposable repository, and completed in 521.43 seconds.

Cloud snapshot enumeration returned two snapshots and asserted that both the fresh snapshot and the
previous historical snapshot
`ee05084ba587ec5ba5e45da4e7834465a8fb43f2bbac353297f903ea1a39113f` remain present. No prune ran.
Yandex and Garage were not modified by the closure. Root-only aggregate evidence is retained at
`/var/lib/omaverstas/backup-activation/evidence/freshness-20261009/infra2-freshness-restore-drill.json`.
This is current pre-production recovery evidence, not live production scheduling or permission to
start domain, DNS, TLS, public edge, or application deployment work.
