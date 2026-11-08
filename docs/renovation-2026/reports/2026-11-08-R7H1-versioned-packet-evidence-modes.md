# R7H.1 versioned packet evidence modes — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Verdict:** **R7H.1 LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING**

**Branch:** `codex/renovation-r7h1-r7h-rerun`

**Base:** `0b46fd19cef9e820e1d8f70d564c17960fec5fe4`

**RED:** `dcd4656a78f82c122c17b8b9d309b72a2d44426c`

**Implementation/tested source:** `8848b10b94c35e941add3fec18c45551a81d2607`

**Alembic:** sole/current `20261108_0077`; no drift

## 1. Preflight and retained history

The start branch/local/upstream/remote were equal at exact historical R7H final `0b46fd1...`, with
accepted R7G.4 `b394073...` and accepted pre-R7H application `0285141...` in ancestry. Historical
ZIP `R7H-20261108-01-evidence.zip` remains byte-identical at
`d1872a865184e4f1f781e81590a21a74711df4a4934a04f824b00cfa1aed6826` and its historical
`32/32` payload verification is not rewritten. That run remains `R7H NEEDS FIX`.

No frontend, dependency, lockfile or migration `0072`–`0076` source changed. Work used isolated
PostgreSQL/Garage namespace `smc-r7h1`; no production/shared database or bucket was used.

## 2. RED and implemented correction

Committed RED `dcd4656...` ran against schema `0076` and produced exactly three expected failures:

1. service seal rejected the valid zero-reference text-only packet as
   `packet_reference_ordinals_invalid`;
2. PostgreSQL lacked `r7_packet_evidence_fingerprint(uuid)`; and
3. PostgreSQL lacked the new persisted mode/evidence columns.

The correction adds explicit versioned licensed-visual, Owner-guided and text-only modes, bounded
dossier/attestation records, canonical Python/PostgreSQL fingerprints, current item/subject checks,
interactive-only Owner-guided handoff and mode-aware downstream lineage. Licensed visual mode still
uses the exact old reference/rights fingerprint and nonempty membership contract.

An initial cumulative run exposed one stale historical test fixture that used an invented item
fingerprint. The production current-facts guard was correct. The fixture now derives the actual
CatalogueItem fingerprint; its file is `4/4`, and the repeated cumulative suite is green.

## 3. Executed gates

| Gate | Result |
| --- | --- |
| committed exact-base RED | expected `3 failed`; exit `1` |
| focused evidence/migration/handoff/P2 | `29 passed / 1 explicit S3 opt-in skip` |
| migration data-bearing and downgrade refusal | `2 passed`; sealed and assembling visual truth preserved |
| R7 foundation regression | `4 passed` |
| R7G–R7G.4 recovery/retention | `129 passed / 1 explicit S3 opt-in skip` |
| cumulative R7B–R7H.1 | `424 passed / 4 explicit S3 opt-in skips` |
| manual/public/Quick Publish/campaign | `86 passed / 2 inherited Starlette warnings` |
| Ruff format/check | pass |
| mypy | pass, `192` source files |
| Alembic current/head/check | sole/current `20261108_0077`; no drift |
| final Phase-A database inventory | zero R7 jobs/packets/CatalogueMedia/background jobs |

The single final full backend suite is intentionally deferred to Phase B under the Owner's
combined-run contract; running another full suite here would duplicate the expensive gate. R7G.4
frontend evidence is inherited because the frontend diff is empty.

## 4. Effects and limitations

- production/live provider/search/research calls: `0`;
- real records or storage objects: `0`;
- approval/selection/suitability/publication/revocation effects: `0`;
- new public endpoint or DTO: none;
- qualified legal review: not exercised;
- real AWS/MinIO/native device/production: `NOT TESTED`.

The separate correction evidence archive and its checksum are recorded in
[`R7H1-evidence-index.md`](../evidence/R7H1-evidence-index.md). Phase B may proceed only from the
frozen documentation checkpoint and may add pilot harness/evidence/docs only. A foundation defect
found there must stop the pilot rather than be patched in the same phase.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
