# Pre-production M2 — Messaging Abuse and Moderation Controls

**Implementation date:** 2026-10-05

**Status:** CLOSED. M3 and M4 subsequently closed; X1 is the next package and has not started.

## 1. Reconciliation and scope

M2 started from clean `main` at
`5f4c7074bf749b9be67f864b60d1526dd4e921f8`. Reconciliation confirmed that M1 already supplied
the fixed two-slot Conversation, immutable Message, sender-scoped idempotency, monotonic sequence,
read state, and moderation-tombstone body shape. The existing discussion moderation capability,
terminal row-locked Resolution pattern, minimized `AuditEvent`, and PostgreSQL abuse-event ledger
were reusable without merging public-discussion and private-message reports.

M2 adds only:

- directed `UserBlock` persistence and messaging-only enforcement;
- a dedicated `DirectMessageReport` / `DirectMessageReportResolution` aggregate;
- recipient-only reporting and bounded immutable evidence capture;
- evidence-only internal moderator queue/detail projection and terminal resolution;
- atomic canonical Message tombstoning;
- 90-day post-resolution evidence retention, minimal legal/safety hold fields, and a bounded purge
  primitive;
- three messaging account budgets in the existing PostgreSQL operational ledger;
- additive Alembic revision `20261005_0043` and focused verification.

M2 adds no HTTP route, frontend, feature gate, Exchange entity/context, Notification, email,
realtime transport, export change, worker schedule, or account-erasure command.

## 2. UserBlock

`user_blocks` contains a UUID key, `blocker_user_id`, `blocked_user_id`, and `created_at`.
PostgreSQL rejects self-edges and duplicate directed pairs. Both User references use
`ON DELETE CASCADE`, so C1 permanent erasure removes either incoming or outgoing edges without
retaining unnecessary identity.

The internal operations are `create_block`, `remove_block`, `is_blocked`, and
`messaging_block_exists_between`. Create/remove lock the two User rows in canonical UUID order and
are idempotent. That same pair lock is already used by M1 sends, so block creation/removal and sends
serialize before the send-side block check.

An edge in either direction rejects both a new Conversation and any new send in an existing
Conversation for both participants. A block does not erase history or change sequence/read state.
Unblock deletes only the actor's exact directed edge. No block field or operation changes Follow,
Feed, profiles, public Items, comments, Saved, ShareLinks, Notifications, or future Exchange
eligibility, and no public block projection exists.

## 3. DirectMessageReport schema and authorization

`direct_message_reports` stores:

- nullable lifecycle-safe reporter and source Message references;
- immutable reporter and sender slots, constrained to opposite slots;
- the shared five-value discussion-report reason vocabulary;
- optional normalized reporter details bounded to 1,000 characters (`other` requires details until
  those details are retention-purged);
- the exact reported body, original Message time, and Conversation creation time;
- nullable public sender handle/display-name evidence as one all-or-nothing pair;
- report creation time, purge deadline/time, and explicit hold time/reason/release time.

The partial unique reporter/Message index makes one report per recipient and Message authoritative
while both references remain. The service loads and locks the exact Message, derives Conversation
membership and both slots server-side, accepts only the recipient of an incoming Message, and
rejects unrelated Users, outgoing/self reports, unavailable Messages, and moderation tombstones.
A valid duplicate returns its existing Report and consumes no new abuse slot.

## 4. Evidence boundary

Evidence capture is atomic with Report creation. Its allowlist is exactly:

- reported body;
- original Message and Conversation timestamps;
- immutable sender slot;
- current active PublicProfile `handle` and `display_name`, only when the sender also has a live
  active account;
- constrained reason and bounded reporter details.

No sender profile produces the neutral `NULL`/`NULL` identity shape. There is no sender User UUID
in the moderator projection. The aggregate has no neighboring-message, transcript, email, bio,
location, link, private Item, note, session, device, or IP field. The moderator service selects
Report plus Resolution only; it exposes no Conversation/message-around-report reader.

## 5. Resolution, tombstone, and audit

`direct_message_report_resolutions` permits one unique terminal Resolution per Report, with nullable
`ON DELETE SET NULL` moderator reference, `no_action` or `message_removed`, optional normalized
1,000-character private note, and creation time. The internal detail/list/resolve operations require
the existing effective `is_community_moderator` capability. Repeated or concurrent resolution
returns the already committed terminal decision; it cannot replace the outcome.

For `no_action`, the Message remains unchanged. For `message_removed`, the transaction locks the
Report and source Message, creates the Resolution, sets `DirectMessage.body = NULL`, sets
`moderation_removed_at`, assigns the retention deadline, and appends audit before commit. The
Message retains its ID, sender slot, client ID, sequence, and unread effects. A rollback restores
all of Resolution, deadline, tombstone, and audit state.

Audit is `action=direct_message_report.resolved`, resource type/id, actor/request identity, and
`metadata_json={"outcome": ...}`. It contains no Message/evidence body, reporter details, moderator
note, Conversation, profile fields, or private context. Resolution creates no Notification, email,
job, sanction, or public signal.

## 6. Evidence retention and hold

The lifecycle is:

1. unresolved: evidence exists, no Resolution and no purge deadline;
2. resolved: deadline is exactly `resolution.created_at + timedelta(days=90)`;
3. purged: body, sender handle/display name, reporter details, and Resolution note are `NULL`, while
   `evidence_purged_at` records the operation.

Reason, terminal outcome, Report/Resolution identifiers, source timestamps, slots, and lifecycle
times remain minimal history. Evidence expiry never changes the canonical Message: a
`message_removed` Message remains a tombstone and a `no_action` Message remains readable to its
participants.

The minimal hold shape is `retention_hold_at`, a required bounded `retention_hold_reason`, and
nullable `retention_hold_released_at`. Ordinary Reports have all three fields `NULL`. Placement and
release are row-locked internal primitives; an active hold is explicit and blocks purge. M2 does
not add case management, an operator/UI workflow, or audit policy for future hold actions.

`purge_due_direct_message_report_evidence` accepts a batch size of 1–500, inner-joins a Resolution,
selects only due unpurged rows without an active hold, orders deterministically, and uses
`FOR UPDATE SKIP LOCKED`. Repeated execution is idempotent. M2 deliberately does not schedule it;
C1/C2 may operationalize the tested primitive.

## 7. Abuse policy and M3 integration

The existing `community_abuse_events` ledger remains the single minimal User/type/time operational
table and now accepts three additional values. Exact per-User windows are:

| Event                           | 10 minutes | 24 hours |
| ------------------------------- | ---------: | -------: |
| `direct_message_sent`           |         30 |      200 |
| `new_direct_conversation`       |          5 |       20 |
| `direct_message_report_created` |         10 |       50 |

Reservations serialize on the User row, preflight every requested event/window before inserting
any event, and share the caller transaction. The ledger stores no body, target, reason, identity
snapshot, IP, or device. Report creation checks target/recipient/duplicate state before reserving;
therefore only a genuinely new Report consumes capacity.

M3 must use the M1 persistence result inside one transaction: authenticate and establish target
eligibility, acquire the canonical User-pair locks, enforce either-direction Block, execute the
M1 idempotent persistence operation, then derive reservations from `message_created` and
`conversation_created` before commit. A duplicate Message maps to no event; a new Message maps to
one send event; a genuinely new Conversation plus first Message maps atomically to send and
new-conversation events. A rejected reservation rolls the uncommitted Message/Conversation back.
This ordering resolves the first-conversation race without redesigning M1 idempotency.

## 8. Lifecycle and migration

Block User FKs cascade. Report reporter/source-Message and Resolution moderator FKs use
`ON DELETE SET NULL`; Resolution cascades only with its owning Report. Message authorship remains
the M1 sender slot. Account erasure can therefore remove live User/Profile links while bounded
Report evidence survives only until its deadline/hold policy. Sender identity evidence is a
retention-governed public snapshot and is removed by purge.

Revision `20261005_0043` is additive on upgrade and is safe with zero or existing M1 rows. Downgrade
drops only M2 tables and deletes the three new ephemeral messaging ledger event types before
restoring the previous abuse-event check constraint; it does not alter M1 Conversations/Messages.

## 9. Verification and next package

Focused tests cover Block direction/idempotency/races/erasure, report authorization/evidence/privacy,
terminal and concurrent resolution, atomic rollback, tombstone/unread invariants, minimal audit,
90-day retention, hold/release, bounded idempotent purge, lifecycle-safe FKs, all six rate windows,
multi-event/concurrent reservation, M1 regression, and `0042 → 0043 → 0042 → head` migration.

M3 subsequently added the participant-scoped messaging HTTP contracts, pagination, idempotent
send/read behavior, report/block endpoints and moderator DM-report routes without changing M2's
persistence or abuse policy. See
[`PREPRODUCTION_M3_MESSAGING_API.md`](PREPRODUCTION_M3_MESSAGING_API.md). M4 subsequently added
the responsive messaging frontend and evidence-only moderator integration; the default-OFF
capability implementation remains C2.
