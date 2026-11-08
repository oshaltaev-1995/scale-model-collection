# R8B1.1 — collector journey gap closeout

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Material base:** `63d656dc6811e05f98f273161fc2e8e7b44d037a`  
**Branch:** `codex/renovation-r8b1-1`  
**Date:** 2026-11-09  
**Scope:** acceptance evidence only; no RC1 product or frozen-test change

## Why this package exists

Independent review retained the original R8B1 evidence but assessed its six stories as `PARTIAL`
and the report/assertion precision as `NEEDS FIX`. R8B1.1 closes only the identified evidence gaps.
The historical R8B1 report, raw RED evidence, local `PASS` and evidence ZIP remain unchanged.

The package does not repeat the whole Phase-B block and does not correct the application. It adds
two external evidence runners and one Compose override on the materials branch, executes them
against the immutable RC1, records settled original screenshots and binds the results to one
sanitized archive.

## Bounded contract

| Story | Inherited from R8B1                            | R8B1.1 addition                                                                                                                                                                                                |
| ----- | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A     | invitation/no-invite and Mailpit verification  | public entry through the visible mobile menu, Catalogue model, real Back/Forward, member sign-in through the visible mobile menu, and a settled RU empty first Collection                                      |
| B     | worker/Garage upload and image-priority flow   | the same linked physical item and exact Catalogue media across detail/list/search after delete-last and reload; supported foreign detail/media-list/detail-grant `404`; recursive allowlisted projection check |
| C     | broad edit/return journey                      | two independently saved sections: save only overview, keep the acquisition draft through **Stay**, discard through **Leave without saving**, then verify A → B → A reload in UI and API                        |
| D     | one/selected/All and broader Analytics journey | exact `issue_number` versus `model_number`, recorded zero versus missing price trap rows, independently calculated currency totals, neutral mixed-foreign rejection, and full rejected-Apply URL comparison    |
| E     | real recoverable removal                       | retain only proven fixed item UUID, runtime-bound media ID, detail-byte equality, owned/not-archived state, zero disposition rows and Cancel behavior                                                          |
| F     | prior Portable flow                            | three visually and cryptographically distinct photos, actual offline reload, then clean-context import with filename/byte/decode/order/third-primary and `portableSource.id` checks                            |

## Safety and evidence boundaries

- One isolated PostgreSQL/Garage/FastAPI/worker/Angular stack used package-owned ports and synthetic
  users, rows and object keys.
- Projection assertions recursively inspect JSON field names and keep a separate private-value
  sentinel check. `deletion_generation_id` remains contractually allowed. Arbitrary user text is
  not treated as a field name.
- No unsupported `kind=original` request is used as privacy proof. No signed URL, token, password,
  storage key or private original is emitted into structured evidence.
- The offline runner uses IndexedDB/OPFS and the installed service worker. Import occurs in a fresh
  browser context and validates all three stored byte sequences.
- Full backend, Angular and build gates are deliberately not repeated. R8B1.1 changes no RC1 source,
  dependency, migration, lockfile, budget or release tooling.

## Explicit non-blocking UX findings

The unchanged RC1 visibly renders `1 Results` and `3 Результаты` from
`frontend/src/app/collections/collections-page.html:30,38`; the numeric label has no plural
selection. This is registered as a small product-copy defect, not repaired here. The successful
verification page should also stop presenting **Verify email** as a next action, and the mobile
photo manager remains dense. Both presentation observations are transferred to the UX backlog.

## Stop boundary

The package may be reported as a local candidate for independent acceptance only when every new
mandatory assertion passes, original screenshots are inspected, exact fixtures are absent after
cleanup, package resources are removed and the evidence archive verifies after separate
extraction. It does not close all of Phase B and does not authorize the next block, RC2, PR, merge,
tag, provider call, release or deployment.

Production remains **NOT TESTED / NOT DEPLOYED**.
