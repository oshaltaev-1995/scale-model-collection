# Continuous homepage carousels — 11 December 2026

The owner clarified that the manufacturer and popular-model carousels must behave
as continuous circular strips. The previous boundary implementation scrolled across
the entire list to its other end. This follow-up replaces that behaviour with a
single-card step in the requested direction, including the first click to the left.

## Implementation

Both homepage tracks share a standalone Angular carousel directive. It reorders
one keyed set of cards and compensates the scroll position while offscreen entries
are moved. The first logical card remains the initial visible card, buffered by
preceding entries. There are no cloned interactive cards or duplicate action state.
The existing catalogue identities, model selection, API, authentication guards and
Favourites/collection behaviour are retained.

Native scrolling, responsive card sizing, reduced motion and keyboard interaction
remain part of the existing interface. This is a local stand and educational
frontend update; no backend/data/schema change or production deployment is included.

## Validation

The full frontend suite passed: 1,056 tests in 123 files. Lint, scoped Prettier,
EN/RU i18n parity (4,204 units each), and both locale builds passed. The final focused
carousel suite passed 22 tests after the partial-overflow guard and native-snap
resize-ordering fixes; the final build and browser evidence cover that revision.

Browser verification measures the same visible card during animation: a previous
step moves it by one card pitch, and the offscreen rebalance leaves its screen
position unchanged. Rapid four-step movements and their return are also checked
in both tracks. Thirteen live browser checks passed in RU/EN at 320, 390, 768 and 1440 px.
The English mobile reduced-motion keyboard checks traversed all 22 models and all
28 manufacturer entries once and returned to their starting cards. There are
exactly 22 model links and 22 Favourites buttons. Position survived sequential
1440 → 390 → 320 → 768 resizes; no document overflow was present. Temporary
browser overrides were reset and the ordinary RU stand was left open.

[Validation receipt](../evidence/CONTINUOUS-CAROUSELS-20261211/validation.json) and
[frame-by-frame browser checks](../evidence/CONTINUOUS-CAROUSELS-20261211/browser-checks.json)
record the results. The full Playwright integration suite was not run; no backend
checks or database operations were needed for this frontend-only change.

## Attribution

As requested for this interface work, the new commit is authored by Mila Shaltaeva,
with Oleg Shaltaev as committer/co-author and Codex-assisted implementation.
Published history and previous authors are preserved.

[Educational frontend commit](https://github.com/mila-1995/lut-web-programming-1/commit/5f1c55c84d9e5c4aa4e7c4cfb598d30afb0a7ec4)
mirrors the six changed frontend files; all 592 allowlisted export hashes match.
