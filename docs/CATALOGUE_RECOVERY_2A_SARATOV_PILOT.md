# Catalogue Recovery 2A.1: Saratov mapping safety and pilot foundation

Status: local internal-review foundation; no media published or regenerated.

Date: 2026-10-14.

Recovery 2A.3 owner decisions and the three bounded correction candidates are documented in
[`CATALOGUE_RECOVERY_2A3_OWNER_REVIEW.md`](CATALOGUE_RECOVERY_2A3_OWNER_REVIEW.md). That later review
record preserves this pilot's eight-release scope and fail-closed publication status.

## Scope and historical semantics

The numbered, post-numbered and unnumbered Saratov models are production periods inside one
connected historical lineage. They are not modelled as three independent Catalogue series. The
pilot does not create an umbrella manufacturer and does not replace or duplicate any
`CatalogueItem`, `CatalogueVariant`, `CatalogueArticleAssignment` or
`CatalogueProductionAssignment` identity.

The factual source remains
[`saratov-curated-v2.json`](../reference/catalogue/saratov-curated-v2.json). It contains the exact
52-record reviewed historical group, including per-record article, variant, production and
evidence references. The pilot manifest
[`saratov-media-pilot-v1.json`](../reference/catalogue/saratov-media-pilot-v1.json) adds only an
internal, checksum-pinned review boundary for eight releases. An `approved` media status and
generation QA are explicitly not accepted as factual verification.

## Mapping safety change

The closed illustration factory's legacy title rule `vaz-2101` was broad enough to bind civilian
and service releases to one asset. The live database is not rewritten by this package. The resolver
now gives the eight source records exact, source-qualified identities while retaining their already
materialized target keys:

| Release | Protected target | Required distinction |
| --- | --- | --- |
| A2 Moskvich-412 | `moskvich-412` | Civilian base; not the GAI or rally execution |
| A8 Moskvich-412 GAI | `resolved:moskvich-412-patrulnyi-avtomobil-gai-sssr:7815ab456c` | GAI livery/equipment; distinct from A2 |
| A9 VAZ-2101 | `vaz-2101` | Civilian release |
| A17 VAZ-2101 GAI | `resolved:vaz-2101-patrulnyi-avtomobil-gai-sssr:8217e77b1f` | Yellow-blue GAI release; distinct from A9 |
| A13 GAZ-24-02 | `gaz-24-02` | Civilian station wagon; family-granularity review still open |
| A23 GAZ-24-02 Aeroflot Escort | `resolved:gaz-24-02-aeroflot-eskort-aerodromnyi:cd43890109` | Aerodrome-service execution; distinct from A13 |
| A14 GAZ-24 | `gaz-24` | Civilian sedan |
| A26 GAZ-24 GAI | `resolved:gaz-24-patrulnyi-avtomobil-gai-sssr:701748b6f7` | GAI livery/equipment; distinct from A14 |

The source-release-first resolver already outranks the legacy title rule during planning. This
package does not run that planner and does not execute its previously observed 456 plan changes or
381 jobs.

DeAgostini service releases are independently protected:

- `deagostini.car-in-service / main:18` resolves to the yellow-blue VAZ-2101 GAI identity, never to
  civilian `vaz-2101`;
- `deagostini.autolegends-ussr / special:police:5` resolves to a separate blue Militsiya SSSR
  identity;
- the selected A17 asset is only a reuse candidate for ANS issue 18. It is not rebound and cannot
  be treated as equivalent without manual verification of livery, equipment and exact execution.

## Read-only mapping diff

The diagnostic compares stored bindings with exact source-release identity. No row or object was
changed.

### Safe existing-asset reuse candidates (manual verification required)

| Selected Saratov asset | Candidate counterpart | Condition |
| --- | --- | --- |
| A2 | DeAgostini Autolegends USSR main 46 | Exact civilian AZLK execution must match |
| A9 | DeAgostini Autolegends USSR main 25 | Exact civilian execution and finish must match |
| A17 | DeAgostini Cars in Service main 18 | Yellow-blue GAI livery, body and equipment must be visually identical |
| A13 | DeAgostini Autolegends USSR main 71 | Exact civilian wagon execution must match |
| A23 | DeAgostini Cars in Service main 21 | Aeroflot livery, equipment and body must be visually identical |
| A14 | DeAgostini Autolegends USSR main 9 | Exact civilian sedan execution and finish must match |
| A26 | DeAgostini Autolegends USSR police special 1 | Yellow-blue GAI execution must be visually identical |

A8 has no currently justified cross-series reuse candidate. A reuse decision records evidence for
the destination release; matching a prototype key or image checksum alone is insufficient.

### Wrong stored release-to-asset bindings

| Release | Current broad asset | Correct disposition |
| --- | --- | --- |
| DeAgostini police special 5, blue VAZ-2101 Militsiya | A9 civilian VAZ-2101 | Separate blue service identity; new content required |
| DeAgostini Cars in Service main 18, VAZ-2101 GAI | A9 civilian VAZ-2101 | A17 asset is a candidate only |
| DeAgostini sport special 8, Moskvich-412 rally | A2 civilian Moskvich-412 | Separate rally content required |
| DeAgostini Cars in Service main 21, GAZ-24-02 Aeroflot | A13 civilian wagon | A23 asset is a candidate only |
| DeAgostini police special 1, GAZ-24 GAI | A14 civilian sedan | A26 asset is a candidate only |
| DeAgostini police special 7, GAZ-24 Olympics | A14 civilian sedan | Separate Olympics service content required |
| DeAgostini taxi special 3, GAZ-24-01 taxi | A14 civilian sedan | Taxi content or verified exact taxi reuse required |
| DeAgostini Cars in Service main 30, GAZ-24-01 taxi | A14 civilian sedan | Taxi content or verified exact taxi reuse required |
| DeAgostini Cars in Service main 35, GAZ-24 commandant | A14 civilian sedan | Separate military-commandant content required |

The two taxi releases also need a manual equivalence decision before one prospective taxi asset
could cover both. Their current source identities describe different service details.

## Eight-release contact sheet

The bounded contact sheet is stored at
[`artifacts/catalogue-recovery-2a1/saratov-eight-release-canary.jpg`](../artifacts/catalogue-recovery-2a1/saratov-eight-release-canary.jpg).
It uses only checksum-matched binaries already present in the local workspace. A2, A9, A13 and A14
could be rendered locally. A8, A17, A23 and A26 deliberately show `LOCAL BINARY UNAVAILABLE`; this
package did not download production objects or substitute another asset. Every cell remains marked
for manual verification.

## Publication boundary

Recovery 1 remains authoritative:

- policy version is `complete-reviewed-series-v1`;
- the public eligibility function remains fail-closed;
- the eight canary releases are not a complete series and all have `public_eligible=false`;
- existing approval statuses, media rows, objects, derivatives, provenance and review history are
  unchanged.

Eventual publication of the Saratov historical group requires all of the following for the exact
52 source records:

1. stable Catalogue and source identities reconcile to the curated v2 source;
2. every release has either a checksum-pinned selected asset or an explicit reviewed no-media
   decision;
3. every selected asset has independent factual evidence for body, historical period, finish,
   livery and service equipment;
4. article, decoration variant and production-assignment distinctions are resolved;
5. rights, provenance, original object and required derivatives are complete;
6. no identity, wrong-binding, replacement or presentation-normalization finding remains open;
7. the owner approves one complete 52-record cohort registry entry.

An asset may later be reused by an individual release in another manufacturer's series, but reuse
does not transfer public eligibility. The destination release must record its own factual review
and must pass its own complete-cohort gate. Publishing reviewed individual releases as exceptions
would require changing `complete-reviewed-series-v1`; that alternative is not implemented and
requires explicit owner approval.

## Original 2A.1 next-decision boundary

Review the contact sheet and manifest, then select which of the four locally available candidates
may proceed to evidence-based visual verification. Acquire the four unavailable selected binaries
through an approved read-only evidence workflow before judging them. Do not reopen the illustration
factory or apply the legacy planner. Recovery 2A.2 completed that bounded retrieval and Recovery
2A.3 records the resulting owner decisions; this paragraph remains as historical context.
