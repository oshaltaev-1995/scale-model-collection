# R8B4.1 command inventory

All commands ran from the RC2 application tree unless a materials path is explicit. Exit code was
zero for every GREEN command below.

| Scope             | Exact command or supported entry point                                                                                          | Result                                                        |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| backend           | `make backend-check`                                                                                                            | Ruff format/check, mypy, 2358 passed, 4 opt-in skips          |
| mail opt-in       | `make mail-test`                                                                                                                | 2 passed, 28 deselected                                       |
| Docker CLI opt-in | `uv run pytest tests/unit/test_infra1_production_foundation.py -q`                                                              | 5 passed                                                      |
| browser           | `make e2e`                                                                                                                      | 186 passed, 61 explicit skips; R1B fixture seeded and removed |
| Angular           | `npm test` in `frontend/`                                                                                                       | 103 files, 786 passed                                         |
| frontend checks   | `npm run format:check`, `npm run lint`, `npm run i18n:check`                                                                    | PASS; 3849 EN / 3849 RU                                       |
| optimized builds  | `npm run build`, `npm run build:native`                                                                                         | PASS with unchanged warning policy                            |
| Alembic           | `uv run alembic current`, `heads`, `check` in the isolated compose backend                                                      | sole/current 0077; no drift                                   |
| Python audit      | frozen full environment plus exported production requirements through `pip-audit --format=json`                                 | 0 full / 0 production                                         |
| npm audit         | `npm audit --json`, `npm audit --omit=dev --json`                                                                               | 16 moderate dev / 0 production                                |
| live priority     | `node docs/renovation-2026/evidence/runners/R8B41-priority-live.mjs` with the isolated R5D fixture and exact RC2 SHA            | PASS                                                          |
| populated restore | `uv run python docs/renovation-2026/evidence/runners/R8B4-0071-0077-restore.py` with `R8B4_EXPECTED_APPLICATION_SHA` set to RC2 | PASS, exact cleanup                                           |

The live-priority command uses an isolated synthetic password supplied through the process
environment. The password is not present in the result JSON, screenshots or distributable logs.
The restore command uses only package-owned local PostgreSQL/Garage/restic resources and removes
its generated project, volumes and network.

The final cleanup ran exact R5D fixture cleanup, stopped the package-owned frontend process, then
used `docker compose down --volumes --remove-orphans` only for `smc-r8b41` and the default isolated
automation project. The cleanup log proves zero matching residual containers, volumes, networks or
listeners on package ports.
