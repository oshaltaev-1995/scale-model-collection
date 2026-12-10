# Mila model information page — 10 December 2026

The public model detail page now follows Mila's [MODEL INFORMATION frame](https://www.figma.com/design/cgS6fD0GW6z9ld7Rc9auFH/OMA-VERSTAS?node-id=104-1496): warm contextual heading, navy model block, contained illustration with one Favourites heart, and a warm two-column information table. The existing public header/footer now also surround model details. Management and native routes keep their previous shell.

The model name remains the page H1; its series or manufacturer supplies the larger contextual heading. Catalogue/manufacturer/series breadcrumbs remain on one horizontally scrollable line. Existing collection actions, Owner editing, source evidence, image credit, authentication and exchange capability checks are preserved. Sources are a secondary collapsed disclosure. Unknown fields are omitted; no scale is inferred. No new Saratov execution or colour controls are exposed.

The Figma connector still identified Oleg's account and denied file access after the Owner added Mila's account. The authorized Chrome Figma session supplied the canvas and visible property-panel measurements. No Figma content or access settings changed. The sample lorem ipsum has no model-description field in the public API and is omitted. Artwork comes from each actual catalogue record; no design screenshot or sample model was embedded as a page asset. [Design mapping](../evidence/MODEL-DETAIL-MILA-20261210/design-mapping.json).

The browser favicon has transparent rounded corners at 20% of its side in both PNGs and all four ICO sizes. The opaque artwork pixels and palette are unchanged. The icon links have a new cache version; the PWA icons and social image are unaffected. Six alpha/pixel checks passed, and all three served assets match their sources. [Favicon checks](../evidence/MODEL-DETAIL-MILA-20261210/favicon-verification.json).

## Validation

- **1036 frontend tests in 122 files PASS**, including semantic facts, nullable fields, exact breadcrumbs, single-heart state, guest sign-in actions without private mutations, and public versus management shell routing.
- ESLint, scoped Prettier, **4203 EN / 4203 RU** messages and both sequential locale builds: **PASS**.
- **13 Chrome checks PASS**, with widths 320, 390, 768 and 1440. Covered a complete MODIMIO record, a DeAgostini series record with prototype years, a Saratov section record and a GAZ record whose scale is unknown. No checked viewport overflowed. Both guest dialogs and Escape focus return worked. Illustration disclosure remained readable. Both languages passed an ordinary reload after refreshing stale local assets. Temporary device/cache overrides were reset.
- The updated Playwright image expectation preserves intrinsic 1536×1024 resolution and `contain`, while reflecting the 620×343 detail frame. The full isolated Playwright integration suite was not run; browser checks used the existing anonymous read-only preview. Private authenticated behaviour is covered by the unit suite, not by a stand login.
- [Validation receipt](../evidence/MODEL-DETAIL-MILA-20261210/validation.json), [browser checks](../evidence/MODEL-DETAIL-MILA-20261210/browser-checks.json), [desktop](../evidence/MODEL-DETAIL-MILA-20261210/ru-desktop.jpg), [tablet](../evidence/MODEL-DETAIL-MILA-20261210/en-tablet.jpg), [mobile](../evidence/MODEL-DETAIL-MILA-20261210/ru-mobile.jpg).

No backend/schema change, production deployment, private database/storage mutation or catalogue content change is included. The [local stand](http://localhost:24300/ru/catalogue/items/b2696628-b166-499d-9997-191017668d49) remains open.

## Saved contribution

Mila's educational [oma-verstas-ui branch](https://github.com/mila-1995/lut-web-programming-1/tree/oma-verstas-ui) contains ordinary commit [`4fd2ab2dd173b6d99560b958da7061a2c6c86093`](https://github.com/mila-1995/lut-web-programming-1/commit/4fd2ab2dd173b6d99560b958da7061a2c6c86093), verified on the remote. Its author is Mila Shaltaeva, with Oleg Shaltaev as committer/co-author; the commit and README distinguish Mila's Figma design/review from assisted implementation and integration. Earlier authors and published history were retained.

All 590 allowlisted frontend files match the export hashes. No backend, private Git history, credentials or generated build were copied. The educational frontend remains a working Angular application with TypeScript; a version without TypeScript would be a separate static deliverable. [Snapshot receipt](../evidence/MODEL-DETAIL-MILA-20261210/public-ui-snapshot.json).
