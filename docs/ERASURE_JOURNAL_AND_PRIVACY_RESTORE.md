# Erasure Journal and Privacy-Quarantined Restore

Status: **implemented and live Cloud.ru restore drill verified on 2026-10-10**.

## 1. Purpose and failure domains

The erasure journal is a minimal privacy-mandate ledger. It prevents an older database/media backup
from resurrecting an account that was permanently erased after that backup was created. It is not
an audit copy of account contents, an analytics stream or a user-facing export.

The recovery domains are deliberately distinct:

- Selectel VPS and PostgreSQL hold active application state;
- Yandex Object Storage holds production media;
- the Cloud.ru restic bucket holds client-side-encrypted disaster backups;
- the dedicated Cloud.ru `omaverstas-production-erasure-journal` bucket holds immutable mandates
  with separate credentials and retention policy.

Backup and journal share a provider but not a bucket, namespace, credential or cryptographic key.
This is credential/resource separation inside one provider, not a claim of provider independence.

## 2. Provider and access contract

The journal bucket must remain private with no website, public Bucket Policy, anonymous ACL or
CORS. It requires versioning, Object Lock and default `COMPLIANCE` retention of 730 days. Each
write also explicitly supplies its own COMPLIANCE retain-until timestamp and verifies it through
`HeadObject`.

Cloud.ru documents that a COMPLIANCE-retained version cannot be deleted, shortened, unlocked or
changed to another mode before expiry. Object Lock applies to versions in a versioned bucket. See
Cloud.ru's [Object Lock model](https://cloud.ru/docs/s3e/ug/topics/concepts__object-lock) and
[retention procedure](https://cloud.ru/docs/s3e/ug/topics/guides__object-lock__lock-versions__retention).

The dedicated service account is assigned a bucket-scoped custom journal object reader/writer role
plus the bucket-scoped Cloud.ru `s3e.viewer-acl` role. The custom role supplies the object actions;
`s3e.viewer-acl` supplies the otherwise missing read-only `GetBucketVersioning` capability. The
effective implementation requirements are:

- `HeadBucket`;
- `GetBucketVersioning`;
- `GetObjectLockConfiguration`;
- `ListObjectVersions`;
- `GetObject`;
- `HeadObject`;
- `PutObject`.

`s3e.viewer-acl` also permits read-only inspection of bucket ACL, CORS, lifecycle, location,
ownership controls, policy/status, website and public-access-block configuration. It does not add
object or bucket mutation rights. The account has no `s3e.admin`, project-administrator,
`s3e.editor` or `s3e.editor-acl` role. In particular it has no
DeleteObject/DeleteObjects/DeleteBucket, retention/object-lock mutation, bucket-policy/ACL/public
configuration mutation, versioning mutation or backup/Yandex access. Cloud.ru's current
[role reference](https://cloud.ru/docs/s3e/ug/topics/security__role) documents the S3 action
mapping and supports bucket-scoped custom roles. A real smoke must prove that an attempted
DeleteObject is denied; policy inspection alone is insufficient.

## 3. Minimal entry and integrity

Each object key is `mandates/v1/<operation_id>.json`. Its canonical JSON contains exactly:

```json
{
  "format": "omaverstas-erasure-mandate",
  "version": 1,
  "operation_id": "<uuid>",
  "user_id": "<uuid>",
  "mandated_at": "<canonical UTC timestamp>",
  "integrity": {
    "algorithm": "HMAC-SHA256",
    "key_id": "v1",
    "signature": "<hex digest>"
  }
}
```

There is no email, handle, name, reason, IP address, profile, Collection, Post, Message, media or
bearer credential. The complete payload plus integrity algorithm and key ID is serialized with
sorted keys and compact separators before HMAC-SHA256. Shape, UUIDs, canonical timestamp, object
key, algorithm, key ID and constant-time signature comparison are all validated.

The 32-byte integrity key is generated locally by the interactive root installer. It never enters
the journal bucket, Git, argv, ordinary logs or Account Data Export. The active copy is mode 0600 in
`/etc/omaverstas/secrets`; a mode-0400 recovery copy is created under
`/var/lib/omaverstas/erasure-journal/recovery`. The operator must copy that file directly into a
trusted password-manager secure attachment or encrypted offline recovery medium without printing
it to a terminal or sending it through chat. Recovery is not approved until that independent copy
has been tested by an authorized operator.

For the release-closure drill, the operator confirmed that this recovery copy was transferred from
the VPS to protected offline/password-manager storage. The key value was not sent to or inspected
by automation.

## 4. Write ordering and idempotency

Production permanent erasure requires the host-only CLI and an operator-generated stable UUID:

```text
python -m scale_model_collection.account_erasure \
  --user-id <exact-user-uuid> \
  --confirm ERASE:<exact-user-uuid> \
  --operator <bounded-operator-label> \
  --reason <bounded-audit-reason> \
  --operation-id <stable-operation-uuid>
```

The same operation UUID must be reused after an ambiguous response or local failure.

The order is privacy-biased:

1. validate exact confirmation, operator and reason;
2. verify the external bucket contract;
3. create the signed mandate with `If-None-Match: *`, COMPLIANCE retention and a unique operation
   UUID;
4. read the exact version back, verify HMAC/key identity and verify reported retention;
5. only then invoke the existing authoritative permanent-erasure service;
6. return the bounded local erasure result.

If the journal is unavailable, misconfigured, invalid or cannot prove retention, no destructive
database/storage work begins. If local erasure fails after the durable mandate, the mandate remains
authoritative. A retry with the same operation UUID accepts only an exactly matching mandate and
replays erasure idempotently. A collision targeting a different user or timestamp fails closed.

The journal writer exposes no delete operation. Inventory uses `ListObjectVersions`, rejects any
delete marker or multiple versions for a mandate key, verifies each entry and derives an inventory
SHA-256 over ordered key/version/body identities. This detects the unsafe states the writer can
observe; the provider's COMPLIANCE retention prevents removal of protected versions during the
retention interval.

## 5. Privacy quarantine

Before any old database/media restore, create the protected quarantine marker through the
maintenance command's `enter` operation. The marker is atomically created mode 0600 and identifies
one quarantine operation. An unreadable configured marker is treated as active.

While active:

- backend allows only `/health/live`; every other HTTP path returns 503
  `SERVICE_PRIVACY_QUARANTINED` with `Cache-Control: no-store`;
- worker refuses startup and a running worker polls the marker and shuts down if quarantine is
  entered;
- email and queued jobs therefore cannot run;
- edge must not be started or exposed;
- both Community and Messaging/Exchange flags remain false.

Backend and worker mount the privacy state read-only. They never receive journal credentials. Only
the explicitly profiled `privacy-recovery` maintenance service receives the journal secrets,
read/write privacy state, root-only evidence directory and bounded recovery egress.

## 6. Restore and reconciliation order

The mandatory disaster-restore sequence is:

1. enter privacy quarantine **before** restoring the old database or media;
2. keep edge/public traffic stopped;
3. restore coherent PostgreSQL and media into the replacement targets;
4. migrate the restored database to the current Alembic head;
5. verify the journal bucket contract and inventory every version;
6. fail closed on malformed shape, delete markers, duplicate versions, wrong key, signature
   mismatch or inventory error;
7. invoke the authoritative permanent-erasure service for every mandate;
8. expire due Account Data Export objects through the authoritative export service;
9. prove that no journaled user exists and no due retained export object remains;
10. atomically write mode-0600 reconciliation evidence containing counts and journal inventory
    digest, not journal payloads;
11. run `release` separately; it re-reads the journal, matches inventory digest/count and
    quarantine operation, and rechecks user/export postconditions;
12. only after release succeeds may normal worker/API startup and later public smoke be considered.

If a mandate targets an already absent user, replay succeeds idempotently. Current-schema erasure
already owns Collection/media, Community, derived recommendation, Messaging/Exchange and related
privacy semantics, so recovery does not duplicate deletion SQL.

## 7. Operator commands

Credentials are installed only from an interactive VPS terminal:

```text
sudo python3 scripts/install_erasure_journal_credentials.py
```

The helper accepts Tenant ID, Key ID and Key Secret with hidden input, generates the integrity key,
refuses overwrite/rotation and installs root-owned protected files. Never paste these values into a
shell command, process arguments, logs, Git or chat.

The isolated release drill is:

```text
sudo python3 scripts/release_closure_erasure_restore_drill.py \
  --application-commit <exact-lowercase-40-character-git-sha> \
  --evidence /var/lib/omaverstas/erasure-journal/evidence/release-closure-0308711.json
```

It uses only synthetic identities and isolated internal-only PostgreSQL/Garage targets. It seeds
representative Collection, media, Community, recommendation, Messaging and Exchange state; takes a
pre-erasure database backup; performs real journal-backed erasure; restores old state under
quarantine; migrates to current schema; replays the live journal; verifies privacy invariants and
explicit release; then removes disposable containers/volumes. It must leave the public edge
stopped. The evidence file remains root:root mode 0600.

The accepted live run used application/tooling commit
`5bb2388f57b8131e47132c0d20df1bb6c404a45f` and evidence path
`/var/lib/omaverstas/erasure-journal/evidence/release-closure-5bb2388.json`. It completed in
78.995 seconds with Alembic `20261010_0051`, four verified immutable synthetic mandates, one replayed
restored identity, three idempotently absent identities, zero journaled users remaining, verified
HTTP quarantine, verified private-object removal, retained anonymous-message semantics, unrelated
user survival and release only after the inventory digest and privacy postconditions were checked.
The journal inventory SHA-256 was
`ac629858ecab2770a9fb9a4d0764f1811ee11a8b90869dec0af1927e412f5119`.

Routine recovery can use the same image through the `privacy-recovery` maintenance profile with
the `enter`, `journal-verify`, `reconcile` and `release` subcommands. The exact Compose invocation
must be bound to the selected immutable release and deployment record; do not hand-edit the marker
or evidence.

## 8. Retention, export and observability

Journal retention is at least 730 days and is not the 90-day moderation-evidence policy. No backup
may be retained or selected for recovery after the corresponding erasure mandates could expire.
If backup retention grows, journal retention must be extended first and the provider/drill contract
revalidated.

The journal is not included in Account Data Export because it is internal disaster-recovery control
data, not account content. Logs may record operation-level success/failure and aggregate mandate
counts, but must not serialize the journal or routinely emit user UUIDs. Root-only drill evidence
uses synthetic UUIDs only.

## 9. Release boundary

The passed live drill closes only the erasure-aware restore gate. It does not deploy the application,
start edge, activate DNS/TLS/Brevo, alter Yandex or Cloud.ru backup contents, enable Community or
Messaging/Exchange, invite users, or close P7.17/P7.18/P7.19/P7.20.
