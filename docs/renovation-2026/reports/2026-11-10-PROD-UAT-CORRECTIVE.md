# PROD-UAT-CORRECTIVE-20261110 run report

## Result at production closeout checkpoint

**Corrective status:** `PRODUCTION DEPLOYMENT COMMITTED`

**Exact candidate/main GitHub CI:** `PASS`

**Post-deploy independent acceptance:** pending

**Previous deployed release:** `4657494ebbe8d03207773a08d5a0045e2716a175`

**Application/release/deployed SHA:** `c48df0187584c30232726346e06b7e593c0af189`

**Branch:** `codex/prod-uat-corrective-20261110`

**Alembic:** sole/current `20261108_0077`, no drift

The prior production UAT remains historical `PARTIAL`. This closeout records a later exact-SHA
correction, real production cutover and fresh Opera GX regression; it does not rewrite the old
observations.

## Finding → correction → regression

| Finding                                            | Root cause                                                                                        | Correction                                                                                     | Evidence                                                                                                                                                                |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AUD8-001 first-item section overlays the editor    | persistent section reused the shared sticky success class                                         | exact flow marker and static/z-index override                                                  | committed RED Angular baseline; component regression; real first-item creation, concurrent save feedback, acquisition edit, 390 px Dark and 200% reflow                 |
| AUD8-002 photo 2 reaches `2/2` but fails           | only the initially selected detail grant was renewed; carousel siblings could retain expired URLs | renew all Ready detail grants; fence opens, late responses and close by item/viewer generation | component race tests; real two-upload PostgreSQL/Garage/API/browser path with forced first delivery failure, exact re-grant, loaded second derivative, ArrowLeft/Escape |
| AUD8-003 could not attest an unqualified UAT photo | the selected historical UAT bytes had no approved publication-rights evidence                     | use a new text-only, no-reference-pixels synthetic R7 result with exact provenance/QA          | durable pilot graph, retained first/corrected attempts, Reviewer/Owner evidence and exact public media/derivative verification                                          |

RED commit `b13d1b5050a0b385a9ad0da69368b84dc1447016` recorded `88 passed / 2
failed`. The implementation commit `1286ab3` made the affected component selection `95/95`.

## Privacy result

The public RU/EN policy was aligned with current processing rather than expanded into a new consent
system. It now states the verified provider roles, browser/local storage, service-worker cache,
first-party `For You` profiling, export/erasure route, recovery/backup handling and the privacy
mailbox. Account exposes a concise data-rights card. Terms and dissemination consent are unchanged;
Privacy acknowledgement is version `2026-11-10` and remains explicit and unchecked.

The Owner's Russia-based operator facts are dated and attributed in
`CLOSED_ALPHA_LEGAL_MINIMUM.md`. EDPB Guidelines 3/2018 support the recorded no-establishment and
no-targeted-offer conclusions on those facts. `For You` creates a concrete monitoring-risk boundary
for a user known to be in the EU; qualified review is required before enabling it for such a person.
This is the precise remaining legal limitation, not a general claim that GDPR can never apply.

Executed privacy/security evidence includes current registration and acknowledgement history,
public dissemination revocation, account export, erasure/restore-reconciliation integration tests,
private-media Owner/cross-owner/Guest controls and 29 focused PostgreSQL checks with one applicable
opt-in deselection in the targeted selection.

## Practical R7 pilot

The isolated pilot generated no provider call from the backend. The external interactive operator
was Codex image generation under the authorized one-initial/one-correction limit. No third-party
reference pixels or private media were supplied.

| Evidence                              | Exact value                                                                                                              |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Request / job                         | `d83e366d-8919-4dce-8ab8-8d478a1d754c` / `1518fe5e-7a05-4f00-af7e-11eef5f08bce`                                          |
| Attempt / handoff                     | `6b3f25eb-7ff6-50bb-a2e4-ee8b630c5b0a` / `f5d971d0-55fc-5a2d-a782-c1135ac7215b`                                          |
| Packet / subject                      | `57c001c5-3794-5309-8535-c232f0d6ff07` / `62e5fd70-6398-58e2-82d4-2d5432a154a8`                                          |
| First master                          | SHA-256 `306100a05ac5a6e0fd55e391a5ce1db429b9fc7ee84b88fbb17da2f7d0277b45`                                               |
| Corrected master                      | SHA-256 `da6dcd8e16417972960a095f6e79ecc2dd19ef1aee1a71953476a77f05d582e7`                                               |
| Result / registration                 | `47051bd6-337d-58b7-a76c-5c8551585070` / `8b9bd862-d8d2-5a29-926e-0af1c49f9394`                                          |
| CatalogueMedia                        | `3186cc48-9e22-5c5b-af1a-4e6f8e1798e0`                                                                                   |
| Reviewer recommendation               | `5cc6a173-b625-4eed-97a0-8a9bea7f1c82` (`recommend_approve`)                                                             |
| Selection / suitability / publication | `ba53ff24-a2b9-4434-829e-51df18d33f89` / `a2bcbfc5-e5ff-4dcd-9082-6b42ef276412` / `2260a30e-2d14-4633-97d7-7b4745f8e2f5` |
| Public detail derivative              | 1536×1024 WebP, 46,712 bytes, SHA-256 `702f8b0a1b37d3263733238ba5da3aa1d24492914df565dc1f0907c74d4bf1f5`                 |

The final master passed content/completeness inspection but measured 64.06% × 44.53%, so framing is
recorded as `review`. The durable R7 job remains `running` after the independent product publication
steps; that state is retained truthfully and not rewritten as a completed orchestration. A replay
after selection/publication changed item facts fails closed with `order_request_invalid`; no second
job/candidate or publication is created.

## Executed local gates

| Gate                            | Result                                                                                          |
| ------------------------------- | ----------------------------------------------------------------------------------------------- |
| Targeted backend                | `63 passed, 1 deselected`                                                                       |
| Backend formatter / Ruff / mypy | PASS; mypy `193` source files                                                                   |
| Full backend                    | `2362 passed, 4 skipped`, two inherited deprecation warnings                                    |
| Opt-in Mailpit                  | `2 passed, 28 deselected`                                                                       |
| Angular                         | `790/790`                                                                                       |
| RU/EN parity                    | `3852/3852`                                                                                     |
| Prettier / lint                 | PASS                                                                                            |
| Optimized web/native builds     | PASS; initial bundle `695.12 kB`; inherited component warnings retained                         |
| Full E2E                        | `186 passed / 62 explicit skipped / 0 failed`; R1B live Catalogue fixture installed and removed |
| Exact real corrective browser   | `2/2`; exact cleanup deleted 16 objects                                                         |
| Alembic current/head/check      | sole/current `20261108_0077`; no drift                                                          |
| Python audit                    | zero known dependency vulnerabilities; project package not on PyPI                              |
| npm production audit            | zero vulnerabilities                                                                            |
| npm complete audit              | `11 moderate`, development tooling only; no automatic breaking update                           |

The extra explicit E2E skip relative to the prior 61-skip inventory is the opt-in real R3C browser
spec added by this package; it was run separately and passed `2/2` against real isolated services.

## GitHub release and production cutover

The final application SHA is `c48df0187584c30232726346e06b7e593c0af189`. Candidate CI
([run 42827889211](https://github.com/oshaltaev-1995/scale-model-collection/actions/runs/42827889211))
and exact-main CI
([run 42831490383](https://github.com/oshaltaev-1995/scale-model-collection/actions/runs/42831490383))
both passed Foundation, Backend and Frontend. The final Playwright inventory was
`186 passed / 62 explicit skipped / 0 failed`, including the live R1B Catalogue fixture.

Release workflows
([backend 42836914064](https://github.com/oshaltaev-1995/scale-model-collection/actions/runs/42836914064),
[edge 42836920635](https://github.com/oshaltaev-1995/scale-model-collection/actions/runs/42836920635))
published these exact revision-labelled images:

- backend/worker/migrator:
  `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:1773d98f4e19391467b83ec7531bae80188f66cc314773059b462b025da7391e`;
- edge:
  `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:15172c7271d4de651b6379ff30f51cab102fb8af36d4c2630bfc0ed62f71da9b`.

Both OCI images retain SBOM and buildx provenance attestations and passed Trivy with zero Critical
and zero High findings. GitHub's separate repository-attestation lookup returned no record; this
does not erase the OCI attestation manifests and is not represented as GitHub Attestations proof.

The previous deployment's retained snapshot
`baf4116abae286f7549cceaa1cec0e19ce3983522139fad0b5c91ac832ffa489`
was rechecked from the primary release evidence: 6,264 objects / 4,673,919,140 bytes, source
`20261023_0061`, isolated restore/migration to `20261108_0077`, backend/worker checks, wrong-key
rejection and corruption detection. The first restore command had one obsolete extra
`--preserved-snapshot`; removing only that parameter while retaining the explicit fresh snapshot
and `--source-revision 20261023_0061` produced the verified second result.

Because production already ran schema `20261108_0077` when this corrective release began, a fresh
independent backup/restore boundary was created before cutover:

- backup `20261110T145104Z-3727fd99`;
- snapshot `66c5a6664c68b96091f41383d9bf51d40a6971b618bd49b66cd290b59eda3e33`;
- 6,272 objects / 4,677,333,077 bytes;
- source/restored revision `20261108_0077`;
- repository check, wrong-key rejection, corruption detection, backend readiness and worker
  availability passed;
- isolated cleanup was exactly 0 containers / 0 networks / 0 volumes.

Strict production preflight passed with `migration_count=0`, risk `REVERSIBLE`, rollback class
`previous_code_release` and no required approvals. No migrator or production DDL was run. Worker
drain began at 15:34:24Z; backend, worker and edge were replaced in order; the configuration and
`/opt/omaverstas/current` were committed to the exact release; closeout completed at 15:39:25Z.

The pre/post database baseline is identical: users 6, Collections 9, physical Items 183,
CatalogueItems 1,200, CatalogueMedia 1,306, Catalogue derivatives 3,498, personal media 18,
personal derivatives 54, R7 tables 23 and public tables 131. Schema stayed `20261108_0077`.
Bounded and extended smoke passed readiness, RU/EN, Privacy version `2026-11-10`, Contacts,
Catalogue public DTO allowlist, Guest private-media denial, R7 structures/triggers and the enabled
Community/Messaging capability values.

Real Opera GX `139.0.6053.42` production UAT passed both corrections. The retained synthetic item
was restored, used to verify the first-item message in normal flow, and both personal photos loaded
through the viewer at `1/2` and `2/2`, including rapid navigation and a full reload. It was then
returned to `Recently deleted` with its original reason; no personal photo was deleted.

Observation recorded 16 samples over 1,227 seconds. Every sample had HTTP 200/ready, all three
containers healthy on the exact digests and worker status available. Maximum active leases, dead,
retry-wait, overdue retries and application ERROR/CRITICAL/Traceback lines were all zero. The three
to four queued jobs all have future `run_after` times; they are not overdue. The result is
`pass_with_host_warning` because approximately 122 MiB swap remained in use while CPU, memory and
disk stayed within the existing host thresholds.

The protected deployment record was written by the exact backend image and has SHA-256
`832e3fdcd4de88daceaf624a38c2b0cae0f2d52bb2a746f754998c5e616651b4` with outcome `committed`.

The sanitized final evidence archive is
`artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110-FINAL-evidence.zip`, SHA-256
`32848ec59b3c65ffc8e293c82911c48791bc774d7f31892a3091eff2055c6d20`. Its documentation snapshot
is `71bd7338ed9fccda9dc3d58d1286917069753bba`; all `148/148` payload hashes passed after a separate
extraction. The final documentation commit only records this already-built archive identity and is
intentionally outside the non-circular payload.

## Visual evidence and cleanup

The original screenshots cover 320/390/768/1440 CSS px, RU/EN and Light/Dark. The two primary
corrective captures are:

- `00-first-item-banner-en-dark-390.png`, SHA-256
  `31962e9f69332acc75d4181e0f7a53fc049066ad25dc9c874eec28cc6b78858c`;
- `03a-second-photo-recovered-en-light-768.png`, SHA-256
  `b4192aad919e38c0ac1b56db427d1f6437a36982800493f38e713b9ded4c8b2c`.

Two additional sanitized real-production Opera captures were inspected at original resolution:

- `01-first-item-banner-ru-dark-opera-sanitized.png`, SHA-256
  `772ea1efd774f465cea977409b8145393d72bd411befd8abac4b06a4928d2100`;
- `02-personal-photo-viewer-second-image-ru-dark-opera-sanitized.png`, SHA-256
  `62025902ffed11fdd100876fe75598726a2a5e9a1ac92d4a479a52407ec67437`.

The distributed crops exclude account data. Raw local screenshots remain outside the evidence ZIP.

All package-owned containers, volumes and network were removed. Ports 14300, 18100, 13900, 55432,
11025 and 18025 were free. The synthetic R7 database/storage existed only in the disposable
automation environment. Unrelated resources were not touched.

## Remaining and next gates

- Post-deploy independent review is pending; deployment itself is committed and healthy at this
  checkpoint.
- Physical devices, packaged native runtime, VoiceOver and provider-outage behavior remain
  `NOT TESTED` in this correction.
- The host `swap_in_use` warning remains a monitor item; no readiness, worker or error degradation
  was observed during the 1,227-second window.
- While the synthetic item was temporarily restored, its Exchange card received the existing
  Closed-Alpha participant-policy `403` under the Owner account and displayed a retry error. This
  was not broadened or bypassed and is outside the two corrective findings.
- The 11 moderate development-tool findings require review before the next release; production
  dependency audits are clean.
- This report does not authorize broader R7 batches or automatic publication.
