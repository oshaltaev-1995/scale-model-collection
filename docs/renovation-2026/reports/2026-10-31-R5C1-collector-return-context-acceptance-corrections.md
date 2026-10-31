# R5C.1 Collector Search Return Context & Acceptance Corrections — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5c1` from
`fec11729b7dc993cc02ec84a134daa8796f93586`

**Tested application/browser harness:** `74f5a2f9ec627883684b9869870eedee7069996d`

**Schema:** sole/current Alembic head `20261031_0070`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

> **Later independent correction:** review accepted the navigation/privacy/evidence parts of this
> run but established that Python full casefold and PostgreSQL libc casefold are not generally the
> same transformation. The successful `İpek` and uppercase-`ΟΣ` evidence below remains historical
> fact; [R5C.2](../packages/R5C2-unicode-search-normalization-consistency.md) adds the missing
> `Weiß`, stored-final-sigma and `Νίκος` endpoint matrix and replaces the backend normalization
> contract.

## Result

The original Directory history entry now owns its exact bounded return key at link activation.
Direct browser Back after a fresh profile navigation restores the real later page, selected-card
focus and activation-time scroll after results load. Angular history state is preserved, explicit
profile return and Forward remain valid, and disappeared rows use the safe heading fallback.

A real PostgreSQL endpoint regression confirmed and fixed the observed dotted-I drift for `İpek`;
the tested uppercase Greek fixture also passed the canonical query/cursor boundary. It did not
prove general Python/SQL casefold equivalence for stored lowercase final sigma or sharp S. The
shared consent predicate is explicitly exercised in Saved, aliased replies and dual-profile
notifications without a policy refactor.

## Red to green

| Reproduction | Baseline | Final |
| --- | --- | --- |
| direct original-history activation scroll/key | `1 failed / 9 passed`; expected `640`, got `0` | focused Directory `12/12`; full Angular `721/721` |
| actual `/api/v1/collectors?q=İPEK` | `1 failed`; empty items | `1 passed`, exact two-page `İpek` result |

The source-level baseline is distinct from the final real browser. The browser used actual
PostgreSQL/FastAPI/optimized Angular, six later-page rows and pointer activation. Restored scroll
was asserted numerically within `8 px`; no fixed delay represented completion.

## Exact executed commands and outcomes

Backend application environment used the guarded isolated
`smc_automation_test` PostgreSQL database:

```text
uv run pytest -q -s tests/integration/test_collector_directory.py \
  tests/integration/test_public_profiles.py \
  tests/integration/test_saved_content.py::test_saved_post_projection_rechecks_current_optional_field_consent \
  tests/integration/test_comments.py::test_aliased_reply_projection_rechecks_current_optional_field_consent \
  tests/integration/test_notifications.py::test_incomplete_location_consent_suppresses_legacy_notification_projection \
  tests/integration/test_r5c_migration.py::test_directory_preference_defaults_private_and_round_trips \
  -k 'not test_directory_10k_projection_stays_page_bounded'
# 22 passed, 1 deselected

uv run pytest -q -s \
  tests/integration/test_collector_directory.py::test_directory_10k_projection_stays_page_bounded
# 1 passed

uv run ruff format --check .
uv run ruff check .
uv run mypy
# pass; 482 formatted files / 180 typed source files

uv run alembic heads
uv run alembic current
uv run alembic check
# sole/current 20261031_0070; no new operations
```

Frontend:

```text
npm test -- --include=src/app/collectors/collector-directory-page.spec.ts
# 12 passed
npm test
# 721 passed, 98 files
npm run lint
npx prettier --check <four changed frontend files>
npm run i18n:check
# 3740 EN / 3740 RU
npm run build
npm run build:native
# optimized localized pass/pass; 686.20 kB raw / 161.17 kB transfer
```

Real browser:

```text
docker compose -p smc-r5c1 -f compose.automation.yaml up/build ...
python scripts/r5c_collector_directory_fixture.py seed
npx playwright test e2e/r5c-collector-directory-real-api.spec.ts --project=phone-chromium
python scripts/r5c_collector_directory_fixture.py verify
python scripts/r5c_collector_directory_fixture.py cleanup
# 2 passed in 5.7s; exact cleanup pass
```

The only injected browser failure was the documented one-shot Directory `503`. All successful
search/profile/preference paths used the real isolated API. The backend Unicode environment was
PostgreSQL `18.6`, provider `c` (libc), collation/ctype `en_US.utf8`.

## Evidence corrections and measurements

The original R5C raw logs remain historical. Their correct interpretation is:

- 10k shape: opt-in/out, profile active/inactive, account active/disabled and grant/revoke only;
- incomplete consent and symmetric blocks: separate API-matrix fixtures;
- plan: representative handwritten `SELECT p.id`, not captured complete ORM SQL;
- old browser: explicit return before history and no numeric scroll assertion;
- old migration: aggregate pass existed, but only R5C.1 names its exact node visibly;
- storage: none created, so no storage inventory measurement;
- old RU no-results screenshot: message outside the visible frame.

The changed SQL expression required the focused 10k rerun. It retained two endpoint SQL statements
per page and no storage work. Initial/later endpoint results were `187.52/41.91 ms` and
`2,626/2,634 B`; representative plans were `33.620/34.158 ms`. This is synthetic local evidence,
not a production SLA, and did not justify a new index.

## Screenshots, cleanup and evidence

Inspected originals:

| File | SHA-256 |
| --- | --- |
| `01-direct-back-focus-en-light-390.png` | `fe3085fb68d936184bf1a7bde0d80f85287decc3b36bdea12e64d22e75c0c91a` |
| `02-no-results-ru-dark-320.png` | `1a5f39ed8c1e21a6977ed60c777d2de99777fd32665d43cedb996b13f0dc7063` |

Both originals were inspected at source resolution; the claimed focus/no-results content is visible
and neither page overflows horizontally. Unchanged R5C originals are inherited, not duplicated.

The exact fixture created 19 users / 18 profiles and no storage objects. Verification found 17
discoverable decoys after target opt-out. Cleanup found zero remaining users, profiles and
Collections. Stack and volumes are stopped/removed after packaging.

- evidence directory: `artifacts/renovation-2026/R5C1-20261031-01/`
- raw logs: `logs/`
- browser JSON: `metadata/playwright-results.json`
- originals: `browser/real/`
- payload manifest/ZIP/external SHA-256: finalized after the documentation checkpoint

## Warnings, limitations and stop

Initial/component CSS warnings are inherited and unchanged in kind. Initial raw size is unchanged
from R5C (`686.20 kB`); estimated transfer is `161.17 kB`. Native passed as a build, not a device
test. Search stays live and intentionally excludes fuzzy search, transliteration and broad accent
folding.

At the original handoff, independent R5C.1 acceptance remained pending. Later review accepted the
bounded navigation/privacy/evidence corrections and required only the R5C.2 Unicode-provider
follow-up. No production access, production migration, real-data mutation, PR, main merge,
deployment or later package occurred. Production is unchanged, `NOT TESTED`, `NOT DEPLOYED`.
