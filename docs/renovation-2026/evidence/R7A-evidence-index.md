# R7A Evidence Index

**Date:** 2026-11-01

**Exact base:** `64e208acbaf1091ae143f901251096dc058ca6cd`

**Unchanged application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Branch:** `codex/renovation-r7a`

**Contract/authority commit:** `937a3b027db694aa50f75a02e5b7f794cd0d07a0`

**Evidence mode:** repository read-only inspection plus documentation edits

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Evidence semantics

This index links evidence used to design the R7 contract. Source/test references mean the file was
inspected; R7A did not rerun application tests. Historical evidence does not establish current
production data or authorization.

## 2. Git lineage evidence

Preflight read-only commands all exited `0`:

| Command/predicate                                      | Result                                     |
| ------------------------------------------------------ | ------------------------------------------ |
| `git rev-parse HEAD` on source branch                  | `64e208acbaf1091ae143f901251096dc058ca6cd` |
| local/upstream/remote source SHA comparison            | all equal to `64e208ac...`                 |
| `git rev-list --left-right --count @{upstream}...HEAD` | `0 0`                                      |
| `git status --short --branch` and untracked inspection | clean                                      |
| `git merge-base --is-ancestor 38f0cf3... 64e208ac...`  | true                                       |
| non-documentation diff from application SHA            | `0` paths; documentation-only R6 closeout  |
| create `codex/renovation-r7a`                          | exact `64e208ac...`                        |

Final local/upstream/remote equality, divergence, clean worktree and final SHA are recorded after the
documentation commit/push and in the final handoff; a file cannot contain its own commit SHA.

## 3. Authoritative contract sources

- [`docs/PRODUCT.md`](../../PRODUCT.md) — Owner-only CatalogueMedia and manual/factory parity;
- [`docs/DOMAIN_MODEL.md`](../../DOMAIN_MODEL.md) — CatalogueMedia, illustration graph, selection,
  decisions and publication;
- [`docs/ARCHITECTURE.md`](../../ARCHITECTURE.md) — processing, external/storage boundaries and
  publication projector;
- [`docs/SECURITY.md`](../../SECURITY.md) — role, rights, private-media, provider and DTO controls;
- [`ADR-R1-001`](../adr/ADR-R1-001-catalogue-governance.md) — current Owner/Reviewer authority;
- [`ADR-R2-001`](../adr/ADR-R2-001-catalogue-media-publication-boundary.md) — layered fail-closed
  publication;
- [`ADR-R2-002`](../adr/ADR-R2-002-independent-item-media-publication.md) — exact per-item checkpoint
  and safe replacement;
- [`ADR-R2-003`](../adr/ADR-R2-003-owner-quick-publish.md) — exact durable Owner intent pattern;
- [`ADR-R2-004`](../adr/ADR-R2-004-durable-selective-batch-publication.md) — bounded execution and
  mixed-result pattern;
- [`docs/CATALOGUE_OWNER_WORKSPACE.md`](../../CATALOGUE_OWNER_WORKSPACE.md) — manual workflow;
- [`docs/CATALOGUE_ILLUSTRATION_REVIEW_WORKSPACE.md`](../../CATALOGUE_ILLUSTRATION_REVIEW_WORKSPACE.md)
  — protected review/readiness surfaces;
- [`docs/CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md`](../../CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md)
  — versioned current QA visual standard.

## 4. Runtime source evidence

### Factory/research/recovery

- `backend/src/scale_model_collection/catalogue_illustration_factory.py` — `build_plan`,
  `record_research_dossier`, `generation_gate_for_job`, `import_generated_candidate`, reconciliation,
  campaign selection and `record_campaign_review`;
- `backend/src/scale_model_collection/catalogue_illustration_factory_cli.py` — complete CLI and
  preview/apply behavior;
- `backend/src/scale_model_collection/catalogue_illustration_research.py` — typed dossier and
  generation packet;
- `backend/src/scale_model_collection/catalogue_illustration_backfill.py` — discovery and
  reference-artifact checkpointing;
- `backend/src/scale_model_collection/catalogue_illustration_resolution.py` — identity rules;
- `backend/src/scale_model_collection/catalogue_illustration_visual_standard.py` — exact raster/QA;
- historical POC/revision/R4/reaudit modules listed in the source inventory.

### Current media/publication

- `backend/src/scale_model_collection/api/catalogue_media.py`;
- `backend/src/scale_model_collection/catalogue_media.py`;
- `backend/src/scale_model_collection/catalogue_media_review.py`;
- `backend/src/scale_model_collection/api/catalogue_illustration_review.py`;
- `backend/src/scale_model_collection/api/catalogue_media_audit.py`;
- `backend/src/scale_model_collection/catalogue_quick_publish.py` and API;
- `backend/src/scale_model_collection/catalogue_batch_publication.py` and API;
- `backend/src/scale_model_collection/catalogue_provenance.py`.

### Worker and schema

- `backend/src/scale_model_collection/jobs.py` — durable job dispatch/handlers;
- `backend/src/scale_model_collection/worker.py` and `worker_ops.py` — heartbeat/drain/operator
  visibility;
- `backend/src/scale_model_collection/models.py` — CatalogueMedia, illustration job/plan/reference/
  attempt, selection, suitability, publication, Quick Publish, batch, BackgroundJob and AuditEvent.

## 5. Migration evidence

| Revision        | Path                                                                          | Evidence used                                       |
| --------------- | ----------------------------------------------------------------------------- | --------------------------------------------------- |
| `20260905_0020` | `backend/alembic/versions/20260905_0020_catalogue_media.py`                   | CatalogueMedia/derivatives/rights/status foundation |
| `20260913_0021` | `backend/alembic/versions/20260913_0021_catalogue_illustration_factory.py`    | job/item plan/reference/attempt graph               |
| `20260915_0022` | `backend/alembic/versions/20260915_0022_illustration_correction_cycles.py`    | historical correction/attempt capacity              |
| `20261004_0041` | `backend/alembic/versions/20261004_0041_worker_reliability.py`                | job leases/retries/worker state                     |
| `20261027_0062` | `backend/alembic/versions/20261027_0062_catalogue_item_media_publication.py`  | independent item publication                        |
| `20261028_0063` | `backend/alembic/versions/20261028_0063_catalogue_media_quick_publish.py`     | durable exact Owner intent pattern                  |
| `20261028_0064` | `backend/alembic/versions/20261028_0064_catalogue_media_batch_publication.py` | bounded batch pattern                               |
| `20261029_0067` | `backend/alembic/versions/20261029_0067_catalogue_media_audit_order_index.py` | bounded media audit                                 |
| `20261031_0071` | `backend/alembic/versions/20261031_0071_incoming_message_policy.py`           | repository sole-head checkpoint inherited by R7A    |

No migration command or database connection was used in R7A.

## 6. Test-contract evidence

Inspected, not executed:

- `backend/tests/integration/test_catalogue_illustration_factory_integration.py` — planner/import
  idempotency, candidate no-auto-approval and historical campaign behavior;
- `backend/tests/unit/test_catalogue_illustration_factory.py` and CLI test — rights/retry/campaign
  rules and preview/apply;
- research, visual-standard, backfill, revision, R4 and reaudit unit tests;
- `backend/tests/integration/test_catalogue_media.py` — Owner/Reviewer roles, manual generated
  candidate without factory, rights, processing, safe replacement and publication;
- `backend/tests/integration/test_catalogue_quick_publish.py` — durable exact Owner intent;
- `backend/tests/integration/test_catalogue_batch_publication.py` — bounded exact batch;
- `backend/tests/integration/test_worker_reliability.py` — leases, retries, restarts, redaction and
  bounded visibility;
- Catalogue media audit, Angular service/component and `frontend/e2e/catalogue-media.spec.ts` for
  current protected surfaces.

## 7. Manifest evidence

Read-only SHA-256 values:

| Path                                                             | SHA-256                                                            | Authority                                   |
| ---------------------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------- |
| `reference/catalogue/illustration-factory-v1.json`               | `5a2175d7aa702b787fb332519ecf28cfa9e1d659b3ba62442e5001b7468e4909` | historical/source-controlled planning input |
| `reference/catalogue/illustration-production-evidence-v1.json`   | `659ca81a6498d7ff3221153b33247dc31e2580c97c8bc460f94f23bdef75b53e` | historical sanitized evidence               |
| `reference/catalogue/illustration-mvp-canary-v1.json`            | `e0575971907e30b76a6acb7ace880a687049e6f01d4b4f60875326be7f69c738` | historical canary                           |
| `reference/catalogue/illustration-poc-v1.json`                   | `6fa4580895bb56b5822db21f206b221e205e4ac6e1cb3c129ec289b9fadd046e` | obsolete POC evidence                       |
| `reference/catalogue/catalogue-illustration-style-audit-v1.json` | `af431895c11931e9582c0981cadf3b7ee839578d8a66dce689fa375f8e349455` | historical QA calibration                   |

Ignored `artifacts/catalogue-illustration-factory/**` names were inventoried to understand retained
recovery material. No raster was opened, changed, copied, imported or added to Git. Historical
commands in `PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md` were not executed.

## 8. Documentation validation commands

| Exact command / check                                                                                              | Exit / result                                     |
| ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| `python3 scripts/check_markdown_links.py`                                                                          | `0`; `Local Markdown links are valid.`            |
| `git diff --check`                                                                                                 | `0`; no whitespace errors                         |
| `frontend/node_modules/.bin/prettier --check $(git status --porcelain=v1 \| cut -c4- \| tr '\\n' ' ')`             | `0`; all 19 changed Markdown paths formatted      |
| shell loop requiring all 19 state entities, 13 workflow terms, six classification values and eight evidence labels | `0`; `R7 contract completeness checks: PASS`      |
| `git status --porcelain=v1 \| cut -c4- \| awk '$0 !~ /^docs\\// {print}'`                                          | `0`; no output, all changed paths under `docs/**` |
| `find docs -type f (raster extensions) -newermt '2026-11-01 00:00:00'`                                             | `0`; `new_doc_raster_count=0`                     |

The initial staged `git diff --cached --check` for contract commit `937a3b0...` returned `2` for
Markdown hard-break trailing spaces in three new headers. The shell command did not stop before the
commit. The closeout change replaces those hard breaks with blank-separated paragraphs; the final
cumulative diff check is the authoritative gate. `git show --check 937a3b0...` remains a retained
read-only reproduction of the intermediate issue.

An initial diagnostic completeness loop exited `1` because it searched the single-line phrase
`external or interactive render` while Prettier wrapped that exact phrase across two Markdown
lines. The check was corrected to require `external` and `interactive render` independently; no
contract content changed to satisfy the harness. The final loop above exited `0`.

The first cumulative gate invocation also stopped at Prettier because zsh passed a newline-delimited
`changed` variable as one filename. It changed no file. The final invocation pipes
`git diff --name-only 64e208ac...HEAD` through `xargs`; it checks all 19 documentation paths and
exits `0`.

Final local/upstream/remote SHA equality, divergence `0/0` and clean worktree are recorded only after
commit/push. No application gate is claimed.

## 9. Negative evidence and unverified facts

- no provider/image-generation/research call;
- no database connection or mutation;
- no storage access or mutation;
- no factory/candidate/import/upload/review/publication command;
- no application/backend/frontend/schema/migration/dependency/lockfile edit;
- no raster/media artifact created;
- no production credential or access;
- current production SHA/data/media/factory/storage/provider configuration remains `NOT TESTED`;
- actual future service authority, schema, pilot and cleanup remain **[requires implementation]**;
- provider terms and uncertain rights cases remain **[requires qualified legal review]**.

## 10. Owner decisions already binding

1. R7 is included in the next accumulated release.
2. Manual upload remains an equal full fallback but does not replace R7.
3. Backend does not call a generator; render uses external/interactive handoff.
4. Reviewer is read/recommend only; Owner alone controls product/publication state.
5. Service/worker receive minimal deny-by-default authority and no Owner-equivalent credential.
6. Private media, personal data and production credentials never enter provider packets.
7. Live provider/generation calls do not run in CI.
8. No candidate becomes public automatically.
9. Bounded attempts, deterministic manifests, idempotency, cancellation, cleanup, rollback and
   audit are mandatory.
10. R8 does not start before implemented R7 receives independent cumulative acceptance.
