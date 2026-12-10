# Unified catalogue search and filters — 10 December 2026

Manufacturers, series and the Saratov/NAP sections previously used separate forms. Some native disclosure elements also enclosed the result cards and pagination, so collapsing search hid the catalogue itself.

All public model lists now use `CatalogueFilterToolbar`. Its disclosure encloses only controls: the search field and Search button, then searchable vehicle brand, sort order and a permanently positioned Clear filters button. Clear is disabled while no filters are active and uses the red brand palette when available. Model cards, result states and pagination are outside the disclosure. The same generated-illustration explanation appears in every toolbar, in RU and EN.

Series and scale selectors have been removed from this toolbar. This is a presentation change; no scale is assumed and unknown-scale records remain eligible. Existing general-search URLs carrying series or scale still filter results, and Clear removes those constraints. Explicit manufacturer/series routes retain their context and `addToCollection`; legacy filtered factory-group links open model results rather than the group’s manufacturer index. Toolbar collapse survives query changes and paging.

The global search retains its manufacturer picker in a context row. Signed-in/demo collection-status controls retain their existing scope; private collection behaviour and auth are unchanged. Vehicle brands use a shared, cached, paginated public text lookup; failure can be retried without blocking model results or downloading the catalogue’s images.

## Validation

- Full frontend suite: **1030 tests in 122 files PASS**.
- ESLint, **4200 EN / 4200 RU** message check and sequential EN/RU build: **PASS**.
- Targeted regressions cover collapse without hiding results, brand-and-scope queries, reset context, failed lookup retry, cached concurrent lookup and complete brand pagination, legacy factory links and existing focus/history behaviour.
- Chrome: **14 browser checks PASS** across 1440×1000, 768×1024 and 390×844, in RU/EN. Covered NAP, Saratov, SSM, Auto Legends of the USSR and the factory-group global results. Search found eight KIM records; collapse kept all eight cards. SSM brand, sort and reset retained the manufacturer route; series cards remained visible when filters closed. No tested viewport overflowed.
- Both ordinary localhost language reloads were checked after refreshing the previously cached local application assets. Temporary cache/device overrides were reset. [Browser checks](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/browser-checks.json), [validation](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/validation.json).
- [Desktop screenshot](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/ru-desktop.jpg), [tablet](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/en-tablet.jpg), [mobile](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/ru-mobile.jpg).

This task changes the frontend only. No production deployment, database migration, catalogue mutation or illustration generation is included.

## Saved branches and preview

The frontend-only educational snapshot is also in Mila’s [oma-verstas-ui branch](https://github.com/mila-1995/lut-web-programming-1/tree/oma-verstas-ui), ordinary commit `867d8c76cd31d7ce59f5b93d96ee9a27273dbf04`, verified on the remote. All 590 allowlisted exported files match the source export; no backend, private history or credentials were copied. [Snapshot receipt](../evidence/CATALOGUE-FILTER-TOOLBAR-20261210/public-ui-snapshot.json).

The existing stand remains open at [NAP](http://localhost:24300/ru/catalogue/sections/nash-avtoprom), using real anonymous catalogue content. The homepage photograph was not changed by this task.
