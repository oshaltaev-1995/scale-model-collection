# R7H.1 — Versioned packet evidence modes

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h1-r7h-rerun`

**Historical R7H checkpoint:** `0b46fd19cef9e820e1d8f70d564c17960fec5fe4`

**Committed RED:** `dcd4656a78f82c122c17b8b9d309b72a2d44426c`

**Implementation/tested source:** `8848b10b94c35e941add3fec18c45551a81d2607`

**Schema:** additive sole/current head `20261108_0077`

**Status:** `R7H.1 LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING`

## 1. Bounded correction

R7H remains historically `NEEDS FIX`: its mandatory P2 stopped before handoff because the
accepted text-only contract allowed no visual input while the prior packet seal required at least
one reference membership. R7H.1 does not rewrite that run. It adds the missing explicit evidence
boundary while preserving the accepted licensed-reference path byte-for-byte.

Every packet now records immutable version-1 state for exactly one mode:

- `licensed_visual_conditioning`: one or more contiguous, current, rights-qualified
  `generation_input` memberships; the existing visual fingerprint algorithm is unchanged;
- `research_grounded_text_only`: zero memberships, no supplied pixels or external-reference
  declaration, and one exact bounded factual dossier; or
- `owner_guided_visual_reconstruction`: zero OMA-managed memberships, no platform-supplied pixels,
  one exact factual dossier and one exact Owner attestation. Only the interactive/manual handoff
  accepts this mode.

The legacy-named `reference_set_fingerprint` column remains the sealed packet-evidence fingerprint.
Its visual semantics are unchanged; nonvisual modes use distinct domain-separated canonical
fingerprints. Mode changes require a new packet because all evidence fields are immutable.

## 2. Exact evidence bindings

The factual dossier binds the packet UUID/checksum, subject identity UUID/fingerprint, current
CatalogueItem facts fingerprint, target granularity/view and five non-placeholder required facts.
The Owner-guided attestation additionally binds the current authorized Owner, dossier, exact item
facts, one-or-two scarce-reference declaration, bounded uncertainty and the four explicit
responsibility/no-retention/no-clearance/new-rendering declarations.

Python and PostgreSQL independently validate and fingerprint both records. Current item facts and
non-superseded subject identity are required at seal and eligibility. Unknown modes/versions,
nonvisual membership, incomplete/mismatched evidence and stale facts fail closed. The sanitized
nonvisual handoff recursively rejects URLs, retained assets, reference bytes, storage locators and
private-media markers.

Owner-guided evidence is not an `allowed` rights disposition and is not qualified legal review.
It records an Owner-controlled external/manual operation in which OMA VERSTAS supplies or retains
no third-party pixels. Text-only evidence states that no third-party reference pixels are used.
Both modes still require exact result receipt, technical QA, factual/visual QA, candidate
registration, ordinary CatalogueMedia processing and later explicit human review. Neither mode
approves, selects, marks suitable, publishes or revokes anything.

## 3. Migration contract

Migration `20261108_0077` succeeds `20261103_0076` and:

- adds the explicit evidence mode/version, pixel/declaration flags, dossier and attestation fields;
- backfills every existing assembling or sealed packet as `licensed_visual_conditioning` without
  changing its packet JSON/checksum or reference fingerprint;
- removes temporary server defaults so direct SQL must state the evidence shape;
- adds shape/checksum constraints, mode-aware fingerprint and evidence validators, and aligns the
  seal, eligibility and lineage functions;
- leaves the old visual fingerprint helper in place; and
- blocks downgrade when a nonvisual packet exists instead of discarding or reinterpreting it.

Fresh head, data-bearing `0076 -> 0077`, empty compatible downgrade/re-upgrade, current/head and
Alembic drift checks pass. No migration `0072`–`0076` was edited.

## 4. Compatibility and authority

The current role matrix is unchanged. Only a current authenticated Owner can seal the exact
packet; Reviewer remains read/recommend-only; service/worker authority remains allowlisted; the
external handoff has no database or product authority. Licensed visual rights predicates,
candidate registration, CatalogueMedia quarantine/processing, public DTO privacy, manual upload,
Quick Publish, batch/campaign and durable R7G–R7G.4 recovery/retention remain intact.

Focused exact-mode pipelines reached processed `CatalogueMedia.status='pending_review'` for all
three modes. They created no approval, selection, suitability, publication or public projection.

## 5. Phase-A evidence and boundary

- committed historical-schema RED: `3 failed` for the expected empty-reference, missing SQL
  function and missing-column witnesses;
- R7H.1 focused/migration/handoff: `29 passed / 1 explicit S3 opt-in skip`;
- R7G–R7G.4: `129 passed / 1 explicit S3 opt-in skip`;
- cumulative R7B–R7H.1: `424 passed / 4 explicit S3 opt-in skips`;
- manual/public/Quick Publish/campaign: `86 passed / 2 inherited warnings`;
- Ruff and mypy (`192` source files): pass;
- schema/current/head/no-drift and zero post-test R7/media/background rows: pass.

Frontend source, dependencies and lockfiles are unchanged. The accepted R7G.4 frontend result is
therefore inherited; it is not rerun as correction evidence. Production and live providers were
not accessed or tested.

The Owner authorized a fresh full P1–P8 R7H rerun only after this correction checkpoint was frozen.
That pilot is a separate Phase-B evidence package and may not change application/domain/schema
source. Independent acceptance of this correction remains pending.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
