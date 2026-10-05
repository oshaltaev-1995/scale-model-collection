# Pre-production M1 — Messaging Persistence

**Implementation date:** 2026-10-05

**Status:** CLOSED. M2 is the next package and has not started.

## 1. Scope delivered

M1 adds only the durable internal foundation for fixed one-to-one private messaging:

- `DirectConversation` and `DirectMessage` SQLAlchemy mappings;
- additive Alembic revision `20261005_0042` over `20261004_0041`;
- canonical live participant pair and erasure-ready participant slots;
- atomic first Conversation plus first Message persistence;
- locked per-conversation message sequence allocation;
- sender-scoped `client_message_id` idempotency;
- conversation-native per-participant incoming/read sequences and unread derivation;
- moderation-tombstone-ready message body shape;
- focused internal persistence helpers and PostgreSQL-backed tests.

M1 adds no API route, frontend, feature gate, Block, Report, moderation action, abuse extension,
ExchangeOffer, exchange context, Notification, Activity, Feed, email, WebSocket, SSE, export change,
or generated/factory data.

## 2. DirectConversation schema and invariants

`direct_conversations` contains:

- UUID primary key;
- two nullable User links and their paired nullable `erased_at` timestamps;
- `last_sequence` and `last_message_at`;
- read-through and last-incoming sequences for slots 1 and 2;
- normal created/updated timestamps.

Every participant slot is constrained to exactly one shape:

- live: `user_id IS NOT NULL` and `erased_at IS NULL`;
- erased: `user_id IS NULL` and `erased_at IS NOT NULL`.

When both links are live, PostgreSQL requires
`participant_1_user_id < participant_2_user_id`. This rejects self-pairs and reversed pairs. A
partial unique index on both non-null links permits exactly one live Conversation per unordered
User pair while allowing one or both slots to be redacted later.

`last_sequence` is greater than zero because the only internal creation path persists the first
Message in the same transaction. Read and incoming sequences are non-negative and cannot exceed
`last_sequence`. M1 exposes no empty-conversation creation primitive.

## 3. User FK and erasure readiness

Both participant links use `ON DELETE RESTRICT`. This is intentional: `SET NULL` alone would
violate the paired slot shape, while `CASCADE` could destroy the surviving participant's history.
Future C1 erasure must lock the Conversation and atomically set the affected User link to `NULL`
and its `erased_at` timestamp before deleting the User row. The database blocks a premature User
delete. Messages keep authorship through immutable `sender_slot`, never a `sender_user_id`.

M1 tests prove that one slot can be redacted, its User can then be removed, the Conversation and
Message remain, the original sender slot remains meaningful, the survivor can advance read state,
and no new Message can be appended after a participant is erased. Both slots may independently
reach the erased shape.

## 4. DirectMessage schema and body invariant

`direct_messages` contains:

- UUID primary key and cascading aggregate FK to `direct_conversations`;
- positive conversation-local `sequence_no`;
- constrained `sender_slot` 1 or 2;
- client-generated UUID `client_message_id`;
- nullable plaintext `body`;
- creation timestamp and nullable `moderation_removed_at`.

The database permits exactly these body states:

- active: body is non-null, contains non-whitespace text, has 1–4,000 Unicode characters, and
  `moderation_removed_at` is null;
- moderation removed: body is null and `moderation_removed_at` is non-null.

The domain helper normalizes accepted text to NFC, normalizes CRLF/CR to LF, trims only outer
whitespace, retains internal newlines, rejects blank/over-limit text and unsafe control characters,
and never interprets HTML or Markdown. M1 deliberately provides no removal mutation; M2 may later
redact the canonical body only after separately preserving its approved bounded report evidence.

There is no edit, unsend, user delete, per-user hide, whole-conversation delete, attachment, or
speculative exchange-context column.

## 5. Sequence allocation and unread semantics

All new sends serialize on `SELECT ... FOR UPDATE` of the `DirectConversation`. The next sequence
is `last_sequence + 1`; Message insert, conversation sequence/timestamp update, and recipient
last-incoming update share the caller's transaction. A rollback therefore publishes none of them.

For a send by slot 1, only slot 2's last-incoming sequence advances; the inverse applies to slot 2.
Sending never advances the sender's read marker and cannot silently consume unseen incoming
Messages. `advance_read_marker` is the only M1 read operation, locks the Conversation, rejects a
sequence outside `0..last_sequence`, and uses `max(current, requested)` so stale calls cannot move
backwards.

A slot is unread exactly when its last-incoming sequence exceeds its last-read sequence. This is
conversation-native state; M1 creates no Notification and no global unread counter. A future badge
counts Conversations satisfying this predicate, not individual Messages. Read state is private and
is not a peer-facing receipt.

## 6. Idempotency and concurrency

`UNIQUE(conversation_id, sender_slot, client_message_id)` makes the same client UUID independent
between participants. Under the Conversation lock, a retry returns the existing Message without
changing its body, allocating a sequence, or updating unread state. A retry body is not an edit:
the already-persisted Message remains authoritative.

First-conversation creation locks both live User rows in canonical order before checking/inserting
the live pair. Simultaneous initiation therefore serializes safely; the second transaction observes
the Conversation and appends or resolves its idempotent retry. The partial unique index remains the
database authority against bypass/race defects. Existing-conversation sends use the same ordered
User locks before the Conversation lock, then allocate under the Conversation lock. This common
order avoids a create/send lock inversion.

M1 checks that both User rows exist, are active, and are not soft-deleted before creation/send.
PublicProfile eligibility is intentionally an M3 application/API policy, not a persistence-helper
authorization surface. Block policy belongs to M2. Participant slot is always derived server-side;
an unrelated User is rejected.

## 7. Indexes and expected query shapes

- Partial unique `(participant_1_user_id, participant_2_user_id)` enforces the live pair.
- Partial `(participant_1_user_id, last_message_at DESC, id DESC)` supports slot-1 inbox ordering.
- Partial `(participant_2_user_id, last_message_at DESC, id DESC)` supports slot-2 inbox ordering.
- Unique `(conversation_id, sequence_no)` both enforces ordering identity and supports paginated
  history scans, so no redundant history index is added.
- Unique `(conversation_id, sender_slot, client_message_id)` supports locked retry lookup and
  enforces sender-scoped idempotency.

Nullable participant indexes exclude erased slots because those rows cannot appear in that User's
future inbox.

## 8. Validation evidence

Targeted M1 evidence:

- 3 pure domain tests passed;
- 8 PostgreSQL persistence/concurrency/lifecycle tests passed;
- 1 isolated migration upgrade/constraint/index/downgrade test passed;
- simultaneous sends allocate distinct monotonic sequences;
- simultaneous unordered-pair initiation produces one Conversation;
- simultaneous identical retry produces one Message;
- Alembic upgrade to `20261005_0042`, downgrade to `20261004_0041`, re-upgrade, and drift check
  passed on isolated automation PostgreSQL;
- targeted and full Ruff format/check passed;
- strict mypy passed for 103 source files;
- the complete isolated backend suite passed: 1,305 passed and 2 expected Mailpit-only tests
  skipped.

No live development PostgreSQL, Garage data, illustration factory tree, backup checkpoint, or
portable-export format was touched.

## 9. Next boundary

The next separately reviewed package is M2 — Block, direct-message Report, evidence expiry, and
bounded abuse controls. M1 does not authorize or begin M2.
