# R8B4 final web candidate and local technical acceptance — run report

**Date:** 2026-11-09, Europe/Helsinki

**Local verdict:** `PARTIAL`; independent acceptance pending

**Frozen/final web application:** `081f41ea33e1694366652384b61279c0e219fff6` (RC1)

**Materials base:** `5667c047ab393f48766ae560deff298f7f87c66f`

**Evidence snapshot:** `f5133eb73a8222eea50fbf5e9a1cf0015086d3c9`

**Final documentation:** reported in the external handoff because this report is part of that commit

**Evidence archive:** `R8B4-20261109-01-evidence.zip`, SHA-256
`0714e002de56954803a04a0155790900879ad7bf652037dc3ceadd6882d2d0e0`; **62/62** payload hashes
passed after extraction to a separate directory.

## 1. Candidate and contrast decision

RC1 is retained unchanged; no RC2 was created. On the live 390×844 application, both Guest and an
ordinary authenticated participant ran all three required sequences: saved Dark/reload/open,
Light-open/switch-Dark and close/reopen in existing Dark. Immediate, post-transition and +350 ms
samples were identical: foreground `rgb(243,239,229)`, background `rgb(30,55,48)`, contrast
**11.1222:1**, 44×55.19 CSS px, accessible name `Close navigation`.

The earlier R8B3.1 Guest 1.17:1 sample remains historical but did not reproduce as a stable or
transient state in this systematic run. The two settled originals were inspected; the control is
visually distinct. `R8B3-UX-004` therefore does not require a candidate change under the Owner's
decision rule.

R8B3.1's corrected denominators are **52 = 28/4/20** routes and **18 = 11/1/6** action families in
`ACTION / OPENED / INHERITED` order. Screenshot `01` actually used an ordinary authenticated
participant; its historical `owner` filename does not prove Owner role.

## 2. Restore and schema acceptance

An isolated package-owned PostgreSQL/Garage/restic stack started from a populated synthetic
`20261031_0071` source, backed it up, restored it into an empty target at 0071 and migrated that
target to sole/current `20261108_0077`. Counts for users, Collections/items/media/derivatives and
Catalogue items/media/derivatives matched before backup, after restore and after migration.

All eight referenced objects matched exact key, byte count and SHA-256. A deliberate missing object
and a deliberate extra object were detected; exact repair restored equality. FastAPI and worker
started. Authorized private Collection/private media and public Catalogue checks passed; the
approved synthetic candidate stayed unpublished; no publication event or R7 job was invented; the
R7 seal trigger was present. The existing guarded drill separately passed current 0077 and
historical 0076→0077. P7.13 and local P7.14 safety simulations passed.

This is a local forward migration and restore proof. Production rollback, deployed source revision
and forward-fix are not inferred.

## 3. Technical gates

| Gate                                                            | Result                                      |
| --------------------------------------------------------------- | ------------------------------------------- |
| backend Ruff/mypy                                               | PASS                                        |
| backend tests                                                   | **2357 passed, 4 skipped, 1 failed**        |
| exact failed backend test with omitted read-only mount supplied | 1 passed                                    |
| Alembic sole/current/drift                                      | PASS, `20261108_0077`                       |
| Angular                                                         | **786/786**, 103 files                      |
| format/lint/i18n                                                | PASS; RU/EN **3849/3849**                   |
| web/native optimized builds                                     | PASS; 693.18 kB initial, inherited warnings |
| standard Playwright                                             | **134 passed, 61 skipped, 52 failed**       |
| restore/P7.13/P7.14                                             | PASS in isolated local environments         |

The backend aggregate failure is a frozen test-container contract: `BACKEND_TEST_REPO_MOUNTS`
does not mount `compose.backup-test.yaml`, while the P7.6 test loads the mounted P7.13 script at
`/scripts` and expects that file at `/`. The exact test passes with the omitted file mounted
read-only. This is not silently counted as a green aggregate.

The 52 E2E failures are inventoried. They are dominated by historical selector/mock assumptions
that no longer match the accepted current shell/workspaces. Accepted R8B1.1/R8B2.1/R8B3.1/R8B4
real journeys cover many corresponding current operations, but do not replace the required green
standard gate. Both harnesses require a new candidate and complete rerun.

## 4. Dependency and composition disposition

Fresh npm audit reproduced 23 full-tree findings (1 low, 18 moderate, 4 high), all on
development/build/test paths; production-only npm audit returned **0**. High paths are Angular CLI
to MCP, Angular build to Vite, and jsdom/vitest to undici. Narrow fixed lines exist.

Backend audit found production-installed `dnspython` 2.8.0 / CVE-2026-114605 (fix 2.9.0) and
development-only `msgpack` 1.2.1 / CVE-2026-114613 (fix 1.2.3). Exploit reachability through the
current email syntax path was not demonstrated, but no accepted mitigation was proved; the
production dependency must be upgraded and retested before closed deployment.

Local CycloneDX inventories contain 526 full and 10 production frontend components; the backend
production export has 54 requirements. Local image IDs were recorded. No published immutable
digest, registry scan or provenance attestation was produced.

## 5. Cleanup and boundaries

Synthetic fixture cleanup returned zero package users/conversations/follows/Catalogue rows and
storage objects. Restore projects removed their exact containers, volumes and networks. Final
package project/volume/network inventory was empty and package ports were free.

The application repository remained clean, equal to upstream/remote at RC1. Only materials
runners/documentation changed. No production, Cloud, provider, registry, PR, merge, tag, release or
deployment action occurred. Physical iPhone/Android, packaged native runtime and VoiceOver remain
`NOT TESTED`.

## 6. Owner decision still required

Before a closed deployment decision, authorize a narrow new candidate that repairs the backend
mount contract, modernizes the 52 stale E2E cases and updates the affected dependency locks. That
candidate must pass the full backend/E2E plus affected frontend/audit/build gates, receive
independent acceptance, and only then proceed through separately authorized `origin/main`,
immutable registry scan/publication and protected-environment backup/deploy/smoke/rollback.

Production is unchanged: `NOT TESTED / NOT DEPLOYED`.
