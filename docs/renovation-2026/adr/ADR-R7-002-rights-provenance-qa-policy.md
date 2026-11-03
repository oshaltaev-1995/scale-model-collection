# ADR-R7-002 — R7 rights, provenance and QA policy

**Date:** 2026-11-03

**Status:** implemented locally; candidate for independent acceptance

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

### QA

Technical QA is a bounded worker operation over one `accepted_for_qa` result. It checks the exact
stored bytes, checksum, decoded single-frame raster type/dimensions and the exact sealed packet's
media-type/byte/width/height constraints. Evidence records ruleset/tool/policy versions, bounded
checks and a canonical checksum. A rerun is a successor.

Factual/visual evidence is positive-schema and binds exact subject, packet, instructions,
references and result. R7E permits only:

- a deterministic stub guarded to the `test` runtime and test model version; or
- a bounded protected operator-evidence reference.

No live model/provider call exists. Missing, failed, ambiguous, stale or superseded evidence cannot
complete an attempt or satisfy R7C.

### Receipt key separation

R7 receipt HMAC uses a versioned domain-separated subkey derived from the configured payload-key
root. The domain includes a fixed R7 receipt label and key version. R7 code does not use the root
directly as the receipt key, and neither key nor receipt token is exposed in provider bundles,
status, CLI output or evidence. Root rotation intentionally changes the derived key; deterministic
restart with the same root/version preserves it.

## Database enforcement

Additive migration `20261103_0074`:

- adds nullable R7E fields so historical incomplete rows remain preserved but ineligible;
- adds immutable `r7_legal_review_cases`;
- adds exact packet/result/QA binding and run-version fields;
- enforces actor-family/evidence shape on new R7E evidence;
- prevents direct-SQL handoff dispatch and attempt completion from bypassing current rights/QA;
- retains ordinary DELETE and zero-UUID fences and adds them to legal-review rows.

There is no permissive backfill and no historical row rewrite.

## Consequences and non-goals

R7D export and R7C registration now fail closed on legacy/incomplete rights, stale source/rights,
open legal review and stale/failed QA. Manual CatalogueMedia upload remains independent and uses
the same later Owner moderation/selection/suitability/publication boundaries.

R7E adds no participant/public API, frontend, research/provider call, Reviewer recommendation,
Owner moderation, automatic registration, publication, pilot, release or deployment. Provider
terms, broader licences, legal resolution and retention policy still require qualified review.
