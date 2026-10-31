# ADR-R5-001 — Discovery, Followers & Incoming Messages

**Status:** `PARTIALLY ACCEPTED` — Directory accepted and implemented locally by R5C; remaining
followers, block-harmonization and message-policy decisions remain `PROPOSED`

**Proposal date:** 2026-10-31

**Package:** R5A source discovery; R5C Directory implementation; later R5D decisions not authorized

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Context

OMA VERSTAS already has optional consent-bound public profiles, private one-way follows, two feed
families, Community discussion and participant-private direct messages. It does not have an opt-in
collector directory, target-facing followers presentation or recipient preference for new ordinary
conversations.

Those missing features must not be inferred from one another:

- an account is the private authentication/ownership identity;
- a PublicProfile is an optional public identity with an immutable handle and current publication
  consent;
- directory discoverability is a separate choice about being enumerated by search;
- Follow is a private one-way preference and Community audience input, not an access grant;
- message initiation is a recipient contact policy, not a consequence of directory visibility;
- a live Exchange offer is an explicit contextual invitation, not a generic messaging permission.

The current implementation is summarized in
[R5 Social, Discovery & Unified Saved Contracts](../design/R5-social-discovery-saved-contracts.md).
Current security explicitly provides no target-follower enumeration and no public graph/count.
Direct messaging currently permits a new conversation between any two active current-consent
profiles unless self, blocked or otherwise ineligible. This ADR proposes deliberate changes; those
rules remain authoritative until a later approved implementation updates the source-of-truth
contracts and code.

## Accepted R5C decision

The Owner accepted only section 1, the authenticated default-OFF Directory, for R5C. Migration
`20261031_0070` adds `PublicProfile.directory_discoverable = false`; no existing or new profile is
implicitly opted in. Eligible Closed Alpha participants, including participants without their own
PublicProfile, may use bounded handle-prefix/display-name-substring search. Every page rechecks
active account/profile state, exact current publication consent, opt-in and `UserBlock` in either
direction. Results expose only public handle, display name and canonical profile route.

Directory opt-in is not publication consent, profile activation, Follow, messaging, Exchange or
private-content authority. Opt-out removes later search results without hiding an otherwise
eligible exact profile or deleting relationships. The API is authenticated and its cursor is bound
to the normalized query; empty input never enumerates all opted-in profiles.

Sections 2–5 remain proposals. R5C does not approve an incoming-follower surface/count, broad
Follow/legacy-Feed block harmonization, an ordinary-message default or any Exchange-policy change.

## Current rule

### Account and public identity

- An active authenticated account may use private Collections without creating a PublicProfile.
- Creating/reactivating a PublicProfile requires exact consent for every populated public field.
- The immutable normalized handle resolves only through an exact `/u/:handle` route.
- Profile deactivation or publication-consent revocation hides the exact profile and dependent
  public projections. It does not erase the account or message history.
- There is no discoverability field, directory endpoint or search page.

### Follow

- Any authenticated alpha participant may follow an eligible non-self active PublicProfile; the
  follower does not need a profile.
- Only the follower sees their private `/following` list and viewer state. They may unfollow by
  handle or remove a retained unavailable edge by its owner-scoped relationship ID.
- The followed collector receives no dashboard, identities, count or notification.
- Temporary target suppression retains the stored row but makes its presentation neutral.
- The base Follow service and legacy Feed do not currently consult `UserBlock`; Community
  projections independently apply symmetric block policy.

### Messaging

- Ordinary initiation requires both users to have active current-consent PublicProfiles and no
  block in either direction. Follow state is not consulted.
- The public Profile Message action first resolves an existing conversation. If absent, one
  explicit first-message send creates the canonical pair and Message.
- The Profile action checks authentication, non-self and capability state, but does not preflight
  the sender's own active profile. A no-profile sender can therefore reach Compose; the
  server-authoritative Send still rejects the request. This is not an authorization bypass.
- Either block direction prevents start/send using one neutral unavailable result. Existing
  participant-authorized history remains readable.
- Sending in an existing conversation still requires both live profiles and no block.
- A contextual Exchange message additionally requires one exact current offer owned by the other
  participant. The offer is rechecked at Send and never transfers ownership.
- There is no recipient setting for who may start an ordinary conversation.

## Proposed decision

Adopt five separate, composable policies.

### 1. Directory discovery is explicit and default-OFF

Add an owner-controlled `directory_discoverable` preference to an existing PublicProfile. It is
`false` for every existing and newly created profile until the owner explicitly enables it.

Enabling the preference:

- does not create or activate a profile;
- does not grant or replace publication consent;
- does not change Collection/Item visibility, Follow, Saved, Feed, Community audience, ShareLink,
  Exchange or messaging permission;
- is effective only while the account/profile/current-consent base remains eligible;
- is audit-attributable as a preference change but is not described as a new legal consent unless
  the authoritative legal contract later requires that wording.

Disabling it removes the profile from future directory results. Exact `/u/:handle` links and
already-authorized public content remain governed by their existing policies. Existing follows and
conversations are not deleted.

The first directory is authenticated-only. It accepts a bounded normalized query and searches:

- normalized handle prefix; and
- normalized display-name text.

It must not search or return email, User ID, account status, bio text, location, links, interests,
holdings, Collection names, posts, follows, messages, private notes or financial data. A result
contains only the already public handle and display name plus a canonical profile route. Exact
matching, prefix/token rules, normalization, cursor encoding and DTO names are engineering choices
within this boundary.

Guests may still open an exact eligible public-profile URL, but receive no directory/search API.
Users without a PublicProfile have no discoverable identity and receive no pressure to create one.

### 2. Follow remains one-way and private

Preserve the current ability for an active authenticated account without a profile to follow an
eligible profile. Follow remains neither friendship nor publication/contact permission.

Recommended presentation:

- the follower keeps `/following`, current follow state and Unfollow;
- the followed profile owner receives a private `/followers` management surface;
- an incoming follower with an active current-consent profile may be shown by its safe handle and
  display name;
- a follower without an eligible public identity is shown only as a neutral **Private follower**
  row with relationship time; no email, User ID, former handle or reason is exposed;
- the profile owner may remove that exact incoming edge by an owner-authorized relationship ID;
  removal is not a block, creates no notification and permits a later follow unless a separate
  block applies;
- public/other users see neither follower/following identities nor counts;
- the owner may see the exact private incoming total; counts shown elsewhere are absent.

The existing target index can support the private list. The list must be bounded and deterministically
ordered. No recommendation, reputation, popularity ranking or notification is introduced.

### 3. Symmetric block suppresses social relationship effects

When a `UserBlock` exists in either direction:

- new Follow creation by handle is neutrally unavailable;
- an existing stored Follow is retained but is not effective for legacy Feed, Community Following,
  follower-only Posts, directory results between the pair or contact actions;
- owner-authorized Follow/Followers management may show only a neutral retained relationship and
  allow that viewer to remove the exact edge;
- no response identifies who blocked whom;
- ordinary and Exchange messaging retain their existing symmetric denial;
- public canonical Collection/Item visibility and exact anonymous public URLs do not become private
  merely because of a social block;
- Community Posts and Post saves retain their existing block-aware audience policy.

This closes the current Follow/legacy-Feed inconsistency without deleting social history or turning
block into a universal public-resource ACL.

### 4. New ordinary conversation initiation follows a recipient preference

Add a separate preference named in collector language as **Who can start a new conversation?**

Recommended values:

| Value                | New ordinary conversation allowed when                  | Recommendation     |
| -------------------- | ------------------------------------------------------- | ------------------ |
| `people_i_follow`    | recipient currently effectively follows sender          | default            |
| `any_active_profile` | sender and recipient satisfy current live-profile rules | opt-in wider reach |
| `nobody`             | never through the ordinary profile action               | explicit opt-out   |

The setting gates only creation of a **new ordinary** conversation. It does not delete or hide
history. Once a conversation exists, sending continues under today's live-profile and symmetric
block rules; a collector who needs to stop an existing participant uses Block. Directory
discoverability is not consulted.

The server, not the button, enforces the preference. A denied, missing, inactive or blocked target
uses the same neutral unavailable family and never reveals the chosen preference.

### 5. Exchange initiation remains a separate explicit invitation

Publishing a currently eligible Exchange offer already states that the owner accepts an exact
contextual proposal about that physical Item. Recommended policy:

- a live exact offer may initiate its contextual conversation even when the recipient's ordinary
  preference is `people_i_follow` or `nobody`;
- both live profiles, current offer eligibility, exact other-participant ownership, capability and
  symmetric block checks still apply;
- withdrawal removes this entry point; it never silently downgrades to a generic ordinary message;
- existing conversation/history remains under the normal participant rules;
- no offer, follow or preference creates a transaction, transfer or reservation.

This is a separate product permission derived from owner-created offer intent, not a hidden
exception to public-profile consent.

## Common predicate contract

| Surface                                     | Required base                                                 | Discovery preference | Follow                             | Block                               | Contact preference                  |
| ------------------------------------------- | ------------------------------------------------------------- | -------------------- | ---------------------------------- | ----------------------------------- | ----------------------------------- |
| exact public profile/public Collection/Item | existing active account/profile/consent and resource policy   | not consulted        | not authority                      | not a universal public ACL          | not consulted                       |
| authenticated directory                     | public identity base                                          | required             | not required                       | suppress pair result                | not consulted                       |
| outgoing/incoming relationship presentation | owner-authorized edge plus current safe identity if available | not required         | exact stored edge                  | neutralize/suppress effective state | not consulted                       |
| legacy Feed                                 | current Activity plus effective Follow                        | not required         | required                           | suppress pair                       | not consulted                       |
| Community Following/follower audience       | current Post audience plus effective Follow                   | not required         | required                           | suppress pair                       | not consulted                       |
| public Collection/Item Saved                | owner relationship plus canonical current resource policy     | not required         | not required                       | unchanged canonical policy          | not consulted                       |
| Community Post Saved                        | owner relationship plus current Post audience                 | not required         | when follower audience requires it | suppress pair                       | not consulted                       |
| new ordinary DM                             | both live profiles                                            | not required         | depends on recipient preference    | deny symmetrically                  | required                            |
| existing DM send                            | both live profiles and participant conversation               | not required         | not required                       | deny symmetrically                  | initiation preference not reapplied |
| contextual Exchange initiation              | both live profiles plus exact offer                           | not required         | not required                       | deny symmetrically                  | ordinary preference not consulted   |

Implementations should centralize the public-identity base and pairwise block check where semantics
match, but must not replace every surface policy with one overly broad helper.

## Lifecycle and data consequences

### Directory opt-out

- remove from directory on the next query;
- preserve exact public route, public-resource visibility, follows, posts, Saved relationships and
  conversations;
- do not change consent or profile status;
- re-enabling restores directory eligibility without backfill.

### Profile deactivation or consent revocation

- fail the shared public-identity base and therefore directory/exact profile/public projections;
- retain stored Follow rows as neutral unavailable edges;
- suppress Feed/Community identity according to current contracts;
- retain Saved rows without target details where their target policy becomes ineligible;
- retain direct-message history for participants but prevent send while profiles are ineligible;
- never infer directory or message preference changes from the lifecycle event.

### Account disablement and permanent erasure

- disabled accounts are ineligible everywhere without exposing the reason;
- permanent User deletion cascades PublicProfile, Follow and private Saved relationships through
  existing FKs;
- current erasure nulls direct-conversation participant identity and preserves neutral history for
  a surviving participant;
- public erased-author Community behavior remains governed by the Community contract;
- no directory snapshot, follower identity snapshot or new conversation identity snapshot is
  introduced by R5.

### Existing follows and conversations

- discovery opt-in does not rewrite existing rows;
- new block effectiveness is derived; it does not mass-delete follows;
- an incoming-message default must not retroactively delete, re-key or reattribute conversations;
- existing messages remain immutable and participant-private;
- no migration may manufacture follower identities or profile consent.

## Alternatives and requested Owner decisions

### Decision A — directory audience

**Recommended:** authenticated participants only, handle/display-name search, default OFF.

**Alternative:** anonymous directory. This makes opted-in identities broadly enumerable and would
need a stronger abuse/rate/cache/privacy contract. It is not recommended for the current
invitation-only stage.

Searching bio/location/interests/holdings is excluded from the first slice even if the directory
audience is later widened.

### Decision B — follower visibility

**Recommended:** private incoming list/count for the profile owner; no public identities or count.

**Alternative:** public aggregate follower count only. It adds social proof but also pressure,
enumeration value and lifecycle/count wording. Public follower/following identity lists are not a
recommended R5 option.

### Decision C — ordinary message default

**Recommended:** `people_i_follow` for new conversations, with explicit owner choices for
`any_active_profile` and `nobody`; live Exchange offers remain separately contactable.

**Alternative:** preserve current `any_active_profile` default. This minimizes behavior change but
does not reduce unsolicited contact for newly discoverable profiles.

## Remaining expected implementation shape, not authorization

A later accepted package will still need, if separately approved:

- additive ordinary-message initiation preference persistence;
- a private owner-only incoming Follow projection and exact incoming-edge removal;
- pairwise block-aware effective Follow/legacy Feed predicates;
- a server-authoritative initiation-policy check immediately before conversation creation;
- a matching non-authoritative Profile-action preflight so an ineligible/no-profile sender does not
  enter a Compose flow that the server must reject, while server enforcement remains mandatory;
- updates to DOMAIN_MODEL, ARCHITECTURE and SECURITY once the decision is approved.

An index should be added only after representative PostgreSQL plans establish need. No backfill
may set discoverability true, publish a profile, infer a message preference from existing messages
or expose a private follower identity.

## Required future evidence

- preserve the accepted R5C account/profile/consent/opt-in/block/search regression matrix;
- following/follower owner isolation, private follower row, removal and no public graph/count;
- both block directions across Follow, legacy Feed, Community, directory and contact actions;
- all three ordinary-message choices, existing conversation/history, profile lifecycle and neutral
  errors;
- exact Exchange offer initiation under every ordinary preference, withdrawal and stale send;
- account erasure and no identity snapshot leakage;
- RU/EN, Light/Dark, keyboard/focus, 1440/768/390/320 and real multi-account browser flows.

## Consequences and stop

R5C implements only the accepted Directory slice and remains a local candidate pending independent
acceptance. The other recommendations still add product choices and likely persistence, so their
source code must not change until the Owner accepts the visible privacy semantics and separately
authorizes an implementation package. Production remains unchanged, `NOT TESTED`, `NOT DEPLOYED`.
