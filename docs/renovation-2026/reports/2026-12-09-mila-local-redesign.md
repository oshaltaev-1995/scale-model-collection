# Mila design: local implementation

The public root now presents Mila's homepage. Catalogue, manufacturer and series listings use
the supplied palette, self-hosted Russo One/IBM Plex Sans, responsive cards, pagination and
the existing search/filter operations. The authenticated `/home` dashboard remains accessible.
The model-detail layout awaits Mila's next design; it has not been replaced.

Support project remains the main homepage action. Favourites is the existing Wishlist with
new RU/EN wording: no new personal entity, identifier changes, or API migration. The new web
shell has one fixed theme. The canonical monochrome logo is copied unchanged from the approved
branding assets, without CSS inversion. The exact local hero source is copied unchanged.

## Catalogue and backend

- `GET /api/v1/catalogue/discovery` includes all public manufacturers, the three presentation
  groups and up to twelve approved illustrated models. Ranking uses distinct active users'
  non-terminal, non-deleted favourites only where their list is explicitly public. Deleted
  accounts and private lists do not contribute. No individual users, notes or counters are
  disclosed. Personal states remain scoped to the current viewer.
- The researched twelve-card selection fills missing places; it is editorial selection, not
  invented visitor popularity. The bounded read examines at most 100 ranked candidates plus
  the twelve editorial identities and skips unavailable/unapproved images.
- Logo migration 0081 adds independent `default/ru/en` histories with exact locale selection
  and default fallback. Prepared English logo uploads remain separate from this code change.
- Migration 0082 reuses `CatalogueVariant` and adds explicit child colour combinations with
  evidence and exact image-review fingerprints. The read endpoint is
  `/api/v1/catalogue/items/{id}/executions`. There is no importer, frontend execution selector,
  automatic base-card merge, personal-link rewrite, or production mutation.
- Generic merges explicitly refuse the new execution evidence until a reviewed transfer path
  exists. Operational/test schema pins and migration checks agree on 0082.

## Local review stand

- RU: `http://127.0.0.1:24300/ru/`; EN: `http://127.0.0.1:24300/en/`.
- The development-only bridge at loopback port 28100 reads the actual public production API
  anonymously. At verification: 4046 cards, 28 manufacturers, three groups and twelve curated
  models. No public metadata or images are fabricated for this stand.
- All production writes and private/account routes are blocked; credentials are not forwarded.
  Real catalogue images/logos use bounded in-memory caching and refreshed grants. First image
  and logo fetches after 61.4 seconds both succeeded. The stand cannot preview account changes
  or the new backend's actual ranking. Those backend paths are checked in isolated PostgreSQL.
- The frontend runs a static localized build without an Angular watcher. PID/log files are
  under ignored `work/mila-redesign-20261209/`; the bridge documentation records restart steps.

Chrome was opened on the stand and marked to remain available. The first visual review found
an incorrect localized hero path and an unsuitable CSS-inverted logo; both were corrected.
**Final browser verification at 1440/744/402 remains pending:** the Mac locked during work and
manual control was requested. Unlock the Mac and return browser control, then reload the tab
and complete this visual check. Do not treat build/tests as pixel-level Figma acceptance.

## Verification

- Frontend: 113 test files, **925 tests passed**; lint, formatting, i18n completeness and both
  production locale builds passed. Existing non-blocking stylesheet budget warnings remain;
  the homepage stylesheet is also 330 bytes above the advisory 4 kB threshold, below 8 kB error.
- Discovery plus existing Catalogue integration: **16 passed** in separate `smc_discovery_test`.
  Ranking, visibility, erasure, terminal/deleted state, own/anonymous projections, image
  eligibility and more than 100 manufacturers are checked with deterministic media providers.
- Locale/execution migrations and logo regression passed in isolated PostgreSQL. Execution,
  merge and publication safety regression: **24 passed**. Domain/normalization: **29 passed**;
  schema/legacy/execution selection: **39 passed**. These overlap and are not additive totals.
- Backend full mypy passed. Scoped Ruff/check/format and `git diff --check` passed.
- Development bridge: **7 security tests passed**, including write/path/credential boundaries.

## Separate Docker check

Removed ten stopped, reproducible old test containers, one unreferenced candidate image and
six specifically identified retired test volumes. About 1.2 GB of logical Docker data was
removed. This is not a claim about exact physical APFS free-space gain. Manual database/media
volumes, unclassified data and `Docker.raw` were retained. No broad prune was used.

## Separate Saratov first batch

All three supplied ZIPs passed safe extraction, CRC and their supplied file hashes. The image
archive already contains 212 PNGs, so generating another complete set would be redundant.
The first 22 masters were compared with actual downloaded source photos: 20 are accepted and
two remain on hold. One accepted master, A26, was corrected using the previous master and two
exact miniature photographs as actual imagegen inputs. Its yellow lettering and monochrome
red emblem were checked again against the photographs; output is opaque 1536×1024, full
silhouette 68.75% wide and 51.56% high, without clipping.

Hold: A34's fitted black roof is not confirmed by the available exact photos; A35 needs an
angle/right-hand-drive decision. The earlier DiP exception is not automatically applied to
Saratov. A further 190 supplied masters have not received this independent visual acceptance.
The original violet-A5 source hold is also not silently promoted to a generation instruction.

The accepted archive is in ignored local work:
`work/saratov-variants-20261209/OMA_SARATOV_BATCH01_20_ACCEPTED_2_HOLD_20261209.zip`.
SHA-256: `aeda11acef8409ac08c82fa4249f75eba3f71cce1e34d5fb1fc43c030e15b0b3`.
It contains twenty PNGs, manifests, reference/provenance records, contact sheet, holds and
checksums; ZIP CRC and internal hashes passed. Historical transformed reference-input hashes
that could not be reproduced were retained as uncertainty, not claimed as confirmed dispatch.
The one new correction has its actual input paths, roles, hashes and prompt recorded.

No deployment, production import, cover replacement or archive deletion was performed.
