# PROD-UAT-CORRECTIVE-20261110 run report

## Result at documentation checkpoint

**Local status:** `PASS`

**Independent/GitHub acceptance:** pending

**Production correction:** not yet deployed at this checkpoint

**Deployed baseline:** `4657494ebbe8d03207773a08d5a0045e2716a175`

**Tested application/browser source before documentation:**
`7e22d817135e33865da4195c53c5e28479d95745`

**Branch:** `codex/prod-uat-corrective-20261110`

**Alembic:** sole/current `20261108_0077`, no drift

The prior production UAT remains historical `PARTIAL`. This report does not retroactively turn the
old observations into a PASS and does not claim production behavior from isolated tests.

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

## Visual evidence and cleanup

The original screenshots cover 320/390/768/1440 CSS px, RU/EN and Light/Dark. The two primary
corrective captures are:

- `00-first-item-banner-en-dark-390.png`, SHA-256
  `31962e9f69332acc75d4181e0f7a53fc049066ad25dc9c874eec28cc6b78858c`;
- `03a-second-photo-recovered-en-light-768.png`, SHA-256
  `b4192aad919e38c0ac1b56db427d1f6437a36982800493f38e713b9ded4c8b2c`.

All package-owned containers, volumes and network were removed. Ports 14300, 18100, 13900, 55432,
11025 and 18025 were free. The synthetic R7 database/storage existed only in the disposable
automation environment. Unrelated resources were not touched.

## Remaining and next gates

- GitHub candidate CI, exact-main CI, image release/scans, production backup/restore and controlled
  cutover are pending at this documentation checkpoint.
- Opera GX production reproduction is `NOT TESTED` locally; Playwright Chromium is not represented
  as Opera GX.
- Physical devices, packaged native runtime, VoiceOver and provider-outage behavior are not part of
  this correction.
- The 11 moderate development-tool findings require review before the next release; production
  dependency audits are clean.
- This report does not authorize broader R7 batches or automatic publication.
