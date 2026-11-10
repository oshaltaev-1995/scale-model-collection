# PROD-UAT-CORRECTIVE-20261110 — production UAT correction package

**Deployed baseline:** `4657494ebbe8d03207773a08d5a0045e2716a175`

**Working branch:** `codex/prod-uat-corrective-20261110`

**Schema:** unchanged, sole head `20261108_0077`

**Historical production UAT:** `PARTIAL`

**Final application/release SHA:** `c48df0187584c30232726346e06b7e593c0af189`

**Package result:** production deployment `COMMITTED`; post-deploy independent review pending

## Scope

This is one bounded corrective release after the 2026-11-10 production UAT. It contains:

1. AUD8-001: keep the persistent first-item status in normal document flow;
2. AUD8-002: renew protected detail grants for every Ready photo before opening the carousel and
   fence viewer races and close/navigation boundaries;
3. an accuracy-only revision of the current RU/EN Privacy Policy and the corresponding notice
   version, without changing Terms or dissemination-consent semantics;
4. visual-standard v2 and a bounded Owner-authenticated operator entry point for one exact
   text-only R7 order;
5. one isolated, rights-qualified, operator-assisted R7 pilot through ordinary CatalogueMedia
   processing, Reviewer recommendation, exact Owner decisions and independent publication;
6. the existing full release gates, GitHub CI, immutable image publication, verified backup/restore
   and controlled production cutover under the separately authorized runbook.

No schema migration, mass media operation, factory batch, automatic publication, provider runtime
dependency, broad legal redesign or public exposure of private media is introduced.

## Corrections

### AUD8-001

The shared `.flash.success` rule made every success message sticky (`position: sticky; z-index: 10`).
The persistent first-item section reused that class, so after the transient toast disappeared the
section continued to overlay the item editor. The correction marks this one status with
`data-layout="flow"` and applies the narrow `position: static; z-index: auto` override. The status
remains a labelled `role="status"` region.

Acceptance covers first creation, concurrent success feedback, acquisition editing, scrolling,
390 px Dark and 200% root-text reflow with no horizontal overflow. The first-item status is not
converted into a disappearing toast.

### AUD8-002

The viewer previously refreshed only the photo chosen to open it, while its image list contained
all Ready photos. Carousel navigation could therefore move to a sibling whose signed detail URL
had expired. The correction:

- renews the detail grant for every Ready row before opening;
- opens only when the exact selected row received a current grant;
- fences late grant success/failure by item episode and viewer-open generation;
- invalidates pending opens on close or item change;
- retains the existing one-shot image-load recovery for the exact current media ID.

The real isolated browser regression uploads two actual images, deliberately makes the first detail
delivery for photo 2 unusable, moves with ArrowRight, observes a second real protected-grant request
and a loaded derivative, returns with ArrowLeft and closes with Escape. Existing API tests retain
Owner-only reads and Guest/cross-owner denial.

## Privacy accuracy boundary

Owner facts recorded on 2026-11-10 are: the operator is permanently based in Russia, manages the
project from Russia, targets a Russian audience and expects EU use to be incidental. The public
policy now accurately names the verified providers, first-party `For You` profiling, browser
storage (including IndexedDB/OPFS), service-worker cache, retention/recovery behavior, account
export/erasure and `privacy@omaverstas.com` contact path.

The assessment follows EDPB Guidelines 3/2018. On the verified facts it found no EU establishment
and no intentional offer to people in the EU. It records a concrete Article 3(2)(b) risk if `For
You` monitors an incidental user while that person is in the EU. Qualified review is required
before enabling that operation for a person known to be in the EU; the current default-off
Community capability is the fail-closed boundary. This is a repository assessment, not legal
advice.

The Privacy notice version changes from `2026-10-17` to `2026-11-10` in backend, API, frontend,
translations and tests. Terms and public-profile dissemination consent versions do not change.
Existing append-only acknowledgement evidence is not rewritten.

## R7 operator-assisted pilot

Visual standard `catalogue-illustration-visual-standard-v2` has checksum
`b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda`. It requires an opaque
1536×1024 PNG master on `#F3EAD8`; normal Catalogue processing emits WebP derivatives. The new
`smc-r7-order` host command requires a fresh exact Owner session, one current CatalogueItem, an
explicit confirmation phrase and a strict request document. It creates only the exact durable
job/subject/sealed packet/attempt/interactive handoff. It has no provider call, raster ingress,
approval, selection, suitability or publication authority.

The isolated pilot used one marked synthetic CatalogueItem and no third-party reference pixels.
The first generated master was retained as evidence. The one permitted correction produced
`r7-pilot-final.png` (SHA-256
`da6dcd8e16417972960a095f6e79ecc2dd19ef1aee1a71953476a77f05d582e7`). Its vehicle bounding box
is 64.06% × 44.53%, below the v2 advisory band; it is therefore truthfully recorded as visual
`review`, not an automatic framing pass. The image is complete, unclipped, nose-left, people-free,
registration-free and uses the required warm background.

The exact result then passed recorded technical and factual/visual QA, normal R7 candidate
registration, ordinary CatalogueMedia derivative processing, Reviewer recommendation, Owner
approval, selection, suitability and independent item publication. The public DTO resolved the
same media ID and a 1536×1024 WebP derivative with SHA-256
`702f8b0a1b37d3263733238ba5da3aa1d24492914df565dc1f0907c74d4bf1f5`. None of these isolated
records or bytes exists in production.

## Gates and stop conditions

Local evidence must remain distinguishable from GitHub and production evidence. Promotion stops
on any failed formatter/type/test/build/E2E gate, non-green exact-SHA CI, image scan with any High
or Critical finding, unverifiable backup, failed restore drill, failed strict-production preflight,
failed readiness/heartbeat/smoke, or an observation-period regression.

The production cutover may proceed only with the separately authorized exact release SHA and
digests, a fresh verified backup, an explicit compatible rollback/restore plan and the existing
closed-registration production configuration. Production results belong in the protected
deployment record; they must not be inferred from this local package.

## Production closeout

The authorized gates completed on 2026-11-10. Exact candidate/main GitHub CI passed, immutable
backend/worker and edge images passed zero-Critical/zero-High scans, and a fresh independent
production backup/isolated restore passed before cutover. Production was already on sole schema
head `20261108_0077`, so strict preflight reported `migration_count=0` and no migrator/DDL ran.

Worker drain, backend, worker and edge replacement, readiness, heartbeat and bounded/extended smoke
all passed. A real Opera GX pass closed AUD8-001/AUD8-002 on the deployed SHA and returned the
synthetic item to its original deleted state. Sixteen observation samples over 1,227 seconds passed
with one non-blocking `swap_in_use` host warning and no application error lines. The allowlisted
protected deployment record outcome is `committed`.

## Evidence

- Run report: [2026-11-10-PROD-UAT-CORRECTIVE.md](../reports/2026-11-10-PROD-UAT-CORRECTIVE.md)
- Operator runbook: [R7 operator-assisted image order](../design/R7-operator-assisted-image-order.md)
- Evidence index: [PROD-UAT-CORRECTIVE-20261110 evidence](../evidence/PROD-UAT-CORRECTIVE-20261110-evidence-index.md)
- Final sanitized archive:
  `artifacts/renovation-2026/PROD-UAT-CORRECTIVE-20261110-FINAL-evidence.zip`, SHA-256
  `32848ec59b3c65ffc8e293c82911c48791bc774d7f31892a3091eff2055c6d20`, extraction verification
  `148/148 PASS`.
