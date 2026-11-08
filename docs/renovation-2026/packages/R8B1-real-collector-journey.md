# R8 Phase B, block 1 — real collector journey

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Accepted material base:** `0dbc703424636dda8fd1289ea7e410d78f087755`  
**Branch:** `codex/renovation-r8b1`  
**Date:** 2026-11-08  
**Scope:** local integrated acceptance only; no RC1 application change

## Outcome under test

This package checks whether an ordinary collector can complete the six bounded journeys identified
by the accepted [R8B surface handoff](../design/R8B-surface-handoff.md):

1. guest Catalogue discovery, invitation, verification, sign-in and the first empty Collection;
2. two physical items, Catalogue-image fallback, personal-photo priority and private delivery;
3. independent editing, unsaved-draft decisions and truthful list/detail return context;
4. one/selected/All Collection Navigator and Analytics with strict ownership and currency meaning;
5. recoverable removal of a mistaken physical item;
6. a genuinely offline local Collection and Portable round trip with a non-first primary photo.

The package is acceptance evidence, not a product-fix package. RC1 is mounted from a clean exact
worktree. The runner, Compose override, report and evidence live only on the materials branch or in
the ignored evidence directory.

## Environment and authority

- Isolated PostgreSQL, FastAPI, Garage, worker, Mailpit and optimized Angular application.
- Chromium through Playwright at CSS widths 1440, 768, 390 and 320. These are browser viewports,
  not physical devices.
- Guest plus two distinct ordinary Closed Alpha participants. Owner authority is used only to seed
  an exact invitation or synthetic Catalogue fixture.
- `SMC_CLOSED_ALPHA_ENFORCED=true`; local mail never leaves Mailpit.
- Synthetic fixture IDs and exact object keys only; no production, live provider, registry,
  production migration or real user/Catalogue mutation.

## Evidence method

Existing real-stack Playwright scenarios are reused where their contract exactly matches the
journey. Two external runners cover invitation/Mailpit and true offline Portable continuity. The
source RC1 scenarios remain untouched. Where an inherited test assertion itself was too broad or
nondeterministic, a Git-archive runner changes only that assertion and records the exact diff and
SHA-256 beside the raw original failure.

Every story records visible UI, authoritative API/database/storage behavior and access boundaries.
Representative originals were inspected at source resolution. The archive contains raw logs,
runner outputs, screenshot hashes, cleanup evidence and committed documentation snapshots.

## Acceptance boundaries

Block 1 may be `PASS`, `PARTIAL` or `NEEDS FIX` independently. It does not close all of Phase B.
The following remain separate:

- social/admin and R7 operator journeys;
- full route/action traversal;
- whole-product visual and accessibility acceptance;
- physical devices and the technical release gate, including disposition of 23 npm advisories.

No PR, merge, tag, registry push, live provider call, release or deployment is authorized.
Production remains **NOT TESTED / NOT DEPLOYED**.
