# R5 Social, Discovery & Unified Saved Contracts

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** R5A source discovery and cumulative R5B, R5C and R5D independently accepted;
ADR-R5-001 and ADR-R5-002 accepted; R5E functional consolidation local `PASS`, independent
acceptance pending

**High-level Saved direction:** `OWNER-APPROVED` by PRD-17 / OWNER-SOC-002

**R5A accepted checkpoint:** `4f208dc74426c769655c593aca6e00a5507b40ac`

**R5B tested application/browser harness:** `35eed81a077790e89a37fe9430fe845353814fae`

**R5B.1 tested frontend application:** `1bcae640a22e19b4a433b78525c57559d24e3bdc`

**R5B.1 browser/evidence harness:** `e388fe29c438d312161b5b4ad8f468390c9e19e5`

**R5C tested application/browser harness:** `3b8ebe7c62d58eb71a52021c8cd3950127066abb`

**R5C.1 tested application/browser harness:** `74f5a2f9ec627883684b9869870eedee7069996d`

**R5C.2 tested backend application/test harness:** `979e07628fc130e2b69f789963c5544d6e97934d`

**R5D.1 accepted final checkpoint:** `ff3ed4e9994f2a6a650f159a93c3704c502a716c`

**R5E tested frontend application:** `54863d799ebe6836637ae4485dd5001161ffca36`

**R5E final browser/evidence harness:** `5a2f1bb1682942cd891f57ea0259d74b61045c8f`

**Accepted application/harness inherited from R4D:**
`c71a37f2176db2819eb21fc4da7d4195eef82ba7`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## 1. Purpose and boundary

R5A maps the social and private Saved capabilities that already exist, separates them from the
missing product decisions, and proposes bounded follow-up packages. It does not implement a
directory, follower surface, message preference, aggregate endpoint, migration or UI.

R5B subsequently implemented the authorized Unified Saved aggregate/UI. Independent review
accepted its bounded R5B.1 correction at `2e8949fce5e45f003cb917ba6951dd4861d085a8`. Corrected R5C
implements authenticated default-OFF Directory and is accepted at
`2a5798fbd7931cbd03caf281dc343a1297988de7`. Corrected R5D implements private incoming Followers,
symmetric social block effects and recipient-directed ordinary-message initiation while preserving
exact Exchange contact; it is accepted at `ff3ed4e9994f2a6a650f159a93c3704c502a716c`. R5E now
consolidates only the functional navigation/return/focus layer at local `PASS`. Historical package
findings below keep their attribution; they are not current pending product decisions.

This document is subordinate to the current authoritative
[MVP scope](../../MVP_SCOPE.md), [domain model](../../DOMAIN_MODEL.md),
[security contract](../../SECURITY.md) and [architecture](../../ARCHITECTURE.md). The current
contracts remain authoritative until a later approved implementation package deliberately updates
them. In particular:

- a public profile is optional and consent-bound;
- following is a private one-way preference, not an access grant;
- direct messages are participant-private and currently require two live public profiles to send;
- either direction of an existing `UserBlock` prevents conversation creation and sending without
  revealing its direction;
- Saved, Wishlist and reactions remain different concepts;
- personal photos, financial facts and private notes remain outside public/social DTOs;
- Catalogue authoring and global media publication remain Owner Admin-only;
- Community and Messaging/Exchange retain independent default-OFF runtime capabilities;
- OPS-01 prevents production work and automatic continuation.

No test named below was executed by R5A. Test files and accepted package records are cited only as
existing evidence whose scope was inspected.

## 2. Executive findings

1. **Social is not missing.** Optional public profiles, exact public-handle routes, outgoing
   Following, legacy publication Feed, Community posts/discussion/recommendations, direct messages,
   contextual Exchange messages, blocks, reports and adjacent notifications already exist.
2. **Discovery is explicit and bounded.** R5C adds an authenticated Directory over explicitly
   opted-in eligible profiles while exact `/u/:handle` links remain independent of discovery.
3. **The graph remains deliberately private.** Outgoing Following and owner-private incoming
   Followers exist; there is still no public follower graph/count or target enumeration.
4. **Follow and block now share the accepted R5 policy.** Either block direction denies new Follow
   and suppresses effective social Follow consumers while retaining the edge for neutral owner
   management. Canonical public Collection/Item ACLs remain separate.
5. **Ordinary messaging follows recipient policy.** New ordinary conversations use the current
   owner-only preference (`people_i_follow`, `any_active_profile` or `nobody`) and final Send
   rechecks it under canonical locking. Existing conversations retain their separate continuity
   contract. No-profile and unavailable states remain neutral rather than revealing target policy.
6. **Exchange contact is already a distinct, exact path.** A live public offer is a locator, not
   authority. An explicit send attaches the exact offer to a normal canonical conversation, and
   send time rechecks the offer, profiles and blocks.
7. **Saved keeps two durable stores.** `SavedPublicContent` stores private references to public
   `Collection` or physical `CollectionItem`; `SavedPost` stores private references to Community
   `Post`. R5B now aggregates them at `/saved` without replacing either store.
8. **Unified Saved is a read model, not a destructive migration.** R5B uses the original IDs and
   timestamps in a typed SQL `UNION ALL`, deterministic keyset pagination, page-bounded enrichment
   and source-specific unsave. Wishlist remains separate; no Catalogue bookmark is implied.
9. **Broad density and typography remain R6.** R5 should make journeys coherent and remove
   redundant functional navigation, but OWNER-SOC-003/004, RU plurals, spacing and system-wide
   visual polish remain R6 work.

## 3. Current eligibility vocabulary

The source does not have one universal social predicate. R5 must preserve this distinction rather
than using a directory checkbox as authority for unrelated resources.

| Predicate                            | Current source meaning                                                                                              | Current consumers                                                                                       | R5 rule                                                                                   |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| public identity eligible             | active `User`, active `PublicProfile`, latest exact publication consent covers populated fields                     | exact profile, public content, Follow target, Feed actor, Saved owner projection, messaging participant | remain the shared public-identity base                                                    |
| directory discoverable               | explicit default-false `PublicProfile.directory_discoverable` plus live identity/consent/block checks             | authenticated `/collectors` search                                                                      | never infer from profile activation or reuse as unrelated authority                       |
| effective follow                     | stored edge plus live follower account and live consented target profile/account                                    | legacy Feed and follower-audience consumers                                                             | keep stored intent separate; add pairwise block suppression only after ADR approval       |
| canonical public resource eligible   | public visibility plus owner/profile/account and lifecycle rules                                                    | public Collection/Item, legacy Saved, Feed subject                                                      | directory opt-out must not change this existing direct-public contract                    |
| Community audience eligible          | live Post, current public/follower audience, author/profile/account, current Follow where required, symmetric block | Community feeds/detail/interactions/Saved Post projection                                               | retain as Community authority                                                             |
| ordinary message initiation eligible | both participants have live current-consent profiles, not self, no block; current recipient policy authorizes a new ordinary conversation | public Profile Message action and `POST /direct-conversations` | existing conversations remain separate; final Send is authoritative                       |
| Exchange message eligible            | ordinary message eligibility plus exact live offer owned by the other participant                                   | PublicItem/Profile/Catalogue Exchange actions and message context                                       | keep separate from ordinary discovery/contact preference                                  |

The proposed R5 predicates are composed, not collapsed:

- directory search = public identity base + explicit discovery preference + pairwise social
  suppression;
- exact public URL = existing public identity/resource policy, not directory preference;
- contact action = public identity base + capability + symmetric block + the relevant ordinary or
  Exchange initiation policy;
- Saved detail = owner-private relationship + the target type's current canonical audience policy;
- neutral Saved/Following rows preserve relationship management without revealing former details.

## 4. Factual capability matrix

### 4.1 Identity, discovery and relationships

| Capability                 | Route and entry                                                                       | Actor/current eligibility                                                                                                 | Authority and persistence                                                                                                              | What works now                                                                                                 | Existing evidence inspected                                                    | Gap / planned slice                                                                 |
| -------------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| own public identity        | Angular `/profile`; `GET/POST/PATCH /api/v1/public-profile`; consent revoke endpoint  | authenticated Closed Alpha account; create/reactivate requires exact field consent                                        | `PublicProfile` plus append-only `PublicProfilePublicationConsent`; immutable handle, default-false Directory and owner-only message preference | create/edit/lifecycle/consent, Directory opt-in and independent new-conversation preference | P4/R5C plus R5D profile/migration regressions                                  | broad profile presentation remains R6                                                |
| exact public profile       | `/u/:handle`; `GET /api/v1/public-profiles/{handle}` plus public content/posts/offers | anonymous read when active account/profile/current consent; viewer-specific actions require authentication/capabilities   | current PublicProfile/public-resource projections; no account DTO                                                                      | exact-link profile, public Collections/Items, optional Community posts, follow/message/Exchange entry points   | public-profile integration/spec/E2E and accepted P4/P5/M4/I1 contracts         | exact handle is not search; action density remains R5/R6                            |
| collector directory/search | `/collectors`; `GET /api/v1/collectors`; owner preference in `/profile`               | authenticated eligible participant; target active account/profile/current consent, explicit opt-in and no symmetric block | `PublicProfile.directory_discoverable`; live bounded read projection; exact route remains independent                                  | normalized handle-prefix/display substring search, keyset pages and bounded profile return                     | cumulative R5C independently accepted at `2a5798f...`                          | preserve; broader discovery/recommendations excluded                                |
| outgoing Following         | `/following`; profile Follow button; `GET/POST/DELETE /api/v1/follows...`             | authenticated participant; eligible non-self target; follower needs no profile; either block direction denies creation    | `PublicProfileFollow`; stored intent survives temporary target suppression/block and effective use is derived                         | private paged state, idempotent mutation, neutral retained row/removal, block-aware effective Follow           | R5D PostgreSQL/Angular/browser evidence                                         | preserve; no public graph or notification                                           |
| incoming followers/counts  | `/followers`; `GET /api/v1/follows/incoming`; exact relationship DELETE               | target profile owner only; eligible identity rechecked per page; blocked/ineligible identity neutral                      | existing `PublicProfileFollow` and target/created index; no snapshot or second graph                                                    | exact private total, keyset pages, safe identity/neutral row, exact retry-safe removal                          | cumulative R5D independently accepted at `ff3ed4e...`; R5E preserves the contract | preserve; no public graph or count                                                   |

### 4.2 Distribution, discussion and navigation

| Capability              | Route and entry                                                                           | Actor/current eligibility                                                                                                                                  | Authority and persistence                                                               | What works now                                                                                     | Existing evidence inspected                                                                        | Gap / planned slice                                                                                                     |
| ----------------------- | ----------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| legacy publication Feed | `/feed`; `GET /api/v1/feed`                                                               | authenticated alpha participant; block-aware effective outgoing follows + effective immutable publication Activities                                       | `SocialActivity`, `PublicProfileFollow`, Likes and `SavedPublicContent` personalization | chronological Collection/Item/contribution activities, Like, save target, privacy recheck          | P5.6 plus R5D both-direction block regressions                                                        | compatibility surface remains; do not silently merge with Community                                      |
| Community               | `/community`, `/community/posts/:postId`, author profile chronology; Community capability | authenticated participant for For You/Following and writes; Latest/detail may be optional-auth subject to audience; publishing requires own public profile | `Post`, media, links, reactions, comments, `SavedPost`, reports, recommendation state   | composer, Latest/Following/For You, discussion, save, reports, notifications, block-aware audience | Community backend/unit/frontend/E2E suites and `COMMUNITY_NETWORK.md`                              | dense screens and separate Saved-post section; functional consolidation in R5, broad presentation in R6                 |
| adjacent notifications  | `/notifications` and preferences; notification API                                        | authenticated alpha participant; current source privacy rechecked                                                                                          | `Notification` and preferences; DM unread is a separate conversation count              | discussion/source links, explicit read, unavailable neutral rows, preferences                      | notifications/preferences integration/spec/E2E                                                     | no follow/save/reaction notification contract; R5 must not invent one                                                   |

When Community is enabled, the shell shows Community and hides the competing legacy Feed link;
`/feed` remains reachable for compatibility. When Community is disabled, the legacy Feed link is
shown. R5A does not deprecate either data source or route.

### 4.3 Messaging

| Capability                  | Route and entry                                                                                                          | Actor/current eligibility                                                                                             | Authority and persistence                                                                             | What works now                                                                                                                               | Existing evidence inspected                                                        | Gap / planned slice                                                                                                                   |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| ordinary direct message     | `/messages`, `/messages/:id`; Message on another active profile; direct-conversation APIs; Messaging/Exchange capability | existing pair first; otherwise both live profiles, no pair block and recipient policy (`people_i_follow` is recipient → sender) | canonical `DirectConversation`, immutable ordered `DirectMessage`, owner-only profile preference, reports | non-mutating action preflight, atomic authoritative first Send, history/unread/idempotency, existing conversation continuity | R5D backend/Profile/UI/browser plus M3/M4 evidence                                 | implemented locally; preference does not close existing history                                  |
| contextual Exchange message | PublicItem/Profile/Catalogue offer action and same Messages route                                                        | both live profiles, no pair block and exact currently eligible offer owned by other participant; ordinary preference ignored | message `exchange_offer` context; current projection re-authorized set-wise                           | cancel creates nothing; exact send creates/reuses conversation; stale offer fails with no ordinary fallback; history bounded                | accepted cumulative R5D plus I1 and accepted R4D                                 | no transaction/transfer engine; preserve through R5E                                               |

The existing block is symmetric for start/send: either directed edge produces the same neutral
unavailable outcome. It does not erase participant-authorized history. Account erasure removes live
participant identity and block/follow/save rows through existing boundaries while preserving a
neutral surviving-participant message history.

### 4.4 Private Saved stores

| Capability                            | Route and entry                                                                                                                        | Actor/current eligibility                                                                                         | Authority and persistence                                                            | What works now                                                                                         | Existing evidence inspected                                     | Gap / planned slice                                                  |
| ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------- | -------------------------------------------------------------------- |
| public Collection/physical-item Saved | `/saved`; Save controls on canonical public Collection/Item and legacy Feed; source `/api/v1/saved`; aggregate `/api/v1/saved/unified` | authenticated alpha participant; target currently canonical-public, non-self                                      | `SavedPublicContent` points to exactly one `Collection` or physical `CollectionItem` | idempotent source save plus R5B aggregate filters/keyset/neutral/remove                                | existing P5.5 tests plus R5B aggregate integration/browser      | R5B implemented locally; source API remains compatible               |
| Community Post Saved                  | Post cards/profile/community; source Community APIs; aggregate `/api/v1/saved/unified`                                                 | authenticated participant; current Post audience and symmetric block policy; OFF aggregate is neutral/remove-only | `SavedPost` points to one `Post`                                                     | idempotent source save, R5B aggregate projection, neutral OFF management and shared removal rate event | existing Community tests plus R5B aggregate integration/browser | R5B implemented locally; duplicate Community list replaced by a link |
| Wishlist                              | `/wishlist` and Wishlist APIs                                                                                                          | owner-private acquisition intent under its own visibility/mutation contract                                       | Wishlist aggregate                                                                   | acquisition planning and fulfillment remain independent                                                | existing Wishlist contracts/tests, not reopened in R5A          | explicitly excluded from Unified Saved                               |

“Item” in existing Saved means a collector's physical `CollectionItem`, not the global reference
`CatalogueItem`. There is no approved Catalogue bookmark target.

### 4.5 Requirement and backlog trace

| Capability/finding                       | Requirement/backlog authority                               | Proposed destination                          |
| ---------------------------------------- | ----------------------------------------------------------- | --------------------------------------------- |
| optional profile, directory and Follow   | PRD-08; `OWNER-SOC-005`                                     | ADR-R5-001; R5C directory and R5D relations   |
| incoming followers and ordinary contact  | PRD-08; `OWNER-SOC-006`                                     | ADR-R5-001; R5D                               |
| one Saved destination                    | PRD-17; `OWNER-SOC-002`                                     | ADR-R5-002; R5B                               |
| concise social journeys                  | PRD-16; `OWNER-SOC-003`, `OWNER-SOC-004`; `AUD9-011`        | R5E functional consolidation; R6 presentation |
| RU counters and notification spacing     | `OWNER-UX-022`, `OWNER-UX-023`                              | R6; not silently closed by R5                 |
| exact discussion notification navigation | `OWNER-SOC-001`, already closed at repository/package level | preserve through R5                           |
| avatar absence                           | PRD-13                                                      | explicit R5 exclusion; no automatic upload    |

This trace is a crosswalk for the capability tables rather than a claim that a later package is
authorized. Existing P4/P5/M3/M4/I1/Community contracts remain the behavioral source of truth.

## 5. Current source and persistence map

| Concern                                      | Current authoritative source/symbol                                                                                                 |
| -------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| profile DTO, create/update/revoke/exact read | `api/public_profiles.py`; `PublicProfile`, `PublicProfilePublicationConsent`, `IncomingMessagePolicy`; consent predicate           |
| follow mutation/list/effectiveness           | `api/follows.py`; `follows.py`; `PublicProfileFollow`; outgoing/incoming lists; `effective_followed_profile_ids()`                  |
| legacy Feed                                  | `api/feed.py`; `feed.py`; `SocialActivity`                                                                                          |
| Community feeds/posts/discussions/saves      | `api/community_feeds.py`, `api/community_posts.py`, `api/community_interactions.py`; `Post`, `PostComment`, `SavedPost`             |
| ordinary/contextual messaging                | `api/direct_messaging.py`; messaging helpers; initiation-policy check; `DirectConversation`, `DirectMessage`, `UserBlock`           |
| public Collection/item Saved                 | `api/saved_content.py`; `saved_content.py`; `SavedPublicContent`; `list_saved()`                                                    |
| notifications                                | `api/notifications.py`, `api/notification_preferences.py`; source-specific safe links                                               |
| Angular route/entry ownership                | `frontend/src/app/app.routes.ts`, `app.html`, profile/following/feed/community/messages/saved components and typed services         |

Relevant accepted contracts are
[P5.1 Follow](../../PLATFORM_P5_1_FOLLOW_MODEL.md),
[P5.5 Saved Public Content](../../PLATFORM_P5_5_SAVED_PUBLIC_CONTENT.md),
[P5.6 Feed Privacy](../../PLATFORM_P5_6_FEED_PRIVACY_ENFORCEMENT.md),
[M3 Messaging API](../../PREPRODUCTION_M3_MESSAGING_API.md),
[M4 Messaging Frontend](../../PREPRODUCTION_M4_MESSAGING_FRONTEND.md),
[I1 Contextual Exchange Messaging](../../PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md) and
[Community Network](../../COMMUNITY_NETWORK.md).

## 6. R5 interaction map and disposition

Sections 6.1/6.2/6.3/6.5 are implemented by R5C/R5D/R5B respectively. R5E implements the bounded
functional route/return/focus part of 6.4 without authorizing a persistence merge or broad R6
redesign.

### 6.1 Find an opted-in collector

1. Authenticated collector opens **Collectors / Коллекционеры**.
2. Search accepts a handle or display name; no private account fields, location/bio text search,
   recommendations or hidden-profile hints appear.
3. Result opens the canonical `/u/:handle` page.
4. Directory opt-out removes the result but does not break an exact existing link or silently
   deactivate the profile.
5. A blocked/ineligible result is simply absent; no block direction or account state is exposed.

Primary choice: query. Permission state: authenticated participant plus opted-in target. Return:
browser Back restores the query, page and focused result.

### 6.2 Follow and understand relationships

1. The public profile has one **Follow / Подписаться** toggle.
2. `/following` remains the follower's private outgoing list and removal surface.
3. Incoming presentation is private to the profile owner; public visitors receive neither
   identities nor counts. Eligible current identities are safe links and all others are neutral.
4. Unavailable or blocked edges retain only neutral management state where the viewer is already
   authorized to manage that edge.
5. Follow never unlocks a private Collection, Item, photo or message.

### 6.3 Start an allowed conversation

1. An existing conversation opens directly; opening never sends.
2. A new ordinary conversation is offered only when both profiles and the recipient's approved
   initiation preference permit it.
3. One explicit Send creates the first immutable plaintext message.
4. A live Exchange offer uses **Propose exchange / Предложить обмен**, shows exact bounded context
   and rechecks it at Send; it is not a generic DM permission or transaction.
5. Unavailable states are neutral; either block direction is never identified.
6. Existing participant history stays readable after later opt-out/profile deactivation/block,
   while sending follows the current policy.

### 6.4 Reach feed and discussion

- Community remains the primary editorial surface while its capability is ON; legacy Feed remains
  a compatibility view rather than a second discovery directory.
- Profile chronology, Following/For You/Latest and notification links all open the same canonical
  Post detail and discussion.
- R5 may simplify duplicate navigation labels and return paths, but does not merge Activity and
  Post persistence or add new notification types.

### 6.5 Save, find and remove content

1. Existing save buttons on public physical items, public Collections, Feed cards and Community
   Posts continue using their authoritative source mutation.
2. One `/saved` destination shows **All / Items / Collections / Posts** in one deterministic order.
3. Opening an available target captures a bounded Saved return context; Back returns to the same
   filter/page/focus.
4. A currently unavailable target remains as a neutral removable reference with saved time and
   type only.
5. **Remove from Saved** deletes only the typed owner relationship. It never deletes the target,
   changes Wishlist or mutates another source.

## 7. Unified Saved read model — implemented by R5B

The detailed normative contract is
[ADR-R5-002](../adr/ADR-R5-002-unified-saved.md). R5B implements its smallest safe shape:

1. keep `SavedPublicContent` and `SavedPost` unchanged as write authorities;
2. add a new owner-private aggregate read endpoint rather than changing the existing response shape
   of `GET /api/v1/saved` or Community Saved;
3. use one SQL `UNION ALL` of owner-qualified relationship rows, normalizing
   `target_kind`, `saved_id`, target ID and `saved_at`;
4. apply type filter and strict keyset cursor in PostgreSQL, then limit before page-bounded target
   enrichment;
5. sort by `saved_at DESC`, fixed target-kind rank and `saved_id DESC`;
6. project each target through its current authoritative public/Community audience policy;
7. retain ineligible rows as detail-free entries; count relationships, not only visible targets;
8. dispatch unsave by typed owner relationship, never by untrusted target type/ID alone;
9. return one page error rather than a silently partial page if aggregate retrieval fails; target
   unavailability is a normal row state, not an endpoint failure;
10. preserve a narrow neutral/remove-only Post management boundary when Community is OFF.

This avoids copying target snapshots, changing timestamps, re-keying rows or introducing a generic
polymorphic save table. R5B measured the union/count/enrichment shape at 10,000 relationships; the
representative local plans did not justify an index.

## 8. Product decisions and disposition

R5A recommended the following. Item 1 was accepted for R5C, items 2–3 were accepted for R5D on
2026-10-31, and item 4 was accepted for R5B. Their alternatives remain historical context rather
than current implementation permission.

1. **Directory audience and fields — accepted authenticated-only.** Search only opted-in active
   current-consent profiles by normalized handle prefix and display-name text. Do not search email,
   User ID, bio, location, links, holdings, interests, posts or message history. Alternative:
   anonymous directory search, which materially increases enumeration and is not recommended.
2. **Incoming follower presentation — accepted private owner visibility, no public graph/count.**
   The owner may see safe active public identities plus neutral private/unavailable entries; other
   users see neither identities nor totals. Alternative: public aggregate count only. Public
   follower/following lists are not recommended.
3. **Ordinary conversation initiation — accepted recipient choice with conservative default.**
   Values are `people_i_follow` (default), `any_active_profile`, and `nobody`; the rule gates only a
   new ordinary conversation. Existing participant history remains readable, and existing
   conversation sending retains current profile/block checks. A live owner-created Exchange offer
   remains a separate explicit contextual invitation. Alternative: preserve today's
   `any_active_profile` default.
4. **Unified Saved unavailable rows — accepted: retain neutral removable entries.** This preserves
   owner intent and reversible privacy. Alternative omission causes silent disappearance and page
   instability. Hard target deletion still removes the FK relationship by existing cascade.

The high-level decision to have one Saved destination is already approved and is not reopened.

## 9. Dependency-ordered R5 packages

### R5B / R5B.1 — Unified Saved vertical slice and bounded correction

**Outcome:** one `/saved` destination aggregates physical items, Collections and Community Posts;
existing source mutations/data remain authoritative.

**Reuse:** `SavedPublicContent`, `SavedPost`, current safe projectors, existing Saved cards/Post
card, bounded R3 return-context conventions.

**Exclude:** Wishlist, Catalogue bookmarks, folders/tags/notes, recommendation ranking, data
migration, Feed/Community merge and broad R6 restyling.

**Decision:** architecture accepted by the R5B authorization; original implementation received
independent `NEEDS FIX`; R5B.1 correction and cumulative R5B are independently accepted at
`2e8949fce5e45f003cb917ba6951dd4861d085a8`.

**Executed evidence:** PostgreSQL owner/privacy/type/cursor/rate/removal tests; mixed-source ties;
source parity; deterministic dual-order Post removal serialization; Angular route/list/remove
races; a Community-ON browser with actual page-two/target/Saved predecessor/Back/Forward and
injected Posts read failure; separate PostgreSQL Community-OFF coverage; inspected RU/EN,
Light/Dark, 1440/768/390/320 originals; inherited guarded 10k union/count/enrichment measurement.

**Migration/index:** none; measured local plans did not justify a speculative index.

### R5C — Opt-in collector directory

**Outcome:** explicit default-OFF discoverability preference, bounded authenticated directory and
canonical result-to-profile return behavior.

**Reuse:** PublicProfile/current-consent predicate, exact public profile DTO, existing search/input
components and route return patterns.

**Exclude:** avatar upload, recommendations, ranking, contacts import, public graph, message policy
and Community redesign.

**Implemented contract:** `PublicProfile.directory_discoverable` defaults false; owner omission
preserves it; authenticated Participant search uses NFKC/whitespace/case-normalized handle-prefix
or display-name substring matching (`2..80`), literal wildcard characters, SQL eligibility and
strict public allowlists. `GET /api/v1/collectors` returns only handle, display name and canonical
profile route, in normalized-handle keyset order with page size 12/default and 24/max.

**Eligibility:** active account/profile, authoritative current publication consent, explicit opt-in
and no symmetric block. Empty input is not a list; direct public-profile policy remains independent.

**Navigation/UI:** `/collectors` owns applied `q`/cursor URL state, known account-scoped
predecessors and bounded profile return context. Reads/finalizers/focus work are fenced across
visits, account changes and destruction. The existing owner profile editor exposes the explicit
preference without discarding other drafts.

**R5C.1 correction:** activation writes the selected bounded return key onto the exact current
directory history entry while preserving Angular history state, then refreshes the same context
with activation-time scroll. Direct Back waits for a fresh page before restoring the selected card;
if it disappeared, focus and scroll move safely to the Directory heading. Forward, explicit return,
account/query/page/lifetime fencing and known-predecessor pagination remain separate. Its `İpek`
and uppercase Greek results remain valid, but PostgreSQL libc casefold was not generally equivalent
to Python full casefold.

**R5C.2 correction:** query and stored display-name matching now use NFKC, collapsed whitespace,
lowercase, U+0307 removal and final-`ς` to `σ` mapping explicitly. This finds `Weiß/WEIẞ`,
`ος/ΟΣ`, `Νίκος/ΝΊΚΟΣ` and `İpek/İPEK` without rewriting names or adding fuzzy, transliteration,
accent-folding or `ss` to `ß` expansion. Cursor identity stays bound to the returned canonical
query; the Angular implementation already used this rule and is unchanged.

**Evidence:** historical R5C evidence remains `25` focused PostgreSQL/security/migration tests,
`718` Angular tests and two browser cases. R5C.1 adds a red direct-history regression, `22` final
focused backend cases plus a separate 10k run, `721` full Angular tests, two real-browser cases and
two inspected correction originals. The 10k shape mixes opt-in/out, active/inactive profiles,
active/disabled accounts and grant/revoke consent; incomplete consent and block rows are separate
API-matrix evidence. Its EXPLAIN is representative handwritten SQL, not a captured ORM statement.
R5C.2 adds a red real-endpoint reproduction, `22` affected backend passes, one rerun 10k pass and
Ruff/mypy/schema gates; R5C.1's unchanged frontend/browser/build evidence is inherited.

**Migration/index:** additive `20261031_0070`; captured 10k plans did not justify a speculative
Directory index.

### R5D — Follower presentation and incoming-message policy

**Outcome:** coherent outgoing/incoming presentation, pairwise block suppression and explicit
ordinary conversation initiation preference while preserving Exchange contact and history.

**Reuse:** `PublicProfileFollow`, target-side index, current neutral Following rows,
`DirectConversation`, `_require_send_profiles()`, `UserBlock`, R4D proposal projection.

**Exclude:** friendship/approval graph, public follower identities, realtime chat, transaction
engine, message-history deletion and new notifications.

**Accepted/implemented contract:** the 2026-10-31 Owner authorization accepts private incoming
Followers with an exact retained-row total, neutral unavailable identities and exact owner removal;
no public graph/count exists. Symmetric block suppresses new/effective Follow, legacy Feed,
Community follower audiences, pairwise Directory and contact actions without deleting the edge or
changing canonical public Collection/Item ACLs. `incoming_message_policy` defaults to
`people_i_follow`, whose direction is recipient → sender; `any_active_profile` and `nobody` are
owner choices. Existing conversations do not reapply initiation preference. An exact live Exchange
offer remains a separate invitation and is rechecked at Send with no ordinary fallback.

**Implemented API/UI:** owner-derived `GET /api/v1/follows/incoming` and exact
`DELETE /api/v1/follows/incoming/{relationship_id}` back `/followers`; `/following` remains
compatible. The owner profile editor persists the private preference independently. Public profile
lookup resolves an existing conversation first and otherwise returns only advisory available,
viewer-prerequisite or neutral unavailable state; Send remains authoritative and atomic.

**Evidence:** `47` focused PostgreSQL policy/migration/Feed/Community cases, `50` focused and `733`
full Angular cases, `3` real multi-account browser journeys and an inspected eight-image visual set.
The 10,000-relationship fixture remains fixed at five SQL statements for page sizes 24/48; measured
first/later 10k pages were `13.081/11.912 ms`. These are isolated local observations, not a
production SLA or independent acceptance.

**R5D.1 correction:** independent review retained that evidence but marked R5D `NEEDS FIX` at
`1a46f34b3c7fe2defe7ab7cf78ac946814638dec`. R5D.1 refreshes already-retained profile rows under
the final profile lock, so ordinary Send cannot combine stale policy with a newly committed Follow.
Followers rows, totals, notices and mutation state are now owned by the exact route visit; exact
relationship presence prevents double decrement after a newer authoritative refresh, and a failed
new cursor cannot display the previous page. Profile and message-policy drafts adopt their own
responses independently. Deterministic red/green PostgreSQL/Router tests and the real isolated
browser harness cover these transitions. Corrected cumulative R5D is independently accepted at
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`.

**Migration/index:** additive `20261031_0071`; upgrade/downgrade/re-upgrade is integration-tested,
sole/current head and drift are clean. The existing target/created Follow index serves bounded page
reads; measured plans do not justify another index. Directory preference is not message permission.
R5D.1 adds no schema/query-shape change and therefore inherits the verified 10k page evidence.

### R5E — Social journey consolidation

**Outcome:** concise task-level navigation among profile, relationship, Community/legacy Feed,
discussion, Messages, Notifications and Saved; duplicate actions removed only when semantics match.

**Reuse:** current routes, cards, focus/return patterns and capabilities.

**Exclude:** data model merge, new ranking/notifications, global header/footer/typography overhaul,
avatar and broad R6 visual changes.

**Implemented contract:** strict account-scoped, 24-hour bounded return contexts now connect
Community/Profile/Notifications to canonical details and Messages while preserving route-specific
meaning. Community/Profile retain at most five page cursors; Notifications retains at most five
loaded pages. Browser Back/Forward, explicit return and a plain section link remain distinct.
Canonical deep links work without stored context. List/detail reads, finalizers and deferred focus
are fenced by account, navigation generation and component lifetime.

Saved retains its existing typed return contract but now exposes a known Previous action on an
empty cursor page and rechecks queued focus after the second animation frame. Public Profile
Compose cancel creates no conversation; an existing conversation opens without a create request.
Notifications keep exact anchors/read semantics. Legacy Feed and exact Exchange are preserved.

**Evidence:** exact-base Saved red `2 failed / 16 passed`; final `83/83` focused, `18/18` Saved and
`751/751` full Angular; `50/50` affected PostgreSQL/security; `4/4` R5E and `4/4` strengthened R5D
real-browser journeys; optimized web/native and four inspected originals. Tested frontend
application is `54863d799ebe6836637ae4485dd5001161ffca36`; final browser/evidence harness is
`5a2f1bb1682942cd891f57ea0259d74b61045c8f`.

**Disposition:** local `PASS`; independent acceptance pending. Carry broad OWNER-SOC-003/004 and
OWNER-UX-022/023 presentation work to R6.

## 10. Unresolved facts and constraints

- R5A did not execute current tests or inspect production/real social data, so it cannot assert
  current record counts or runtime health.
- R5D now applies `UserBlock` symmetrically to Follow creation/effective legacy Feed while
  preserving the already block-aware Community, Directory and messaging policies. Canonical public
  Collection/Item routes remain outside that pairwise social suppression.
- A private/no-profile account can still follow. R5D represents that incoming relationship only as
  a neutral owner-private row and never infers email/User identity.
- Public-profile publication consent and directory discoverability are different choices. A new
  directory preference cannot publish an inactive/unconsented profile, and opting out cannot be
  treated as consent revocation.
- Community capability OFF does not erase `SavedPost` rows. R5B renders them neutrally and permits
  exact owner removal without loading hidden Post data.
- Permanent FK target deletion removes current save relationships; no source snapshot exists to
  reconstruct a neutral row afterward. R5 should state this honestly rather than promise complete
  historical bookmarks.
- Existing source APIs retain offset/keyset compatibility. R5B's aggregate has its own deterministic
  filter-bound cursor and does not alter those source schemas.
- Saved pagination Previous is an account-scoped bounded Saved predecessor, not arbitrary browser
  history. Rows/count/cursor belong to an exact applied route state, and confirmed typed removals
  reconcile idempotently across reads without granting stale callbacks UI authority.
- Affected SavedPost mutations serialize User/quota state before re-reading the relationship;
  source Unsave and typed saved-ID Remove cannot hold those locks in opposite order.
- Production capabilities, current production SHA, real account consent, data volumes and visual
  behavior are `NOT TESTED` by this package.

## 11. R5A validation boundary

R5A validates only documentation structure, links, source references, Git diff boundaries and the
absence of migration changes. It deliberately does not run backend, Angular, Playwright, builds,
database drift, performance, browser or screenshot gates. Future evidence listed above is a
contract for later packages, not R5A evidence.
