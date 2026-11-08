# R7I cumulative acceptance matrix

**Assessment date:** 2026-11-08

**Frozen R7 checkpoint:** `f6427647fd2ba5d1819e0942fedbdba1319895c6`

**R7H.5 tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Pilot tested source:** `95886331ab1d408ef11c1193f1c3821b120cd0c7`

**Sole schema head:** `20261108_0077`

**Local verdict:** `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`

**Independent disposition used by RC-PREP:** cumulative R7 accepted at frozen code
`f6427647fd2ba5d1819e0942fedbdba1319895c6`; R7I accepted at closing documentation
`aaff1ec9009895071d2b46d8847833de68233568`. The local verdict above remains the historical R7I
result rather than being rewritten retrospectively.

This is the self-contained acceptance map required by sections 12, 14 and 15 of the
[controlled media recovery contract](R7-controlled-media-recovery-contract.md). It assesses the
existing implementation; it adds no behavior and does not assemble a release candidate.

## 1. Disposition vocabulary and applicability method

- **CURRENT:** directly checked at frozen checkpoint `f642764...`.
- **INHERITED — APPLICABLE:** an earlier executed gate is used only after checking the responsible
  product/schema/dependency/harness paths between its tested SHA and `f642764...`.
- **NEXT EXTERNAL GATE:** deliberately requires independent review and cannot be self-awarded by
  R7I.
- **NOT CONFIRMED:** evidence is absent or does not prove the claim.

Applicability checks established:

- `9588633... -> f642764...`: no diff in `backend/src`, `frontend/src`, R7 migrations or dependency
  files. Later non-documentation changes are operational restore tooling/tests and the R7H.3
  browser harness.
- R7G.4 is not used as the final recovery/schema boundary: R7H.1 subsequently changed packet
  evidence modes, recovery fingerprints/eligibility and added migration `20261108_0077`. The fresh
  R7H compatibility run and the R7H.3 full backend run exercise that later boundary; no responsible
  R7 domain/schema change follows the pilot source before `f642764...`.
- `659ccc7... -> f642764...`: no product, schema or dependency diff.
- `5effca2... -> f642764...`: no frontend source/config/dependency diff. Therefore the accepted
  R7G.3/R7G.4 frontend evidence remains applicable.
- `eaee99d... -> f642764...`: documentation only.
- migrations `0072`–`0077` are byte-identical to the reviewed artifacts; `alembic heads` at the
  frozen checkpoint reports only `20261108_0077`.

An ancestor relationship alone was not used as proof. Raw path diffs and migration hashes are in
the R7I evidence package.

## 2. Section 12 mandatory scope

| §12 | Requirement                                                                                                    | Actual behavior at frozen checkpoint                                                                                                                                                                                                                                                                | Code / schema / API                                                                                                                      | Primary tested evidence                                                                                                                                                                                                | Final-checkpoint applicability                                                                                                | Result and limitation                                                                                                                                                                                                                                       |
| --- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Durable provider-neutral graph and one schema head                                                             | Versioned subject, source/rights, packet, handoff, attempt, result, QA, correction, registration, recommendation and compensation/recovery records retain exact identities and checksums.                                                                                                           | `r7_models.py`; `r7_media_recovery.py`; migrations `0072`–`0077`                                                                         | R7B.4 archive at tested `d54454d...`; R7E.1; R7G.3/G.4; R7H.3 restore and trigger checks                                                                                                                               | Schema hashes and all R7 domain paths unchanged after the relevant tested sources; current head checked at `f642764...`       | **CURRENT / fulfilled.** No production migration. Data-bearing `0076` and nonvisual `0077` downgrades intentionally fail closed.                                                                                                                            |
| 2   | Bounded non-user identity and deny-by-default operation allowlist                                              | Service/worker principals are operation- and resource-scoped; unknown operations and user-equivalent Owner actions are denied.                                                                                                                                                                      | `r7_media_recovery.py` actor/authority/operation enums and `R7AuthorityPolicy`; R7 API/service adapters                                  | Cumulative R7B–R7H suites; `test_r7_media_recovery.py`; R7F role matrix; R7H.3 protected API/browser evidence                                                                                                          | Responsible authority code unchanged after `9588633...`; R7H.3 browser harness is later and exact for public/protected routes | **INHERITED — APPLICABLE / fulfilled.** Runtime least-privilege is enforced by application/database contracts; no claim that a schema-owner DB credential is harmless if misused outside those contracts.                                                   |
| 3   | Provider-neutral registration into normal CatalogueMedia                                                       | An exact completed result is registered once, stored as ordinary `CatalogueMedia`, processed by the existing media pipeline and remains unapproved/unselected/unsuitable/unpublished.                                                                                                               | `r7_candidate_registration.py`; normal CatalogueMedia models/services; registration CLI                                                  | R7C archive; `test_r7c_candidate_registration.py`; P1/P2/P3/P4/P6/P8 registration outcomes                                                                                                                             | Registration and media paths unchanged from pilot source to frozen checkpoint                                                 | **INHERITED — APPLICABLE / fulfilled.** Registration is not an Owner product-effect decision.                                                                                                                                                               |
| 4   | Explicit external/interactive handoff; no backend generator                                                    | The backend exports a bounded provider-neutral bundle and accepts a file/result through `interactive_file_v1` or a no-network stub. It never calls an image generator.                                                                                                                              | `r7_handoff.py`; `r7_handoff_cli.py`; ordinary worker; `R7ProviderAdapter` protocol                                                      | R7D archive; `test_r7d_handoff.py`; `test_r7d_handoff_unit.py`; P1–P8                                                                                                                                                  | Handoff code unchanged after the fresh pilot                                                                                  | **INHERITED — APPLICABLE / fulfilled.** Pilot operator steps were driven by the synthetic harness; P6 used a deterministic local raster and is not evidence of a human-run CLI or live generator/provider.                                                  |
| 5   | Complete rights/provenance/checksum and fail-closed unknown/forbidden handling                                 | Evidence mode, current subject facts, references or dossier, rights disposition, packet/output checksums, QA and attribution are versioned and exact. Unknown, forbidden, incomplete and stale inputs stop before candidate registration/publication.                                               | `r7_rights_qa.py`; ADR-R7-002; migrations `0074`, `0075`, `0077`                                                                         | R7E.1 archive; `test_r7e_rights_qa*`; `test_r7h1_packet_evidence_modes.py`; P2/P7/P8                                                                                                                                   | Rights/QA/schema paths unchanged after pilot; restored trigger checks passed at R7H.5                                         | **INHERITED — APPLICABLE / fulfilled.** Unresolved licence/transformation cases stay blocked pending qualified legal review.                                                                                                                                |
| 6   | Reviewer recommend-only; Owner-only product effects; legacy campaign fenced                                    | Reviewer can inspect and append a recommendation. Only a current Owner can approve/reject in R7 review; approval still does not select, mark suitable or publish. The executable legacy Reviewer apply path is denied while preview remains read-only.                                              | `r7_review.py`; `api/r7_review.py`; `catalogue_illustration_factory.py::record_campaign_review`; existing CatalogueMedia Owner endpoints | R7F.1 archive; `test_r7f_review.py`; `test_r7_legacy_campaign_authority.py`; R7H.3 role/browser gate                                                                                                                   | Review and legacy-campaign code unchanged after R7H pilot source; browser harness later proves protected denials              | **INHERITED — APPLICABLE / fulfilled.** R7 has no automatic publication path.                                                                                                                                                                               |
| 7   | No-write dry-run, deterministic manifest, bounded batch/attempts and durable cancellation                      | R7G planning runs in a repeatable read-only transaction and emits a canonical manifest. Default pilot batch is 10, hard maximum 25; normal attempt ceiling is 3 with one separately authorized recovery attempt. Cancellation is durable and effect-fenced.                                         | `r7_recovery.py`; recovery API/CLI; R7 FSM                                                                                               | R7G.3/G.4 archives; R7H rerun; R7H.3 focused/full backend                                                                                                                                                              | R7H.1 later changed fingerprints/eligibility and added `0077`; fresh R7H/H3 evidence applies at `f642764...`                  | **INHERITED — APPLICABLE / fulfilled.** This dry-run plans exact recovery/cleanup actions, not a live provider generation campaign; it makes zero provider calls.                                                                                           |
| 8   | Idempotency, restart, orphan detection and exact cleanup                                                       | Replay converges on exact identities or conflicts; stale facts fail closed; workers resume only proven boundaries; orphan reconciliation uses recorded exact keys; cleanup never lists a bucket/prefix and retains immutable history.                                                               | `r7_candidate_registration.py`; `r7_handoff.py`; `r7_recovery.py`; job retention policy in `jobs.py`; migration `0076` triggers          | `test_r7c_restart_resumes_every_prepare_commit_boundary`; `test_r7g_crash_after_delete_restarts_at_committed_target_boundary`; `test_r7g_database_failure_after_storage_delete_resumes_from_durable_target`; R7G.3/G.4 | Code/schema unchanged after accepted G.4; P8 confirms current replay/conflict/stale behavior                                  | **INHERITED — APPLICABLE / fulfilled.** Garage/unversioned storage cannot prove atomic delete and therefore retains a visible residual rather than claiming cleanup.                                                                                        |
| 9   | Controlled isolated pilot, ≤10 subjects, required lifecycle cases                                              | Eight isolated P1–P8 subjects cover licensed success, reference-free text-only success, technical and factual correction/retry, cancellation, Owner-guided manual fallback, rights block, replay/conflict/stale facts. Separate recovery tests prove resume.                                        | `test_r7h_rerun_pilot.py`; real PostgreSQL/Garage/worker harness                                                                         | P1–P8 `8/8` at `9588633...`; separate `test_r7g_cancellation_and_fresh_resume_authorization`; R7H rerun ledger                                                                                                         | Core pilot/domain code unchanged; H3/H5 operational changes do not alter outcomes                                             | **INHERITED — APPLICABLE / fulfilled.** P5 proves cancellation only; resume is not inferred from it. No live provider or human-operated render was tested.                                                                                                  |
| 10  | Role/privacy tests, real PostgreSQL/storage/worker, provider stub and separately recorded interactive evidence | Real PostgreSQL/Garage/worker paths execute; no-network stub and exact interactive-file mode are distinct. Guest sees public Catalogue only; Ordinary receives no internal R7 data; Reviewer is read/recommend-only.                                                                                | R7 protected APIs/DTO allowlists; R7 worker/handoff services; H3 E2E harness                                                             | R7H.3 full backend `2337 passed / 2 expected mail opt-in skips`; browser `7 passed / 17 project skips`; P1–P8; R7D unit/integration                                                                                    | Product/API paths unchanged after H3; H5 changes only test restore tools                                                      | **INHERITED — APPLICABLE / fulfilled.** Browser distribution: one read-only/keyboard test on Chromium, Firefox and WebKit plus four stateful Chromium cases. Interactive path is automated synthetic evidence, not a live-provider/human-operator campaign. |
| 11  | Public projection unchanged; explicit Owner publication; no production/real-data mutation                      | Candidate B gains no selection, suitability, publication or revocation. Image A is published before B exists and retains exact selection/suitability/publication/public derivative through B worker/review. Public DTO allowlists exclude prompts, rights evidence, storage keys and private media. | existing CatalogueMedia selection/suitability/item publication and public projection; R7 review API                                      | R7H/H2 compatibility `77`; G.4 `86`; H3 focused `81`, full backend `2337/2`, A→B and DTO comparison                                                                                                                    | Existing media/public projection code unchanged from H3 to frozen checkpoint                                                  | **INHERITED — APPLICABLE / fulfilled.** Synthetic data only. Production and real Catalogue records were not touched.                                                                                                                                        |

## 3. Pilot P1–P8 outcome map

| Case | Mode / boundary                                | Observed result                                                                                                                                      | What it does not prove                                                                          |
| ---- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| P1   | `licensed_visual_conditioning`                 | Rights-qualified reference membership, exact checksums, handoff, raster, QA, normal candidate registration and review complete.                      | No live provider call and no publication.                                                       |
| P2   | `research_grounded_text_only`                  | Complete factual dossier seals with zero visual-reference memberships; handoff and candidate path complete.                                          | No claim that absent image references existed.                                                  |
| P3   | licensed visual / technical QA correction      | Attempt 1 fails technical QA; bounded correction produces attempt 2, which passes and converges.                                                     | No retry beyond the recorded ceiling.                                                           |
| P4   | licensed visual / factual-visual QA correction | Ambiguity is recorded, corrected and passed on attempt 2.                                                                                            | No autonomous factual judgment or qualified legal conclusion.                                   |
| P5   | cancellation before adoption                   | Durable cancellation leaves no result, candidate, CatalogueMedia or product effect.                                                                  | Does **not** prove resume; resume is evidenced separately by R7G recovery tests.                |
| P6   | `owner_guided_visual_reconstruction`           | Current Owner attestation, no OMA-managed reference URL/pixels, `interactive_file_v1`, deterministic local raster, QA, media and review; not public. | Not licensed visual conditioning, not a live generator call and not a human-operated CLI trial. |
| P7   | incomplete rights                              | Stops before handoff/storage/candidate.                                                                                                              | Blocked cases remain blocked; no legal clearance is inferred.                                   |
| P8   | exact replay / conflict / stale facts          | Exact replay converges; conflicting idempotency input and stale current facts fail closed.                                                           | No widening to changed facts.                                                                   |

All eight cases use synthetic subjects and package-owned storage. The harness performed the
operator actions deterministically. No external research, model or provider endpoint was called.

## 4. Section 14 cumulative criteria

| §14 criterion                                                            | Evidence reconciliation                                                                                                       | Disposition                          |
| ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------ |
| All §12 mandatory items                                                  | Eleven-row matrix above                                                                                                       | **FULFILLED at frozen checkpoint**   |
| Negative authority matrix                                                | R7B.4/R7F.1 tests, H3 API/browser denials, legacy campaign fence                                                              | **INHERITED — APPLICABLE**           |
| Provider outage/cancel/restart preserve manual media and public image    | No-network handoff tests; P5; restart tests; H3 A→B chronology; manual compatibility gates                                    | **INHERITED — APPLICABLE**           |
| Complete immutable candidate lineage                                     | R7 schema/FSM, packet evidence modes, QA/correction, candidate, recommendation and Owner decision identities                  | **INHERITED — APPLICABLE**           |
| Dry-run zero writes/provider calls                                       | Repeatable read-only R7G plan plus no-network evidence                                                                        | **INHERITED — APPLICABLE**           |
| Idempotent, stale-safe registration and cleanup after partial failure    | R7C and R7G recovery suites, exact-key reconciliation, G.4 durable-job retention                                              | **INHERITED — APPLICABLE**           |
| Controlled pilot and zero residuals                                      | P1–P8 8/8; exact database/storage cleanup; H5 package stack cleanup                                                           | **INHERITED — APPLICABLE**           |
| CatalogueMedia/Quick Publish/batch/public regressions                    | G.4 `86/86`; R7H/H2 `77`; H3 `81` and `2337/2` plus A→B public projection                                                     | **INHERITED — APPLICABLE**           |
| No private data, keys, credentials or raw evidence in public output/logs | DTO allowlists, sentinel tests, sanitized archive review and H3 Guest/Ordinary full response comparison                       | **INHERITED — APPLICABLE**           |
| One migration head, rollback documented, no production execution         | `0071 -> 0072 -> 0073 -> 0074 -> 0075 -> 0076 -> 0077`; current head check; H3/H5 restore; fail-closed data-bearing downgrade | **CURRENT / fulfilled**              |
| Explicit independent cumulative R7 acceptance                            | Independent review accepted `f642764...` / `aaff1ec...` after R7I                                                             | **FULFILLED before RC1 preparation** |

R7I did not self-award the final §14 bullet. RC-PREP records the later independent decision as an
input without rewriting the historical R7I local verdict or its raw evidence.

## 5. Migration, restore and rollback truth

The additive chain from the last pre-R7 accepted head is:

`20261031_0071 -> 20261101_0072 -> 20261102_0073 -> 20261103_0074 -> 20261103_0075 -> 20261103_0076 -> 20261108_0077`.

R7H.3/H.5 evidence covers current `0077` restore, strict graph/current checks, an isolated historical
`0076 -> 0077` upgrade and restored R7 trigger/function/constraint behavior. Empty-schema migration
round trips are historical evidence only. Rollback is deliberately conditional:

- `0076` refuses a data-bearing downgrade that would discard R7G authority/recovery evidence;
- `0077` refuses downgrade when nonvisual packet evidence exists;
- operational rollback therefore disables R7 effects and uses a compatible forward/application
  correction while preserving evidence. R7I does not promise a destructive schema downgrade.

## 6. R8 handoff and residual limits

R8 receives frozen source `f642764...`, sole head `0077`, this matrix, the source/operation/role map,
the P1–P8 ledger, cleanup records, migration/restore evidence and archive verification ledger.
Only console entry points were added to `backend/pyproject.toml`; dependency versions and lockfiles
did not change, so the third-party SBOM package set is unchanged.

### Source, operation and authority map

| Boundary               | Accepted source / operation                                               | Authority                                                   | Forbidden effect                                                                           |
| ---------------------- | ------------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| licensed visual        | rights-qualified, checksum-bound reference memberships                    | Owner seals exact packet; bounded service exports it        | unknown/forbidden rights, private media or credentials cannot enter handoff                |
| text-only              | exact versioned factual dossier; zero visual memberships                  | Owner seals; service/worker may hand off exact bundle       | no invented reference URL/pixel or implied licence                                         |
| Owner-guided           | exact Owner attestation and dossier; no OMA-managed third-party URL/pixel | current Owner authorization; `interactive_file_v1` only     | no automated/stub dispatch and no legal-clearance claim                                    |
| provider adapter       | `interactive_file_v1` or test-only `deterministic_stub_v1`                | receives sanitized bundle only; has no application identity | no backend generation, Owner decision or Catalogue mutation                                |
| bounded service/worker | exact allowlisted FSM transition, lease and resource                      | narrow non-user principal                                   | cannot recommend as Reviewer, approve/reject as Owner, select, mark suitable or publish    |
| Reviewer               | protected read and append-only recommendation                             | current Reviewer                                            | no approval/rejection product effect, selection, suitability, publication or cleanup grant |
| Owner                  | packet/handoff authorization and separate R7 approval/rejection           | current active Owner, exact item/media/facts                | R7 approval still does not imply selection, suitability or publication                     |
| public/ordinary user   | existing public Catalogue projection only                                 | no R7 protected operation                                   | no packet, prompt, rights evidence, storage key, private media or collector data           |

The first-release provider allowlist is exactly `interactive_file_v1` plus test-only
`deterministic_stub_v1`; no live provider configuration is enabled. If R8 authorizes a live
configuration, secret values must remain outside Git under the existing P7.9 file-backed secret
contract (`/etc/omaverstas/secrets/` on the host and service-specific `/run/secrets/` mounts). R7I
records only these locations, never values.

Residual limits and practical consequences:

- **Cloud.ru/production restore not tested:** deployment and production migration stay disabled;
  R8 must validate candidate-specific backup, restore and rollback procedures before authorization.
- **Real versioned object storage not tested:** Garage correctly fails closed without immutable
  versions; provider-specific exact-version delete remains disabled until R8 proves capability and
  postconditions.
- **Live provider terms/outage not tested:** no live adapter or credentials are enabled. Owner and
  qualified legal review must approve terms, retention and lawful-use cases before configuration.
- **Qualified legal judgment not performed:** unknown or forbidden rights remain blocked; R8 must
  carry the disposition register, not reinterpret it.
- **Human-operated interactive handoff not tested:** the path is real but harness-driven. An
  approved operator procedure remains a release-candidate acceptance item.
- **Physical devices and assistive technology not tested:** optimized native/web builds and the
  three-engine browser run are not device/AT evidence; R8 owns those checks.
- **First-release bounds:** one interactive adapter, hard batch maximum 25, three normal attempts
  plus one separately authorized recovery attempt, no autonomous research/generation or bulk
  approval. These are contract limits, not hidden deficiencies.

Manual CatalogueMedia upload, manual publication, Quick Publish and selective batch publication
remain independent fallbacks. A provider or R7 outage must not block them or replace an existing
public image.
