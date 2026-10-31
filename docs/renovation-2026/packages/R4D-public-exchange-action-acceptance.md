# R4D — Public Exchange Action Acceptance & Eligibility Consistency

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independently accepted with cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`

**Base:** independently accepted R4C checkpoint
`303b49c173827c82e49a71768d500624ade48543`

**Branch:** `codex/renovation-r4d`

**Tested application and browser harness:**
`c71a37f2176db2819eb21fc4da7d4195eef82ba7`

**Alembic:** unchanged sole/current head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Defined acceptance contract

The recovered roadmap wording supplied in the R4D handoff defines `AUD9-012` as a direct Exchange
action on another collector's public physical Item, subject to correct permissions. The historical
private screenshot, route, actor and state remain unavailable. R4D validates this current contract
without claiming that it reconstructs the old observation.

The current actions remain separate:

- `/items/:itemId`: the ordinary item owner stores **Available for exchange** intent or records a
  completed lifecycle disposition;
- `/u/:handle/items/:publicItemId`: an eligible other collector can choose **Propose exchange**;
- `/u/:handle` and `/catalogue/items/:catalogueItemId`: the same exact eligible offer has supporting
  contextual actions;
- the composer sends one explicitly confirmed direct message with the exact `exchange_offer` ID;
- no action transfers ownership, changes Collection/lifecycle/holding role, or implements a
  negotiation engine.

## Reproduced discrepancy and correction

At the exact R4C base, `project_public_exchange_offers()` classified an authenticated viewer by
guest/self/block only. PublicProfile therefore rendered a send-ready action for a viewer without
an active current-consent public profile. `direct_messaging._require_send_profiles()` rejected the
same actor at send time.

The red PostgreSQL integration regression returned `available` instead of
`messaging_unavailable`. The real Angular/FastAPI/PostgreSQL baseline then displayed **Propose
exchange** to the no-profile visitor and failed the action-absence assertion.

The bounded correction adds one set-wise viewer-profile/current-consent check only when a page
contains another collector's offer. `proposal_state` is now `messaging_unavailable` when that
sender cannot satisfy the existing messaging profile contract. Self remains `self`; Guest remains
`sign_in`; blocks remain generic unavailable; the offer and its public fields remain readable.
The send endpoint still revalidates the live profile, block and exact-offer context.

No DTO field, schema, migration, public-read policy, role or frontend application component changed.

## Current role/action matrix

| Actor/current state                                         | Public offer read                   | Direct action                | Send result                                        |
| ----------------------------------------------------------- | ----------------------------------- | ---------------------------- | -------------------------------------------------- |
| eligible ordinary collector, other owner                    | allowed                             | visible                      | one exact contextual message after explicit Send   |
| Guest                                                       | allowed on public Item/Profile      | absent                       | no authenticated send                              |
| item owner/self                                             | allowed                             | absent                       | self proposal unavailable                          |
| authenticated viewer without active current-consent profile | allowed                             | generic unavailable          | server `409 MESSAGING_UNAVAILABLE`                 |
| either direction blocked                                    | allowed                             | generic unavailable          | server revalidates and rejects                     |
| offer withdrawn after composer opens                        | prior UI may remain open            | stale action cannot complete | `409 EXCHANGE_CONTEXT_UNAVAILABLE`; draft retained |
| Catalogue contextual list                                   | participant-authenticated read only | same eligible action         | same exact context policy                          |

The matrix exposes neither block direction nor private profile/account facts.

## Real isolated acceptance

The fixture uses three ordinary closed-alpha participant accounts, two active current-consent public
profiles, one no-profile account, one published synthetic Catalogue record, one public owned
physical Item and no Catalogue-admin privileges. It targets only the automation PostgreSQL database
ending in `_test`; no storage objects are created.

The settled real journey proves:

1. Owner A enables the offer through the real `/items/:itemId` UI; lifecycle `owned`, visibility
   `public` and Collection ID remain unchanged.
2. Visitor B opens the real public Item, finds a keyboard-operable action, opens/cancels it, receives
   focus back, and still has zero conversations.
3. Profile and Catalogue actions open/cancel the same item/recipient without a message.
4. B explicitly sends once; the response and message history contain exactly one message for the
   exact recipient and offer context.
5. A block removes only the action, not the readable offer. Guest, self and no-profile contexts have
   no send-ready action.
6. With a composer open, A withdraws the offer. Send is rejected with the specific stale-context
   error; B's draft remains; no second message appears.
7. The fixture finishes with the original item owner/Collection/lifecycle/visibility intact. The
   earlier message retains truthful unavailable history after withdrawal/recreation.

Garage, worker and Mailpit ran as standard isolated stack dependencies. This fixture created no
Garage object and no external delivery; Mailpit remained local.

## Validation

| Evidence                                                          | Result                                                                                                                     |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| exact API red regression                                          | `1 failed` on expected `messaging_unavailable`, received `available`                                                       |
| real-browser red baseline                                         | owner setup `1 passed`; no-profile boundary `1 failed` with misleading CTA                                                 |
| exact API green regression                                        | `1 passed`                                                                                                                 |
| public Exchange + owner offer + contextual messaging integration  | `20 passed`                                                                                                                |
| focused Profile/PublicItem/Catalogue/dialog/service Angular tests | `38 passed` in `5` files                                                                                                   |
| real isolated browser                                             | `4 passed`; no mocked successful Exchange/profile/messaging response                                                       |
| backend static                                                    | Ruff format/check pass; strict mypy pass for `177` source files                                                            |
| frontend static/localization                                      | lint pass; RU/EN `3,697 / 3,697`                                                                                           |
| schema                                                            | sole/current `20261030_0069`; Alembic check reports no upgrade operations                                                  |
| cleanup                                                           | exact fixture users/items/offer/conversation/audit targets `0`; storage objects `0`; automation containers/volumes removed |

The frontend application/templates/styles/translations are unchanged. The accepted full Angular
`683/683` and optimized web/native build evidence is inherited at frontend
`28f01906769a52f584df429f52300e00bc7c16cd`; it was not redundantly rerun. The new Playwright file
is test harness, not shipped application code. The recurring Node `NO_COLOR`/`FORCE_COLOR` warning
is non-functional.

## Visual evidence

Five settled final originals cover EN/RU, Light/Dark and 1440/390/320 CSS px: owner offer state,
no-profile unavailable state, direct public-item action, contextual composer and stale-context
error with retained draft. One red baseline original shows the misleading no-profile CTA. All were
inspected at original resolution; assertions also require no horizontal page overflow.

The narrow Profile exchange card retains pre-existing density around the fallback image and offer
metadata. R4D changes no layout; broader presentation remains R6 work.

## Boundary and verdict

The defined current `AUD9-012` criteria are satisfied locally and ready for independent closure.
The original screenshot remains unrecovered and is not presented as reproduced. R4D adds no
transfer engine, lifecycle policy, local recovery, public-media policy, frontend redesign or later
package. Independent R4D/R4 closeout is still pending review.

OPS-01 remains active. No PR, main merge, production migration, release or deployment occurred.

## Post-package independent acceptance and evidence attribution

Independent repository/source review subsequently accepted R4D and cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`. This later disposition supersedes only the pending
sentence above; the historical local report and original execution claims remain intact.

The independent reviewer inspected the actual test/harness source but did not rerun the stack and
did not receive or inspect the raw evidence ZIP, raw logs or original screenshots. Therefore:

- the runtime counts and visual observations above remain supplied R4D execution evidence;
- the real harness proves cancel-time focus restoration, but does not itself activate the CTA by
  Tab/Enter;
- exact context eligibility also relies on the backend regression, while the browser compares the
  returned context with message history;
- the fixture's constant `private_sentinel_exposed` flag is not an independent privacy assertion;
- residual-zero cleanup is supported by the recorded residual queries, not by the cleanup
  function's intended-target counts.

Production remains unchanged, `NOT TESTED` and `NOT DEPLOYED`.
