# R8 Phase B surface and journey handoff

**Inventory source:** exact RC1 `081f41ea33e1694366652384b61279c0e219fff6`  
**Status:** inventory only — none of the rows below is Phase B verification.

## Current route inventory

The Angular router contains 51 explicit route records plus one wildcard (the empty redirect is
included in the 51). Principal route families:

| Family | Routes/surfaces to exercise in Phase B |
| --- | --- |
| Public/auth/legal | `/login`, `/register`, verification/reset, Terms, Privacy, Guidelines, Contacts, Support, Apps |
| Account/workspace | `/account`, `/profile`, `/privacy`, `/home`, `/getting-started`, notifications/preferences |
| Social | `/community`, Post detail, `/feed`, `/following`, `/followers`, `/collectors`, `/saved`, `/messages`, conversation detail, moderation |
| Public/capability | `/s/:token`, `/u/:handle`, public Collection and physical-item detail |
| Personal collection | `/collections`, `/collections/local`, `/items/:itemId`, `/wishlist`, `/transfers`, `/analytics` |
| Public Catalogue | `/catalogue`, Catalogue item, manufacturer and series detail |
| Catalogue admin | `/catalogue/manage`, item workspace, logos, contributions, media, media review/audit, duplicates |

Server composition includes protected routers for Catalogue authoring/review/audit/Quick
Publish/batch/timeline/merge/R7; personal Collections/media/history/Analytics; public profiles,
shares and Exchange; Community/follow/Saved/message/notification policy. Capability dependencies
must be tested in both allowed and disabled modes without inferring production flags.

## Critical Phase B journeys

1. Guest Catalogue list → detail → maker/series → Back/Forward; zero protected Exchange requests.
2. Invitation/participant login, consent/profile publication and revoked/stale optional-field
   suppression across direct and correlated projections.
3. Owner creates a physical item; no photo uses Catalogue fallback; processing/failure remains
   distinct; first ready personal photo wins; last deletion restores fallback; cross-account access
   stays denied.
4. Server item edit plus specialist sections, dirty navigation, exact return context, lifecycle
   disposition/mistaken removal/restore/purge and Portable recovery boundaries.
5. Local/offline create/photo primary/order/delete/export/import/reload while remaining distinct
   from server identity and publication rights.
6. Navigator one/selected/all with PRD-19 exact filters, natural codes, inactive categories,
   zero/null/currency and Back/Forward; Analytics purchase-only parity and Wishlist population.
7. Saved mixed rows/neutral unavailable/remove/source parity; Directory opt-in; private Followers;
   symmetric blocks; ordinary message policy versus exact Exchange invitation.
8. Owner Catalogue manual upload, existing candidate, safe replacement, Quick Publish, selective
   batch, timeline/audit/merge; Reviewer read/recommend only; public DTO/derivative verification.
9. Human-operated R7 path: create synthetic eligible handoff; CLI export with exact confirmation;
   operator returns a synthetic file through CLI ingress; worker/QA/registration/recommendation;
   prove candidate is not selected/suitable/public and previous image remains public.
10. Shell/footer/legal/privacy/support, RU/EN, Light/Dark/System, 1440/768/390/320, keyboard/focus,
    actual browser/text zoom, supported engines, device/AT where access exists.
11. Candidate-specific migration/backup/restore/forward-fix/rollback rehearsal on isolated or
    separately authorized environment; production remains a separate decision.

## Limits that must remain visible

- selected Collections: at most 50 unique / 100 raw IDs, all-or-nothing ownership;
- selective Catalogue batch: at most 20 unique item IDs;
- R7 pilot/recovery: default batch 10, hard maximum 25, three attempts plus one separately
  authorized recovery attempt;
- money remains currency-separated; Navigator acquisition price differs from Analytics
  purchase-only spending;
- private media and financial facts never become public merely because a route is shareable;
- test-only deterministic provider is not a live provider; automated P6 is not the human CLI
  journey;
- native build output is not native-device evidence.

## Stop/escalation conditions for Phase B

- any global mutation available to Reviewer/ordinary/service outside its exact allowlist;
- any private media, money, notes, rights evidence, keys, tokens or raw R7 payload in public DTOs;
- a stale/failed replacement changes the prior public image;
- invalid selected scope broadens to All/default/partial ownership;
- lifecycle/restore/Portable creates a foreign or silently substituted identity;
- R7 human path implicitly approves/selects/suits/publishes or makes a live provider call;
- migration/restore mismatch, incomplete exact cleanup or use of a production destination.

