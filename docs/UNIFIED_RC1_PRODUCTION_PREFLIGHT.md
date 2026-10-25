# OMA VERSTAS RC-1 production read-only preflight

Status: **READY FOR SELECTEL RELEASE GATE**

Application RC: `56eefb067b3a7389a3706c1691767e614d97b6f0`

QA evidence commit: `3989d643041502b7700c45ff9468ab623b03b5d0`

Production snapshot time: 2026-10-25 08:12 EET

## 1. Scope and method

This was a single bounded read-only comparison of the current production database and runtime with
the versioned RC-1 manifests. No backup, migration, reconciliation command, write query, object
storage mutation, restart, deployment, feature-flag change, push or merge was performed.

Database evidence was collected in short `REPEATABLE READ READ ONLY` transactions with a 15–20
second statement timeout and a two-second lock timeout. Queries returned aggregate counts,
relationship checks and deterministic fingerprints only. No user profile, email, model text,
financial detail or other personal data was exported. Runtime inspection was limited to container
image labels/status, host load and disk availability.

Two initial connection attempts stopped before a production transaction was opened: the first used
the container default peer identity and the second selected the maintenance `postgres` database,
which does not contain the application schema. The subsequent application-database sessions were
read-only and completed successfully.

## 2. Production release and schema

| Check | Production result |
|---|---|
| Public application release | `5c1032d02f3a2b1a3628fe1ff436c4a40a568940` |
| Schema | `20261022_0060` |
| Backend/worker image | `sha256:7461c36ba4e21a4a26a09a12d405ad47120d705f727881d1bf269dae2f6e1e4a` |
| Edge image | `sha256:7de1048c1f68066f7e24f00bb6bd9dad93bfd990c42e3d8db09edb2f987a7d63` |
| Containers | backend, edge, PostgreSQL and worker healthy |
| Host | load `0.25 / 0.32 / 0.35`; root filesystem 73% used, 21 GB available |

The backend/worker OCI revision label remains
`94d9a84c30a17fd7b1ab2fa8125e2cec1e919ba0`, while the edge label is the public release SHA. This is
the already documented deployment composition: release `5c1032d` intentionally reused the
unchanged backend image. It is not an unexpected production divergence.

## 3. Catalogue baseline

| Invariant | Expected before RC | Observed | Result |
|---|---:|---:|---|
| `CatalogueItem` | 1,042 | 1,042 | PASS |
| DeAgostini items | 485 | 485 | PASS |
| DeAgostini series | 4 | 4 | PASS |
| Active managed logos | 9 | 9 | PASS |
| Active Saratov publication | 1 | 1 | PASS |
| Saratov publication items | 52 | 52 | PASS |

Global Catalogue relationship checks found zero missing manufacturers, zero missing series, zero
item/series manufacturer mismatches and zero duplicate `(series_id, issue_number)` groups. The
pre-release Catalogue identity fingerprint is
`e5e08460337e4b4d71667aead9731f8a` (MD5 comparison token over sorted technical identity tuples,
not a security hash).

## 4. Active logo baseline

The nine active production tuples `(target_kind, target_key, content_sha256)` match the first nine
approved entries of `catalogue-navigation-logos-v3.json` exactly:

- expected / observed / exact matches: `9 / 9 / 9`;
- missing / unexpected active tuples: `0 / 0`;
- incomplete active storage/checksum/dimension metadata: `0`;
- tuple fingerprint: `252b5226fafc5ff56b56739742dddde5`.

The six RC-only DeAgostini series logos are correctly treated as expected-after-release assets, not
as part of the production-before baseline. Their absence was not classified as a production defect.

## 5. Saratov publication and media evidence

Production has one active publication with the exact expected contract:

- scope: `presentation_group / saratov-historical-lineage-v1`;
- policy: `complete-reviewed-series-v1`;
- declared and actual item count: 52;
- readiness fingerprint:
  `8a44516489fd009f3ba029d3eef9a0bf10b4ff98cad0dbcd4b2fb6669a0ff61c`.

All 52 versioned manifest tuples matched production by ordinal, stable Catalogue UUID and selected
content checksum. There were no missing or additional tuples. Every publication member has an
existing Catalogue item, media row, active selection and active `suitable` decision; all media,
selection and decision checksums/fingerprints agree with the immutable publication record. All 52
media rows remain approved and neither hidden nor withdrawn.

Current aggregate preservation evidence is also consistent with the documented production
baseline: 1,304 Catalogue media rows, 831 approved rows, 1,042 active selections and 64 active
suitable decisions. The exact 52-row publication tuple fingerprint is
`f85e4c6b8c69a3cb075311e36a7db10b`.

Therefore the previously missing proof for the 52 published Saratov images is closed. RC-1 does not
weaken or replace `complete-reviewed-series-v1`.

## 6. Owner collection invariants

Collection `6969a92a-b84e-4163-837f-5f9b2c514114` was inspected only through aggregate relationship
queries.

| Invariant | Expected | Observed | Result |
|---|---:|---:|---|
| Physical instances | 158 | 158 | PASS |
| Catalogue links | 110 | 110 | PASS |
| Unlinked instances | 48 | 48 | PASS |
| Distinct linked Catalogue UUIDs | 36 | 36 | PASS |
| Orphan Catalogue references | 0 | 0 | PASS |

The 110 links contain 24 repeated Catalogue-link groups, with maximum multiplicity eight and 74
additional physical instances beyond the 36 unique identities. This is exactly consistent with the
domain rule that repeated physical models remain distinct instances; it is not duplicate-link
corruption. The sorted `(CollectionItem UUID, Catalogue UUID-or-NULL)` relationship fingerprint is
`7749117c6b87904b377ab4c23c9fcbce`.

None of the collection's linked items belongs to the 157 UUIDs scheduled for series reassignment.
The complete relationship fingerprint must nevertheless be repeated before and after the future
apply; this preflight does not waive that release safeguard.

## 7. Six-series manifest compatibility

The production baseline was compared directly with the deterministic
`deagostini-six-series-v1.json` plan without running its reconciliation CLI.

| Manifest condition | Result |
|---|---|
| Existing reassignment UUIDs present | 157 / 157 |
| Correct DeAgostini manufacturer | 157 / 157 |
| Exact expected previous series + issue | 157 / 157 |
| Expected vs actual stable-identity fingerprint | `bed90e78a08fac92f349b054a5631b4b` / same |
| Deterministic new UUID conflicts | 0 / 156 |
| Pre-existing target-series UUID conflicts | 0 / 6 |
| Current source-series population | 310 |
| Expected post-apply source-series population | 153 |

The 157 stable identities are therefore in precisely the state accepted by the reconciliation
service: each item exists under its pinned previous series and issue number, and none is already
partially moved. The 156 deterministic create UUIDs and six target-series UUIDs are unused in
production, so the planned additions do not collide with existing identities.

For transparency, 156 of the 157 existing rows have presentation text that is not byte-for-byte
equal to the research manifest's `name_ru` (punctuation, transliteration and historical qualifiers
are typical differences). This is not a baseline mismatch: for `reassign` records the reviewed
implementation intentionally validates and changes only the stable UUID, manufacturer, previous
series and previous issue; it preserves the existing item name and provenance. The preflight did
not reinterpret these textual variants or modify them.

## 8. Expected state after the future release

The production baseline is compatible with the already accepted isolated transition to:

- 1,198 total Catalogue items;
- 641 DeAgostini items in ten DeAgostini series;
- 156 deterministic creates and 157 stable-UUID series reassignments;
- 15 active managed logos;
- schema `20261023_0061`;
- the same 52 exact Saratov publication members and checksums;
- the same owner-collection relationship fingerprint.

This read-only result does not prove the future production migration/apply. The Selectel gate must
still exercise `0060 -> 0061`, and deployment must stop before apply if the repeated baseline
transaction differs from this report.

## 9. 320 px regression assessment

The independent browser evidence was reviewed without changing RC code:

- RU `/register` at 320 CSS px: `clientWidth=320`, `scrollWidth=348`;
- the same route at 390 px: `clientWidth=scrollWidth=390`;
- the public controls remain present and reachable at 320 px; no action or navigation path is lost;
- required 390/900/1440 acceptance surfaces are bounded.

320 px remains a compatibility target in the broader browser regression set, so the defect should
not be dismissed. It is correctly classified as **P2 / non-blocking UX follow-up**, not a release
blocker: it is a bounded 28 px layout overflow on one RU anonymous header, does not reproduce at the
required 390 px mobile width and does not prevent registration or navigation. A later targeted fix
should compact/wrap that header and add the exact 320 px regression without redesigning navigation.

## 10. Discrepancies and remaining release risks

No production baseline mismatch was found.

Remaining safeguards for the next stage:

1. Run the full Selectel release gate against the exact final candidate; this preflight is not a
   substitute for migration, test, build or vulnerability gates.
2. Before deployment, create and verify the required fresh backup and rollback references.
3. Immediately before apply, repeat the 1,042/9/52 and 158/110/48/36 checks plus all fingerprints;
   stop on any change.
4. After apply but before application promotion, require 1,198/641/10/15, exact 52 Saratov tuples,
   unchanged owner relationship fingerprint, zero FK errors and zero unexpected public media.
5. Keep the 320 px RU header issue in the concrete UX follow-up list.

The VPS currently reports all four application containers healthy and sufficient immediate disk
headroom. No host maintenance or reboot was performed; pending operating-system maintenance is
outside this preflight and should not be combined casually with the application release.

## 11. Verdict

**READY FOR SELECTEL RELEASE GATE**

The exact production baseline, all 157 stable reassignment identities, all 156 create-conflict
checks, the nine current logos, the complete 52-item Saratov publication and the owner collection
relationships are compatible with RC-1. This verdict authorizes only the next protected release
gate; it does not authorize or claim a migration, backup, deployment or production smoke.
