# R8A — independent RC1 requirements traceability

## Boundary

R8A audits frozen RC1 `081f41ea33e1694366652384b61279c0e219fff6` without changing product,
backend, frontend, schema, dependencies or release tooling. The materials branch was created
directly from RC1. No Phase B walkthrough, production/Cloud access, live provider, registry,
release, migration or deployment is authorized.

## Deliverables

- [obligation registry](../design/R8A-obligation-registry.md): 152 stable R0–R7 product/finding
  rows and a detailed PRD-19 decomposition;
- [authority/projection matrix](../design/R8A-authority-projection-matrix.md);
- [Phase B surface/journey inventory](../design/R8B-surface-handoff.md), explicitly not
  verification;
- [run report](../reports/2026-11-08-R8A-requirements-traceability.md);
- [evidence index](../evidence/R8A-evidence-index.md) and compact sanitized archive.

## Verification policy

Prior evidence is inherited only after checking the tested SHA, scenario/environment and later
responsible diffs. Exact RC1 tests are narrow seam checks, not a replay of every prior package or
the full release gate. Production facts and physical-device/AT claims remain excluded.

## Exit rule

R8A may be a local `PASS` only when every stable obligation is classified, counts reconcile,
historical corrections remain visible, critical authority/projection seams have adequate current
or applicable inherited evidence, and no contradiction requires changing frozen RC1.

Independent acceptance remains required before R8 Phase B can start.
