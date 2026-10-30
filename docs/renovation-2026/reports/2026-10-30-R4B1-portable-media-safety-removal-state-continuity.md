# R4B.1 run report — Portable Media Safety & Removal State Continuity

**Run date:** 2026-10-30 (Europe/Helsinki)  
**Result:** local `PASS`; independent acceptance pending  
**Base:** `248e5266fe94b41fded83c1a2dab29d65d637948`  
**Backend correction:** `5c0333aaef944d0bc1a0a7df76099361477ccde3`  
**Tested application/browser harness:** `28f01906769a52f584df429f52300e00bc7c16cd`  
**Branch:** `codex/renovation-r4b1`  
**Production:** unchanged and `NOT TESTED`

## Outcome

R4B remains recorded as historical local `PASS` / independent `NEEDS FIX`. R4B.1 closes the
independently reproduced Portable overlap, list-state continuity and historical-generation API
findings without changing ADR-R4-001, schema, recovery duration, local deletion policy or public
DTOs.

The Portable winner owns unique bytes and the losing attempt can clean only its own isolated keys.
The Collections list adopts a confirmed command before its separate read refresh and fences late
callbacks by route/lifetime. Known non-current deletion generations now fail predictably. The
confirmation/deadline surface is keyboard- and narrow-screen-safe.

## Red baseline retained

`artifacts/renovation-2026/R4B1-20261030-01/red-baseline/` contains behavior-level failures from the
required base:

- deterministic overlapping Portable apply: winner's referenced original became unavailable;
- confirmed list removal/read failure: old nondeleted row remained visible;
- delayed list mutation outcome: newer navigation could be refreshed;
- historical G1 reuse: retained job uniqueness produced an uncontrolled database failure.

These are retained separately from implementation-iteration failures and final green evidence.

## Executed final gates

| Gate | Result |
| --- | --- |
| Backend correction group | `10 passed`; one read-only pytest-cache warning only |
| Backend affected compatibility | `23 passed` |
| Portable overlap, Memory + real Garage | `2 passed` |
| Public/ShareLink/Exchange focused group | `2 passed` |
| Ruff format / check | `470` files / pass |
| Strict mypy | `177` source files / pass |
| Focused Angular | `159/159` |
| Full Angular | `683/683`, `94` files |
| Frontend lint / changed formatting | pass / pass |
| i18n | `3,697 EN / 3,697 RU` |
| Optimized localized web build | pass; initial `685.73 kB` |
| Optimized localized native build | pass; initial `685.73 kB` |
| Real isolated browser | `1/1`, `11.2 s` |
| Alembic | sole/current `20261030_0069`; no drift |

The initial bundle is `+0.39 kB` versus R4B (`685.34 kB`). Existing initial/component budget
warnings remain unchanged in kind; optimization and budgets were not disabled or raised. Native is
a build result, not native-device acceptance.

R4B's prior `0069` downgrade/upgrade campaign is inherited because R4B.1 changes neither models nor
migrations. Unchanged historical R2/R3, 10k and production/release gates were not repeated.

## Real scenario assertions

The real browser used isolated PostgreSQL, Garage, FastAPI, worker and optimized Angular. It:

1. uploaded and processed a real synthetic private PNG;
2. removed/restored the same server record with the same item UUID, media UUID and readable
   original/derivative bytes;
3. exercised keyboard focus, Back, Escape and an enabled dark destructive confirmation;
4. injected only a single post-restore list `503`; the real restore stayed adopted, the stale row did
   not return, and Retry performed only the read;
5. rejected the old generation after a second deletion;
6. rendered the expired recovery state with Restore absent;
7. exported a deleted server item, imported it locally, exported Portable v1.3 locally, and restored
   it on the server as a new private item with one fresh generation;
8. asserted the local immediate/nonrecoverable deletion warning without accepting the dialog.

The Portable overlap test independently runs two actual `apply_restore` handlers with barriers,
real PostgreSQL and both memory/real Garage storage. It verifies the committed original and every
derivative through database references, one completed result/aggregate/generation/purge job and
exact loser-key cleanup.

## Visual inspection

| Screenshot | SHA-256 | Purpose |
| --- | --- | --- |
| `01-remove-choice-en-light-1440.png` | `2a17bd85dfabaf6caf0da451ffb7b9226c4f070bbe3c6cbb4ef0c6382a46b880` | desktop choice hierarchy |
| `02-mistaken-confirm-en-dark-390.png` | `f527d9ad99c55bc3d8f468dcff1206f4ad167121f58279d5e1cd1a9c17e92aed` | enabled narrow dark confirmation |
| `03-recently-deleted-en-dark-390.png` | `cc527ff3477845f4059f250282e986dbc275edc90af9876da24736655fad4fb9` | retained private photo/deadline |
| `04-confirmed-restore-refresh-error-en-light-390.png` | `0b43cedc6731744b7d6c229b87aa04021efd51403f7f685636c2df4c5369a348` | confirmed state with honest read error/Retry |
| `05-remove-choice-ru-light-768.png` | `ea619a77eff201740ef65ad3b30978c284bc2caf61a47caf1b107771b7cb54c9` | RU tablet choice |
| `06-expired-recovery-ru-dark-320.png` | `b4479c97cf72ea0a0bbeed70f72952ea4c30bd874d4b60a0a175aec086c8add6` | RU 320 px expired state |
| `07-local-immediate-delete-boundary-en-light-390.png` | `b7c4207352882a7a6243ebf6f08d2511c8701ea8eaea10656e71dfe62be56f5c` | separate local immediate-delete boundary |

All originals were inspected at original resolution. No horizontal page overflow, clipped primary
action or broken image was found. The compact 320 px menu/status text wraps normally inside the
card; broader shell density remains R6 work.

## Cleanup and limitations

The browser teardown had already removed the fixed synthetic database identities, so a later
pre-cleanup `verify` correctly observed their absence and is retained as
`fixture-precleanup-observation.log`. Final idempotent cleanup completed `6/6` exact known object
deletes and produced no retry key. The stack, network and all three automation volumes were removed.

Persistent deletion failure for an unadopted restore namespace is explicit and operationally
recoverable using the logged restore/attempt UUID; no general durable cleanup queue was added in
this bounded package. No such failure occurred in the final run.

Evidence root: `artifacts/renovation-2026/R4B1-20261030-01/`. The final archive and checksum are
recorded after documentation finalization.

## Stop

No R4 closeout, local trash, transfer engine, R5/R6/R7/R8, PR, merge, deployment, production access
or production migration occurred.
