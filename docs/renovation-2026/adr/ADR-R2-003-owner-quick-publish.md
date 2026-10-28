# ADR-R2-003 — Owner Quick Publish Orchestration

**Status:** Owner-approved target contract; implementation proposed for a separately authorized
R2B.2C package and not implemented by R2B.2B Polish

**Decision date:** 2026-10-28

**Extends:** ADR-R2-002. It changes the number of Owner interactions, not the five fail-closed
domain layers, public projection, role matrix or historical evidence.

## Context

The normal guided path deliberately exposes upload → technical approval → selection → suitability
→ publication as separate Owner actions. That remains useful when a candidate needs deferred or
comparative review. It is needlessly repetitive when Owner Admin personally prepared the image,
checked it before upload and wants the system to complete the same protected operations after
technical processing.

The required UX therefore offers two explicit choices beside the same rights/provenance form:

- **Save and publish** — create one durable Owner-authorized Quick Publish intent;
- **Save as candidate** — keep the present deferred-review path with no automatic decisions.

Quick Publish is not a factory run, bulk approval, weaker publication rule or browser-side chain of
privileged requests.

## Decision

One authenticated Owner action may authorize the complete exact-item image workflow. The server
must persist that authorization before upload/finalize and, after mandatory technical processing,
orchestrate the existing domain operations without another Owner click:

1. validate and process the untrusted file and create required derivatives;
2. record technical approval for the exact processed bytes;
3. append the exact active selection;
4. append `suitable` for that selection fingerprint;
5. obtain and revalidate the exact per-item publication fingerprint;
6. append the independent item publication checkpoint;
7. verify that the public Catalogue DTO names that media and that its allowed derivative is
   retrievable.

Each operation remains a distinct domain fact with its normal identifiers, actor, timestamps,
fingerprints and audit evidence. The orchestration may reduce interaction count, but it may not
collapse the domain model or set several columns as an unaudited shortcut.

If the Catalogue record itself is still a draft, the UI must say plainly whether **Save and
publish** also authorizes publication of the exact current record version. That authorization must
be stored explicitly and bound to the item lock version. The system may never silently publish
changed model facts merely because an image intent exists.

## Durable authorization boundary

The browser must not remain open and must not replay Owner endpoints on a timer. R2B.2C should add a
durable, item-scoped intent with at least:

- intent ID, Owner actor ID, Catalogue item ID and media submission ID;
- immutable rights/provenance declaration fingerprint and uploaded-object identity;
- expected item lock version, active-selection identity and latest item-publication event;
- whether exact record publication was visibly authorized;
- idempotency/request key, current orchestration state and bounded failure code;
- one append-only result per attempted domain step and the final public-verification result.

The existing `BackgroundJob` lease/idempotency machinery can execute the work, but its encrypted
payload and coarse job status are not by themselves a user-visible authorization/history model.
R2B.2C must decide whether to add an intent table plus step records or an equivalently durable
projection before implementation. Any schema change is additive and local-test-only until a future
release is separately authorized under OPS-01.

A worker acts only on one valid pending intent. It receives no general Owner session or broad
Catalogue authority. Domain events identify the Owner who authorized the intent and the narrow
system executor that performed the step.

## Concurrency, retries and failure

The intent is optimistic and exact:

- technical processing binds the authorization to the finalized object and resulting checksum;
- approval, selection and suitability bind that checksum and their current review fingerprints;
- record publication, if authorized, binds the saved item lock version;
- item publication binds the latest exact readiness fingerprint and prior publication event.

Any unrelated selection, rights/moderation change, item edit, revocation or publication change that
invalidates the recorded expectations stops the intent as `stale`. The orchestrator must not fetch
new state and silently broaden the old authorization.

Retries are idempotent per intent and per step. They may resume a step already proven to have
succeeded, but may not append duplicate selection, suitability or publication events. Permanent
file, rights, derivative or readiness failure stops the workflow. Earlier valid evidence remains in
history; no false rollback or deletion is attempted.

For replacement, the currently eligible public image remains available under ADR-R2-002 until the
new exact checkpoint succeeds. A failed or stale Quick Publish intent therefore cannot cut over to
an unready candidate or remove the valid old public image.

## Honest status and public verification

The protected status projection must distinguish at least `awaiting_upload`, `processing`,
`advancing`, `stale`, `blocked`, `failed`, `verification_failed` and `published`. It must expose a
short user-facing reason plus the detailed evidence already available to Owner.

The UI may report **Image published** only after all of the following agree:

- the item publication event was appended successfully;
- the real public item DTO selects the expected media ID and allowed content kind;
- the public derivative is retrievable and corresponds to that projection.

If the checkpoint exists but DTO/derivative verification fails, the result is not success. The UI
states that publication was recorded but public verification failed and offers a safe retry of
verification, not another blind publication.

## Role and privacy boundary

- Only Owner Admin can create or retry a Quick Publish intent.
- Reviewer remains read-only and Guest/Ordinary User receive no protected intent or evidence.
- Public DTOs remain unchanged and expose neither originals, object keys, rights evidence, intent
  payloads nor actor data.
- Personal `CollectionItem` photos remain outside this workflow.
- No factory endpoint, generation job, auto-approval policy or autonomous publication is involved.

## Proposed bounded R2B.2C

R2B.2C should implement only the single-item manual-upload case:

- the two Owner choices and truthful asynchronous status in the existing model editor;
- durable Owner intent, narrow worker orchestration, exact locking/fingerprints and audit evidence;
- safe replacement and idempotent recovery;
- role/security, malformed-file, rights, stale/concurrent mutation and partial-step regressions;
- one real isolated upload → worker → public DTO/derivative browser/API acceptance in RU/EN and
  supported narrow viewports.

It must not add batch selection, start R2C, run the factory, change Reviewer rights, mutate real
Catalogue data or deploy. R2B.2B Polish records this contract only; it contains no Quick Publish
code, endpoint, migration or automatic mutation.
