# R5E — Social Journey Consolidation

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Accepted base:** `ff3ed4e9994f2a6a650f159a93c3704c502a716c`

**Branch:** `codex/renovation-r5e`

**Tested frontend application:** `54863d799ebe6836637ae4485dd5001161ffca36`

**Final browser/evidence harness:** `5a2f1bb1682942cd891f57ea0259d74b61045c8f`

**Alembic:** sole/current head `20261031_0071`; no drift; no migration

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Disposition and boundary

Cumulative R5B, R5C and R5D are independently accepted at, respectively,
`2e8949fce5e45f003cb917ba6951dd4861d085a8`,
`2a5798fbd7931cbd03caf281dc343a1297988de7` and
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`. Their historical `NEEDS FIX` findings remain in the
programme record. R5E changes only functional route, return, focus and stale-work ownership over
those accepted contracts.

It adds no API, persistence model, authorization, notification type, ranking rule or migration. It
does not merge legacy Feed and Community, change Exchange authority, expose hidden social data or
perform R6 presentation work.

## Route and action matrix

| Source/state | Actor/capability | Action and canonical target | Return and expected focus | Finding and R5E disposition |
| --- | --- | --- | --- | --- |
| Collectors, Following or Followers result | authenticated participant; each source keeps its own current eligibility | collector name → `/u/:handle` | Browser Back or source-specific explicit return restores the bounded list/card context | Existing R5C/R5D helpers preserved. R5D carry-over now proves the second later-page removal before remount and tests profile return separately. |
| Public Profile chronology | current profile/post eligibility; Community ON for Post projection | Open post → `/community/posts/:postId`; Discuss → the same route with `#discussion` | account-scoped Profile context restores collection/item pages, at most five Post cursors, scroll and source action focus | Added source-aware Post/author navigation and bounded replay; unavailable targets fall back to the profile heading without cached detail. |
| Community Following/Latest/For You, including loaded later pages | current feed capability/audience | Open post or Discuss → canonical Post detail/anchor; author → canonical profile | explicit Community return and Back restore feed, at most five cursors, scroll and card action; missing card focuses the heading | Added canonical `feed` URL state, bounded contexts and generation/account/lifecycle fences. Late prior-feed success/error/finalizer cannot replace the current tab. |
| Legacy Feed | existing authenticated compatibility contract | existing Collection/physical Item/Profile targets | existing browser/route semantics | Preserved. No Activity/Post persistence merge and no competing route were introduced. |
| Public Profile ordinary contact | Messaging ON; current advisory eligibility, with Send authoritative | existing conversation → `/messages/:id` without POST; new contact → Compose then one explicit Send | Cancel creates nothing; conversation/inbox retains the Profile return link and source query | Corrected source-aware return. Real browser proves Cancel has no conversation and existing open has no POST. Neutral prerequisite copy does not reveal recipient policy. |
| Public physical Item/Profile Exchange entry | Messaging + Exchange ON and exact live offer | Propose exchange → existing contextual Compose | existing exact context remains attached; stale/foreign context cannot become ordinary contact | Preserved and covered by affected backend plus R5D carry-over browser evidence. |
| Notification source | authenticated owner of that notification | exact target URL, including Community `#discussion` | bounded Notifications context restores loaded pages and notification link focus | Added exact `UrlTree`/fragment navigation, read-before-navigation continuity and account/visit fences. Same-URL semantics remain intact; unrelated notifications are not marked read. |
| Saved Items/Collections/Posts | authenticated relationship owner | current canonical target | existing Saved return restores filter/cursor/entry focus; missing entry uses safe heading fallback | Confirmed and fixed two source observations: an empty known cursor page now keeps **Previous**, and queued focus/scroll is rechecked after the second animation frame. |
| Messages inbox/conversation | authenticated participant | conversation row → `/messages/:id` | Back to inbox preserves current query; optional Community/Profile/Notifications return remains visible when valid | Added source-context continuity and request/send-version fencing. An old response/finalizer cannot overwrite another conversation or route visit. |

Browser Back/Forward, an explicit **Back to …** promise and a plain section link remain separate
intentions. The new `socialReturn` key is not an arbitrary redirect: it resolves only to Community,
Profile or Notifications with a strict source-specific shape.

## Bounded context and lifecycle contract

`SocialJourneyContextService` stores only version, account ID, source, bounded source state, scroll,
focus identity and timestamp in `sessionStorage`:

- expiry is 24 hours;
- at most 24 contexts are kept per account;
- Community/Profile retain at most five opaque cursors;
- Notifications retain at most five loaded pages;
- keys, handles, cursors, page numbers, text and scroll are strictly bounded;
- malformed, expired or account-mismatched data is ignored and removed where possible.

The canonical destination remains independently usable without a context. The generic return link
recognizes only the three fixed route families. List reads, errors, finalizers, mutation responses,
polling and deferred focus callbacks are fenced by the relevant request/navigation generation,
account and component lifetime. Cancelling a UI subscription does not cancel a durable backend
operation.

## Reproduced, fixed, preserved and deferred

### Reproduced and fixed

The exact accepted base produced `2 failed / 16 passed` in the Saved component spec:

1. an empty cursor page did not render its known Previous action;
2. a queued first animation-frame callback could still scroll/focus after the visit changed.

Both now have deterministic DOM regressions and pass in the `18/18` focused Saved run. The broader
navigation changes add positive and stale-response regressions rather than inventing artificial
red failures for new functionality.

### Preserved

- accepted Directory, Followers, ordinary-message and exact Exchange authorization;
- Community audience/block policy, notification read semantics and neutral unavailable results;
- Saved typed identity, filter/cursor/removal contract and Community-OFF behavior;
- Wishlist separation, legacy Feed compatibility and all backend/public DTO privacy boundaries;
- no public graph, private-photo/financial/rights leakage or target-policy explanation.

### Deferred

R6 still owns broad typography, global shell/header/footer, tall empty/status blocks, explanatory
text density, RU plural work and remaining social action density. R8 still owns a separately
authorized accumulated release gate. Avatar work, new notifications, realtime chat and Feed/Post
persistence consolidation remain excluded.

## Validation summary

| Gate | Result |
| --- | --- |
| exact-base Saved red reproduction | `2 failed / 16 passed` |
| focused Angular | `83/83` across 10 files |
| focused Saved Angular | `18/18` |
| full Angular | `751/751` across 101 files |
| affected PostgreSQL/security integration | `50/50` |
| backend static | Ruff pass; mypy pass across 180 source files |
| frontend quality | lint pass; i18n `3774/3774`; changed-file Prettier pass |
| optimized builds | web/native pass; initial `686.31 kB`, transfer estimate `161.15 kB` |
| R5E real browser | `4/4` against isolated PostgreSQL/FastAPI/worker/Angular |
| strengthened R5D carry-over browser | `4/4`; continuous second Delete precedes remount |
| schema | sole/current `20261031_0071`; no drift; no migration |
| cleanup | zero exact fixture rows/objects; zero package containers/volumes/networks |

The affected backend run covers Community feeds/posts, Notifications, direct messaging, Unified
Saved and public profiles. No SQL or enrichment path changed, so the independently accepted R5B
and R5D bounded 10k evidence is inherited rather than replayed. Native build is not device testing.

The existing 500 kB initial-bundle warning and existing component-style warnings remain visible;
budgets and optimization were not relaxed.

## Visual evidence and stop

Four settled originals were inspected at original resolution:

1. Community late-page return, EN/Light/1440;
2. Profile-aware Messages return, EN/Dark/768;
3. exact Notification return, RU/Dark/390;
4. Saved empty-cursor recovery, EN/Light/320.

No horizontal page overflow or broken claimed state was observed. The RU notification actor/text
gap directly touched by the journey was corrected; systemic plural/spacing review remains R6.

R5E stops at local `PASS`; independent acceptance remains pending. The agreed functional R5 scope
is a candidate for cumulative independent acceptance, not an independently accepted programme
checkpoint or release candidate.
