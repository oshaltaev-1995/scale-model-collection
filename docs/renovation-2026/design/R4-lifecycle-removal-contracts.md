# R4 Lifecycle and Recoverable Removal Contracts

**Discovery date:** 2026-10-30 (Europe/Helsinki)

**Status:** R4A source-verified map plus Owner-approved R4B implementation contract and bounded
R4B.1/R4B.2/R4B.3 safety corrections; corrected R4B and R4C are independently accepted. R4D
defines and locally passes the current `AUD9-012` public-item acceptance contract; independent R4D
and cumulative R4 closure remain pending.

**R4A discovery base:** `a413214f18c47896f735bf104e9297cb99889d2d`

**Corrected R4B accepted checkpoint:** `137776238ab4e5b88c3a98e57994c406ca7a5776`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## 1. Scope, authority and evidence labels

R4A remains documentation and source discovery only. It reconciled the cumulative accepted R3 code
with the lifecycle, archive, recovery, Portable and local/offline contracts. The Owner approved the
recommended mistaken-entry policy for R4B on 2026-10-30; implementation evidence remains separate.
See [ADR-R4-001](../adr/ADR-R4-001-recoverable-mistaken-entry-removal.md).

### R4B implementation outcome

R4B implements the approved server contract with migration `20261030_0069`. The exact command is
bound to a persisted `deletion_generation_id`, the prior generation and item `updated_at`; restore
is bound to the current generation and exact `deleted_at`. One matching purge job and audit
transition commit with deletion, and stale generations no-op or conflict rather than acting on a
later removal. The database constraint now admits the three states in section 3 and no others.

Portable restore validates source coherence, assigns one fresh 30-day generation to each new
deleted copy, and commits the imported aggregate, purge job and durable apply result atomically.
The item workspace provides one guided Remove decision, while Recently Deleted identifies an owned
mistake versus terminal history and displays the effective deadline. Local deletion remains
immediate and explicitly irreversible. See the R4B package/run report for its historical local
evidence. Independent review later found the overlap, cancellation and adoption-outcome defects
described in R4B.1–R4B.3; the corrected cumulative slice is now independently accepted at the
checkpoint above. Production testing remains pending.

### R4B.1 corrective outcome

Independent review retained R4B's product decisions but found two implementation boundaries and one
controlled-input API defect. R4B.1 does not revise the ADR:

- each Portable apply invocation uploads to its own restore-attempt namespace; the database adopts
  the exact winner keys, cleanup checks committed owner references before deleting exact attempt
  keys, and a stale/failing attempt cannot rewrite a completed restore;
- Collections removal/restoration callbacks are bound to the originating component/navigation/
  canonical state, and the confirmed command response is adopted before a separate read refresh;
- every already recorded historical purge generation is rejected predictably, while exact replay
  of the currently active generation stays idempotent;
- the guided dialog now moves/restores focus deliberately and an expired deadline no longer
  advertises Restore.

No model or migration changed; sole Alembic head remains `20261030_0069`. The local correction is
`PASS` at application/browser harness `28f01906769a52f584df429f52300e00bc7c16cd`; independent
review accepted these correction groups but recorded R4B.1 `NEEDS FIX` for the cancellation boundary
described below. Production remains pending/`NOT TESTED`.

### R4B.2 cancellation correction

R4B.2 preserves the accepted attempt-owned namespace and winner rules while closing graceful
worker cancellation. Each storage `PUT` is shielded because cancelling an `asyncio.to_thread` S3
call cannot stop its underlying thread. Cancellation receives a bounded settle window, then exact
reference-aware cleanup removes only unadopted keys. Database-adopted original/derivative keys and
the durable completed result remain unchanged; cancellation is propagated rather than reported as
restore success.

If the write exceeds the foreground bound, an in-process reconciliation retains a strong task
reference and exact restore/attempt/key identity. A failed exact delete emits the same actionable
identity for retry. This is not a general durable cleanup queue and does not claim protection from
abrupt host loss. Final local evidence is `PASS` at tested backend application `e5180da` and
browser/evidence harness `452ba17`. Independent review accepted those correction groups but
recorded R4B.2 `NEEDS FIX` at `0d5d2bc2095bae447e67b7cc9163fb9f5e10d118` for the transaction-exit
race addressed below. No model or migration changed; sole/current head remains `20261030_0069`.

### R4B.3 adoption cancellation correction

R4B.3 preserves the accepted upload and cleanup behavior while fencing the database adoption
outcome. `apply_restore` owns a separate adoption task; caller cancellation does not cancel that
task. Destructive cleanup now waits for the task to complete transaction commit or rollback. A
successful outcome exposes committed owner references before reference-aware cleanup, while a
non-cancelled exception proves transaction rollback before unadopted attempt keys are deleted.

If that exact outcome does not settle within the foreground bound, a strongly referenced
in-process reconciliation retains restore/attempt/key identity and defers cleanup. A cancelled
adoption task remains ambiguous because SQLAlchemy's shielded transaction exit may outlive it;
objects are retained and logged rather than treated as rolled back. The abrupt process/host-loss
limitation remains. Local evidence is `PASS` at tested backend application
`7471f434d361ec2d6f9a47d41c27e481a84f9f59`. Independent review accepted R4B.3 and the corrected
cumulative R4B slice at `137776238ab4e5b88c3a98e57994c406ca7a5776`. UI, models and migrations
are unchanged, and sole/current head remains `20261030_0069`.

This document uses these labels:

- **implemented** — exact-base source plus an existing focused test proves the mechanism;
- **partial** — a relevant mechanism exists but does not satisfy the proposed R4 behavior;
- **missing** — the inspected implementation has no such mechanism;
- **conflicting** — current invariants prohibit the requested behavior;
- **not verified** — source does not establish the claim and R4A did not execute runtime tests;
- **authoritative** — current approved domain/product/security rule;
- **proposed** — recommended future behavior, not approved or implemented.

Existing test files were inspected. R4A did not execute them and does not turn inspection into new
runtime evidence.

## 2. Accepted R3 checkpoint

Independent review accepted R3F.1 and the cumulative planned functional R3 scope at exact HEAD
`a413214f18c47896f735bf104e9297cb99889d2d`:

- R3B: personal-photo priority, eligible published Catalogue fallback, truthful delivery/recovery
  and collector-facing attribution;
- R3C: physical-item/photo workspace continuity, independent drafts, navigation boundaries,
  server/local photo management and Portable v1.3 preservation;
- R3D: one-Collection Navigator, exact/date/price/seller filters, natural ordering, `issue_number`
  and URL/return continuity;
- R3E: complete-owner validation for one, selected or All owned server Collections;
- R3F/R3F.1: the existing Analytics report over those scopes, with independent scope/settings
  drafts and exact confirmed membership.

The accepted R3F.1 evidence remains inherited: backend `8` controls, focused/full Angular
`24/675`, browser `4` mocked plus `1` real isolated journey, RU/EN `3681/3681`, optimized web/native
builds, initial bundle `685.29 kB`, Analytics chunk `43.03 kB`, and unchanged sole/current Alembic
head `20261030_0068`. Independent review also ran a bounded 16-method control script; it was not a
second Angular/browser suite. R4A does not rerun or expand that campaign.

Earlier local `PASS` and independent `NEEDS FIX` reports remain historical evidence. R3 functional
acceptance does not close R6 visual/accessibility work, prove native devices, create a release
candidate or test production.

## 3. Authoritative lifecycle invariants today

1. One `CollectionItem` is one physical item and one ownership episode. Similar models and shared
   Catalogue links never collapse physical identity.
2. New items default to lifecycle `owned`, holding role `collection` and an explicit owned
   Collection. Catalogue linkage is optional.
3. Holding role `collection | duplicate` is independent of lifecycle and may change only while
   owned.
4. Terminal lifecycle values are `sold`, `exchanged`, `gifted`, `lost` and `disposed`.
   Disposition kind `other` also maps to `disposed` while preserving its exact kind.
5. A disposition appends the authoritative history and changes lifecycle atomically. It never
   archives automatically.
6. Archive is an orthogonal visibility state, but current policy permits it only for a terminal
   item. Unarchive changes only that visibility.
7. Voiding an active disposition preserves the row, restores `owned`, restores its saved prior
   holding role and clears archive.
8. Real-outcome removal is terminal → explicit archive → soft delete. Explicit `mistaken_entry`
   alone permits owned/unarchived → soft delete without a fabricated outcome. Both use 30-day
   recovery → asynchronous purge; nothing is automatically selected for deletion.
9. Deleted rows are owner-private Recently Deleted records. Restore before the deadline keeps the
   same item identity and leaves a terminal item archived.
10. Personal financial/media facts remain owner-scoped. Public/share/Exchange projection is a
    derived current-state gate, not a copied permission.

These Owner-approved rules are the R4B implementation contract.

## 4. Exact source map

| Concern                                                 | Exact source / symbol                                                                                                           | What it proves at the accepted base                                                                                                                                           |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| item constraints and identity                           | `backend/src/scale_model_collection/models.py`, `CollectionItem` (current source; R4A line anchors are historical)              | lifecycle/holding enums; deletion timestamps form either a terminal archived row or the exact owned/unarchived mistaken-entry exception; stable UUID and owner/Collection FKs |
| disposition history                                     | same file, `Disposition`, lines 5835–5918                                                                                       | one active disposition per item; prior holding role; correction link; money only for sale; void state                                                                         |
| item creation/update/role                               | `api/collections.py`, `create_item`, `update_item`, `change_holding_role`, lines 1166–1430                                      | active owned Collection requirement; owner-qualified row lock; owned-only role change and audit                                                                               |
| lifecycle commands                                      | `api/history.py`, `dispose_item`, `void_disposition`, `archive_item`, `unarchive_item`, lines 499–667                           | transactional transitions, exact owner scope and row locks                                                                                                                    |
| delete/restore                                          | `api/history.py`, `_purge_intent_key`, `soft_delete_item`, `restore_deleted_item`, lines 669–765                                | 30-day timestamp, encrypted exact-generation job, audit, deadline and matching-job cancellation                                                                               |
| purge worker                                            | `jobs.py`, `_purge_collection_item`, lines 1202–1288                                                                            | exact owner/item/generation revalidation, due-time check, unsettled-media fence, storage-before-row deletion, idempotent stale/already-purged outcomes                        |
| owner browse                                            | `personal_item_query.py`, `query_owner_items`, lines 229–455                                                                    | normal/Former/archive views exclude deleted; Recently Deleted requires deleted; owner and scope predicates apply in SQL                                                       |
| Analytics                                               | `api/analytics.py`, `_item_predicates`, `_current_item_predicates`, lines 286–337 and report builders                           | every report excludes deleted; owned and terminal/archived dimensions remain distinct; selected scope is set-wise                                                             |
| owner timeline                                          | `api/history.py`, `item_timeline`, lines 923–1057                                                                               | timeline projects acquisition, packaging, valuations, custom events and dispositions; it does not project archive/delete/restore audit events                                 |
| private media                                           | `models.py`, `Media`; `api/media.py`; `tests/integration/test_private_media.py`                                                 | item-owned media survives soft delete and exact objects are removed at final purge; primary/order belongs to the same item                                                    |
| public item views                                       | `api/public_collection_views.py`, item predicates around lines 291–292 and 498–499                                              | archived/deleted items are absent from public collection views                                                                                                                |
| ShareLinks                                              | `api/share_links.py`, target gates around lines 412–418 and 462                                                                 | stored capability does not override current archive/delete state                                                                                                              |
| Exchange intent                                         | `models.py`, `CollectionItemExchangeOffer`, lines 2890–2918; `exchange_offers.py`, lines 45–95                                  | one stored offer per physical item; effective public eligibility requires owned, active and nondeleted; no ownership transfer transaction                                     |
| Portable export                                         | `portable_export.py`, item/media snapshot and readable workbook around lines 309–421 and 694–853                                | deleted rows and deletion timestamps are exported; workbook marks Recently Deleted; original ready photos are included                                                        |
| server Portable restore (historical R4A source finding) | R4A-inspected `portable_restore.py`, `CollectionItem` rebuild then around lines 782–839                                         | at the R4A base it remapped to a new item ID and copied deletion timestamps without a purge job; R4B superseded this behavior with a fresh exact generation/job               |
| local/offline storage                                   | `frontend/src/app/core/local-collection.service.ts`, `saveItem`, `deleteItem`, portable import around lines 180–222 and 360–425 | local item stores lifecycle/role strings but no archive/deletion generation; delete immediately removes photos/item; imported source JSON is retained only as metadata        |
| item UX                                                 | `frontend/src/app/collections/item-page.ts`, disposition/archive/delete/restore actions around lines 2869–3678                  | separate disposition, void, archive, delete and restore flows; current delete copy exposes 30 days                                                                            |
| list UX                                                 | `collections-page.html`, state tabs/actions around lines 625–668 and 1196–1472                                                  | distinct Current/Duplicates/Former/Archive/Recently Deleted surfaces                                                                                                          |
| primary lifecycle tests                                 | `backend/tests/integration/test_history_lifecycle.py`                                                                           | transitions, correction, concurrency, owner isolation, recovery deadline and idempotent purge coverage                                                                        |
| media deletion tests                                    | `backend/tests/integration/test_private_media.py`, especially recovery/purge test near line 748                                 | media retained during recovery and storage cleanup before final purge                                                                                                         |
| public/social fail-closed tests                         | `test_public_collection_views.py`, `test_share_links.py`, `test_exchange_offers.py`, lifecycle notification/comment tests       | current archive/delete gates suppress projections without transferring ownership or consent                                                                                   |
| Portable tests (historical R4A source finding)          | R4A-inspected `backend/tests/integration/test_import_export.py`, then near lines 1816 and 1863                                  | at the R4A base only issue compatibility and normal photo/role/order round trip were covered; R4B–R4B.3 now add deleted-generation, overlap and cancellation/adoption cases   |

Line anchors describe the exact accepted base and may move in later implementation commits.

## 5. Current R4 capability and evidence matrix

The R4A conflict is preserved in its package/report. This table describes the implemented and
independently accepted corrected R4B checkpoint; source references are inspection evidence unless
the evidence column names an executed regression.

| Capability                                                   | Intended actor/state and route/action                                                                                                          | Authoritative source                                                                       | Existing accepted evidence                                                                                                                                                                  | Current status / genuine gap                                                                                                                                                  |
| ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sale, exchange, gift, loss, disposal and other real outcomes | Owner of active `owned` item: `/items/:itemId` → **Remove** → **I no longer own it** → exact outcome                                           | `api/history.py::dispose_item`; `item-page.html` removal/disposition dialog                | `test_dispositions_views_archive_and_void_restore_prior_role`, `test_new_disposition_kinds_corrections_filters_and_owner_isolation`; item-page “all six disposition kinds” test             | **implemented and accepted**; a recorded exchange is one physical item's outcome, not a negotiated transfer                                                                   |
| Correct/void a wrong disposition                             | Owner of terminal item with active disposition: item detail → **Void disposition**; a later corrected disposition may reference the voided row | `api/history.py::void_disposition`; `item-page.ts` disposition actions                     | the two lifecycle tests above plus `test_concurrent_disposition_and_transaction_rollback`                                                                                                   | **implemented and accepted**; the wrong row remains historical                                                                                                                |
| Archive/unarchive                                            | Owner of terminal item: item detail/list actions; owned archive remains forbidden                                                              | `api/history.py::archive_item`, `unarchive_item`; `CollectionItem` archive constraint      | `test_dispositions_views_archive_and_void_restore_prior_role`, `test_archive_soft_delete_restore_and_idempotent_purge`; affected item/list Angular state tests                              | **implemented and accepted**                                                                                                                                                  |
| Truthful mistaken-entry removal                              | Owner of active owned curated/duplicate item: item detail or list → **Remove** → **I added it by mistake**                                     | `api/history.py::soft_delete_item`; `item-page.html`; migration `20261030_0069`            | `test_concurrent_mistaken_removal_and_disposition_never_mix_states`, `test_mistaken_entry_exact_generation_repeat_and_aba_safety`; Angular exact-command/focus tests; R4B.1 browser journey | **implemented and accepted**; historical R4A “conflicting/proposed” state is superseded                                                                                       |
| Same-UUID recovery, expiry and exact purge                   | Owner in Recently Deleted before deadline; worker after exact due generation                                                                   | `api/history.py::restore_deleted_item`; `jobs.py::_purge_collection_item`                  | `test_archive_soft_delete_restore_and_idempotent_purge`, exact-generation ABA/reuse tests and expired-state Angular/browser evidence                                                        | **implemented and accepted**; after deadline restore conflicts; stale/restored purge generations no-op                                                                        |
| Personal media and dependent private facts                   | Same owner/item throughout recovery                                                                                                            | `Media` ownership/cascades; item child FKs; purge worker                                   | `test_item_recovery_preserves_media_and_final_purge_retries_storage_cleanup[mistaken_entry\|terminal_archive]`                                                                              | **implemented and accepted**; same UUID, primary/order, history and private facts survive recovery and purge only at the final boundary                                       |
| Item/list entry points and Recently Deleted                  | Owner item detail and scoped Collections views                                                                                                 | `item-page.*`; `collections-page.*`; `personal_item_query.py`                              | focused/full Angular `159/159` and `683/683`; confirmed remove/restore-before-refresh, late-navigation and expired-recovery tests; inherited real browser `1/1`                             | **implemented and accepted**; confirmed mutation survives read failure without crossing navigation                                                                            |
| Navigator/Analytics membership and money                     | Owner one, selected or All owned Collections                                                                                                   | `personal_item_query.py`; `api/analytics.py`                                               | `test_mistaken_entry_membership_is_consistent_for_navigator_and_analytics_scopes`; R4B.2 final selector set                                                                                 | **implemented and accepted**; deleted rows are absent, exact restored membership returns, purchase-only/currency-separated rules are unchanged                                |
| Public, ShareLink and Exchange eligibility                   | Public/capability/participant reads only while every current surface gate passes                                                               | `public_collection_views.py`; `share_links.py`; `exchange_offers.py`; `public_exchange.py` | `test_share_access_fails_closed_for_account_and_resource_lifecycle`, `test_eligibility_counts_and_public_failures_are_current_and_non_disclosing`, R4B.1/R4B.2 focused public group         | **implemented and accepted**; restore preserves stored intent but mints no grant and cannot revive a revoked link                                                             |
| Direct public-item Exchange contact                          | Eligible ordinary collector on `/u/:handle/items/:publicItemId`; matching Profile and Catalogue contextual actions                             | `api/public_exchange.py`; `api/direct_messaging.py`; three existing Angular surfaces       | R4D red/green sender-profile regression; real PostgreSQL/FastAPI/Angular journey for enable → cancel → exact contextual send, block, stale withdrawal, Guest/self/no-profile boundaries     | **locally satisfied; independent acceptance pending**; readable offers remain visible when messaging is unavailable and send-time policy remains authoritative                |
| Portable deleted copy and cancellation safety                | Authenticated owner restoring a coherent archive into a new private aggregate                                                                  | `portable_restore.py::apply_restore` and R4B.1–R4B.3 reconciliation helpers                | fresh-generation round trip, overlap cases, 3 adoption-outcome cases, 8 cancellation cases and 26 unique final affected cases at backend `7471f43...`                                       | **implemented and independently accepted**; new IDs and fresh generation/job; abrupt process/host loss during in-memory reconciliation remains an accepted bounded limitation |
| Local/offline deletion                                       | Holder of local IndexedDB item: local editor delete                                                                                            | `local-collection.service.ts::deleteItem`; local UI warning                                | inherited local immediate-delete text/editor/browser evidence at frontend `28f0190...` / harness `452ba17...`                                                                               | **approved explicit distinction**: immediate and irreversible on that device; local recoverable deletion is a separate unapproved product decision, not server parity         |
| Negotiated cross-account or multi-item transfer              | Would require both participants and a new transaction contract                                                                                 | no current aggregate; offer intent and per-item disposition are separate                   | R4A source review; X1/X3b/I1 contracts                                                                                                                                                      | **out of agreed R4 scope**; no transfer engine is claimed                                                                                                                     |

### Transaction and repeat behavior already present

- Item lifecycle mutations use owner-qualified row locks; nested IDs are never authorization.
- One active disposition is protected by an index as well as command validation. Concurrent
  disposition requests settle as one success and one conflict.
- Disposition void is repeat-safe when the item already returned to owned; archive/unarchive avoid
  duplicate mutations when already in the requested state.
- The exact current-generation remove command is repeat-idempotent and does not extend its deadline
  or duplicate the job/audit transition. Reuse of any known historical generation is rejected with
  stable `409 DELETION_GENERATION_REUSED`; stale expected state or revision conflicts.
- Restore is bound to the current generation and exact deletion timestamp. A repeat after successful
  restore conflicts rather than acting on a future generation. It cancels only queued/retry work;
  a worker that already holds the job rechecks generation and deadline under row lock.
- Purge treats missing row and changed generation as successful no-op outcomes.

## 6. History and dependency truth

### Records retained during the recovery window

The same item UUID retains acquisition, packaging history, valuations, dispositions, custom events,
Tags, characteristic values, Catalogue link, stored Exchange intent and personal media. Archive and
soft delete do not rewrite those records. The current owner timeline is assembled from specialized
facts only, so it displays disposition/correction but not archive/delete/restore audit events.

`AuditEvent` is an operational security/audit record with resource identifiers rather than the
collector's domain timeline. It can survive item purge, but its existence is not evidence that a
post-purge collector history surface exists. R4 must not claim otherwise or create a generic event
store by default.

### Permanent purge

Foreign-key behavior removes item-owned child records and the stored Exchange offer. The fulfilled
Wishlist's item link is deliberately `ON DELETE SET NULL` while fulfilment remains. Import job result
JSON may retain a historical created-ID string; it is not a live FK or restorable item. A ShareLink
or public/social reference becomes unavailable under existing lifecycle gates or its FK policy;
none transfers the private item to another owner.

### Collection/category changes during recovery

Current item soft deletion does not move the parent Collection or category. A Collection cannot be
deleted while it still contains an active, archived or recoverably deleted item. Categories are
deactivated rather than removed while assigned. Consequently an ordinary restore should find its
same parent and assignment. If a future administrative repair can legitimately change either,
restore must validate the current owner-qualified relationship and fail truthfully rather than
falling back to a default Collection or dropping the category silently.

## 7. Projection, privacy and compatibility consequences

### Owner list, Navigator and Analytics

`query_owner_items` excludes deleted rows from Current, Duplicates, Former and Archive; the
Recently Deleted view selects them explicitly. Analytics `_item_predicates` always excludes
deleted rows, including All and selected-owned scope. Restoring an owned mistaken item returns
it to its exact prior curated/duplicate population. Terminal restore returns to Archive under the
current path.

R4B.2 executed the one, selected and All membership regression and proved exact restored item IDs
and counts without changing the accepted R3 navigation/request-fencing implementation. Purchase-
only spending and separate currencies remain unchanged; removal is not an acquisition, sale or
valuation. This is accepted inherited/runtime evidence, not a new R4C execution.

### Private media and Catalogue fallback

Soft delete retains personal media and no object is public merely because the item is deleted.
Purge removes originals/derivatives before deleting the aggregate. Restore must preserve primary,
order, failure state and the R3 display resolver. Catalogue fallback remains a read-time projection,
not copied data or an ownership grant.

### Public/share/social and Exchange

Every existing public/share/offer path re-evaluates current owner/profile/resource visibility and
archive/deletion. Deletion therefore withholds projection without destroying stored consent/intent.
Under exact restoration, a restored owned item may become eligible again if its stored visibility,
ShareLink and offer still satisfy that surface's own gates. Public pages, capability ShareLinks and
Exchange do not inherit one another's prerequisites. Revoked links, withdrawn consent and invalid
permissions remain ineffective. This consequence must be stated before confirmation.

### Portable v1.3

Historical R4A source finding: export included deletion timestamps and marked Recently Deleted,
while server restore copied those timestamps without scheduling a new purge generation. That was a
concrete compatibility defect at the R4A base, not a reason to weaken live purge. The then-existing
v1.3 tests covered issue-number compatibility and ordinary media/role/order round trips but not the
deleted state.

Current implemented R4B–R4B.3 rule: a valid deleted row imports into a fresh 30-day generation with
a new exact purge job, never an expired copied wall-clock deadline. Import/adoption is atomic and
attempt-owned; cancelled cleanup cannot precede the exact adoption commit/rollback outcome. Old
archives without a removal-purpose field require an honest legacy classification from coherent row
state; they must not be silently called “mistaken entry.”

### Local/offline

Local IndexedDB has no archive/recovery worker. Delete is immediate and local Portable import does
not enforce a server deleted state. R4 must keep local and server labels/actions distinct, avoid
sending local IDs to server endpoints and avoid claiming recovery on a closed/offline device.
Portable ZIP remains the explicit bridge; no sync or local/server union is authorized.

## 8. Approved mistaken-entry contract

An owned curated or duplicate item may enter the same 30-day Recently
Deleted projection through an explicit `mistaken_entry` command without disposition or archive.
The item remains `owned`, keeps its holding role and same UUID, and becomes unavailable everywhere
except owner recovery/export surfaces until restore or purge.

The current terminal archive-first path is untouched. Existing records need no backfill. The
database constraint is broadened only to the exact coherent owned/unarchived deletion state. The
request records purpose and an exact expected deletion/state token; audit metadata records the
authorized correction without claiming a sale, worker identity or research that did not occur.

Meaningful history does not make a mistaken correction false. It does require stronger confirmation
because acquisition, valuations, notes and media will be permanently purged after the deadline.
The system never rewrites those facts into a disposition.

## 9. Collector interaction contract

### State/action table

| Visible state                    | Primary action                                         | Secondary/advanced action                                                              | Required explanation                                                                                    |
| -------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| owned curated/duplicate          | **Remove / Убрать**                                    | Edit; move curated/duplicate                                                           | next panel asks whether a real ownership event happened or the record was a mistake                     |
| owned, “no longer mine” branch   | choose Sale/Exchange/Gift/Lost/Dispose                 | Cancel                                                                                 | records real history; item moves to Former and is not archived automatically                            |
| owned, “added by mistake” branch | **Move to Recently Deleted / Переместить в удалённые** | Cancel                                                                                 | 30-day deadline; attached facts/photos; public/share/offer restoration consequence; no default checkbox |
| terminal active                  | **Archive / В архив**                                  | Correct disposition                                                                    | archive retains history and does not delete now                                                         |
| terminal archived                | **Delete / Удалить**                                   | Unarchive                                                                              | moves to Recently Deleted for 30 days                                                                   |
| Recently Deleted                 | **Restore / Восстановить**                             | none before deadline; permanent purge is automatic only after the established deadline | exact expiry and restored state; no promise after expiry                                                |
| wrong disposition                | **Correct disposition / Исправить событие**            | Archive only after a truthful terminal outcome                                         | void preserves the wrong record and restores ownership/prior role                                       |

### Representative copy

English:

- “What happened to this model?”
- “I no longer own it” — “Record a sale, exchange, gift, loss or disposal. The history will be
  preserved.”
- “I added it by mistake” — “Move this record to Recently Deleted. You can restore it for 30 days;
  after that its private photos and history are permanently removed.”
- “Restoring returns the same record. Its previous visibility and exchange availability may return
  if they are still enabled.”

Russian:

- «Что произошло с моделью?»
- «Модель больше не у меня» — «Запишите продажу, обмен, подарок, утрату или списание. История
  сохранится.»
- «Я добавил модель по ошибке» — «Переместите запись в “Недавно удалённые”. Её можно восстановить
  в течение 30 дней; затем личные фотографии и история будут удалены окончательно.»
- «При восстановлении вернётся та же запись. Прежняя видимость и доступность для обмена могут
  вернуться, если они всё ещё включены.»

Copy must use the actual absolute expiry timestamp where practical, not “about a month.” Errors,
deadline, permanent loss and public/share consequences remain visible. Optional conceptual help
may use the existing accessible information control. Dirty-section protection, route identity,
focus restoration and Navigator return context from R3 remain mandatory.

## 10. Historical implementation sequence and optional later decisions

The first-slice text below is preserved as R4A planning rationale. R4B implemented it and R4B.1–
R4B.3 corrected it; only the separately approved options after it remain future work. No slice
begins automatically.

### Historical R4A recommendation — R4B, now implemented and accepted

**Problem:** a collector cannot truthfully correct an owned mistaken entry while retaining the
approved 30-day recovery boundary.

**Result:** server-owned curated and duplicate items gain the explicit mistaken-entry branch in the
existing Remove flow; existing terminal archive/delete remains unchanged.

**Reuse:** `CollectionItem` deletion timestamps; Recently Deleted query/tab; encrypted
`BackgroundJob`; exact worker purge; owner audit; current restore; item/list dialogs; R3 URL,
dirty-state, image and async boundaries.

**Backend scope:**

- one migration for the exact three-state deletion constraint;
- explicit request purpose and expected current-state/deletion token;
- item-row serialization, repeat semantics and audit metadata;
- restore exact-generation protection;
- existing purge/public/share/Exchange/list/Analytics behavior proved for the new owned branch;
- safe server Portable restore policy for deleted rows, including a fresh purge generation.

**Frontend scope:** one progressive Remove decision on item/list surfaces; truthful 30-day
confirmation; owned and terminal labels/actions; Recently Deleted restore state; no global redesign.

**Local scope:** no recovery implementation in the first slice. Keep immediate local delete clearly
labelled and prevent server-recovery wording on local routes. A separate local-recovery decision is
required before changing IndexedDB format.

**Meaningful tests:** PostgreSQL state/constraint matrix; exact ownership and foreign neutral 404;
curated/duplicate remove/restore; terminal unchanged; disposition/removal races; repeated/stale
commands; purge deadline and storage retry; children/money/media/offer preservation; public/share
suppression/restoration; one/selected/All Navigator and Analytics; Portable deleted-row restore
generation; Angular dirty/route/return/focus behavior; RU/EN copy/accessibility.

**Real evidence:** one isolated PostgreSQL + Garage + worker + FastAPI + optimized Angular journey
with synthetic data, real personal media retention, browser restore before deadline and exact
cleanup. The purge-after-deadline worker case may use controlled database time in isolation; no
30-day wait or production mutation is needed.

**Historical stop:** R4B was delivered for independent acceptance. The corrected cumulative slice
is now accepted; local recovery, transfers and R6 still require separate authorization.

### Possible second slice — only if separately approved

Address local/offline recoverable deletion if the Owner wants parity. It needs an explicit
IndexedDB/OPFS retention and closed-device expiry policy; it cannot pretend a background purge runs
while the app is closed. Preserve Portable v1.3 and avoid synchronization.

### Separate later contract, not required by mistaken-entry removal

An actual negotiated exchange/transfer across accounts or multiple items needs a distinct aggregate,
participant authorization, atomicity, failure/rollback, privacy and history decision. Current
Exchange offer intent plus per-item dispositions is not that transaction. Do not couple it to R4B.

## 11. R4B acceptance matrix — reconciled

The contract cases remain useful regression requirements. Their accepted evidence and any bounded
limitation are summarized in section 5; R4C did not rerun them.

| Case                                                        | Expected contract                                                                                     |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| owner removes owned curated item as mistake                 | one deleted generation; no disposition/archive; Recently Deleted only                                 |
| owner removes owned duplicate as mistake                    | same, holding role retained and restored                                                              |
| owner uses terminal item delete                             | current terminal + archived gate remains required                                                     |
| owned item uses legacy terminal delete path without purpose | conflict; no inferred correction                                                                      |
| foreign/missing item                                        | non-disclosing owner-scoped 404; no rows/jobs/audit leak                                              |
| two remove requests, same exact generation/purpose          | one job/audit transition; repeat returns current state                                                |
| remove races disposition/role/edit/archive                  | row serialization; one valid winner; loser explicit 409; no mixed state                               |
| restore before deadline with exact generation               | same UUID/children/role return; matching job neutralized                                              |
| stale restore after another deletion generation             | conflict; later generation untouched                                                                  |
| restore at/after deadline                                   | conflict; no silent extension; worker remains authoritative                                           |
| purge storage transient failure                             | row/history retained for retry; no partial false success                                              |
| purge succeeds                                              | exact objects removed before aggregate; stale retries no-op                                           |
| acquisition/valuations/notes/tags/history                   | unchanged during recovery; cascaded only at final purge                                               |
| currencies and purchase spending                            | no synthetic amounts/events; deleted excluded; restored exact values return                           |
| private media                                               | primary/order and bytes preserved through restore; exact cleanup on purge                             |
| Catalogue fallback                                          | no copied media/rights; restored resolver follows current R3 eligibility                              |
| public/share/Exchange                                       | unavailable while deleted; restore follows explicit approved policy only                              |
| one/selected/All browse and Analytics                       | deleted absent, restored exact scope/role returns, no default/partial fallback                        |
| Collection/category changed or invalid                      | exact owner relationship required; no silent move/drop/default                                        |
| Portable deleted archive                                    | fresh approved recovery generation + purge job, or explicit rejection; never stale orphan timestamps  |
| older Portable archive                                      | compatible issue fields; legacy removal purpose labelled unknown, never invented                      |
| local/offline                                               | explicit immediate local-delete wording unless a separate recovery slice is approved                  |
| R3 regressions                                              | dirty drafts, A/B fences, photo resolver, exact return context and Analytics scope/settings preserved |

## 12. AUD9-012 current acceptance disposition

`AUD9-012` reported that an expected Exchange action was absent, but the raw Role UX report and
screenshot are not retained in Git: R0 deliberately indexed that private source archive by hash
only. The normalized row does not preserve the exact route, actor, lifecycle state, profile state or
feature-capability state. R4D therefore does not claim to reproduce the historical observation.
The Owner-supplied recovered roadmap wording defines the current acceptance target instead. Four
actions remain distinct:

1. recording that the current owner's physical item was exchanged exists at
   `/items/:itemId` → **Remove** → **I no longer own it** → **Exchange**;
2. offering an owned item exists on the same item page as **Available for exchange**, while the
   backend remains authoritative about lifecycle and effective public eligibility;
3. discovering/contacting another collector exists contextually on Catalogue detail,
   PublicProfile and PublicItem through eligible offer rows and **Propose exchange**; it requires an
   authenticated non-owner with an active public profile and available messaging relationship;
4. negotiation/acceptance or account-to-account/multi-item transfer does not exist and is
   explicitly outside X3b/I1 and agreed R4.

R4D establishes the explicitly defined current contract: an eligible ordinary collector can open
another collector's public physical Item, discover **Propose exchange**, cancel without creating a
message, and explicitly send one message bound to the exact recipient and `exchange_offer` ID.
Profile and Catalogue expose the same eligible action. Guest, self, a sender without an active
current-consent profile, a blocked pair, and a withdrawn/stale offer cannot obtain or complete a
send-ready action. The public offer remains readable where the existing public policy permits it.

The starting discrepancy was real: PublicProfile could receive `proposal_state=available` for an
authenticated sender without an active profile, while the send endpoint rejected the same actor.
R4D makes the set-wise server projection reuse the active-profile/current-consent condition and
retains send-time revalidation. It adds no transfer engine, public field, schema or broader right.
These current acceptance criteria pass locally and are ready for independent closure. The original
private screenshot, route, actor and state remain unavailable and are not claimed as reproduced.

## 13. R4D closeout and stop boundary

The five ADR-R4-001 decisions remain approved and the corrected R4B implementation is independently
accepted, and R4C is independently accepted at
`303b49c173827c82e49a71768d500624ade48543`. R4D locally satisfies the bounded current
`AUD9-012` public-item acceptance contract. Cumulative R4 independent closure remains pending
external review. Immediate local deletion is an approved explicit distinction for R4B; recoverable
local deletion remains a separate product decision and is not silently claimed.

Production remains unchanged, `NOT TESTED` and `NOT DEPLOYED` under OPS-01. R4D authorizes no
transfer engine, local recovery, further runtime expansion, R5/R6/R7/R8 work, merge or release.
