# R7H.3 — strict schema, restore and publication continuity

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h3`

**Exact base:** `8f3f8491aa2f31b6cbc4734ddb078e2484524473`

**RED:** `b8b44b5f64dba0efcf5902770d05825aff279a5b`

**Operational/restore implementation:** `bf83d6b89f5fa187835b903e50a5f101495839e8`

**A-before-B harness/tested source:** `659ccc7b9ea7a52b72f629493999616f48c0578d`

**Schema:** unchanged sole/current `20261108_0077`

**Status:** `R7H.3 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Bounded correction

R7H.2 remains a historical local `PASS`, while independent review records `NEEDS FIX`. R7H.3
does not reopen its corrected stale-head paths or the retained P1–P8 pilot. It closes three bounded
evidence and operational gaps:

1. complete and strict database/repository Alembic revision checks;
2. an actually executed isolated INFRA-2B restore contract; and
3. chronological proof that an existing published image A predates and survives preparation and
   review of R7 candidate B on the same Catalogue item.

There is no product frontend, domain-service, schema, migration, dependency or lockfile change.
The Cloud.ru entry point keeps its production restrictions and was not invoked.

## 2. Strict revision contract

`scripts/operational_schema_head.py` keeps the independent expected value
`20261108_0077`. Repository inspection now requires exactly one literal `revision` and
`down_revision` per migration, rejects unsupported declarations, duplicate revisions, missing
parents and cycles, then proves one exact graph head. Database inspection validates the complete
revision row/output set: exactly one arbitrary valid Alembic identifier is accepted only when it
equals `0077`. Unknown additional lines cannot disappear during parsing.

The committed RED tests prove the former false passes for an extra `branch_head` database row and
for a graph whose only file is `0077` pointing to an absent `0076`. The same tests are green after
the correction, and the real repository plus an isolated migrated PostgreSQL database are also
checked.

## 3. Isolated INFRA-2B contract

`scripts/infra2b_restore_contract.py` is the shared narrow pre-migration binding between the
declared source revision, immutable backup metadata and the complete restored `alembic_version`
row set. The existing cloud entry point calls it without weakening its production guards.
`scripts/infra2b_local_restore_drill.py` executes the same material contract using disposable
PostgreSQL, Garage and restic services only.

The current-head path creates and backs up a synthetic `0077` database, restores it into a distinct
empty database and checks declared/metadata/actual revision equality before any migration. A
deliberate `0076` declaration is rejected while the target remains empty. On the successful restored
copy the drill proves the `0077` packet-evidence functions, enabled seal trigger and validated
constraints. A forbidden mutation of a sealed synthetic text-only packet is rejected by the
expected immutable-packet protection inside a rolled-back transaction, and the row remains
unchanged. A separate legitimate `0076` backup is restored and upgraded to `0077`, preserving its
sentinel row.

This is not P7.13 renamed and not a mocked success. P7.6 and P7.13 are separately repeated because
their common head helper changed. Cloud/production restore remains `NOT TESTED`.

## 4. Published A before candidate B

The existing real-review fixture now creates one synthetic item per scenario, processes and
explicitly publishes media A through the ordinary selection, suitability and item-publication
services, and records its exact identities. Only after that checkpoint does it create current B
inputs, register B through the actual R7C service and process B with `Worker.run_once()`.

The durable ledger records:

- `a_published_before_b_inputs`;
- `b_inputs_before_registration`;
- `b_registered_before_worker`;
- `b_processed_before_review`; and
- post-review verification.

At every boundary, A retains its exact media, selection, suitability, publication and public
derivative identities and the revocation set remains empty. B gains no selection, suitability,
publication or revocation. Reviewer recommendation and Owner approve/reject are separate explicit
review actions; the tampered candidate fails closed.

The browser role-matrix test reads the complete real public CatalogueItem DTO as Guest and Ordinary,
asserts the exact public field allowlist and equality after normalizing only signed URL/expiry
values, and proves B's job, registration and media identifiers are absent. Protected queue access
remains Guest `401` / Ordinary `403`, and a Reviewer Owner-mutation remains `403`.

## 5. Evidence interpretation corrections

- Playwright result `7 passed / 17 expected project skips` means three read-only cross-browser
  checks (Chromium, Firefox and WebKit) plus four stateful Chromium checks. It is not seven tests
  run independently in every browser.
- The data-bearing migration evidence is specifically
  `test_r7h1_upgrade_preserves_existing_visual_packet_and_defaults`; the adjacent downgrade test
  proves nonvisual downgrade rejection and must not be substituted for the data-preservation claim.
- The R7H.2 `130` authority/recovery/retention selection is exactly the six files collecting
  `13 + 26 + 34 + 47 + 3 + 7` cases. The historical ledger describes its `140` as that recovery
  scope plus protected review roles; current collection reconstructs the ten-case difference from
  one role matrix, one fresh revoked-Reviewer case, three Reviewer status/deletion cases, three
  Owner status/deletion cases and two Owner-handler cases. The raw historical command is absent,
  so this is a selector reconciliation, not a claim of test loss; the full backend suite remains
  the shared complete gate.
- P7 contains a persisted synthetic rights-disposition row, but that row is deliberately
  incomplete and is not proof of lawful permission. Its primary verified result is fail-closed
  before external-result, storage, candidate or publication effects.

## 6. Boundaries and stop

No external provider/model/research call, production access, production migration, factory change,
automatic approval/selection/suitability/publication/revocation, R7I or R8 is authorized or
performed. R7H.3 can become only a local candidate for independent cumulative R7H acceptance.
Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
