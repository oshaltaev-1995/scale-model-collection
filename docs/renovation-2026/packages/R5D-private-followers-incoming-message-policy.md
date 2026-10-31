# R5D — Private Followers & Incoming Message Policy

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Accepted base:** `2a5798fbd7931cbd03caf281dc343a1297988de7`

**Branch:** `codex/renovation-r5d`

**Tested application/browser harness:** `85095873f947ce5891250c6510025c32f70f16d7`

**Alembic:** sole/current head `20261031_0071`; clean drift; additive migration round-trip tested

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Disposition and boundary

Independent review accepted cumulative R5C/R5C.1/R5C.2 at the exact R5D base. The review verified
the GitHub lineage/source, evidence ZIP and `34/34` payload hashes, inspected the red/green
PostgreSQL evidence and ran a bounded exact-source query/cursor probe. It did not independently
rerun the application stack. The prior R5C `NEEDS FIX` findings remain historical.

The Owner then accepted ADR-R5-001 sections 2–5 for this bounded package. R5D adds private incoming
relationship management, symmetric social block effectiveness and a recipient preference for a
new ordinary conversation. It does not add friendship, public followers/counts, message-history
deletion, notifications, realtime chat, transactions/transfers, a new feed or R5E/R6 work.

## Implemented contract

### Private one-way Followers

- `GET /api/v1/follows/incoming` derives the target owner from the authenticated session. It uses
  deterministic `(created_at DESC, id DESC)` keyset traversal, default/max page sizes `24/48`, a
  strict versioned cursor and one exact private count of retained incoming rows.
- Current active account/profile/current-consent identity is enriched set-wise only for the page.
  Directory opt-in is deliberately not required. Either block direction or any identity
  ineligibility produces only `available=false`, relationship UUID/time and no target data.
- Safe available identity is limited to current handle, display name and canonical profile path.
  Email, User/profile UUID, former identity, hidden fields, suppression reason and block direction
  are absent from the response DTO.
- `DELETE /api/v1/follows/incoming/{relationship_id}` is target-owner scoped, repeat-safe and locks
  the exact relationship after the canonical User pair. An old ID cannot remove a later refollow.
  Removal is not Block and creates no notification.
- `/following` remains compatible; `/followers` is its private companion with honest total,
  loading/error/retry, neutral rows, bounded paging and account/visit/request fencing.

No incoming list/count exists on public profile routes. Guest requests remain 401; another signed-in
account cannot select a target owner or read/remove its rows.

### Symmetric block effects

Follow creation, outgoing/incoming removal and Block serialize on the same UUID-ordered User-pair
lock. A block in either direction neutrally prevents new Follow and suppresses effective Follow for
legacy Feed, Community follower audiences, pairwise Directory and contact actions. Stored edges
remain available only as neutral owner-private management rows.

This derived suppression does not alter canonical public Collection/Item or anonymous route
authorization, ShareLinks, Community's existing Post/Saved policy, or historical rows.

### Recipient policy for a new ordinary conversation

Migration `20261031_0071` adds `PublicProfile.incoming_message_policy` with a database/model default
and check constraint:

| Value | New ordinary conversation rule |
| --- | --- |
| `people_i_follow` | recipient currently effectively follows sender; default |
| `any_active_profile` | both participants satisfy current live-profile rules |
| `nobody` | ordinary initiation unavailable |

The direction is deliberately recipient → sender. Sender → recipient does not satisfy the default.
The field is owner-only, omitted from public DTOs and preserved when an unrelated profile update
omits it. Preference save uses the existing expected-version/CSRF/audit boundary and a separate UI
draft, so it does not reset Directory opt-in or unsaved profile fields.

`GET /api/v1/direct-conversations/by-participant/{handle}` first resolves an existing canonical
conversation. If none exists, it returns only advisory `available`, `viewer_profile_required` or
neutral `unavailable`; it never returns the recipient's policy or block direction and never creates
state. The public-profile action consequently distinguishes **Open conversation**, **Message**, a
viewer prerequisite and neutral unavailability without treating preflight as authorization.

The first ordinary Send remains authoritative. Existing pair creation holds the canonical User
locks; R5D then locks/rechecks both profiles and the exact direction-specific Follow before commit.
A stale policy/follow/block/profile change rolls the transaction back, leaving no empty
conversation, Message or abuse reservation. Existing participant conversation/history is resolved
before initiation policy and retains the established live-profile/symmetric-block send rule.

### Exact Exchange invitation

An exact live Exchange offer bypasses only the ordinary preference. Both live profiles, capability,
pair block, exact current offer, owner/recipient relationship and existing contextual projection
remain required. The offer is rechecked at Send. Withdrawn, stale or foreign context returns the
existing neutral conflict and never falls back to an ordinary message. No ownership, reservation,
transaction or transfer is created.

## UI and continuity

- `/following` and `/followers` share one compact relationship navigation without a public count.
- Available incoming identities link to the exact profile. A bounded, account-scoped return key
  restores the list page, scroll and focused row through explicit return and Browser Back/Forward;
  a missing row falls back to the heading.
- Confirmed removal is reconciled locally before refresh. A later refresh error is separate and
  cannot resurrect the row or double-decrement an authoritative total.
- Cursor errors recover explicitly to the first page; they never broaden through a silent request.
- Profile actions and preference requests are fenced by account, route/visit and current request.
- RU/EN, Light/Dark, keyboard focus/status and 1440/768/390/320 px states use existing OMA tokens.
  The 768 px public-profile actions use a responsive grid so the Message label cannot collapse
  vertically.

## Data, query and migration shape

No new Follow table, follower snapshot, event store or index is introduced. The incoming page uses
the existing target/created index, an exact count, a bounded page query and set-wise identity/block/
consent enrichment. The representative 10,000-row fixture returned a constant five SQL statements
for 24- and 48-row pages. The page plan used
`ix_public_profile_follows_target_created`; the count sequential scan reflects the deliberately
single-target 10k fixture and completed locally in `1.371 ms`. No speculative index is justified.

The sole schema change is the additive preference column/check constraint. Existing rows receive
the conservative `people_i_follow` default. The migration test upgrades from `20261031_0070`,
proves the default/constraint, downgrades without losing the profile row and upgrades to head again.
No discoverability, consent, Follow, conversation or real data is rewritten.

## Validation summary

| Gate | Result |
| --- | --- |
| focused PostgreSQL policy/security/migration | `47/47` passed |
| backend static | Ruff format/check pass; mypy pass for six changed source files |
| focused Angular | `50/50` passed across five affected files |
| full Angular | `733/733` passed across 99 files |
| frontend quality | lint and changed-file Prettier pass; i18n `3771/3771` |
| optimized builds | web/native pass; `686.31 kB`, estimated transfer `161.16 kB` |
| real isolated browser | `3/3` multi-account journeys passed |
| visual evidence | eight originals inspected; no page overflow; keyboard/focus asserted |
| 10k incoming projection | five statements/page; `13.081/11.912 ms` first/later 24-row pages |
| schema | sole/current `20261031_0071`; no drift; round-trip integration pass |
| cleanup | zero fixture users/follows/conversations/Catalogue items and zero storage objects |

The initial bundle is `+0.11 kB` versus the recorded R5C boundary (`686.20 kB`); estimated transfer
is `+0.08 kB`. Existing initial/component budget warnings remain visible and no budget or
optimization was changed. A native build is not native-device acceptance. Local synthetic timings
are not a production SLA.

## Inherited and not tested

Exact public Collection/Item and anonymous route policy source is unchanged; R5D changes no such
DTO/endpoint. R5C Directory's accepted Unicode/navigation/privacy evidence is inherited at the
exact base, while affected symmetric block consumers are included in the 47-case R5D run. R5B Saved,
R4D Exchange projection and existing message-history persistence remain their accepted source
boundaries; R5D adds focused regressions instead of replaying R1–R4/R8 gates.

Production, real accounts/social data, deployment, production migration, native devices and the
full release gate are `NOT TESTED`. R5E social consolidation, R6 design work, R7 factory and R8 were
not started.

## Evidence and stop

Original screenshots are under
`artifacts/renovation-2026/R5D-20261031-01/browser/real/`; the evidence ZIP and external SHA-256 are
recorded in the dated run report. The isolated stack used only synthetic package fixtures and was
removed with its volumes after exact cleanup.

R5D stops at local `PASS`; independent acceptance remains pending. Production is unchanged,
`NOT TESTED`, `NOT DEPLOYED`.
