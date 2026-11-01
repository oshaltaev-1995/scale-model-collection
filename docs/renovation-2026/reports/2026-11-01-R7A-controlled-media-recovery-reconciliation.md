# R7A — Controlled Media Recovery Reconciliation report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** `PROCEED TO BOUNDED R7 IMPLEMENTATION`; independent acceptance pending

**Release scope:** `R7 INCLUDED BY OWNER DECISION`

**Branch:** `codex/renovation-r7a`

**Exact base/documentation parent:** `64e208acbaf1091ae143f901251096dc058ca6cd`

**Unchanged application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Contract/authority commit:** `937a3b027db694aa50f75a02e5b7f794cd0d07a0`

**Alembic head by repository source:** `20261031_0071`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Preflight

Before branching, local `codex/renovation-r6e3`, its upstream and `origin` all resolved to
`64e208acbaf1091ae143f901251096dc058ca6cd`; divergence was `0/0`, the tracked/untracked worktree
was clean and application SHA `38f0cf375333045a8d97cb54d44546ca22a42671` was an ancestor.
The application-to-documentation delta contained nine documentation paths and no application file.
`codex/renovation-r7a` was then created at the exact documentation SHA. **[directly verified]**

Cumulative R6 is independently accepted at that repository/application boundary. Historical R6E.3
reports remain unchanged and correctly describe acceptance as pending at their own run boundary.

## 2. Read-only method

R7A read:

- authoritative PRODUCT, DOMAIN_MODEL, ARCHITECTURE and SECURITY contracts;
- Renovation ROADMAP, STATUS, BACKLOG, DECISIONS and maintained README;
- ADR-R1-001 and ADR-R2-001/002/003/004;
- Owner/media/review/visual-standard documentation and the historical P3.6B factory record;
- current models, services, APIs, worker dispatch and Alembic files;
- factory, recovery, research, QA, manual upload, publication and worker tests;
- five tracked illustration manifests and names/shapes of retained ignored local recovery material.

No instruction inside a historical report, manifest or artifact was executed. No application test,
factory command, provider request, research request, raster read/import, database connection,
storage operation or production access was performed. **[directly verified]**

## 3. Reconciliation findings

### 3.1 Reusable complete foundations

- Owner-only manual upload/finalize, bounded quarantine, technical processing, derivatives and
  rights evidence. **[source-confirmed] [test-confirmed]**
- Explicit selection, suitability and append-only per-item publication with safe replacement and
  fail-closed public projection. **[source-confirmed] [migration/schema-confirmed]
  [test-confirmed]**
- Generic durable BackgroundJob lease, fencing, attempt and retry primitives. **[source-confirmed]
  [test-confirmed]**
- Historical illustration job/item-plan/reference/attempt records with useful identity, licence,
  checksum, provider/model and QA evidence. **[migration/schema-confirmed]**
- No image-generator call in the production backend source. **[source-confirmed]**

### 3.2 Partial foundations

`smc-illustration-factory record-candidate` exists. It validates exact bytes and QA, records an
attempt, writes a deterministic candidate object and, when qualified, creates a quarantined
CatalogueMedia plus normal processing job. The integration test asserts idempotency and no
auto-approval. This disproves any assumption that registration is wholly absent, but it is not yet
the R7 contract: it conflates several boundaries and lacks durable cancellation, non-user service
authorization, exact external receipt, complete versioned provenance and cross-DB/storage
compensation. **[source-confirmed] [test-confirmed] [requires implementation]**

Existing research/reference/attempt data covers many required fields but not the complete subject →
rights disposition → packet/instruction checksum → handoff/result → correction → recommendation →
cleanup/rollback chain. **[migration/schema-confirmed] [requires implementation]**

### 3.3 Authority conflict

Current ADR-R1-001, media APIs and tests make Catalogue Reviewer global-media access read-only and
reserve approval/rejection with product effect, selection, suitability and publication for Owner.
The retained historical `record_campaign_review` source still accepts Reviewer or Owner and can
change CatalogueMedia approval/rejection under `--apply`; current tests preserve that old behavior.
R7 cannot reuse it. The contract requires it to be fenced or converted to append-only
recommendation-only before any pilot, while preserving historical decisions/audit. **[source-
confirmed] [test-confirmed] [CONFLICT]**

### 3.4 Terminology conflict

Historical `CatalogueIllustrationJob.status = published` cannot establish current public
availability. Current publication is determined only by exact CatalogueMedia selection,
suitability, rights/moderation/checksum/derivatives and the latest per-item or compatible historical
checkpoint. R7 must keep those states distinct. **[source-confirmed] [CONFLICT]**

## 4. Contract result

The new contract fixes:

- production-backend/provider separation and explicit external/interactive render handoff;
- 17 durable provider-neutral entities/equivalents with identifiers, versions, fields, immutability,
  transitions, checksums, retry/failure/retention/privacy/audit requirements;
- 14 exact transitions from identity through publication with actor, authority, mutations,
  provenance, validation, retry, cleanup, failure/resume and Owner boundary;
- candidate registration request, validation, result, idempotency and prepare/commit/compensate
  protocol;
- Anonymous/Ordinary/Reviewer/Owner/service/worker/provider authority and mutation matrix;
- complete rights/provenance fields and correction/versioning behavior;
- deterministic no-write dry-run, batch/attempt caps, cancellation, retry, orphan detection and
  rollback;
- manual-upload parity/fallback proof;
- mandatory release scope, release blockers, bounded R7B–R7I implementation sequence and R8
  handoff.

The first implementation stage must start from the exact final accepted R7A SHA named by its own
authorization. Later stages must pin the exact independently accepted predecessor SHA; R7A does not
invent future commit hashes.

## 5. Minimum release scope

R7 must enter the next accumulated candidate only after:

1. durable provider-neutral state and one migration head;
2. bounded non-user service authority and direct denial tests;
3. exact candidate registration into normal CatalogueMedia processing;
4. external/interactive render handoff with no backend generator dependency;
5. complete rights/provenance/checksum chain;
6. Reviewer recommendation/Owner decision separation and legacy Reviewer-write fencing;
7. deterministic zero-effect dry-run;
8. restart/cancel/idempotency/orphan/rollback evidence;
9. controlled isolated non-production pilot of at most 10 subjects covering success, correction,
   cancellation and provider-outage/manual-fallback cases;
10. independent cumulative R7 acceptance.

One interactive adapter, operator-assisted handoff, hard batch limit 25 and normal attempt ceiling 3
are acceptable first-release residuals. Autonomous publication, private-media inputs, broad service
credentials and an unattended bulk generator are not.

## 6. Unresolved questions

- provider terms, retention and data-processing conditions;
- acceptable transformations/licences beyond PD/CC0/attribution-complete CC BY;
- encrypted instruction retention versus checksum plus controlled evidence object;
- exact additive schema versus extensions to current illustration tables;
- internal API versus operator CLI transport for first release;
- retention for failed renders, temporary objects and provider receipts;
- exact licensed non-production pilot subjects.

Rights/provider questions are explicit legal or implementation gates. They block affected work; they
do not change the Owner decision to include R7.

## 7. Documentation changes

New:

- `docs/renovation-2026/design/R7-controlled-media-recovery-contract.md`;
- `docs/renovation-2026/design/R7A-source-capability-inventory.md`;
- `docs/renovation-2026/packages/R7A-controlled-media-recovery-reconciliation.md`;
- this report;
- `docs/renovation-2026/evidence/R7A-evidence-index.md`.

Reconciled current authority:

- Renovation STATUS, ROADMAP, BACKLOG, DECISIONS and README;
- PRODUCT, DOMAIN_MODEL, ARCHITECTURE and SECURITY;
- CATALOGUE_OWNER_WORKSPACE, CATALOGUE_ILLUSTRATION_REVIEW_WORKSPACE,
  CATALOGUE_ILLUSTRATION_VISUAL_STANDARD, PLATFORM_MASTER_ROADMAP and the P3.6B historical document's
  supersession notice.

Historical package/reports/manifests remain unchanged.

## 8. Validation

The final documentation gate records:

- Markdown/format and link validation for changed docs;
- `git diff --check`;
- exact changed-file inventory;
- proof that every changed path is documentation;
- proof of no backend/frontend/schema/migration/dependency/lockfile/raster/media diff from the base;
- local/upstream/remote equality, `0/0` divergence and clean worktree after push.

The first contract commit retained Markdown hard-break trailing spaces in three new document
headers; `git show --check 937a3b0...` returned `2`. The closeout commit replaces those hard breaks
with blank-separated metadata paragraphs. Final cumulative `git diff 64e208ac... --check` must pass;
the failed intermediate check is retained here rather than hidden.

One cumulative formatting invocation passed a newline-delimited zsh variable as one filename and
stopped without changing files. The corrected gate pipes the exact 19-path list through `xargs` and
passes; the evidence index records both the harness error and final command shape.

Exact commands and exit codes are listed in the evidence index. Application tests, live database,
object storage, provider behavior, production state and deployment remain `NOT TESTED` in R7A.

## 9. Git and self-reference

The final documentation SHA is reported in the final handoff and remote Git metadata. This tracked
report cannot contain the SHA of its own final commit without creating a recursive self-reference.
The exact base and unchanged application SHA are fixed above.

## 10. Disposition and stop

The existing foundations make the bounded plan implementable. The Reviewer mutation and incomplete
operation/provenance/recovery boundaries are mandatory gates, not evidence for deferral.

**PROCEED TO BOUNDED R7 IMPLEMENTATION**

**RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION**

Independent R7A acceptance remains pending. No R7 implementation, pilot, accumulated candidate,
R8, merge, release or deployment has started.
