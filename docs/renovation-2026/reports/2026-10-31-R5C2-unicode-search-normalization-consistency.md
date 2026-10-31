# R5C.2 Consistent Unicode Collector Search — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5c2` from
`162322ae4c3d0f11ee63762f3d535b889ad76a2f`

**Tested application/test harness:** `979e07628fc130e2b69f789963c5544d6e97934d`

**Schema:** sole/current Alembic head `20261031_0070`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

Directory queries and stored display names now share an explicit provider-compatible lowercase
identity: NFKC, collapsed whitespace, lowercase, U+0307 removal and `ς` to `σ`. This closes the
remaining `Weiß`/stored-final-sigma regression without changing stored names, public DTOs,
eligibility, page ordering, cursor shape or frontend behavior. Plain `ss` intentionally does not
expand to `ß`.

The independent review accepted the R5C.1 navigation/privacy correction and retained its supplied
gates. Its Unicode finding was source/provider/documentation analysis, not an independent runtime
rerun; the red and green runtime evidence below was executed in this package.

## Red to green

| Request | Baseline | Final |
| --- | --- | --- |
| `q=WEIẞ&page_size=1` | HTTP 200, `items=[]` | `unrelated-weiss-a`, canonical `weiß`, next cursor |
| canonical `q=weiß` + cursor | unreachable useful page from baseline result | `unrelated-weiss-b` |
| `q=weiss` + `weiß` cursor | query identities differ | stable `COLLECTOR_DIRECTORY_CURSOR_INVALID` 422 |
| `q=ΟΣ` | uppercase-only behavior could mask final sigma | lowercase/uppercase `ος/ΟΣ` identities match |
| `q=ΝΊΚΟΣ` | stored `Νίκος` could be absent | both `Νίκος` and `ΝΊΚΟΣ` match |
| `q=İPEK` | R5C.1 behavior | both `İpek` and `İPEK` still match across two pages |

The `ΟΣ` substring also truthfully matches the ending of both `Νίκος` fixtures; the test asserts
all four returned identities rather than pretending display-name matching is exact-only.

## Exact executed gates

```text
docker compose -p smc-r5c2 -f compose.automation.yaml run --rm \
  -e SMC_RUN_DATABASE_TESTS=1 \
  -v ./backend/tests/integration/test_collector_directory.py:/app/tests/integration/test_collector_directory.py:ro \
  backend \
  uv run pytest -q -s \
  tests/integration/test_collector_directory.py::test_directory_display_name_case_matching_is_consistent_with_database_locale
# red: 1 failed; final: 1 passed in 1.56 s

docker compose -p smc-r5c2 -f compose.automation.yaml run --rm \
  -e SMC_RUN_DATABASE_TESTS=1 \
  -v ./backend/tests/integration/test_collector_directory.py:/app/tests/integration/test_collector_directory.py:ro \
  backend uv run pytest -q \
  tests/integration/test_collector_directory.py \
  tests/integration/test_public_profiles.py \
  tests/integration/test_saved_content.py::test_saved_post_projection_rechecks_current_optional_field_consent \
  tests/integration/test_comments.py::test_aliased_reply_projection_rechecks_current_optional_field_consent \
  tests/integration/test_notifications.py::test_incomplete_location_consent_suppresses_legacy_notification_projection \
  tests/integration/test_r5c_migration.py::test_directory_preference_defaults_private_and_round_trips \
  -k 'not test_directory_10k_projection_stays_page_bounded'
# 22 passed, 1 deselected in 18.21 s

docker compose -p smc-r5c2 -f compose.automation.yaml run --rm \
  -e SMC_RUN_DATABASE_TESTS=1 \
  -v ./backend/tests/integration/test_collector_directory.py:/app/tests/integration/test_collector_directory.py:ro \
  backend uv run pytest -q -s \
  tests/integration/test_collector_directory.py::test_directory_10k_projection_stays_page_bounded
# 1 passed in 8.23 s

uv run --directory backend ruff format --check .
uv run --directory backend ruff check .
uv run --directory backend mypy
# 482 files formatted; checks pass; 180 typed source files pass

docker compose -p smc-r5c2 -f compose.automation.yaml run --rm backend \
  sh -ec 'uv run alembic heads; uv run alembic current; uv run alembic check'
# 20261031_0070 sole/current; no new upgrade operations
```

The guarded database reported PostgreSQL `18.6`, locale provider `c` (libc), collation and ctype
`en_US.utf8`. The final endpoint matrix proves returned identities, original/canonical cursor
compatibility and unrelated-query rejection; it does not merely compare helper output.

## Bounded performance and inherited gates

The 10,000-row shape retained 6,316 eligible profiles and exactly two SQL statements on both pages.
Initial/later measurements were `173.27/38.39 ms`, `2,626/2,634 B`; representative handwritten
equivalent plans executed in `29.114/30.616 ms`. R5C.1 measured `187.52/41.91 ms` and
`33.620/34.158 ms`. These synthetic local observations are not a production SLA. The plan still
uses SQL eligibility, bounded top-N ordering and the established consent index; no new index is
warranted.

Only these tracked application/test files differ from the exact base:

- `backend/src/scale_model_collection/api/collector_directory.py`;
- `backend/tests/integration/test_collector_directory.py`.

Therefore frontend application source and build configuration are unchanged. R5C.1's `721/721`
Angular, `3740/3740` RU/EN parity, optimized web/native builds, direct-Back browser evidence and two
inspected originals are inherited under the package's conditional gate. No new screenshots were
required.

## Cleanup, evidence and stop

Before cleanup the isolated database contained exactly the final synthetic searcher and no 10k
performance rows. Exact deletion left users, Collections, profiles and consents at zero. No S3
objects were created. `smc-r5c2` containers, network and three volumes were removed; post-checks
reported `0/0/0`.

- evidence directory: `artifacts/renovation-2026/R5C2-20261031-01/`
- evidence ZIP: `artifacts/renovation-2026/R5C2-20261031-01.zip`
- ZIP SHA-256: `f13289725f0b60ff9eca11c326f13660d38392ef3f74f47a19b5e5b31bc93263`
- payload manifest: `34/34` entries verified successfully after extraction

Independent acceptance remains pending. Production remains unchanged and was not accessed,
tested, migrated or deployed. No PR, merge, real-data mutation or later package occurred.
