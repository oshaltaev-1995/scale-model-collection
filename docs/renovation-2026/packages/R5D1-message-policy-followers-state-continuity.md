# R5D.1 — Message Policy Freshness & Followers State Continuity

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Required base:** `1a46f34b3c7fe2defe7ab7cf78ac946814638dec`

**Branch:** `codex/renovation-r5d1`

**Tested application/browser harness:** `f6651ceace4361cffcfee3b30388a22024e9f0eb`

**Alembic:** sole/current head `20261031_0071`; no drift; no migration

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Disposition and boundary

Independent review retained R5D's reported local evidence but marked the package `NEEDS FIX` at
`1a46f34b3c7fe2defe7ab7cf78ac946814638dec`. Its exact-source probes reproduced five finding
groups that the original gates had not exercised: authoritative policy freshness (demonstrated by
two Send schedules), Followers F1–F3, and an independent profile/message-policy draft collision.
R5D therefore is not independently accepted yet.

R5D.1 corrects only those boundaries and closes two narrow original-contract evidence gaps. It
does not change the approved relationship/contact policy, DTOs, routes, schema, public visibility,
Community capability, Exchange rules or R5 package sequence. R5E/R6/R7/R8 were not started.

## Corrected behavior

### Authoritative ordinary-message policy

The final profile read performed after canonical User-pair locking now uses SQLAlchemy
`populate_existing` together with `SELECT ... FOR UPDATE`. A profile object retained by the
request's identity map is therefore refreshed from the committed database state before
`incoming_message_policy` is evaluated.

Two explicit PostgreSQL barriers prove that Send cannot:

- authorize from an earlier `any_active_profile` value after the recipient commits `nobody`; or
- combine an earlier `people_i_follow` value with a later Follow edge after `nobody` was committed.

Both schedules return the existing neutral `409 MESSAGING_UNAVAILABLE` and leave zero new
conversations, messages and successful-send abuse accounting. Canonical lock order, existing
conversation continuity and exact Exchange authorization are unchanged.

### Followers route and mutation ownership

- A new cursor/return-context visit clears route-owned rows, notices and in-progress mutation UI.
  A delayed acknowledgement from the old visit remains fenced and cannot strand or clear a newer
  operation.
- A removal acknowledgement decrements a total only when its exact relationship still exists in
  the currently rendered authoritative page. A newer refresh that already excluded that row is
  not decremented twice.
- A syntactically valid cursor whose request fails no longer displays the previous page under the
  new URL. Error and Retry belong to the requested page.
- Same-page confirmed removal still survives a failed refresh. Later-page explicit return and
  vanished-row focus fallback remain bounded and accessible.

The backend contract is additionally regression-tested so repeated/delayed removal of the old
relationship ID after refollow cannot delete the new edge.

### Independent profile drafts

Profile save now separates authoritative profile/version adoption from editable draft adoption.
The response may refresh stored metadata, while:

- an independently changed message-policy draft is preserved;
- profile fields edited after submission remain dirty and are not overwritten by the older
  response; and
- the existing message-policy save continues to preserve unsaved profile fields.

No preference is silently written by a profile-only request, and explicit Cancel retains its
existing meaning.

### Legacy Feed block evidence

The affected legacy Feed test now executes both block directions. Viewer → actor and actor → viewer
each suppress effective followed activity; removing the first block restores the two fixture
activities before the opposite direction is asserted. This is executed runtime evidence, not
source-review inference.

## Evidence map

| Finding | Red reproduction | Correction | Final evidence |
| --- | --- | --- | --- |
| stale final policy | two deterministic PostgreSQL cases returned `201` | locked profile read refreshes retained identity-map rows | `2/2` barrier cases return neutral `409`; no residue |
| F1 delayed delete across Next | old `removing` blocked the new page | visit owns and resets mutation UI | Router/DOM + real delayed-network journey |
| F2 double decrement | total became `0` while C remained | decrement requires exact row in current result | deferred unit + real overlap/failing-refresh journey |
| F3 failed new cursor | old A rows rendered under B cursor | route visit clears route-owned result | Router failure regression |
| policy/profile draft collision | profile response reset `Nobody` draft | independent submitted/current snapshots | component test + real profile-save journey |

The original R5D 10,000-row query evidence is inherited exactly because incoming list/count SQL,
enrichment and response DTOs did not change. Migration round-trip evidence is also inherited; this
package verifies sole/current head and clean drift without replaying an unrelated downgrade.

## Validation summary

| Gate | Result |
| --- | --- |
| red PostgreSQL policy races | `2 failed`, `14 deselected` on exact base |
| red focused Angular | `4 failed / 12 passed` on exact base |
| focused PostgreSQL/security | `52/52` passed, including Feed and refollow gaps |
| focused Angular | `17/17` passed |
| full Angular | `739/739` passed across 99 files |
| backend static | Ruff format/check pass; mypy pass |
| frontend quality | lint and Prettier pass; i18n `3771/3771` |
| optimized builds | web/native pass; `686.31 kB`, transfer `161.14 kB` |
| real isolated browser | `4/4` passed |
| schema | sole/current `20261031_0071`; no drift; no migration |
| cleanup | zero fixture users/follows/conversations/Catalogue items and zero storage objects |

Existing build warnings remain unchanged: the initial 500 kB warning and previously known
component-style warnings. The raw initial bundle is unchanged from R5D; estimated transfer is
`0.02 kB` smaller. Budgets and optimization were not relaxed.

## Visual evidence and stop

Three new originals were inspected at their original sizes:

1. `09-overlap-recovery-ru-dark-390.png` — newer truthful total plus explicit refresh recovery;
2. `10-delayed-delete-next-page-en-light-390.png` — the next-page removal remains usable;
3. `11-policy-draft-en-dark-768.png` — saved profile fields with the unsaved `Nobody` draft intact.

The eight R5D originals remain the provenance for unchanged views. No horizontal overflow was
observed in the new narrow captures. Broader copy/density/header work remains R6.

R5D.1 stops at local `PASS`; independent acceptance remains pending. Production and real accounts
were not accessed, tested, migrated or deployed.
