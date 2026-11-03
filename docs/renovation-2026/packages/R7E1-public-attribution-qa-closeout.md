# R7E.1 — Public attribution projection and QA completeness closeout

**Date:** 2026-11-03

**Status:** `R7E.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7e1`

**Exact R7E base:** `11c2efc3d01ce8821eed4c6687d6d82eec2cf6c6`

**RED commit:** `05b9ce511e413cfb7e8c45da0f1809ea770610ad`

**Tested application commit:** `ccfd22aff52ae807f1b9388087706b600ce947f9`

**Alembic:** sole/current `20261103_0075`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Historical disposition and bounded outcome

R7E recorded a local `PASS` at implementation `967f80e2818e3ddcc7c870ce5acfe49ec3e2cccb`.
Independent review then found that R7C always wrote `attribution_required=false` and null public
credit, the factual/visual rubric could pass on one positive finding, application completion did
not explicitly bind the result to the exact attempt, and the source-checksum description exceeded
what the checksum actually bound. Independent disposition was `NEEDS FIX`.

R7E.1 corrects only those boundaries. It does not add R7F recommendation or Owner workflow,
participant UI/API, provider calls, legal resolution, automatic product effects or publication.

## 2. Public-attribution projection

`project_r7_public_attribution()` is the single provider-neutral projection over the exact ordered
eligible rows returned by `validate_r7_packet_eligibility()`:

- public-domain and CC0-only rights sets project `false/null`;
- CC BY 4.0 contributes only the exact Owner-recorded `attribution_text`;
- credits follow packet ordinal, collapse internal whitespace, use exact case-sensitive
  deduplication and join with the stable U+0020/U+00B7/U+0020 sequence (space, middle dot,
  space);
- mixed packets expose only CC BY credit, never source URLs, canonical identifiers, rights or legal
  evidence, UUIDs, storage keys or tokens;
- empty/control-bearing/overlong credit and a combined value beyond the existing 1000-character
  `CatalogueMedia.public_attribution` limit fail closed;
- `r7-public-attribution-v1` fingerprints the policy and projection versions, exact normalized
  credits, final fields and exact rights-set fingerprint.

The projection is part of shared R7D eligibility, so an unsafe required credit blocks before
dispatch. Callers, providers, Reviewers, workers and services cannot supply or override it.

## 3. Durable R7C registration

Registration operation shape `r7c-registration-v2` stores the exact projection version,
fingerprint, required flag and public credit. Historical v1 operations remain readable but are
non-actionable and fail closed for a new effect.

R7C derives the projection before durable prepare, then revalidates the exact current source,
rights, successor, legal-blocker and attribution state inside the locked media commit. Command and
operation fingerprints bind the projection to the exact rights set. Committed-resource replay
compares the stored operation and `CatalogueMedia` fields byte-for-byte/field-for-field. A changed,
tampered or superseded projection conflicts; an interrupted or concurrent identical command
converges on one result.

`CatalogueMedia.rights_basis` remains `generated`. CC BY media now receives exact
`attribution_required=true` and approved public credit; PD/CC0 remains `false/null`. The ordinary
media worker preserves these fields. The resulting candidate remains quarantined/pending review
and inactive for existing Owner/Reviewer product-effect routes. Manual upload is unchanged and
does not depend on R7.

## 4. Complete factual/visual rubric

New ruleset `r7-factual-visual-qa-v2` requires exactly one passing finding for each code:

1. `identity_consistent`;
2. `geometry_consistent`;
3. `colour_consistent`;
4. `markings_consistent`.

Duplicate or missing mandatory findings and any non-pass mandatory outcome are rejected.
`reference_coverage_incomplete` and `visual_ambiguity` are optional blockers; when present they can
only derive `fail` or `needs_review`. Unknown/empty findings remain invalid. The protected operator
reference remains an evidence pointer, not a Reviewer/Owner decision. The deterministic stub still
runs only when `SMC_ENVIRONMENT=test`.

Evidence checksum and the downstream current-QA validator bind ruleset v2 and the normalized full
rubric. Migration `0075` adds a PostgreSQL rubric predicate and insert trigger and updates attempt
completion eligibility, so direct SQL cannot turn incomplete QA into completion. PostgreSQL checks
structural/transition invariants; documentation does not claim universal cryptographic
recomputation in the database.

## 5. Exact attempt/result lineage

`complete_attempt()` locks and loads the external result before transition and requires both
`result.job_id == attempt.job_id` and `result.attempt_id == attempt.id`. The shared validator then
requires the technical and factual rows to identify the same exact result, subject, packet and
checksums. The transition request fingerprint now includes the external-result UUID as well as both
QA UUIDs. Cross-attempt substitution fails before transition with no partial effect. The existing
database trigger remains the second line of defence.

## 6. Source checksum v2

`r7-source-reference-checksum-v2` now binds:

- job and subject-identity-version UUIDs;
- reference key and version;
- original and canonical source identifiers;
- source type and role;
- author/publisher and access date;
- normalized rights metadata and restrictions;
- retained-asset checksum and retention permission;
- checksum and rights-policy versions.

Cross-job, cross-subject, cross-key and original-versus-canonical changes are covered. New source
rows use schema version 2. Historical schema-v1 rows are preserved without permissive backfill but
cannot satisfy current eligibility.

## 7. Additive migration and compatibility

`20261103_0075` is the sole additive successor to published `0074`; `0072`–`0074` are unchanged. It
adds nullable attribution-evidence fields and constraints to registration operations, permits only
the v2 operation shape for new effect, installs the v2 factual-rubric SQL guard and tightens
attempt-completion eligibility. It does not rewrite media, registration, rights, source or QA
history.

Fresh full-chain upgrade, `0074→0075`, `0075→0074→0075`, sole head/current and Alembic no-drift
all pass. The two existing SQLAlchemy introspection warnings for `dialect_options`/`not_valid` are
unchanged.

## 8. Verification

| Gate                                 | Result                                                  |
| ------------------------------------ | ------------------------------------------------------- |
| committed RED unit                   | expected `3 failed`; nonzero exit retained              |
| committed RED PostgreSQL integration | expected `2 failed`; nonzero exit retained              |
| focused R7E.1 unit                   | `35 passed`                                             |
| new R7C attribution cases            | `6 passed`                                              |
| R7E integration isolated rerun       | `8 passed in 7.30s`                                     |
| first cumulative R7B–R7E.1 attempt   | `239 passed, 3 failed in 134.27s`; retained, not a gate |
| complete unit inventory              | `1433 passed in 6.77s`                                  |
| complete integration inventory       | `700 passed, 2 skipped in 961.57s`                      |
| complete backend                     | `2133 passed, 2 skipped`                                |
| R7 migration integration             | `2 passed in 12.40s`                                    |
| Ruff                                 | all checks passed; `516 files already formatted`        |
| mypy                                 | no issues in `187` source files                         |
| Alembic                              | fresh/round-trip/head/current/no-drift passed at `0075` |

The first cumulative attempt ended with three late worker-claim assertions returning false. It is
preserved as non-passing evidence. The affected R7E file then passed `8/8` alone, and the complete
128-file integration inventory passed in one final isolated run (`700 passed, 2 skipped`), proving
the final tree without hiding the earlier result. The two skips are existing mail-provider opt-in
tests requiring `SMC_RUN_MAIL_TESTS=1`. Existing FastAPI/Starlette `HTTP_422` deprecations appeared
twice and are unchanged.

No frontend route, component or public contract was changed; Angular, browser and screenshot gates
are not applicable. Public DTO unit coverage verifies exact approved credit and absence of storage
identity/raw evidence.

## 9. Authority, privacy and remaining limits

- Reviewer stays read/recommend-only; service/worker receives no approve, reject-with-product-
  effect, select, suitability, publish or unpublish authority.
- Registration produces no automatic approval, selection, suitability or publication.
- Provider/research/model calls, qualified legal decisions and real credentials are absent.
- Engineering validation is not legal advice; unsupported rights remain blocked for qualified
  review.
- No production state, schema, media or data was inspected or changed.

Independent acceptance remains pending. R7F requires an independently accepted R7E.1 SHA and a
separate authorization.

**R7E.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7E.1.
