# PROD-UAT-CORRECTIVE-20261110 evidence index

## Identity

- deployed/base SHA: `4657494ebbe8d03207773a08d5a0045e2716a175`;
- RED SHA: `b13d1b5050a0b385a9ad0da69368b84dc1447016`;
- tested/deployed application and release SHA:
  `c48df0187584c30232726346e06b7e593c0af189`;
- branch: `codex/prod-uat-corrective-20261110`;
- evidence documentation snapshot SHA: `71bd7338ed9fccda9dc3d58d1286917069753bba`;
- schema: unchanged, sole/current `20261108_0077`.

Candidate/main GitHub CI, both image release workflows, verified backup/restore, controlled cutover,
Opera GX regression, 1,227-second observation and protected deployment record are complete.

## Primary evidence locations

- local raw logs: `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/logs/`;
- original browser images:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/browser/r3c/`;
- R7 pilot graph, inputs and retained images:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/pilot/`;
- image release manifests, SBOM, provenance and Trivy:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/release/`;
- sanitized production and prior restore/cutover/observation/deployment evidence:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/production/`;
- sanitized real Opera captures:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110/screenshots/production-opera-sanitized/`;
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
- final archive:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110-FINAL-evidence.zip`;
  external SHA-256
  `32848ec59b3c65ffc8e293c82911c48791bc774d7f31892a3091eff2055c6d20`;
  all `148/148` payload hashes passed after a separate extraction.
- `production/server-evidence/deployment.json` is the protected allowlisted deployment record;
  SHA-256 `832e3fdcd4de88daceaf624a38c2b0cae0f2d52bb2a746f754998c5e616651b4`.
- `production/server-evidence/observation-summary.json` summarizes 16 samples / 1,227 seconds and
  records `pass_with_host_warning` solely for `swap_in_use`.
- production environment files, credentials, signed grants and raw signed-in screenshots are
  excluded. Only sanitized crops are distributed.

## Environment limits

The isolated browser regression used Playwright Chromium with real PostgreSQL, Garage, FastAPI,
worker and Angular. The later deployed regression separately used real Opera GX `139.0.6053.42`.
Physical-device, packaged-native-runtime and VoiceOver acceptance remain `NOT TESTED`.

The archive contains the exact evidence-documentation snapshot above. The later final documentation
commit records the already-built archive checksum and therefore is intentionally outside that
non-circular payload.
