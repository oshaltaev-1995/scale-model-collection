# Private account settings API

The local account-settings package adds private name editing, verified login-email changes,
password changes and recoverable deletion requests. Migration `20261211_0084` adds
`User.account_name`, `AccountEmailChange` and `AccountDeletionRequest`. Production deployment and
migration are separate operations; this document records the implemented local contract.

## Identity and privacy

The account name is optional private data, independent of PublicProfile, its display name and its
publication consent. Name/email/password commands preserve User, collection, personal-item and
catalogue-reference UUIDs. Existing legal-acceptance and consent history is unchanged.

Profile fields are `{account_name, email, pending_email}`. The two optional values can be null.
A name is 1–100 characters after trimming, without control characters; null clears it. An empty or
whitespace-only submitted string is rejected. Email is normalized using the existing canonical
email rules. Private Account Data Export format `1.4` includes name/email/locale in
`account_profile`; credentials and action tokens are excluded.

## HTTP contract

All paths below start with `/api/v1/account`. Authenticated mutations use the existing server
session, session-bound CSRF, exact Origin/Referer and JSON content-type checks. Request bodies are
strict: extra fields and caller-supplied User IDs are rejected.

| Method and suffix            | Body                               | Result                                                                                           |
| ---------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| `GET /profile`               | —                                  | Authenticated private profile.                                                                   |
| `PATCH /profile`             | `{account_name: string             | null}`                                                                                           | Updated private profile; email unchanged. |
| `POST /email-change`         | `{email, current_password}`        | 202 `ACCOUNT_EMAIL_CHANGE_REQUESTED`; verification queued for the new inbox.                     |
| `POST /email-change/confirm` | `{token}`                          | `ACCOUNT_EMAIL_CHANGED`; all account sessions revoked and caller cookies cleared.                |
| `POST /password`             | `{current_password, new_password}` | `ACCOUNT_PASSWORD_CHANGED`; requesting session retained, other sessions revoked.                 |
| `POST /deletion`             | `{current_password, confirm:true}` | 202 `{code:"ACCOUNT_DELETION_REQUESTED", request_id, requested_at, purge_after}`.                |
| `POST /deletion/status`      | `{token}`                          | `{request_id, requested_at, purge_after, status:"pending"}` for an eligible recovery capability. |
| `POST /deletion/cancel`      | `{token}`                          | `ACCOUNT_DELETION_CANCELLED`; no automatic login or session revival.                             |

Status-only responses use `{code}`. Account success responses are private/no-store; cookie-clearing
responses use no-store. Password policy remains 15–128 characters with the existing blocked-password
checks. Failed current-password guesses consume the per-account sensitive-operation rate limit.
Invalid public capability submissions consume the per-client-address action budget.

Email change leaves the current login email authoritative until the new inbox is verified.
A newer request invalidates earlier pending proofs. The response and pending state do not expose
whether the new address is occupied; a uniqueness conflict at confirmation returns a generic invalid
capability error. Proof is bound to the issuing credential and original email, is single-use, and
expires under the existing verification TTL (24 hours by default).

Password change invalidates outstanding reset, verification and email-change proofs. Email
confirmation and deletion also invalidate outstanding account tokens. Existing session expiry,
CSRF/origin and rate-limit errors remain authoritative.

## Public action pages

Email links target `/account/confirm-email?token=…` and `/account/recover?token=…`. These action
pages are available to both guests and signed-in viewers; `/account` itself remains authenticated.
GET links never confirm a new email, cancel deletion or otherwise change account state.

Action POSTs require CSRF bootstrap plus explicit confirmation for mutation. Both signed anonymous
CSRF and valid session-bound CSRF are supported. An unknown/revoked session cookie does not prevent
using a valid anonymous capability: optional authentication rolls back its rejected read before the
public command starts. No User ID is accepted as capability authority.

Keep action tokens out of logs, storage, analytics and login return URLs. Remove the query token from
browser history after completion. Successful email confirmation clears cached authentication and
requires sign-in with the new email. Recovery never signs the user in automatically.

## Deletion and recovery

Deletion is a request, not immediate irreversible erasure. It disables the account, revokes sessions,
preserves collections/private items/favourites and queues recovery mail. Display the server's actual
`purge_after`, exactly 30 days after `requested_at`. Queue acceptance does not prove email delivery.

Recovery requires the single-use token for the exact pending self-service generation before its
deadline. Operator status changes invalidate that recovery capability; direct operator activation of
a pending request is refused. Recovery preserves stored history but restores no old sessions; it does not create or rewrite
public-profile consent. Final erasure refuses an unexpired recovery window and remains the existing
reviewed, journaled operator workflow. This package adds no automatic final-purge scheduler.

## Transactions and frontend integration

Login holds the User row lock through fresh credential/status validation and session creation.
Account changes share that lock: preceding logins are included in revocation; waiting logins reject
stale passwords/email/status. Reset requests match the requested email and account status under the
User lock, and issuance refreshes the recipient. Verification/reset redemption locks User before its
purpose token and rereads invalidation after waiting, matching account-change lock order.

A combined name/email form uses separate commands. Handle a saved name followed by a failed email
request as partial success. Ask for the current password when requesting an email change. New-password
confirmation is a frontend equality check; the API accepts only current/new password fields.
Use existing versioned legal-acceptance endpoints when new acknowledgement is required; accepting
these documents does not imply public-profile publication consent.

Errors retain `{detail:{code}}`. Additional expected codes include `AUTH_CURRENT_PASSWORD_INVALID`,
`ACCOUNT_NAME_INVALID`, `ACCOUNT_EMAIL_INVALID`, `ACCOUNT_TOKEN_INVALID`, `ACCOUNT_TOKEN_EXPIRED`
and `ACCOUNT_DELETION_EXPIRED`; existing password-policy and auth error codes are reused.

## Delivery and validation limits

The existing worker, encrypted payloads, local SMTP/File and Mailganer adapters support the two new
message kinds with normal bounded retries. The host `requeue-email` recovery allowlist is not extended
for these kinds. Terminal delivery failures require reviewed operator follow-up through the privacy
contact. No production mail, real account or irreversible erasure was used for this package's QA.

Validation used the dedicated `smc-account-ui-20261211` automation project and
`smc_account_ui_test` database, independently of manual and visual-review data. The combined backend
suite passed 120 cases, including 16 real PostgreSQL concurrency/capability regressions; one existing
opt-in live Mailpit case was skipped. The nonempty 0084→0083→0084 migration test passed separately.
See [validation evidence](../renovation-2026/evidence/ACCOUNT-SETTINGS-20261211/backend-validation.json)
and [the implementation report](../renovation-2026/reports/2026-12-11-account-settings.md).
