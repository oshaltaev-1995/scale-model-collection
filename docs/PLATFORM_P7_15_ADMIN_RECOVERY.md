# P7.15 — Admin Recovery

**Status:** CLOSED (offline implementation; operator strong-access activation remains required)

**Evidence date:** 2026-09-25 (Europe/Helsinki)

**Next package:** P7.16 — Security hardening

ALPHA-1 + ROLE-1 later extends the same exact-target, dry-run, confirmation and append-only audit
contract with Closed Alpha invitations, participation and Owner/Admin assignment. The current
procedure is documented in [`CLOSED_ALPHA_ACCESS_CONTROL.md`](CLOSED_ALPHA_ACCESS_CONTROL.md); it
does not broaden host or infrastructure privileges.

## 1. Purpose and authoritative requirement

P7.15 provides a purpose-built host CLI for exceptional account, email-job, restriction and role
recovery. It does not add a public route, admin UI, SQL console, arbitrary field editor, password
setter, impersonation mechanism or broad administrator role.

The roadmap says exactly:

> P7.15 — Admin recovery
>
> Provide narrow audited operational tools for:
>
> - account recovery;
> - verification recovery;
> - stuck jobs;
> - selected moderation/admin repair actions.
>
> Require strong authentication/MFA before external alpha where planned.
>
> Do not build a generic database admin interface.

## 2. Reconciliation

| Requirement | Starting state | P7.15 result |
| --- | --- | --- |
| Account recovery | PARTIAL | Exact inspection, session revocation and normal token/email recovery commands |
| Verification recovery | PARTIAL | Fresh normal verification token and durable email job; no manual verification bypass |
| Stuck jobs | PARTIAL | Existing redacted P7.10 inspection plus narrow dead-email reconstruction/requeue |
| Moderation repair | PARTIAL | Active posting-restriction revoke only |
| Role provisioning | MISSING | Exact independent reviewer/moderator grant/revoke only |
| Durable audit | COMPLETE | Existing append-only `AuditEvent` reused transactionally; no migration |
| Operator authentication | MISSING externally | Host/OS/SSH boundary now; strong access/MFA remains activation-required |
| Generic admin surface | COMPLETE (absent) | Remains absent |

No conflict was found. Existing self-service authentication, P6 moderation, P7.10 leasing and P7.14
deployment contracts remain authoritative.

## 3. Tool and authorization boundary

Run the installed backend module on the trusted production host:

```text
python -m scale_model_collection.admin_recovery <group> <command> ...
```

The current offline authorization boundary is local process execution by an authorized OS/SSH
operator, access to only the P7.9 runtime database secret, an explicit stable `--operator` label,
a bounded `--reason`, and an exact confirmation for mutation. The label is attribution, not
authentication. The tool does not require root and does not receive the migration/admin database
credential, S3/Brevo keys, TLS material, backup key, or arbitrary database URL from command input.

No production host identity system exists yet, so MFA is **not active**. Before external alpha,
production access must use a dedicated named operator OS identity, key-based SSH or equivalent
strong access, a second factor where the hosting/access layer supports it, least privilege, and
access revocation/audit. This remains:

**EXTERNAL OPERATOR MFA / STRONG ACCESS ACTIVATION REQUIRED BEFORE EXTERNAL ALPHA.**

No new application secret is required. P7.9's service-specific file-backed runtime DB password is
the only present application credential consumed by this CLI.

## 4. Supported commands

| Command | Target | Effect |
| --- | --- | --- |
| `account inspect` | exact UUID or normalized exact email | Safe account state and active-session count |
| `account revoke-sessions` | exact User | Revokes all non-revoked sessions; no new session |
| `account resend-verification` | pending, non-deleted User | Invalidates prior live token and queues a fresh normal verification email |
| `account initiate-password-reset` | active, verified, non-deleted User | Invalidates prior live token and queues a fresh normal reset email |
| `jobs inspect` | exact job UUID | Safe state only; never payload, lease token or error text |
| `jobs requeue-email` | terminal dead eligible email job | Creates a new bounded job from authoritative DB intent and preserves the dead row |
| `moderation revoke-restriction` | exact active restriction UUID | Uses the existing P6 revoke semantics and preserves the restriction record |
| `roles grant/revoke` | exact User | Originally reviewer/moderator; ALPHA-1 adds participant and verified Owner/Admin capability changes |
| `invitations grant/revoke` | exact protected email input | ALPHA-1 adds/revokes one pseudonymized registration invitation |

There is deliberately no arbitrary email change, password setting/reveal, token reveal, account
undelete, account disable/delete, content restoration, report-resolution rewrite, arbitrary job
payload/retry mutation, broad role string, generic row update or SQL command. Account disable and
soft-delete restoration require a later explicitly approved workflow rather than an unsafe generic
escape hatch.

## 5. Account recovery behavior

Lookup accepts exactly one User UUID or one email processed by the normal email normalizer and an
exact equality query. Substrings, fuzzy matching, multiple selectors, malformed identifiers and
missing targets fail closed. Inspection returns only ID, exact email, lifecycle/verification state,
two operational role flags and active-session count; it omits hashes, tokens, profile/content,
private items/media, financial fields and session identifiers.

Session recovery revokes existing sessions and cannot mint or impersonate one. Verification and
password-reset recovery call the same normal issuance functions as self-service: row locking,
cryptographically random plaintext token delivery, hash-only database persistence, prior-token
invalidation, normal TTL and encrypted durable email job. The token is absent from CLI output,
audit and logs. Already verified, inactive, deleted or otherwise ineligible accounts are refused.
Provider delivery happens later in the existing worker, so a provider outage causes normal durable
retry and does not roll back or duplicate the operator transaction.

Manual verification was not implemented: it would bypass proof of mailbox control. Arbitrary email
replacement was not implemented because identity dispute evidence and policy are not yet defined.

## 6. Dead-job recovery and lineage

Only `dead` verification, password-reset and notification-email jobs are eligible. A running job is
refused even when its lease expired; P7.10's normal reclaim/fencing path remains authoritative.
Corrupt encrypted payload failures, unknown kinds, missing authoritative token/delivery rows,
ineligible accounts and already terminal notification deliveries are refused. The command never
decrypts, displays or reuses an old terminal payload (P7.10 intentionally erases it).

Recovery locks the dead job and reconstructs fresh intent from its server-issued idempotency key
and authoritative token/delivery rows. Verification/reset recovery creates a new token and job;
notification recovery creates a new encrypted job for the existing unsent delivery. The new job
starts with attempts `0` and the configured bounded attempt budget. The old dead row, attempts and
safe failure evidence remain unchanged. An `AuditEvent` links old target to replacement UUID, and
the locked prior-audit check prevents a second operator replacement. This is at-least-once external
delivery; it does not claim exactly once.

## 7. Moderation and role repair

Restriction recovery accepts only an exact active posting-restriction UUID and invokes the existing
domain revoke function. Expired/already-revoked targets are refused; the history row remains. The
host operator is represented in the recovery `AuditEvent`, while the nullable user-moderator FK is
left empty because a host OS operator is not impersonated as an application User.

At the original P7.15 closure, role repair was limited at parser and type boundaries to
`catalogue_reviewer` and `community_moderator`. ALPHA-1 retains those independent operations and
adds explicit participant plus Owner/Admin choices. Owner/Admin grant additionally requires a
verified account and atomically establishes the required reviewer, moderator and participant
bundle; it is still a narrow application capability, not a generic field editor or infrastructure
role. Invitation and role mutations use the same exact-target, dry-run, confirmation and audit
contract. The narrow Owner/Admin application API cannot grant Owner/Admin and forbids
self-targeting.

## 8. Audit, transaction and concurrency contract

Every successful mutation writes one existing `AuditEvent` in the same database transaction as the
state/token/job change. An audit insert or enqueue failure rolls back the whole operation. Events
contain action, target type/UUID, optional target User UUID, normalized operator label, bounded
reason, allowlisted before/after summary and timestamp. They never contain plaintext tokens,
password/hash, job payload/body, email body, lease token, provider response, private content,
database URL or secret. There is no audit update/delete command.

Targets are row-locked for mutation. Token issuance also uses its established User lock. Dead-job
recovery locks the original job and checks lineage under that lock. Concurrent duplicate recovery
therefore produces one replacement and one refusal rather than contradictory changes.

## 9. Confirmation, dry-run, output and exit codes

Every mutation supports `--dry-run`; it performs exact resolution and eligibility checks but writes
no token, job, audit or domain row. A real mutation requires the literal:

```text
RECOVER:<target-uuid>:<action>
```

Operator labels are 1–64 ASCII identifier characters. Reasons are Unicode NFC, 1–500 characters,
trimmed, and reject control characters/newlines. Values are passed through typed ORM operations;
there is no shell invocation or SQL interpolation.

Output is bounded JSON. Exit codes are `0` success/eligible, `1` refused/not eligible, `2` invalid
or absent/conflicting target/confirmation, and `3` configuration/system failure. Failure output is
a stable status only; exception/secret/payload text is not printed or logged by this CLI.

Examples (inspect/dry-run first; values are illustrative only):

```bash
python -m scale_model_collection.admin_recovery account inspect --user-id <USER_UUID>
python -m scale_model_collection.admin_recovery account revoke-sessions \
  --user-id <USER_UUID> --operator <OS_OPERATOR> --reason '<CHANGE_TICKET_REASON>' --dry-run
python -m scale_model_collection.admin_recovery jobs requeue-email \
  --job-id <DEAD_JOB_UUID> --operator <OS_OPERATOR> --reason '<ROOT_CAUSE_FIXED>' --dry-run
```

Repeat without `--dry-run` and with the exact confirmation only after reviewing the safe preflight
and incident evidence.

## 10. Production activation and incident procedure

Before external alpha:

1. provision a dedicated named operator OS/SSH identity and strong second factor where supported;
2. restrict host/database access and verify the operator receives only the runtime DB secret;
3. verify immutable OS/SSH access evidence and P7.12 alert/log transport activation;
4. run `inspect`, then the mutation's `--dry-run` with incident/change reference in `--reason`;
5. obtain any required second-person approval for role or identity-sensitive recovery;
6. run exact confirmation once, capture only safe result/audit UUID and verify the outcome;
7. for email, observe the durable job through P7.10/P7.12 rather than assuming provider delivery;
8. review/revoke operator access after incident or personnel change.

P7.13 backups are disaster recovery, not a substitute for audited narrow repair. P7.14 deploy
preflight remains separate. P7.16 must threat-model host/operator compromise, audit tampering,
account identity disputes and final production SSH/MFA controls. P7.18 must bind this command to the
real host invocation and incident/change process without mounting broader secrets.

## 11. Verification and data safety

Focused isolated PostgreSQL tests cover exact UUID/normalized-email lookup, missing/fuzzy refusal,
session revocation, deterministic confirmation, mutation/audit atomicity, verification/reset normal
flows, previous-token invalidation, ineligible/deleted refusal, enqueue failure rollback, dead-job
lineage, fresh attempts, duplicate/concurrent recovery, valid and expired running-lease refusal,
corrupt-payload refusal, independent role changes, restriction history, safe inspection, reason/
operator injection rejection and CLI exit/error privacy. Synthetic fixtures use only the guarded
automation database.

At the original P7.15 closure no Alembic migration was added and the repository head was
`20261004_0041`. ALPHA-1 later adds migration `20261016_0052` for the two User capabilities and
pseudonymized invitations; it does not rewrite the earlier evidence below. The normal
developer database was queried only for aggregate baseline/integrity evidence and was not upgraded
or mutated. P7.15 adds no public route, product UI, provider resource, email send, migration, worker
reliability redesign, monitoring deployment or P7.16 implementation.

Closure verification passed: 650 backend tests with two expected Mailpit-gated skips, plus the two
opt-in Mailpit tests; Ruff format/check and strict MyPy over 99 source files; frontend format/lint,
249 unit tests, 1804/1804 EN/RU parity, both localized production builds, and 108 Playwright
responsive/accessibility cases; local/automation Compose parsing; secret hygiene; Markdown links;
`git diff --check`; one Alembic head and isolated `alembic check`; npm production audit and Python
dependency audit. The Python audit found no known dependency vulnerability and expectedly skipped
the local non-PyPI project itself. The initial real-S3 full-suite pass encountered one isolated
Garage disconnect; after restarting that disposable service, its contract and the corrected route
test passed, and the complete suite then passed cleanly.

Before and after, the manual database remained: 2 Users, 4 Collections, 162 CollectionItems, 990
CatalogueItems, 9 private Media, 260 CatalogueMedia, 311 succeeded BackgroundJobs, zero other job
states, zero NotificationEmailDeliveries, zero posting restrictions, one catalogue reviewer and
zero community moderators. Its deliberately untouched revision remains `20261003_0040`; isolated
automation uses the repository head `20261004_0041`.

## C2 delta

Interactive feature OFF does not gate host-only admin recovery or permanent account erasure. After
real erasure, any disaster restore requires independent erasure-journal replay in privacy
quarantine before public cutover; admin recovery must not reactivate an erased identity.
