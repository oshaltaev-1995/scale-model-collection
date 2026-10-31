# R5C.1 — Collector Search Return Context & Acceptance Corrections

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Required base:** `fec11729b7dc993cc02ec84a134daa8796f93586`

**Branch:** `codex/renovation-r5c1`

**Tested application/browser harness:** `74f5a2f9ec627883684b9869870eedee7069996d`

**Alembic:** sole/current head `20261031_0070`; no migration or drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

> **R5C.2 correction (2026-10-31):** independent review accepted this package's navigation,
> lifecycle-fencing, consent-consumer and evidence corrections, but found that Python full
> `.casefold()` and PostgreSQL 18.6 libc `casefold()` were not generally equivalent. The recorded
> `İpek` and uppercase `ΟΣ` results remain valid; stored `Weiß`, lowercase final sigma and `Νίκος`
> required the bounded provider-compatible correction in
> [R5C.2](R5C2-unicode-search-normalization-consistency.md).

## Disposition and boundary

Independent review retained the R5C local evidence but assigned `NEEDS FIX` for one navigation
contract. It verified GitHub lineage, the ZIP and `22/22` payload hashes, inspected six originals
and ran an exact-source stub probe. It did not rerun Angular, PostgreSQL or a browser.

R5C.1 closes direct browser-history return, verifies and corrects two bounded backend boundaries,
and corrects evidence wording. It does not change discoverability policy, public DTOs, storage,
schema, Saved behavior, follower/message policy or any later package.

## Direct-history contract

The outgoing profile link retains its explicit `directoryQ`, cursor and `directoryReturn` fallback.
At actual pointer, keyboard or middle-button activation, the Directory also:

1. derives a key from the exact account/query/cursor/selected handle visit;
2. records the actual departure `scrollY` and selected handle;
3. replaces only the current Directory history URL with the bounded key;
4. preserves the existing Angular history-state object;
5. allows normal RouterLink/native link navigation to continue.

On direct Back, a fresh exact page must load before focus/scroll restoration. A present result gets
focus without an intermediate scroll and the recorded position is restored. A disappeared result
exposes no retained profile data, focuses the Directory heading and uses top-of-page fallback.
Forward and the explicit profile return link remain supported. Known predecessor pagination is
unchanged, and query/account/visit/destruction generation fences still reject old callbacks.

## Unicode and consent boundaries

The real endpoint reproduced a normalization mismatch: Python lowercasing retained U+0307 for
capital dotted I while PostgreSQL 18.6/libc `en_US.utf8` did not. R5C.1 used functions named
casefold plus explicit U+0307 removal, which made `İpek` and the tested uppercase `ΟΣ` work but was
not a general Python/SQL equivalence under libc. Frontend canonicalization also mapped final sigma.
Regression fixtures use unrelated handles and exact names `İpek` and `ΟΣ`; `İPEK` traverses a real
later cursor page and that uppercase Greek fixture resolves correctly. R5C.2 replaces the backend
rule with explicit compatible lowercase semantics for stored lowercase/uppercase variants. Display
values, Cyrillic/accented Latin, literal wildcard escaping, ordering and page bounds remain
unchanged.

The existing `.correlate(profile)` consent predicate remains unchanged. New focused tests prove its
current optional-field suppression and re-availability in a Saved Post outer join and an aliased
comment-reply projection; the existing notification test proves both actor and item-owner aliases.

## Evidence corrections to historical R5C

- the 10k fixture mixes opt-in/out, active/inactive profiles, active/disabled accounts and
  grant/revoke consent; it has no incomplete-consent or block rows, which belong to the API matrix;
- the stored EXPLAIN is a representative handwritten `SELECT p.id` with equivalent predicates,
  order and limit, not the captured full ORM statement;
- the old browser journey first used explicit return and did not numerically assert scroll;
- the old focused-backend command record contains a placeholder and is not reconstructed as
  historical proof; R5C.1 records exact selected nodes;
- the migration roundtrip now has an explicitly named passing node;
- the fixture created no storage objects; no bucket inventory was measured;
- the old RU 320 original did not visibly show the no-results message; the R5C.1 original does.

Historical raw logs and their aggregate pass counts are preserved without alteration.

## Verification result

| Gate | Result |
| --- | --- |
| red direct-history component baseline | `1 failed / 9 passed`; activation context retained stale `0` instead of `640` |
| red real-PostgreSQL Unicode baseline | `1 failed`; `İPEK` returned no exact display-name row |
| focused Angular | `12/12` after the final normalization regression |
| full Angular | `721/721`, `98` files |
| focused backend | `22 passed`, `1` separate 10k test passed |
| shared consent consumers | Saved Post, aliased replies and notifications pass |
| static/i18n | Ruff format/check, mypy `180` files, lint, Prettier, `3740/3740` |
| optimized builds | web/native pass; initial `686.20 kB`, transfer `161.17 kB` |
| real browser | `2 passed`; direct Back/Forward, explicit return, opt-in/out, no-results and one injected `503` |
| schema | sole/current `20261031_0070`; `alembic check` clean |

The rerun 10k endpoint shape retained two SQL statements/page, `2,626/2,634 B`, and measured
`187.52/41.91 ms` for initial/later pages. Representative plan execution was `33.620/34.158 ms`.
No index or migration is justified by this bounded local synthetic run.

The real browser fixture used 19 users / 18 profiles. Opting in the target produced six results on
the later page; pointer activation from the lower target then direct Back restored exact query,
cursor, focus and scroll within `8 px`. Forward and keyboard explicit return passed. After target
opt-out, exact direct-profile access remained readable while both Directory pages excluded it.

## Visual evidence and limitations

Two inspected originals are sufficient for the changed claims:

- `01-direct-back-focus-en-light-390.png` — returned later page with visible target focus;
- `02-no-results-ru-dark-320.png` — the actual localized no-results explanation is visible.

Both have no horizontal page overflow. Unchanged R5C visual evidence is inherited. General mobile
intro/empty-state density remains R6. Existing CSS/initial-bundle warnings remain; budgets and
optimization were unchanged. Native is build evidence, not device testing. Search remains live and
intentionally has no fuzzy, transliteration or broad accent-folding behavior.

## Cleanup and stop

Exact fixture cleanup reports zero remaining users, profiles and Collections. The fixture created
no storage objects. The isolated stack/volumes are removed after the final evidence archive.

At this package's original handoff, R5C.1 was a local candidate pending independent acceptance.
Later review accepted its bounded navigation/privacy/evidence corrections while requiring R5C.2
for the remaining Unicode-provider mismatch. No production access, production migration,
real-data mutation, PR, main merge, deployment, R5D/R5E/R6/R7/R8 or later package occurred.
