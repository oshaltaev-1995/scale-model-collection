# R7H.2 — Alembic 0077 operational tooling alignment

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h2`

**Exact base:** `ba4819925439a3891f6ec6d1fb7e3b9b647f8eff`

**Operational implementation:** `3104e947dc8a97dc493da1cf99791b2eacf6e8b9`

**Browser/evidence harness:** `ca19d1fa7d3308f67470bf9cc81d8b523015e6a2`

**Schema:** unchanged sole/current head `20261108_0077`

**Status:** `LOCAL PASS`; independent acceptance pending

## 1. Historical disposition and bounded correction

Historical R7H remains `NEEDS FIX`: its first run exposed the text-only packet mismatch. R7H.1
implemented the three explicit packet-evidence modes and its fresh conditional pilot rerun passed
P1–P8 `8/8`. That rerun nevertheless remains `NEEDS FIX` because the mandatory full backend gate
found four operational consumers still expecting Alembic `20261103_0076` while the repository and
database head were already `20261108_0077`; the frozen-source rule stopped before browser
acceptance.

R7H.2 corrects only that operational contract and completes the deferred gates. It adds no product,
domain, migration, dependency or frontend-application behavior. Migration `0077` is byte-for-byte
unchanged with SHA-256
`d43dc38292b3d5908ed2a07b5c55b96d638d5b1e0affd140f415bc18552f329f`.

## 2. Operational head contract

`scripts/operational_schema_head.py` is the one explicit release-tooling authority for the expected
head `20261108_0077`. It independently parses the repository migration graph, rejects zero,
multiple or stale heads and requires exact single-line `alembic current` equality. It does not
derive its expected value from the graph it validates.

The following operational consumers now import or embed that exact value:

- `scripts/p7_6_postgres_smoke.py`;
- `scripts/p7_13_backup_restore_smoke.py`;
- `scripts/infra2b_cloud_restore_drill.py`;
- `compose.backup-test.yaml`; and
- the deploy/database contract tests.

The previous/current pair remains explicit: accepted predecessor `20261103_0076`, current
`20261108_0077`. Unit regressions prove stale repository head, multiple heads and mismatched
database current state fail closed. The local P7.6 smoke proves fresh upgrade, actual
`0076 -> 0077`, backup/restore, data/schema preservation and restart/reconnect. The local P7.13
smoke proves encrypted backup/restore, wrong-key rejection and corruption detection. The
Cloud.ru-specific drill was not executed because production/cloud access is forbidden; its source
contract is covered and the production fact remains `NOT TESTED`.

## 3. Deferred browser gate

The existing R7F Reviewer/Owner workspace remains the product surface; R7H.2 adds no new page. The
isolated real-browser fixture was strengthened to seed a distinct already-published image A before
staging R7 candidate B. Chromium, Firefox and WebKit exercise Reviewer recommendation, Owner
approval, rejection/tamper fail-closed behavior, keyboard access and responsive RU/EN Light/Dark
states.

Post-run verification proves for all three synthetic subjects that image A retained the exact
selection, suitability and publication rows, with zero revocations, while the R7 candidate never
became selected, suitable or public. The fixture and E2E changes are test-only; no frontend
application source, template, style or translation changed.

## 4. Evidence boundary

- baseline reproduction: exact four stale-head failures;
- strengthened head-contract tests: `8 passed`;
- affected operational/deploy unit tests: `26 passed`;
- focused R7H/R7H.1/R7H.2: `29 passed`;
- cumulative R7B–R7H.2: `436 passed`;
- authority/recovery/retention: `130 passed`;
- manual/public/Quick Publish/batch/campaign: `77 passed`, two inherited deprecation warnings;
- final full backend: `2330 passed, 2 skipped`, two inherited deprecation warnings;
- real browser: `7 passed`, `17` intentional per-project skips;
- Alembic fresh/current/head/no-drift and data-bearing `0076 -> 0077`: pass;
- Ruff/mypy changed scope: pass (`192` typed source files).

The full root Ruff sweep still reports two inherited formatting findings and one inherited S607 in
unrelated scripts. Changed files pass. Frontend application gates are inherited from accepted R7G.4
(`786/786`, RU/EN `3849/3849`, lint/Prettier and optimized web/native builds) because application
source is unchanged; the changed E2E file passes focused Prettier and the real browser gate.

P1–P8 `8/8` is retained from the exact R7H.1 rerun source `95886331...`; it is not represented as a
new pilot campaign. R7H.2 rechecks three mode-integrity paths on real PostgreSQL/Garage and closes
the operational and browser gates that previously stopped.

No live provider/model/research call occurred. No automatic approval, selection, suitability,
publication or revocation was added or executed. Production remains unchanged — `NOT TESTED / NOT
DEPLOYED`. R7I and R8 have not started.
