# Pre-production M4 — Direct Messaging Frontend

**Implementation date:** 2026-10-05

**Status:** CLOSED. X1 is the next separately reviewed package and has not started.

## 1. Scope delivered

M4 adds the responsive EN/RU frontend for the closed M1–M3 direct-messaging contracts:

- typed Angular messaging DTOs and one HTTP service;
- authenticated `/messages` and `/messages/:conversationId` routes;
- a Community-navigation Messages entry with a request-driven unread-conversation badge;
- desktop two-pane and mobile route-based inbox/conversation layouts;
- chronological history, bounded older-message loading and scroll-position preservation;
- explicit read advancement only when a user opens a conversation;
- retry-safe plaintext composition using one stable `client_message_id` until authoritative success;
- a first-message dialog on another authenticated collector's public profile;
- truthful block/unblock state and send-unavailable rendering;
- recipient-only message reporting with duplicate-report feedback;
- an evidence-only direct-message report family in the existing moderator workspace;
- responsive, localized, keyboard-usable and Axe-covered states.

M4 adds no backend route, schema migration, feature gate, realtime transport, Notification row,
email, attachment, rich-text, group-chat, Exchange entity/context, account-erasure behavior,
worker job, generated/factory data, or backup-format change.

## 2. Routes and shell integration

Both message routes use the existing authenticated guard and lazy-load the same workspace
component. `/messages` is the inbox/list state. `/messages/:conversationId` is a direct, reload-safe
conversation state. No first conversation is selected automatically on desktop. On narrow screens,
the inbox and conversation are separate route-driven views with an explicit Back to inbox action.

Messages appears in the Community navigation between Saved and Notifications. Its badge is the M3
count of unread Conversations, never a count of individual Messages, and visually caps at `99+`.
The label retains the real count for assistive technology. The count is refreshed at authenticated
shell initialization, explicit read completion and successful send; there is no polling.
Transient count failures preserve the last known value instead of publishing a false zero.

## 3. Inbox and conversation behavior

The inbox consumes the opaque cursor and newest-first ordering exactly as supplied by M3. It shows
only the other participant's safe projection, the bounded 200-character latest-message preview,
time, unread state and neutral inactive/deleted labels. Available participant handles may link to
their public profile; unavailable identities expose no stale link.

History consumes newest-first M3 pages but renders them in natural chronological order. Older
pages are prepended and preserve the reader's scroll position. A route/request version guard
prevents late conversation responses from replacing a newer selection. Opening a conversation is
the explicit user action that advances its read marker through the authoritative last sequence.
Inbox and shell unread state are updated from the returned read state.

Message bodies are rendered only through Angular text interpolation with preserved newlines. M4
uses no `innerHTML`, Markdown renderer or URL conversion. Moderation removals use the localized
neutral tombstone and retain their sequence position.

## 4. Send and public-profile initiation

The composer submits only on an explicit Send message action, enforces the shared 4,000-character
limit and is disabled when M3 reports `send_available=false`. Each draft receives one browser UUID.
That UUID and the draft remain unchanged after a failed request so an explicit retry resolves
through M3 idempotency. Both are cleared only after an authoritative success. A successful send is
de-duplicated by server Message ID before local append and then refreshes inbox/unread projections.

An authenticated non-owner sees Message on an active public profile. The accessible focus-trapped
dialog sends `target_handle`, plaintext body and the stable client UUID to the M3 start endpoint,
then routes to the returned Conversation. Guests and profile owners do not receive this entry
point. Server authorization remains authoritative for races involving profile, account or Block
state.

## 5. Block and report UX

Block requires an explicit confirmation, never hides history, and disables sending according to
the returned state. Unblock removes only the viewer's own edge. When sending remains unavailable
after unblock, the UI uses neutral wording and does not reveal whether the other participant has a
Block edge or another eligibility condition.

Only an available incoming Message receives a Report action. The focus-trapped dialog uses the
shared five-reason vocabulary, bounded optional details, and requires details for `other`. Existing
report state is loaded from the M3 state endpoint; an idempotent duplicate (`created=false`) is
reported truthfully as already submitted. The dialog explicitly states that moderators receive
the selected Message evidence rather than the full conversation.

## 6. Moderator integration and privacy boundary

The existing guarded moderator route now has separate Discussion reports and Direct-message
reports families. The direct-message list renders only M3 summary metadata. Detail renders only
the submitted reason/details, source times, bounded sender identity snapshot when present,
reported body or retention-purged state, hold indicator and terminal resolution. It provides no
Conversation link, neighboring-message reader, arbitrary participant lookup, email, private Item,
Collection or account data.

The only terminal choices are No action and Remove message. Removal uses a specific confirmation
and produces the M2/M3 neutral Message tombstone. Purged evidence disables removal while retaining
the minimal resolution history.

## 7. Localization, accessibility and responsive behavior

All new visible and assistive copy has stable EN/RU catalog identifiers. Deleted collector is
rendered as `Deleted collector` / `Удалённый коллекционер`. Dialogs use the shared focus trap,
restore focus on close, expose a name and modal semantics, and close by explicit control, backdrop
or Escape when no request is pending. The conversation history is keyboard focusable, controls
meet the shared minimum target size, and status/error messages use appropriate live roles.

The layout is bounded at 320 px, 390 px, tablet, desktop and wide desktop widths. Desktop preserves
the two-pane workspace; mobile preserves full-width list or conversation without horizontal
overflow. EN/RU layouts and the inbox, conversation, report dialog and moderator evidence detail
are covered by isolated Playwright/Axe checks.

## 8. Verification evidence

M4 verification uses only frontend unit tests and an isolated mock Playwright API. It never reads
or mutates live PostgreSQL, Garage, factory or backup state. Focused service/component coverage
checks request shapes, unread fallback, chronological rendering, explicit read, stable retry IDs,
profile initiation, inbound-only reporting, duplicate-report feedback, shell order/badge capping
and bounded moderator evidence. The Playwright path exercises collector A initiation, collector B
inbox/read/reply/block/report and moderator review/resolution, plus Russian mobile navigation and
Axe scans.

Repository-standard frontend format, lint, complete unit, EN/RU parity, localized production
builds, focused messaging Playwright, shell/profile/moderation regression, responsive overflow and
diff checks are the closure gates recorded with the package commit.

## 9. Next boundary

The next separately reviewed package is X1 — ExchangeOffer domain. M4 does not authorize or begin
X1, X2, X3, I1, C1 or C2. The default-OFF activation capability remains C2 work.
