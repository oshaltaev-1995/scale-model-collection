# PROD-UAT-CORRECTIVE-20261110 evidence index

## Identity

- deployed/base SHA: `4657494ebbe8d03207773a08d5a0045e2716a175`;
- RED SHA: `b13d1b5050a0b385a9ad0da69368b84dc1447016`;
- tested local application/browser SHA before documentation:
  `7e22d817135e33865da4195c53c5e28479d95745`;
- branch: `codex/prod-uat-corrective-20261110`;
- schema: unchanged, sole/current `20261108_0077`.

The final candidate, GitHub runs, release digests and production deployment record are later gates;
they are not predeclared here.

## Primary evidence locations

- local raw logs: `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/logs/`;
- original browser images:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/browser/r3c/`;
- R7 pilot graph, inputs and retained images:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/pilot/`;
- package: `docs/renovation-2026/packages/PROD-UAT-CORRECTIVE-20261110.md`;
- report: `docs/renovation-2026/reports/2026-11-10-PROD-UAT-CORRECTIVE.md`;
- operator runbook: `docs/renovation-2026/design/R7-operator-assisted-image-order.md`.

## Evidence interpretation

- `make-e2e.log` is the retained first full E2E failure caused by an ambiguous Account heading
  selector after the new privacy card; `make-e2e-rerun.log` is the final green full run.
- `r3c-corrective-real-browser-exact-final.log` is the final two-journey real browser execution;
  `r3c-first-item-banner-final.log` is the final settled first-item evidence capture.
- `durable-graph.json` is an allowlisted synthetic isolated graph. It contains no production data,
  session token, receipt token, credential, storage key or private user media.
- `r7-pilot-master.png` is the retained first external attempt; `r7-pilot-final.png` is the one
  authorized correction. Neither image is a production asset.
- the evidence archive has its own content-hash manifest and is verified after extraction; its path
  and external SHA-256 are recorded after assembly.

## Environment limits

The browser regression used Playwright Chromium with real isolated PostgreSQL, Garage, FastAPI,
worker and Angular. It is not an Opera GX or physical-device result. GitHub and production evidence
must identify their own exact environments and cannot inherit a local PASS silently.
