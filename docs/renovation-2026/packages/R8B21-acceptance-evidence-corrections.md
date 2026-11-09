# R8B2.1 — acceptance-evidence corrections

## Boundary

R8B2.1 corrects only the independently identified acceptance-evidence gaps in R8B2. The immutable
tested application remains RC1 `081f41ea33e1694366652384b61279c0e219fff6`; the materials branch
`codex/renovation-r8b2-1` starts at exact R8B2 materials SHA
`85ba10b11ed4bfdcb23a3ffb7c24e4fa9c793bc0`. Application, application tests, dependencies,
migrations and release tooling are unchanged.

The historical R8B2 local `PASS` and its archive remain immutable. Independent review classified
that package as `NEEDS FIX (acceptance evidence)`, not as an established RC1 application defect.

## Corrections

- Publicity is exercised as 11 ordered single-setting states on one entity graph. Guest and a
  second participant each request the canonical profile, Collection, item and same existing share
  link after every state: 88 observed requests. Expected values are declared before mutations.
- DTO allowlists come from the frozen RC1 serialization models, not from the observed object.
  Unknown nested object, array-element and Owner fields plus a marker inside a string are rejected;
  ordinary text containing `generation` remains valid.
- Wishlist insertion is verified in Wishlist after UI action and compared with a settled, paged
  Unified Saved aggregate before/after. Community-OFF proves the exact neutral Post relationship,
  absence of content/link/target identity, exact removal and empty reload.
- The historical selective-batch preview failure is retained. A semantic runner then performs the
  real one-confirmation batch (`1 published / 1 already current / 1 blocked`). A Reviewer builds a
  valid preview/fingerprint/payload and receives `403`; batch/result/publication row hashes remain
  byte-for-byte equivalent before and after.
- Real Quick Publish candidate/reload and safe-replacement cases pass `2/2`. Five recovery
  presentations use substituted responses and are labelled `presentation-only`; they assert the
  current RC1 headings, available actions and narrow-screen overflow.
- Global Images and History are queried by exact item and media IDs. The publication event source
  ID is matched to the same event in the item Timeline.

## R7 authority clarification

The official R7 CLI in the original R8B2 run was invoked by Codex after Oleg explicitly delegated
command execution. The real worker accepted the result. Role probes and later Catalogue operations
used application ASGI transport.

The authority boundary follows the frozen contract and source:

- recommendation requires a current active Reviewer;
- R7 candidate approve/reject requires the current active Owner authorized for that exact R7 job;
- selection, suitability, publication and revocation are later ordinary Owner Catalogue endpoints
  with their own current-state/fingerprint checks, not continuations of the exact-job Owner guard.

Accordingly, the original other-Owner `404` proves the task-bound R7 review denial only. It is not
claimed as a denial from a later, different Catalogue endpoint. Counter snapshots are described as
after registration, after the combined recommendation plus task-bound Owner approval stage, and
after separate Catalogue effects. No standalone post-recommendation counter snapshot is claimed.

## Acceptance boundary

R8B2.1 does not rerun R7, the full backend/frontend/build gates or create another release
candidate. Success means `LOCAL PASS / INDEPENDENT ACCEPTANCE PENDING`. Production is
`NOT TESTED / NOT DEPLOYED`; the next Phase-B block remains separately gated.
