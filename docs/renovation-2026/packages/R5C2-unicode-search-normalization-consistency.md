# R5C.2 — Consistent Unicode Collector Search

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Required base:** `162322ae4c3d0f11ee63762f3d535b889ad76a2f`

**Branch:** `codex/renovation-r5c2`

**Tested application/test harness:** `979e07628fc130e2b69f789963c5544d6e97934d`

**Alembic:** sole/current head `20261031_0070`; no migration or drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Disposition and boundary

Independent review accepted the R5C.1 direct-history correction, activation-time scroll capture,
account/visit/lifecycle fences, missing-card fallback, affected consent-consumer evidence and
historical-report corrections. It verified the exact GitHub chain, the R5C.1 ZIP and `35/35`
payload hashes, and inspected both original screenshots. It retained the supplied `22` backend,
`721` Angular and `2` browser passes. Its Unicode finding came from exact source, the recorded
PostgreSQL provider, PostgreSQL documentation and a host-libc probe; it was not a new independent
API/PostgreSQL/browser run.

R5C.2 corrects only that matching inconsistency. Navigation, privacy, eligibility, DTOs, cursor
shape, schema and frontend application code are unchanged. No later R5 package is started.

## Root cause and normalization contract

R5C.1 used Python full `.casefold()` for the query and PostgreSQL `casefold()` for stored display
names. The isolated database is PostgreSQL `18.6`, provider `c`/libc, collation and ctype
`en_US.utf8`; under this provider PostgreSQL case folding follows lowercase semantics rather than
Python full folding. Consequently Python produced `weiss`/`νίκοσ`, while stored `Weiß`, `ος` and
`Νίκος` could remain `weiß`/`ος`/`νίκος` in SQL.

The bounded replacement uses the same explicit identity on every side:

1. NFKC normalization;
2. trim and collapse Unicode whitespace;
3. lowercase, not full case folding;
4. remove U+0307 after dotted capital I;
5. map Greek final sigma `ς` to ordinary sigma `σ`.

Python and PostgreSQL now implement this rule directly. Angular already used lowercase, removed
U+0307 and mapped final sigma, so no frontend source or build configuration changed. Stored and
displayed names are not rewritten. This is not fuzzy search, transliteration or accent folding.
In particular plain `weiss` does not match `Weiß`; `WEIẞ`, `Weiß` and canonical `weiß` do.

Handle prefix matching, literal `%`/`_`/backslash escaping, query bounds, deterministic handle
ordering, SQL eligibility-before-limit and query-bound keyset cursors remain unchanged.

## Regression and performance evidence

The real endpoint matrix uses unrelated ASCII handles and stored names `Weiß`, `WEIẞ`, `ος`, `ΟΣ`,
`Νίκος`, `ΝΊΚΟΣ`, `İpek` and `İPEK`. The exact baseline returned no row for `WEIẞ`. Final behavior
finds both lowercase/title and uppercase variants. A page-size-one `WEIẞ` request returns the first
row, then its returned canonical `weiß` continues to the second row with the same cursor; using
the unrelated `weiss` identity with that cursor returns the existing predictable 422. Existing
Cyrillic, accented Latin, compatibility normalization, literal wildcard and privacy cases remain
in the focused suite.

| Gate | Result |
| --- | --- |
| red real-PostgreSQL endpoint | `1 failed`; `WEIẞ` returned `[]` instead of `unrelated-weiss-a` |
| final Unicode matrix | `1 passed` |
| affected Directory/privacy/consent/migration | `22 passed`, `1` 10k case deselected |
| 10k bounded projection | `1 passed`; fixed `2` statements/page; `2,626/2,634 B` |
| backend static | Ruff format/check pass; mypy pass for `180` source files |
| schema | sole/current `20261031_0070`; `alembic check` clean |

The changed 10k expression measured initial/later endpoint latency `173.27/38.39 ms` and
representative plan execution `29.114/30.616 ms`. The R5C.1 comparison was `187.52/41.91 ms` and
`33.620/34.158 ms`; this small synthetic run is not an SLA, but it shows no measured regression
or per-row query growth. No index or migration is justified.

Because frontend application source and build configuration are byte-unchanged from the accepted
R5C.1 boundary, its `721/721` Angular, `3740/3740` i18n, optimized web/native builds, two browser
passes and two inspected originals are inherited exactly as authorized. No screenshot or browser
campaign was repeated for this backend-only correction.

## Cleanup and stop

The guarded `smc-r5c2` stack used only `smc_automation_test` and fresh package volumes. Exact final
cleanup removed the remaining synthetic searcher and verified zero users, Collections, profiles
and consents. Tests created no storage objects. Containers, network and all three package volumes
were removed and verified absent.

R5C.2 is a local candidate pending independent acceptance. Production was not accessed or tested.
No PR, main merge, deployment, production migration, real-data mutation, R5D/R5E/R6/R7/R8 or
later package occurred.
