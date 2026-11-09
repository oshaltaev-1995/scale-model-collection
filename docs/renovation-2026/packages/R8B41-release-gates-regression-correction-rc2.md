# R8B4.1 — release gates, regression correction and RC2

**Application base (RC1):** `081f41ea33e1694366652384b61279c0e219fff6`

**Materials base:** `ea8b64ed04a5d4f2a76c77659fee3a109379bc3e`

**Application branch:** `codex/renovation-rc2`

**Materials branch:** `codex/renovation-r8b4-1`

**Tested RC2 application:** `71cabb9fb4e8e1f5c43ac2112637df31324474ce`

## Bounded outcome

R8B4.1 creates RC2 only to close the release-gate failures accepted for correction after R8B4:

- supply `compose.backup-test.yaml` read-only to the hermetic backend test container;
- update the fixed compatible `dnspython`, `msgpack`, Angular build/CLI, Vite/MCP and undici lines;
- reconcile the 52 historical browser cases with the already accepted current UI contracts;
- correct one reproduced product defect: the Dark empty-Home “Add an item” CTA contrast;
- make affected browser personas and Axe scans deterministic without disabling checks or adding skips.

There is no schema/migration, domain authority, publication, privacy or deployment change. RC1 and
the R8B4 evidence archive remain immutable historical inputs. The historical R8B4 evidence
snapshot is `f5133eb73a8222eea50fbf5e9a1cf0015086d3c9`; its ZIP SHA-256 is
`0714e002de56954803a04a0155790900879ad7bf652037dc3ceadd6882d2d0e0`.

## Product correction

Only `frontend/src/app/daily/home-page.scss` changes product presentation. The empty-state primary
link now uses the same semantic primary control tokens already used by other primary actions. A
live ordinary-user run measured 1.8365:1 on RC1 and 4.8528:1 on RC2 after all finite animations;
the associated serious Axe contrast finding is gone. Collections already measured 4.8528:1 and
did not require a product change.

Quick Add and session expiry were live control checks rather than inferred mock results:

- controlled first POST 503; draft preserved; second POST reached real FastAPI and returned 201;
- exactly one matching physical item existed and its exact card opened;
- the session remained valid after retry;
- after real `logout-all`, a new item read returned 401, the UI reached `/login`, and private shell
  and item content were absent.

## Test and dependency contract

The application package preserves all existing behavioral assertions. URL assertions permit only
the accepted canonical scope/return parameters while continuing to require exact item IDs and
states. Guarded real-stack suites remain guarded; the supported project E2E command still executes
the R1B guest Catalogue fixture and accounts for every remaining skip.

Backend production and full Python audits are clean after `dnspython==2.9.0` and dev-only
`msgpack==1.2.3`. Frontend production audit remains zero. The full frontend development/build tree
retains 16 moderate findings in ESLint/type-analysis URI/glob tooling. The audit-proposed fixes are
cross-major/downgrade paths and are not applied automatically; they remain an explicit tooling
upgrade decision, not a browser-runtime advisory.

## Boundaries

- Production, Cloud, registry, PR, merge, tag, release and deployment are not touched.
- Physical iPhone/Android, packaged native runtime and VoiceOver remain `NOT TESTED`.
- Local image/SBOM output is not an immutable published digest or registry attestation.
- RC2 is only a candidate for independent acceptance. It does not authorize closed deployment.

See the [run report](../reports/2026-11-09-R8B41-release-gates-regression-correction-rc2.md),
[52-case reconciliation](../evidence/R8B41-e2e-failure-reconciliation.md),
[skip registry](../evidence/R8B41-standard-e2e-skip-registry.md) and
[evidence index](../evidence/R8B41-evidence-index.md).
