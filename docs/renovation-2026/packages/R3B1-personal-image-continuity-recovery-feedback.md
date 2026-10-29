# R3B.1 Personal Image Continuity, Recovery & Truthful Feedback

**Date:** 2026-10-29

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3b` at
`8c1b5518733423064f394ab7263d4440204fd560`

**Tested application code:** `9006e012b081c96d9da3ff196ace07b2788a3ecb`

**Package branch:** `codex/renovation-r3b1`

**Alembic:** unchanged sole head `20261029_0067`; no drift

## Boundary

R3B.1 corrects continuity and feedback defects found by independent review of R3B. It does not
change the accepted source order, Catalogue publication policy, private-media pipeline, public or
share DTOs, or the meaning of a physical `CollectionItem`. No schema, cache, second media system,
Navigator, multi-Collection scope, Analytics or broad R3C workspace work was added.

Here, **personal owner** is the authenticated owner of the physical item. It is not the global
Catalogue Owner Admin role.

## Owner presentation clarification

The R3B.1 Owner Addendum narrows presentation without deleting evidence:

- research/reference URLs, prompts, evidence notes, rights basis and authoring/review workflow stay
  in the existing protected administrative domain and are not added to personal Collection, Home,
  search or item-image presentation;
- ordinary OMA `own_work` or `generated` artwork keeps the existing
  `attribution_required=false` default and receives no inferred credit from internal provenance;
- Collection/Home/search cards do not repeat universal “personal photo / Catalogue photograph /
  Catalogue illustration” captions;
- item detail uses a quiet **From Catalogue / Из каталога** indication and the existing accessible
  information disclosure to explain that the image is a shared model reference rather than a photo
  of the collector's physical item;
- only a media row whose existing contract explicitly records `attribution_required=true` renders
  its allowlisted `public_attribution`, compactly and outside the artwork;
- no historical attribution flag, real Catalogue record, source evidence or publication decision
  is rewritten.

The additive owner DTO already excluded internal authoring provenance, so no new privacy mechanism
or public API change was needed.

## Corrections

### Authoritative mutation responses

The existing successful item mutations now use the same owner image projector as the owner detail
read. This covers create, Catalogue link/unlink, overview update, holding-role change,
archive/unarchive and soft-delete/restore responses. A successful save can no longer serialize an
uncomputed projection as `display_image=null` and temporarily remove a valid Catalogue fallback.

The response is resolved after the mutation transaction and patches no unrelated client draft
facts. Ownership and existing mutation business rules remain unchanged.

### Confirmed deletion and source changes

When the current ready personal media disappears from the authoritative media list, the client
invalidates that source immediately. While the replacement projection is loading it shows a compact
updating state; on failure it shows a truthful error with bounded explicit Retry. The deleted photo
is never reused as the current hero. A later successful read restores the eligible Catalogue image
or the confirmed placeholder.

Item, Catalogue-link, source, media, URL and expiry identity fence delivery recovery. Late callbacks
from an unlinked or older source cannot revive it.

### List/Home recovery

Collection and Home recovery now distinguish `in-flight`, `completed` and `exhausted`. Success,
failure and completion are fenced by request generation and the exact visible source revision.
Duplicate Home occurrences share one compatible recovery; a successful result reaches Recent and
Search and clears their shared failure state. Duplicate browser error events do not spend another
attempt while a recovery is in flight.

There is at most one automatic refresh per source revision. Collection/detail expose explicit
Retry; Home keeps the compact unavailable state and the existing route to item detail instead of
adding card controls or a renewal loop.

### Current upload feedback

Upload feedback tracks exact media IDs from the active upload attempt. Historical failed rows stay
visible and actionable but cannot make a later ready upload report failure. A mixed batch reports
ready, failed and not-uploaded counts for that attempt only. Processing state remains independent
from the currently usable display image.

## Privacy and compatibility

- Guest remains `401`; a foreign owner still receives the neutral owner-resource denial and cannot
  obtain another account's private read grant.
- Owner DTOs and browser content expose no storage keys, originals, rights evidence, internal
  generation/reference provenance or operation payloads.
- Catalogue fallback stays display-only and never becomes a private gallery member or mutation
  target. Private photos remain excluded from public Catalogue/profile/share projections.
- Eligible Catalogue photograph/prototype behavior, stale publication fail-closed behavior and
  real merge-to-survivor projection are covered without changing ADR-R2 publication rules.
- Existing Catalogue and private-media history is preserved. There is no data backfill or mass
  attribution update.

## Verification summary

- baseline focused frontend regressions reproduced `4 failed / 96 passed` before the fixes;
- final focused Angular: `3` files / `106` tests;
- final full Angular: `93` files / `594` tests;
- focused PostgreSQL R3B.1: `5 passed`; affected Collections/private-media/R3B.1 set with the
  isolated S3 flag: `32 passed`;
- Ruff, affected mypy, Angular lint, changed-file Prettier and RU/EN parity (`3,596 / 3,596`) pass;
- optimized localized web and native builds pass with unchanged hard budgets;
- real isolated PostgreSQL + Garage + worker + API + Angular/Playwright: `1/1` passed. It covers
  ordinary overview save, delete-last restoration, injected delivery failure/retry, retained old
  failed upload followed by a ready upload, foreign-account read-grant denial and public DTO
  sentinels;
- fixture verification found two Catalogue publications plus three private media rows (one active,
  one failed) before exact cleanup; cleanup removed all three rows' `17` targeted objects;
- sole Alembic head remains `20261029_0067`; `alembic check` reports no operations.

The current relevant set ran with the isolated S3 flag and the real scenario used Garage. The full
accumulated storage-security suite was not rerun; R3B.1 does not claim that every S3-gated test ran.

## Known limitations and stop

- A short-lived signed URL already delivered to an authorized browser is not instantly revoked;
  subsequent authoritative reads and UI source identity fail closed.
- The repository-wide Prettier command still reports the two inherited unchanged files listed in
  the run report. Every R3B.1 frontend source passes its changed-file check.
- Existing initial-bundle/component warning budgets remain; no hard budget failure was introduced.
- Broader photo-workspace/navigation continuity remains R3C. Navigator, selected-Collection scope,
  Analytics, R6 design work and production release remain separately authorized.

Stop after the R3B.1 documentation commit and normal branch push. No PR, main merge, deployment,
factory execution or automatic R3C is part of this package.
