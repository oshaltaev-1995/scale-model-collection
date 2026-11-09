# R8B4 — final web candidate and local technical acceptance

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`

**Materials base:** `5667c047ab393f48766ae560deff298f7f87c66f`

**Branch:** `codex/renovation-r8b4`

**Scope:** evidence runners, isolated synthetic execution and documentation only. No application,
test, dependency, lockfile, schema, migration or release-tool source changed.

## Outcome

R8B4 keeps RC1 as the final web candidate but records local technical acceptance as `PARTIAL`.

- The systematic 390 px Guest/ordinary recheck passed at 11.12:1 in all requested Dark-theme
  sequences. The earlier 1.17:1 observation remains historical but was not stable or reproducible;
  no RC2 or CSS change is needed for this finding.
- The accepted R8B3.1 summary is corrected to 28/4/20 route rows and 11/1/6 action families in
  `ACTION / OPENED / INHERITED` order. Historical screenshot `01` used an ordinary authenticated
  participant, not Owner Admin.
- A populated synthetic PostgreSQL/Garage source at 0071 was backed up, restored into an empty
  target, migrated through the repository chain to 0077 and verified with application, worker,
  private-media, Catalogue, object-checksum and R7 controls. The separate 0076→0077 drill passed.
- Backend static checks, Angular 786/786, i18n 3849/3849, optimized web/native builds and the
  guarded restore drills passed. The project backend and standard Playwright aggregate gates did
  not finish green; their raw nonzero results are release blockers, not hidden or relabelled.
- Fresh audits found no frontend production advisory, 23 development/build advisories, one
  production-installed backend dependency CVE and one development-only backend audit-tool CVE.

## Candidate decision

RC1 remains immutable at `081f41ea...`. A new candidate is required before closed deployment to:

1. add the missing `compose.backup-test.yaml` mount to the backend container gate;
2. update stale Playwright selectors/fixtures to current RC1 surfaces and make the standard E2E
   gate green;
3. update `dnspython` to a fixed compatible release and dispose the remaining development/build
   advisories without `audit fix --force`;
4. repeat the affected complete backend/frontend/E2E/audit/build gates.

These are release-readiness corrections, not authorization to mutate frozen RC1 in R8B4.

## Boundaries

- The native output passed as a build only. Packaged native runtime, physical iPhone/Android and
  VoiceOver remain `NOT TESTED`.
- Local image IDs, CycloneDX inventories and audit reports are local composition evidence. No
  immutable registry digest, published provenance or registry image scan was produced.
- Production source revision, data, storage, credentials, backup, capacity, DNS and deployment are
  `NOT TESTED`; production is unchanged and `NOT DEPLOYED`.
- No PR, merge, tag, registry push or release workflow ran.

## Deliverables

- [run report](../reports/2026-11-09-R8B4-final-web-candidate-local-technical-acceptance.md)
- [technical gate reconciliation](../evidence/R8B4-technical-gate-reconciliation.md)
- [vulnerability disposition](../evidence/R8B4-vulnerability-disposition.md)
- [evidence index](../evidence/R8B4-evidence-index.md)

Independent acceptance remains pending.
