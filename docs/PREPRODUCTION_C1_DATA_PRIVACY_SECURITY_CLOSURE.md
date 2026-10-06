# C1 — Messaging & Exchange Data, Privacy, Erasure and Integrated Security Closure

**Decision date:** 2026-10-06
**Status:** implemented; C1 closed; C2 is next

## 1. Boundary and reconciliation

C1 closes the data-lifecycle and privacy obligations introduced by M1–M4, X1–X3b and I1. It does
not activate the product capability. The repository already contained durable participant slots,
lifecycle-safe report references, evidence-purge primitives, private export infrastructure and the
authoritative Exchange eligibility projector. C1 reuses those foundations and fills these gaps:

| Concern | Starting state | C1 result |
| --- | --- | --- |
| Permanent account erasure | participant-slot schema only | host-authorized, exact-target erasure procedure |
| Catalogue attribution | six `User` FKs blocked deletion | historical attribution becomes nullable with `ON DELETE SET NULL` |
| Owned collection graph | competing collection/item cascades | dependent ownership FKs cascade and Items are removed before User deletion |
| Account Data Export | absent | private Account Data Export 1.0 ZIP |
| Portable Exchange intent | absent from portable 1.2 | additive portable 1.3 intent table |
| DM report expiry | purge primitive existed | bounded daily/startup worker maintenance invokes it |
| Integrated evidence | vertical tests existed | erasure/export/privacy/security regression coverage added |

No public account-erasure endpoint, marketplace, transaction state, Wishlist matching, notification,
email or feature gate is introduced.

## 2. Permanent account erasure

Permanent erasure is a host-only Python command, not an authenticated public route:

```text
python -m scale_model_collection.account_erasure \
  --user-id <exact UUID> \
  --confirm ERASE:<exact UUID> \
  --operator <bounded operator label> \
  --reason <bounded reason>
```

The exact confirmation string, non-empty operator and reason are mandatory. The operation first
locks and disables the account, marks `deleted_at`, revokes active Sessions, identifies private
Garage objects and neutralizes still-active encrypted jobs attributable to the User. Private
objects are deleted outside the database transaction. The final transaction then:

1. locks the User and every affected `DirectConversation`;
2. nulls the matching live participant FK and records its erased timestamp;
3. removes public identity evidence from reports for messages authored by that slot;
4. deletes the User's ExchangeOffers and all block edges involving the User;
5. removes the User's physical collection graph and other cascade-owned private data;
6. deletes the User; and
7. appends one body-free, secret-free `account.permanently_erased` audit event.

The exact User UUID remains only where required for lifecycle/audit integrity. Email, handle,
display name, profile and private media are not retained by the messaging projection. The command
is retry-safe after the User is gone and reports `already_erased`.

### Messaging history

Messages and conversation sequence remain legitimate history for a surviving participant.
Authorship continues to use immutable `sender_slot`; the erased participant renders only as the
existing deleted-collector projection and no new send is possible. Both participants may be erased:
both live FKs then become null while slot authorship remains unambiguous. Message bodies are not
copied or rewritten by erasure.

Exchange context fails closed. Owned Offer rows are deleted, `DirectMessage.exchange_offer_id`
becomes null through the I1 FK, and the surviving message exposes only the neutral unavailable
context marker. A later new Offer cannot relink historical messages.

### Moderation evidence

Reports submitted by the erased User remain as bounded moderation records with a null reporter FK.
When the erased User authored the reported message, the captured sender handle/display name are
cleared. The exact reported body and constrained report lifecycle remain until the existing M2
resolution/90-day purge policy says otherwise. This prevents account erasure from destroying active
safety evidence while removing recoverable account identity.

## 3. Account Data Export 1.0

The existing private ExportJob API accepts `output_kind = account_data` only with `scope = all`.
The generated `account-data-export.zip` contains:

- `manifest.json`, version `1.0`, with file integrity metadata;
- canonical deterministic UTF-8 `account-data.json`;
- the requester's current participant-visible conversations and messages;
- safe other-participant `available`, `unavailable` or `deleted` projections;
- message bodies or the existing moderation tombstone, never removed-message body/context;
- current I1 context as either the X2-safe public projection or a detail-free unavailable marker;
- only block edges created by the requester; and
- only DirectMessage reports submitted by the requester, with submitted details and terminal
  outcome but without evidence snapshots, moderator identity/note, holds or queue internals.

The snapshot is PostgreSQL `REPEATABLE READ READ ONLY`. Context references are resolved set-wise and
re-authorized at export time. Signed Catalogue-image URLs are deliberately omitted from the durable
archive; private Item photos and private parent Collection data are never projected. Cross-owner
job access and download grants retain the existing neutral owner-only authorization. The artifact
uses the existing private Garage namespace, short-lived signed grant, 24-hour expiry and cleanup.
The collection portable backup remains a separate artifact.

## 4. Portable Collection format 1.3

Portable format `1.3` is an additive successor to `1.2`. It adds
`CollectionItemExchangeOffers`, containing only:

- `collection_item_id`;
- `created_at`;
- `updated_at`.

Row existence is stored owner intent. The archive does not store `effectively_public`, eligibility
reason, profile state, public DTO, Offer UUID, messaging state or transaction state. Restore remains
out of scope; a future restore must treat the row as intent and re-evaluate every live X1
prerequisite. The human-readable XLSX is unchanged because it is not a system restore format.
Historical 1.0–1.2 archives remain documented and interpretable.

## 5. Evidence expiry operationalization

The existing bounded M2 purge primitive is now part of normal worker maintenance at startup and on
the daily maintenance boundary. Each run uses the established maximum batch, row locking and
`SKIP LOCKED`; it remains idempotent, skips unresolved or held reports, and clears due message body,
sender identity, reporter details, Exchange context evidence and moderator note. Logs contain only
the maintenance event name and purged count. Existing worker heartbeat/failure visibility applies;
there is no sensitive payload in logs and no new scheduler or infrastructure service.

## 6. Integrated privacy and security verdict

The following boundaries are enforced together:

- conversation/message identifiers never authorize cross-user access;
- account-export identifiers and grants remain owner-scoped and non-browsable;
- exported context is current and safe, not a stale private snapshot;
- erasure revokes Sessions before destructive work and neutralizes attributable pending jobs;
- private Garage originals, derivatives, quarantine/import sources and export artifacts are removed;
- participant history survives without live account identity;
- Exchange UUIDs remain locators, not authorization;
- blocks, profile/account lifecycle and X1 eligibility continue to fail closed;
- moderation tombstones never expose body or Exchange context;
- report retention and legal/safety holds remain authoritative;
- ordinary logs and AuditEvent contain no message body, report evidence, private object key or
  secret.

The implementation adds Alembic revision `20261006_0046`. It changes only C1 export/check and
erasure-related FK/nullability constraints. Upgrade, downgrade, re-upgrade and drift check are
verified against isolated PostgreSQL.

## 7. User experience

The existing Transfers page adds one EN/RU “Account data ZIP” choice. Choosing it uses all-data
scope and the same queued/private/expiring download workflow as other exports. There is no public
erasure button because C1 deliberately keeps permanent erasure behind explicit host authorization.

## 8. Explicit non-goals and next package

C1 does not add the runtime feature gate, enable Messaging/Exchange, alter DirectMessage semantics,
add transactional Exchange behavior, implement restore or account-data import, change backup
retention, add Account Data Export to the collection portable format, or upgrade Angular.

The next package is **C2 — activation and bounded P7 delta revalidation**. It must keep the
capability OFF by default, test OFF/ON paths, include the new 0046 schema and both export formats in
backup/restore/deploy evidence, and resolve the existing Angular Router pre-deploy advisory without
folding that dependency work into C1.
