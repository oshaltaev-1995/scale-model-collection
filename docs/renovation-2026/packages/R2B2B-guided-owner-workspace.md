# R2B.2B — Guided Owner Catalogue Workspace

**Status:** `PASS` at repository/package level; combined R2B.2 is complete on the work branch

**Authorized:** 2026-10-28

**Exact base:** R2B.2A `6151656e89dc9daa5829ce0b7d1eba4d64b1864e`

**Design contract commit:** `e23b8096d609321191c81c8e7f61e97d76b21f74`

**Implementation commit:** `1a188dff775335574adea54834740a1e38a71640`

**Branch:** `codex/renovation-r2b2b`

## Objective

Give Owner Admin one calm, state-driven workspace for creating or resuming one Catalogue model,
manually adding or replacing its image, completing the independent technical/selection/suitability
decisions, publishing the record and exact image checkpoint, and verifying the real public result.
The interface must preserve ADR-R1-001 and ADR-R2-002 rather than hiding several mutations behind a
false one-click success.

## UX baseline and implemented contract

The R2B.2A interface required three administrative pages, at least two cross-route transitions, at
least one repeated model search, and still lacked a final per-item publication action. UUIDs,
checksums and fingerprints occupied the main review path.

R2B.2B adds one exact-item route:

- `/catalogue/manage/items/new` for Owner-only creation;
- `/catalogue/manage/items/{itemId}` for Owner operation and Reviewer read-only inspection;
- the records and review pages link directly to it and preserve the return URL;
- draft creation replaces `new` with the UUID without recreating the component or losing the
  upload prompt/state;
- direct URL, refresh and Back/Forward reconstruct the same item from server state.

The resulting task has zero repeated model searches and zero cross-route transitions between
upload, review, suitability and image publication. One primary next action follows actual server
state. Safe actions have no confirmation; final record publication and final image publication each
have one explicit inline confirmation. Technical identifiers remain available in a disclosure.

## Implemented Owner workflow

### Record and upload

- Create or update an item draft through the existing authoring API, retaining optimistic locking.
- Upload JPEG/PNG/WebP through the existing intent → direct object storage → finalize → worker path.
- Capture content type, illustration granularity, rights basis, source/licence/permission evidence,
  attribution and explicit rights confirmation before finalize.
- Separate transfer, server processing, pending review, terminal failure and duplicate states.
- Use bounded, cancellable polling and preserve manual refresh.
- Treat a manually supplied generated image exactly as a normal rights-documented candidate; no
  factory job or factory endpoint is required.

### Review and publication

- Existing candidates are shown and can be resumed after a direct refresh without re-uploading.
- Technical approval, explicit selection, exact-fingerprint suitability, record publication and
  item-image publication remain separate Owner actions.
- The compact summary names all five layers: record, media, selection, suitability and public image.
- The item publication request sends the preview's exact `readiness_fingerprint`.
- A stale `409` reloads current state and does not silently retry publication.
- After checkpoint success, the workspace reloads the public Catalogue DTO and reports success only
  after the expected public image URL loads in the browser.
- Record publication and image publication remain visibly separate outcomes.

### Replacement and history

When a new candidate is selected, the current eligible image and staged candidate appear side by
side. The old checkpoint continues to serve its still-valid image until the new candidate receives
its own suitability decision and explicit item checkpoint. Cutover appends publication history;
old media, decisions, provenance and events are not deleted or rewritten.

## Role and privacy boundary

| Capability                                                   | Guest | Ordinary User | Catalogue Reviewer | Owner Admin |
| ------------------------------------------------------------ | ----: | ------------: | -----------------: | ----------: |
| Public Catalogue projection                                  |   Yes |           Yes |                Yes |         Yes |
| Open existing guided workspace                               |    No |            No |          Read-only |         Yes |
| Create a new Catalogue model                                 |    No |            No |                 No |         Yes |
| Upload/approve/select/decide/publish/revoke shared media     |    No |            No |                 No |         Yes |
| Inspect candidates, rights evidence, decisions and readiness |    No |            No |                Yes |         Yes |

The route guard is presentation defence; unchanged backend authorization remains authoritative.
Reviewer receives information instead of disabled Owner controls, and direct media approval and
publication writes return `403`. The public projection exposes only approved public derivatives;
private object keys, rights evidence, actor identities and personal `CollectionItem` media remain
outside the public DTO.

## Reused API contract

R2B.2B adds no backend write endpoint and no migration. The workspace composes existing APIs for:

- item create/update and explicit record publication;
- media upload intent, direct storage transfer and finalize;
- protected candidate detail, technical approval and explicit selection;
- illustration suitability decision;
- item publication preview, exact-fingerprint publish and reasoned revoke;
- public Catalogue item projection and derivative load.

The only backend response extension exposes the already-known item `editorial_state` in protected
illustration detail so the five-layer summary does not infer record publication.

## Acceptance evidence

The guarded real E2E uses synthetic data in isolated PostgreSQL, Garage object storage, the real
worker, real session/CSRF/API calls and the localized Angular gateway. It proves:

- new draft → manual upload → worker processing → approve → select → suitability → record publish
  → exact item publish → public DTO/image load;
- direct refresh resumes the existing candidate with no second upload;
- a deliberately concurrent suitability mutation makes the first publication stale; exactly one
  failed request is sent and the Owner must review/retry the refreshed fingerprint;
- replacement A remains public while B is staged, then B cuts over and A/history remains;
- an unready sibling in the same manufacturer does not block the ready item;
- no factory URL is requested;
- Reviewer sees the same evidence read-only and direct writes return `403`;
- RU/EN, Light/Dark, 1440/768/390/320 px, keyboard/focus, axe serious/critical and horizontal
  overflow checks.

Invalid file, missing rights and object-storage failure have focused Angular recovery tests.
Processing failure, rights enforcement, duplicates, role denial and publication compatibility have
backend integration coverage. These levels are reported separately; no mock is presented as the
real Owner E2E.

Privacy-safe screenshots and a SHA-256 manifest are kept outside Git under
`artifacts/renovation-2026/R2B2B-20261028-01/`.

## Preserved state

No real Catalogue row or media object was read or changed. Москвич-407, ГАЗ-12 ЗИМ and early
«Автолегенды СССР» were not used. Existing UUIDs, cohort and per-item publications, selections,
suitability decisions, rights/provenance, media history, factory lineage, audit history and personal
collection media remain intact. Migration head stays `20261027_0062`.

## Deferred work and stop boundary

- R2C server-paged aggregate queue, bounded selection and honest per-item batch results;
- R2D duplicate/logo/provenance integration and conservative merge execution;
- R3 private-photo priority → Catalogue fallback → placeholder;
- R7 factory integration and any automation;
- accumulated production release gate, production migration/runtime and deployment.

R2B.2B stops here. OPS-01 remains active. No main merge, production access, real-media mutation,
factory run, mass generation, automatic publication or later package is authorized.
