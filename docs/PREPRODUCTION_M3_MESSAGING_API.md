# Pre-production M3 — Direct Messaging HTTP API

**Implementation date:** 2026-10-05

**Status:** CLOSED. M4 subsequently closed; X1 is the next package and has not started.

## 1. Reconciliation and delivered scope

M3 started from clean `main` at
`8eb698280ec4d576fa40f4e04e0827347a3bdbbf`. Reconciliation found no schema or policy
contradiction: M1 already supplied the canonical two-slot Conversation, atomic first Message,
sequence/read state and sender-scoped idempotency; M2 already supplied directed blocks, recipient
reports, bounded moderator evidence, terminal resolution and transaction-local abuse reservations.
Existing session authentication, Origin/CSRF validation, stable coded errors, request IDs and the
community-moderator capability were reused.

M3 adds only authenticated FastAPI routes, explicit DTO allowlists, current PublicProfile lifecycle
checks and PostgreSQL-backed API/security tests. It adds no migration, frontend code, Exchange
entity/context, feature gate, Notification, email, realtime transport, export change or factory
change.

## 2. Endpoint surface

Participant routes:

| Method   | Path                                                         | Purpose                                             |
| -------- | ------------------------------------------------------------ | --------------------------------------------------- |
| `GET`    | `/api/v1/direct-conversations`                               | Keyset-paginated inbox                              |
| `POST`   | `/api/v1/direct-conversations`                               | Start/find a pair and persist the submitted Message |
| `GET`    | `/api/v1/direct-conversations/unread-count`                  | Count unread Conversations, not Messages            |
| `GET`    | `/api/v1/direct-conversations/{conversation_id}`             | Participant-safe Conversation state                 |
| `GET`    | `/api/v1/direct-conversations/{conversation_id}/messages`    | Sequence-paginated history                          |
| `POST`   | `/api/v1/direct-conversations/{conversation_id}/messages`    | Append an idempotent Message                        |
| `PUT`    | `/api/v1/direct-conversations/{conversation_id}/read`        | Explicit monotonic read advancement                 |
| `PUT`    | `/api/v1/direct-conversations/{conversation_id}/block-other` | Create the viewer's directed Block                  |
| `DELETE` | `/api/v1/direct-conversations/{conversation_id}/block-other` | Remove only the viewer's Block                      |
| `POST`   | `/api/v1/direct-messages/{message_id}/reports`               | Recipient-only report creation                      |
| `GET`    | `/api/v1/direct-message-reports/state`                       | State for at most 100 supplied Message IDs          |

Moderator routes:

| Method | Path                                                            | Purpose                  |
| ------ | --------------------------------------------------------------- | ------------------------ |
| `GET`  | `/api/v1/moderation/direct-message-reports`                     | Page the DM report queue |
| `GET`  | `/api/v1/moderation/direct-message-reports/{report_id}`         | Read submitted evidence  |
| `POST` | `/api/v1/moderation/direct-message-reports/{report_id}/resolve` | Terminal resolution      |

There is no User/message/conversation search and no arbitrary moderator Conversation reader.

## 3. Authorization and lifecycle policy

Every route requires the existing active server-managed session. Every mutation additionally uses
the existing same-origin JSON and double-submit session CSRF boundary. A Conversation UUID never
grants access: list/detail/history/read/block/send require the current User in a live participant
slot. Foreign and missing Conversation identifiers both return `404 CONVERSATION_NOT_FOUND`.

Starting requires an active PublicProfile for the current User and resolution of the target through
an active normalized public handle joined to an active, non-deleted User. Self, malformed/missing
handle, inactive profile/account and either block direction all collapse to
`409 MESSAGING_UNAVAILABLE`. The target User UUID is never accepted or returned.

Existing history remains readable after a block or after the other account/profile becomes
inactive. Sending requires two live participant links, two active/non-deleted Users, two active
PublicProfiles and no block in either direction. Every unavailable send condition returns the same
`409 MESSAGING_UNAVAILABLE`; it never says who blocked whom. Follow and ShareLink state are not
consulted.

## 4. Public identity and participant DTO

The shared participant projection is:

```json
{
  "state": "available | inactive | deleted",
  "handle": "string or null",
  "display_name": "string or null",
  "label_code": "COLLECTOR_UNAVAILABLE | DELETED_COLLECTOR | null"
}
```

Only a currently active profile joined to an active/non-deleted User returns its handle and display
name. An ineligible live slot returns `inactive` with `COLLECTOR_UNAVAILABLE`; an erased slot
returns `deleted` with `DELETED_COLLECTOR`. These are localized-ready codes. M3 persists no
identity snapshot and reveals no reason for unavailability.

## 5. Inbox, detail and history DTOs

The inbox item allowlist is Conversation ID, safe other-participant projection,
`last_message_at`, `last_sequence`, the viewer's own `last_read_sequence` and
`last_incoming_sequence`, `unread`, neutral `send_available`, the viewer's own directed-block
boolean, and latest Message preview. No User UUID, email, peer read receipt, raw slot, profile
bio/location/links, block graph, abuse counter, report or evidence field is present.

Inbox ordering is `last_message_at DESC, id DESC`. The opaque cursor encodes only that timestamp
and Conversation UUID, pages are limited to 50, and malformed cursors return
`422 MESSAGING_CURSOR_INVALID`. The normal preview is the first 200 Unicode characters of the
canonical plaintext. A moderation tombstone returns no body and `MESSAGE_REMOVED`.

History is newest-first by `sequence`, accepts exclusive `before_sequence`, is limited to 100 and
returns `next_before_sequence` only when another page exists. Each Message contains only ID,
sequence, `self | other`, `available | removed`, body or tombstone code, and creation time.
`client_message_id`, raw sender slot and moderation/report internals are excluded.

## 6. Read and unread behavior

`PUT .../read` accepts `through_sequence`, rejects values outside `0..last_sequence`, and advances
only the viewer's marker with `max(current, requested)`. It cannot decrease state or change the
peer's marker. GET never marks anything read and no peer-facing receipt exists.

`GET .../unread-count` performs an indexed aggregate over the viewer's two possible participant
slots and counts Conversations whose own `last_incoming_sequence > last_read_sequence`. It does
not count Messages, materialize a counter or use `Notification`.

## 7. Blocking, reporting and moderation

Block/unblock derives the other User from the authorized Conversation. PUT is idempotent; DELETE
removes only the viewer's edge. The response exposes only the viewer's own edge and neutral
effective send availability. An opposite edge survives DELETE and is never identified.

The report route accepts only constrained reason and optional details. M2 derives Conversation,
recipient/sender slots and evidence from the canonical Message. Foreign, outgoing, missing and
unreportable targets return non-browsable `404 MESSAGE_NOT_FOUND`; invalid report content returns
`422 MESSAGE_REPORT_INVALID`. A duplicate returns its existing state with `created=false` and
consumes no quota. The state route returns only IDs for reports owned by the current User.

The moderator list contains queue metadata only and omits evidence text and reporter details. The
detail DTO exposes exactly M2's bounded evidence snapshot, resolution and retention state. It
contains no transcript, neighboring Message, Conversation lookup, email or User UUID. Resolution
uses the effective community-moderator capability and M2's atomic tombstone/audit operation. A
different second terminal outcome returns `409 MODERATION_CONFLICT`; purged evidence remains null
and is never reconstructed from Message history.

## 8. Idempotency and abuse ordering

Start and append perform these steps in one transaction:

1. authenticate and establish handle/participant plus an initial profile-eligibility check;
2. let M1 acquire canonical User/Conversation locks and enforce M2 block state;
3. obtain M1's authoritative `conversation_created` / `message_created` result;
4. lock and re-check both profiles to close the lifecycle race;
5. derive abuse event types and reserve all required capacity before commit.

An existing sender/client UUID consumes no capacity. A new Message consumes one
`direct_message_sent`; a genuinely new Conversation plus first Message consumes that event and one
`new_direct_conversation`. M2 preflights every requested window before inserting any event. A
reservation failure therefore rolls back Message, Conversation and any event from the attempted
operation. Report duplicate detection similarly precedes its one
`direct_message_report_created` reservation.

## 9. Error, plaintext, logging and audit contract

The stable M3 vocabulary includes `CONVERSATION_NOT_FOUND`, `MESSAGE_NOT_FOUND`,
`MESSAGING_UNAVAILABLE`, `MESSAGE_BODY_INVALID`, `MESSAGING_READ_INVALID`,
`MESSAGING_CURSOR_INVALID`, `MESSAGE_REPORT_INVALID`, `RATE_LIMITED`,
`MODERATION_REPORT_NOT_FOUND`, `MODERATION_RESOLUTION_INVALID` and `MODERATION_CONFLICT`.
Cross-participant IDs use the same 404 response as absent IDs.

Message normalization and the 4,000-character boundary remain authoritative in M1. HTML-looking
fragments, quotes, ampersands, Unicode and newlines are returned as raw JSON strings for ordinary
Angular text interpolation; no HTML sanitization, Markdown or trusted-HTML path is introduced.

The handlers add no body, preview, report details/evidence or moderator-note logging. Existing
request middleware logs request metadata/request ID only. Ordinary send/read/block creates no
AuditEvent or Notification. M2's minimized moderator resolution AuditEvent remains authoritative
and contains only outcome metadata.

## 10. Verification and next boundary

PostgreSQL-backed M3 coverage verifies authentication/CSRF, participant IDOR resistance, neutral
initiation/send failures, plaintext and length boundaries, sender derivation, retry quota behavior,
rate rollback, simultaneous initiation, inbox/history pagination, explicit monotonic read state,
unread Conversation count, block direction/idempotency, inactive identity projection, recipient
reporting/state, moderator queue/detail/resolution, tombstones and purged evidence behavior.

Final isolated evidence was:

- M3 API suite: 7 passed;
- combined M1/M2/M3 plus auth/privacy/moderation regression: 61 passed, 1 expected Mailpit-only
  skip;
- complete backend suite: 1,330 passed, 2 expected Mailpit-only skips;
- Ruff format/check and strict mypy passed for 107 source files;
- Alembic current/head remained `20261005_0043` and `alembic check` reported no new operations;
- Markdown links, secret hygiene and `git diff --check` passed.

M3 needs no migration. Every PostgreSQL test used the isolated automation database; live
PostgreSQL, Garage, illustration/factory output and backup checkpoints were untouched.

M4 subsequently added the Angular routes, navigation, unread badge, inbox/conversation/composer,
block/report dialogs, EN/RU rendering and evidence-only moderator integration described in
[`PREPRODUCTION_M4_MESSAGING_FRONTEND.md`](PREPRODUCTION_M4_MESSAGING_FRONTEND.md). M3 deliberately
does not implement `SMC_MESSAGING_EXCHANGE_ENABLED`; C2 still owns fail-closed production
activation, so these local/test API routes are not authorization to activate the extension in
production.
