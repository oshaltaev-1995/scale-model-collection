# INFRA-2 — Production object storage migration and backup foundation

**Status:** STORAGE MIGRATION AND INDEPENDENT RECOVERY DRILL VERIFIED

**Evidence date:** 2026-10-09 (Europe/Helsinki)
**Scope:** prepare and prove an exact, reversible migration from the current private Garage corpus
to the already provisioned private Yandex Object Storage bucket, then verify independent recovery
through INFRA-2B. This package does not deploy the application publicly or enable a live backup
schedule for a nonexistent production database.

## 1. Reconciled architecture

The application already has one provider-neutral `S3ObjectStorage` boundary. PostgreSQL stores
opaque object keys, not Garage URLs or provider object identifiers. The adapter uses SigV4,
path-style addressing, exact-key five-minute signed POST uploads, short-lived signed GET reads,
private SDK reads/writes/copies/deletes, and external bucket management in production. Yandex
Object Storage therefore requires configuration and live compatibility proof, not a domain or
schema redesign.

The live bucket inventory, rather than an assumed list of database references, is the migration
authority. Known application namespaces are:

- `quarantine/`, `originals/`, and `derivatives/` for private physical-item media;
- `catalogue-media/quarantine/`, `catalogue-media/originals/`, and
  `catalogue-media/derivatives/` for contributed Catalogue media;
- `catalogue-illustration/candidates/` for illustration-factory candidates;
- `imports/` for private import sources;
- `exports/` for time-bounded collection/account export artifacts.

The migration copies every object returned by a complete source-bucket listing, including a future
or currently unknown prefix. This is intentionally broader than P7.13's coherent backup set, which
contains PostgreSQL-referenced retained originals and derivatives but excludes transient artifacts.

## 2. Production target and configuration

The production target is the private `omaverstas-production-media` bucket at
`https://storage.yandexcloud.net`, region `ru-central1`. The bucket is externally provisioned,
STANDARD class, limited to 50 GB, default-encrypted by the selected Yandex KMS key, and currently
has versioning OFF. The application keeps `SMC_S3_MANAGE_BUCKET=false`; it must not change bucket
policy, CORS, encryption, lifecycle, or access controls at startup.

The tracked `.env.production.example` contains only the endpoint, region, bucket and protected file
paths. The two real runtime values remain root-owned mode-0600 files:

```text
/etc/omaverstas/secrets/s3_access_key
/etc/omaverstas/secrets/s3_secret_key
```

Compose mounts them read-only as `/run/secrets/...` into backend and worker only. Development and
automation continue to use their isolated Garage services. `SMC_MESSAGING_EXCHANGE_ENABLED=false`
remains an explicit API/worker activation brake.

Provider evidence used for this contract is the official Yandex documentation for the
[S3 API](https://yandex.cloud/en/docs/storage/s3/),
[bucket access and endpoint model](https://yandex.cloud/en/docs/storage/concepts/bucket),
[KMS-backed server-side encryption](https://yandex.cloud/en/docs/storage/tutorials/server-side-encryption),
[object conditional writes](https://yandex.cloud/en/docs/storage/s3/api-ref/object/upload), and
[Object Storage roles](https://yandex.cloud/en/docs/storage/security/). Live acceptance still has
to prove the configured account, bucket and KMS behavior.

## 3. Secret installation

`scripts/infra2_install_storage_credentials.py` is an interactive, fail-closed helper. It accepts
secrets only through non-echoing terminal prompts, confirms the secret key, rejects redirected
stdin, validates `/etc/omaverstas/secrets` as root:root 0700, writes root:root 0600 files, and refuses
replacement. Rotation is deliberately a separate reviewed operation. The Access Key ID is treated
as secret under the existing production contract.

For migration only, the same helper can install a separate source Garage pair as:

```text
/etc/omaverstas/secrets/infra2_source_s3_access_key
/etc/omaverstas/secrets/infra2_source_s3_secret_key
```

These source credentials are never application runtime credentials. Neither pair belongs in shell
arguments, environment values, Compose output, Git, chat, or migration reports.

## 4. Migration and verification tool

`scripts/infra2_storage_migration.py` has six bounded operations:

1. `smoke` verifies authenticated metadata/list, create-only write, full-byte read, server-side
   copy, signed POST/GET compatibility, default KMS encryption, anonymous list/read denial, delete,
   and cleanup under a unique `infra2-smoke/` prefix.
2. `inventory` performs a complete paginated listing and downloads every object to compute actual
   SHA-256, byte size and content type. It records encryption metadata as evidence but never treats
   ETag as a content checksum.
3. `migrate` reads each source object again, detects source drift, uses a create-only conditional
   target write, and re-reads the target bytes. Correct existing targets are skipped; a mismatched
   existing target blocks the run without overwrite. Concurrency is bounded to 1–8 workers.
4. `compare` independently inventories the target and proves an exact key/size/SHA-256/content-type
   set match. Its mismatch report exposes only truncated SHA-256 key identifiers.
5. `summarize` emits only count/byte aggregates for allowlisted application namespaces so a live
   delta can be reconciled without printing opaque object keys. Inventory and migration emit one
   aggregate progress record per 100 completed objects.
6. `reconcile-listing` compares the complete post-freeze key/size listing with the full-byte source
   manifest. Migration then re-hashes each source object before upload, so listing drift and
   same-size byte drift both fail closed without a redundant second pre-copy download pass.

The source and target manifests and detailed migration result contain opaque object keys and are
sensitive. They are written atomically as mode 0600 only beneath an owner-only directory and must
remain outside Git. Console summaries contain only aggregate counts/bytes/status. Temporary object
bytes are mode 0600 and removed after each transfer. A second run is safe and verifies/skips exact
objects. The tool stops on unreadable objects, inventory drift, conflicting target bytes, unsupported
manifest shape, a failed KMS/private/signed operation, or an object above its explicit safe 5-GiB
single-PUT boundary.

Exact Python dependencies are isolated by `infra/storage-migration/requirements.txt`; they are not
added to the application runtime contract. `infra/storage-migration/infra2.env.example` contains
only the two endpoints, regions, bucket names and protected credential-file paths used by the
operator tool; it contains no credential value. Ubuntu 24.04 requires the `python3.12-venv` package
before creating the protected tool environment; a missing `ensurepip` is a prerequisite failure,
not a storage or VPS failure.

## 5. Safe source transport

Garage remains on the operator workstation and must not be exposed publicly. During the later live
run, a dedicated SSH session forwards the workstation's existing loopback-only Garage endpoint to a
VPS loopback port:

```bash
ssh -N -R 127.0.0.1:13900:127.0.0.1:3900 omaverstas-prod
```

The source migration endpoint is then `http://127.0.0.1:13900` on the VPS. The binding must be
confirmed as loopback-only. No firewall rule, public listener, host-networked container, Docker
socket mount, or public Garage endpoint is permitted. If reverse forwarding is disabled or the
source cannot be reached privately, stop; do not rebind Garage to a public interface.

## 6. Ordered live execution and stop conditions

After the operator credential step, live work proceeds in this exact order:

1. install the isolated tool runtime in `/var/lib/omaverstas/storage-migration`;
2. run target smoke and confirm all temporary objects were deleted;
3. establish and verify the loopback-only source tunnel;
4. run source smoke only if its temporary namespace is acceptable, otherwise perform authenticated
   read-only metadata/list and proceed directly to inventory;
5. write the full source inventory under the root-only evidence directory;
6. review aggregate count/bytes against the historical 4,556 / 2,128,470,643-byte checkpoint and
   explain any live delta;
7. migrate with bounded concurrency and preserve Garage unchanged;
8. run a full independent target inventory and manifest comparison;
9. verify representative migrated keys from every populated application namespace, signed access,
   copy/delete semantics in the unique smoke prefix, and anonymous denial;
10. validate production Compose/preflight without starting services or the `public` profile;
11. verify UFW, SSH hardening, listeners, Docker health and secret permissions;
12. retain protected evidence and Garage rollback state.

Any inconsistent source inventory, target conflict, nonzero content mismatch, broader-than-approved
IAM requirement, failed KMS operation, public access, destructive DB rewrite, or loss of rollback
causes an immediate stop. No source object is deleted in INFRA-2.

There is currently no public production traffic. Eventual cutover therefore uses an explicit write
freeze: stop/keep stopped every process capable of writing Garage, take a fresh source inventory,
reconcile/copy any delta, verify the exact target again, switch production configuration, then run
isolated application smoke. Rollback restores Garage configuration while the unchanged source
remains available. No dual-write subsystem is justified.

## 7. Application compatibility and privacy

The provider smoke exercises the same SigV4/path-style operations used by `S3ObjectStorage`,
including signed browser POST/GET, SDK read/write/copy/delete and KMS-encrypted storage. The complete
inventory reads every migrated byte. Representative evidence must include populated Catalogue,
private item media, derivative and transient import/export prefixes when present.

The bucket stays private. Catalogue images continue through the approved short-lived application
delivery path, and private media continues to require owner authorization before a read grant.
Neither a public bucket nor a provider URL is persisted in PostgreSQL. Database media references
remain unchanged because keys are copied exactly.

## 8. Independent backup and erasure gates

Yandex Object Storage is the primary media store, not its own backup. The accepted P7.13 tooling
already creates a coherent PostgreSQL dump plus the referenced object set, a SHA-256 manifest, an
encrypted restic snapshot, `restic check --read-data`, and an isolated restore. The production
destination must be in an account/provider and operational failure domain independent of both the
Selectel VPS and the primary Yandex account/bucket. A second bucket in the same Yandex account is
not accepted.

Cloud.ru Evolution Object Storage is the activated independent destination for the current
authoritative pre-production recovery set. The encrypted restic import, wrong-key rejection,
`restic check --read-data`, isolated PostgreSQL/media restore and current-code application/worker
smoke passed on 2026-10-09. Live production scheduling and monitoring remain deferred until a
production database/application exists; this result does not invent a live database backup.

Post-erasure restores remain privacy-quarantined. The separate append-only,
integrity-authenticated erasure journal in an independent failure domain is also not implemented and
remains a hard production-erasure gate. Storage migration does not weaken deletion or retention
semantics.

## 9. Live migration evidence

The operator installed the real target and source credentials directly on the VPS through the
non-echoing helper. No credential value was returned to Codex, printed by the migration tool, or
stored in a tracked file. The final target smoke proved private access, direct and signed
round-trips, server-side copy, cleanup and KMS-backed encryption. Its temporary objects were
deleted.

The authoritative live Garage inventory contained **5,978 objects / 4,504,476,548 bytes**. The
allowlisted namespace summary was:

| Namespace | Objects | Bytes |
| --- | ---: | ---: |
| `catalogue-illustration/candidates` | 1,349 | 2,366,835,241 |
| `catalogue-media/derivatives` | 3,393 | 143,000,902 |
| `catalogue-media/originals` | 1,131 | 1,967,807,823 |
| `derivatives` | 78 | 4,331,436 |
| `exports` | 1 | 135,148 |
| `originals` | 26 | 22,365,998 |

The difference from the P7.13 referenced-object checkpoint is explained primarily by 1,349
illustration candidates, which that coherent database-referenced backup did not include. Excluding
the candidate prefix, the live bucket contained 4,629 objects / 2,137,641,307 bytes: 73 objects /
9,170,664 bytes above that historical checkpoint. The full bucket, not the historical subset, was
migrated.

Before copy, the target inventory was empty. Backend and worker writers were stopped; a post-freeze
listing reconciliation reproduced exactly 5,978 objects / 4,504,476,548 bytes. Migration then
reported 5,978 `copied-verified` objects and zero existing/raced objects. The independent target
inventory again read 5,978 objects / 4,504,476,548 bytes. Manifest comparison found zero missing,
extra or mismatched keys across exact key, size, actual-byte SHA-256 and content type. A second
migration run copied zero objects and reported all 5,978 as `verified-existing`, proving practical
idempotency. No migration retry or unresolved transfer error remained.

All source/target evidence remains root-only on the VPS under
`/var/lib/omaverstas/storage-migration/evidence`; it is intentionally not committed. The temporary
reverse tunnel was removed after verification. Garage and the durable `final-1042` checkpoint
remain unchanged.

The final freshness closure subsequently protected this exact full corpus in the independent
Cloud.ru restic repository. Its explicit `full_bucket` scope has no exclusions and includes all
1,349 illustration candidates. Backup ID `20261009T170459Z-3b83e150` restored independently as
5,978 objects / 4,504,476,548 bytes with exact manifest size, SHA-256 and content-type
reconciliation. This backup read the source state only; Yandex and Garage remained unchanged. See
[INFRA-2B — Independent off-host backup activation](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md).

The live provider smoke uses the same pinned boto3/botocore versions, SigV4 and path-style request
shape as the application adapter. Together with the populated-prefix inventory and exact-byte
comparison, it proves the required object operations and privacy boundary. A complete backend API
smoke against Yandex was not run because no production database/application is deployed and
starting it is outside INFRA-2; that remains part of the later isolated cutover validation.

Repository production Compose validation passed without starting services. It retained internal
PostgreSQL/backend/worker networks, digest-only images, no privileged/host-network/Docker-socket
services, an explicit `public` profile for the only eventual 80/443 bindings, external bucket
management disabled, and Messaging/Exchange OFF. Read-only VPS post-checks found Docker and
containerd active/enabled, swap active, no failed units and only SSH plus loopback resolver TCP
listeners after removal of the migration tunnel. The password-protected operator post-check also
confirmed active UFW with the unchanged SSH/80/443 allowlist, effective key-only/root-disabled SSH,
all four target/source credential files as root:root 0600 beneath the root:root 0700 secret
directory, no mistaken credential copies, and zero Docker containers. No application was started
on the VPS and nothing listened on 80/443.

The local development database was already at Alembic `20261004_0041` while this repository expects
`20261006_0046`. After the deliberate writer freeze, current backend readiness therefore remained
503 and the worker could not restart against missing Messaging tables. INFRA-2 did not mutate or
upgrade the local PostgreSQL database. This pre-existing local schema/runtime drift is separate
from the fully verified object migration and must be reconciled under an explicitly authorised
database operation.

Repository validation passed the focused INFRA tests, the complete isolated backend suite (1,375
passed; four expected environment-dependent skips), Ruff format/check, strict MyPy, Alembic head
and drift check, Python dependency audit, production Compose topology preflight, Markdown links,
secret hygiene and `git diff --check`. The quality run exposed and fixed repository-only test
harness defects: the automation image now explicitly opts into dev/check dependencies while the
default production image remains runtime-only, and the P7.6/P7.13 isolated smoke contracts now
expect the current Alembic head. The P7.18 two-release rehearsal now also performs the documented
candidate migration before code cutover and records the measured schema transition, so rollback is
proved against the forward schema rather than an obsolete pre-migration database. Hermetic tests
also clear the activation flag and mount their root-level read-only contract fixtures;
Docker-CLI-dependent preflight remains executed on the host, not through a Docker socket mounted
into the test container. Its immutable previous-release pin is the verified INFRA-2 starting
baseline `bda8ffb426e901abb0f5d4334ebe80fc7bcd0eed`, which is schema-0046-compatible; the obsolete
pre-Messaging schema-0041 image is intentionally no longer used as a rollback candidate.

## 10. Explicit boundaries

- No schema migration or database reference rewrite is required.
- Garage and the durable `final-1042` checkpoint are not modified or deleted.
- Domain, DNS, TLS, Brevo, public edge and Closed Alpha are not configured or started.
- Messaging/Exchange remains OFF.
- Bucket versioning remains OFF; changing it is not part of this migration.
- Cloud.ru is the independently restore-drilled backup destination. Exact activation evidence is
  tracked in [INFRA-2B](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md). The erasure journal remains a
  separate open external gate.
- The separate backend/worker image gcc-14/zlib High-CVE gate is not waived or closed.
- INFRA-2 completion does not approve production cutover.
