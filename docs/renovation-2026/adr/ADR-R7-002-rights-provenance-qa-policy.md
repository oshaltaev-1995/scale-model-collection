# ADR-R7-002 — R7 rights, provenance and QA policy

**Date:** 2026-11-03

**Status:** R7E.1 implemented locally; candidate for independent acceptance

**Policy identifier:** `r7-rights-policy-v1`

**Applies to:** R7 generation-input evidence, handoff eligibility, QA completion and R7C
candidate registration

## Context

R7B–R7D provided immutable operation evidence, sealed packets, exact candidate registration and a
provider-neutral handoff. A historical `allowed` string was nevertheless insufficient to prove
that one exact source could be exported, transformed and used by the exact packet. QA rows also
lacked one implemented execution boundary binding stored bytes, packet constraints and immutable
factual evidence.

Software must validate engineering-policy shape without presenting that validation as legal advice.
No approved qualified-legal resolver exists in the application. Ambiguous evidence must therefore
remain durable and blocked.

R7E originally recorded a local `PASS`. Independent review subsequently found that R7C discarded
required CC BY public credit, one positive factual finding could yield an aggregate pass, exact
attempt/result identity was not checked at the application completion boundary, and the source
checksum description exceeded its actual scope. R7E.1 closes those findings without rewriting the
historical R7E result.

## Decision

### Engineering policy

`r7-rights-policy-v1` permits a generation input only when all of the following hold:

- the current immutable source version has a canonical identifier, `generation_input` role,
  bounded metadata/restrictions, policy version and recomputable checksum;
- the current immutable rights version is an exact Owner record for the job's current authorized
  active Owner and binds the source checksum;
- disposition is `allowed`, restrictions are empty and transformation use is
  `generation_and_transformation`;
- the licence identifier is `public-domain`, `cc0-1.0` or `cc-by-4.0`;
- CC BY has explicit non-empty public attribution; PD/CC0 do not carry an inconsistent required
  attribution flag;
- no source/rights successor or exact open legal-review blocker exists.

`unknown`, `unverified`, `restricted`, `forbidden`,
`legal_review_required`, custom terms and incomplete attribution fail closed. The evaluator
records bounded issue codes; it does not decide whether an ambiguous use is lawful.

### Correction and legal review

Source and rights evidence is append-only. A correction creates exactly one linear successor and
never mutates the predecessor. The current version is the version with no successor.

An ambiguous Owner intake is persisted as a blocking rights disposition and one idempotent,
immutable `r7_legal_review_cases` row. The protected projection exposes only an opaque case ID,
state, policy version and bounded issue codes to Owner/Reviewer readers. Ordinary/public reads and
all Reviewer mutations are denied.

Qualified resolution is intentionally disabled: assignee, resolver and resolution fields must
remain null and the row remains `open`. A future qualified-legal capability requires a separate
ADR, schema/API implementation and authorization. Owner, Reviewer, operator, service and worker are
not treated as qualified legal authority.

### Shared downstream gate

One validator recomputes the current exact job/Owner/item/subject, packet seal, packet and
instruction checksums, ordered source/rights membership, reference fingerprint, legal blockers and
currentness. R7D uses it before export/dispatch. R7C repeats it under lock before a new registration
and additionally requires current exact passing technical and factual/visual QA.

Historical exact R7C replay remains readable after a later terminal parent state; it grants no new
effect.

### Public attribution and registration evidence

`r7-public-attribution-v1` is derived only from the exact current eligible ordered reference rows.
Public-domain/CC0-only sets project `attribution_required=false` and null credit. CC BY 4.0 uses
only the explicit Owner-recorded `attribution_text`; multiple credits preserve packet order,
normalize whitespace, deduplicate exact values and use U+0020/U+00B7/U+0020 as the stable
delimiter. Empty,
control-bearing, ambiguous or over-1000-character output fails closed. Source URLs, identifiers,
rights/legal evidence, UUIDs, storage keys and tokens are never inferred into public credit.

The projection fingerprint binds policy/projection versions, exact normalized credits, final
fields and the exact rights-set fingerprint. R7D eligibility checks it before dispatch. R7C
registration shape `r7c-registration-v2` stores and revalidates it before durable preparation,
inside the locked media commit and on replay. Historical v1 operations remain preserved but cannot
authorize a new effect. R7 candidates remain inactive for existing product-effect routes.

### QA

Technical QA is a bounded worker operation over one `accepted_for_qa` result. It checks the exact
stored bytes, checksum, decoded single-frame raster type/dimensions and the exact sealed packet's
media-type/byte/width/height constraints. Evidence records ruleset/tool/policy versions, bounded
checks and a canonical checksum. A rerun is a successor.

Factual/visual evidence is positive-schema and binds exact subject, packet, instructions,
references and result. Ruleset `r7-factual-visual-qa-v2` requires exactly one passing finding for
each of `identity_consistent`, `geometry_consistent`, `colour_consistent` and
`markings_consistent`. Missing, duplicate or non-pass mandatory findings are rejected;
`reference_coverage_incomplete` and `visual_ambiguity` can only make the aggregate result `fail` or
`needs_review`. R7E permits only:

- a deterministic stub guarded to the `test` runtime and test model version; or
- a bounded protected operator-evidence reference.

No live model/provider call exists. Missing, failed, ambiguous, stale or superseded evidence cannot
complete an attempt or satisfy R7C.

Attempt completion explicitly loads and locks the external result, requires its exact job and
attempt identity, and binds that result UUID plus both QA UUIDs into the transition request
fingerprint. PostgreSQL retains a second structural/transition guard; it is not represented as a
universal cryptographic recomputation boundary.

### Source checksum scope

`r7-source-reference-checksum-v2` binds job ID, subject identity version ID, reference key/version,
original and canonical source identifiers, source type/role, author/publisher, access date,
normalized metadata/restrictions, retained-asset checksum/permission and policy/checksum version.
New source rows use schema version 2. Historical v1 evidence is preserved without backfill and
fails current eligibility.

### Receipt key separation

R7 receipt HMAC uses a versioned domain-separated subkey derived from the configured payload-key
root. The domain includes a fixed R7 receipt label and key version. R7 code does not use the root
directly as the receipt key, and neither key nor receipt token is exposed in provider bundles,
status, CLI output or evidence. Root rotation intentionally changes the derived key; deterministic
restart with the same root/version preserves it.

### R7F exact human-review binding

`r7-review-context-v1` reuses the shared eligibility validator and recomputes the exact current
v2 registration, job/Owner/item facts, subject, sealed packet, ordered source/rights set,
attempt/result, complete QA, public-attribution projection, CatalogueMedia content/review
fingerprint and all three derivatives. The context fingerprint is the concurrency identity for
Reviewer advice and exact Owner moderation. Registration v1 and any stale, superseded, tampered,
legal-blocked or incomplete graph are non-actionable.

Reviewer recommendations are append-only advisory evidence with a linear supersession chain. They
never alter moderation, selection, suitability, publication or storage. The existing Owner
approve/reject transaction locks and rechecks the same exact context; a recommendation is visible
but not required and never executes the Owner action. Manual CatalogueMedia without an R7
registration continues through its existing review rules.

## Database enforcement

R7E additive migration `20261103_0074`:

- adds nullable R7E fields so historical incomplete rows remain preserved but ineligible;
- adds immutable `r7_legal_review_cases`;
- adds exact packet/result/QA binding and run-version fields;
- enforces actor-family/evidence shape on new R7E evidence;
- prevents direct-SQL handoff dispatch and attempt completion from bypassing current rights/QA;
- retains ordinary DELETE and zero-UUID fences and adds them to legal-review rows.

There is no permissive backfill and no historical row rewrite.

R7E.1 additive successor `20261103_0075` leaves `0072`–`0074` unchanged. It adds nullable exact
attribution-projection evidence and v2 registration constraints, a PostgreSQL v2 factual-rubric
predicate/insert guard and tightened attempt-completion eligibility. It rewrites no historical
source, rights, QA, registration or media row. The sole/current head is `20261103_0075`.

## Consequences and non-goals

R7D export and R7C registration now fail closed on legacy/incomplete rights, stale source/rights,
open legal review and stale/failed QA. Manual CatalogueMedia upload remains independent and uses
the same later Owner moderation/selection/suitability/publication boundaries.

R7E/R7E.1 add no participant/public API, frontend, research/provider call, Reviewer recommendation,
Owner moderation, automatic registration, publication, pilot, release or deployment. R7F adds only
the protected Reviewer/Owner human-review surface above; it adds no provider call, legal
resolution, automatic product effect, schema change, pilot, release or deployment. Provider terms,
broader licences, legal resolution and retention policy still require qualified review.
