# Platform P3.6A — Catalogue Illustration Feasibility POC

## Outcome

P3.6A is closed as a bounded feasibility experiment. It does not publish media, create
`CatalogueMedia` rows, alter the Catalogue, or begin P3.7. The recommendation is **REVISE POC**:
the generation and bounded-QA path is viable for well-supported vehicles, but rights-eligible
reference discovery reached only 3 of 30 vehicles after visual triage. Metadata-only selection also
admitted watermarked, modified, and non-isolated vehicles, so a production follow-on needs a
stronger visual-reference gate before it can reduce operator review safely.

The bounded P3.6A-R1 follow-up subsequently tested that missing gate and deeper source coverage
without rewriting this baseline. It reached 30/30 generation-ready reference coverage; see
`PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md` for the separately preserved revision evidence.

> A Catalogue illustration represents a real vehicle prototype or an explicitly labelled
> vehicle-family fallback. It is not a photograph of the user’s physical scale model and must never
> be presented as one.

> Private CollectionItem photos remain separate personal media and are never used as shared
> Catalogue illustrations without a new explicit rights submission and moderation process.

## Relationship to P3.6 and P3.7

P3.6 remains the authoritative rights-documented, reviewer-moderated shared-media aggregate.
P3.6A is an isolated upstream experiment that produces candidates and a private review bundle only.
Any later integration must submit an approved candidate through the existing P3.6 quarantine,
rights, moderation, derivative, and publication lifecycle. No generated POC file is implicitly
approved or publishable. P3.7 provenance has not started.

## Fixed vehicle set and identity resolution

The versioned manifest is `reference/catalogue/illustration-poc-v1.json`. It contains exactly the
approved 30 vehicle identities and stable curated keys. Each row records the requested and canonical
names, manufacturer, model/modification/family where applicable, body type, production-period
display text, aliases, Wikidata QID, Commons category, confidence, and explicit ambiguity notes.
Normalization is Unicode NFKC, trim, whitespace collapse, and casefold only; it never transliterates
Cyrillic.

All 30 identities resolved. Twenty-four are exact and six are deliberately high-confidence rather
than exact:

- `moskvich-412`: multi-factory identity must retain context;
- `izh-2125-kombi`: requested export designation resolves to ИЖ-2125 Комби;
- `zil-115`: sources connect the designation to the later ЗИЛ-4104 lineage;
- `gaz-24-02`: workbook-style ГАЗ-2402 resolves to ГАЗ-24-02;
- `raf-977`: Commons material can mix D/DM modifications;
- `uaz-452`: the code denotes a family with multiple body variants.

Ambiguity lowers the generation granularity. It is never repaired with an invented exact identity.

## Sources, rights, and reference selection

Wikidata entity resolution and Wikimedia Commons category/image metadata form the primary source
path. The Openverse verification parser is implemented as a supplementary, fail-closed path; it was
not needed for the three accepted references in this run. Network access is restricted to reviewed
HTTPS hosts, downloads are bounded by MIME type, bytes, pixels, and dimensions, and every accepted
reference records its source page, original file URL, retrieval time, creator, licence metadata,
dimensions, MIME type, and SHA-256 checksum.

The strict allowlist is Public Domain, CC0, and CC BY. CC BY-SA, CC BY-NC, CC BY-ND, unknown,
ambiguous, or missing licences are rejected. Attribution requirements are preserved. Reference
ranking rejects metadata indicating models/toys, drawings, interiors, engines, wrecks, or modified
vehicles. A second visual triage rejected a custom-painted VAZ-2101, an interior-only VAZ-2103, a
distant multi-vehicle VAZ-2103 scene, two watermarked/decorated airport-service images, and a
watermarked VAZ-2105 pickup conversion.

That triage exposed the POC's principal limitation: source metadata alone cannot reliably detect
watermarks, special liveries, conversions, or poor vehicle isolation. P3.6B must add an explicit,
tested image-level reference assessment before generation; merely expanding search volume would not
solve the quality boundary.

## Generation packet and rendering

Each eligible target receives a structured, versioned generation packet containing canonical
identity, aliases, manufacturer, production period, body type, exact modification/family boundary,
critical visual characteristics, known ambiguity, selected licensed references, licence summary,
provider/model provenance, output specification, and a deterministic prompt built from
`COLLECTOR_CATALOGUE_ILLUSTRATION_V1`.

The illustration template asks for a complete front three-quarter vehicle, restrained museum
catalogue treatment, correct door count/proportions/roofline/windows/grille/lights/wheels, no scenery,
people, packaging, toy styling, registration text, random lettering, or watermark, and transparent
or uniform museum-ivory background. This run used the configured built-in OpenAI image-generation
provider. The POC does not require or read an API key.

Three vehicles were generated in seven total attempts:

- ВАЗ-2101: three attempts; invented body detail/tight crop, then checkerboard background, then pass;
- ВАЗ-2102: first-attempt pass;
- ГАЗ-24-02: three attempts; checkerboard background twice, then pass.

The retry ceiling is two correction retries after the initial attempt. A correction prompt carries
only the detected defects and preserves the prior packet. No unbounded regeneration is allowed.

## Automated QA and human boundary

The QA record combines deterministic image checks with structured semantic visual assessment.
Deterministic checks cover decode, resolution, alpha/neutral background, checkerboard-like border
variation, crop margins, and baseline style characteristics. Semantic categories cover vehicle
identity, body type, doors, proportions, wheelbase impression, windows, roofline, bonnet/boot,
grille, lights, wheels, artifacts, plates, text, and watermarks. Every attempt records category
scores, problems, confidence, recommendation, and candidate checksum.

Passing QA changes the POC state only to `needs_human_review`. It never means P3.6 approval. The
ignored review bundle shows references, licence evidence, packet facts, attempts, QA, exact/family
label, warnings, and the suggested operator action. Human approval and P3.6 ingestion remain future,
explicit actions.

## Run results

| Vehicle | Identity | Eligible refs | Attempts | Final result | Granularity |
| --- | --- | ---: | ---: | --- | --- |
| ВАЗ-2101 | exact | 1 | 3 | needs human review | exact modification |
| ВАЗ-2102 | exact | 2 | 1 | needs human review | exact modification |
| ВАЗ-2103 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2104 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2105 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2106 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2107 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2108 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2109 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-21099 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2110 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2111 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2112 | exact | 0 | 0 | no eligible reference | — |
| ВАЗ-2121 Нива | exact | 0 | 0 | no eligible reference | — |
| Москвич-412 | high | 0 | 0 | no eligible reference | — |
| ИЖ-1500 Комби | high | 0 | 0 | no eligible reference | — |
| Москвич-2140 | exact | 0 | 0 | no eligible reference | — |
| Москвич-2141 | exact | 0 | 0 | no eligible reference | — |
| ЗИЛ-115 | high | 0 | 0 | no eligible reference | — |
| ЗИЛ-117 | exact | 0 | 0 | no eligible reference | — |
| ГАЗ-24 Волга | exact | 0 | 0 | no eligible reference | — |
| ГАЗ-2402 Волга | high | 1 | 3 | needs human review | vehicle family |
| ГАЗ-3102 Волга | exact | 0 | 0 | no eligible reference | — |
| ГАЗ-13 Чайка | exact | 0 | 0 | no eligible reference | — |
| ГАЗ-14 Чайка | exact | 0 | 0 | no eligible reference | — |
| РАФ-2203 Латвия | exact | 0 | 0 | no eligible reference | — |
| РАФ-977 | high | 0 | 0 | no eligible reference | — |
| УАЗ-469 | exact | 0 | 0 | no eligible reference | — |
| УАЗ-452 | high | 0 | 0 | no eligible reference | — |
| ЗАЗ-968 | exact | 0 | 0 | no eligible reference | — |

Aggregate metrics after visual triage:

| Metric | Result |
| --- | ---: |
| Identity-resolution coverage | 100% (30/30) |
| Exact identity resolution | 80% (24/30) |
| Eligible-reference coverage | 10% (3/30) |
| Public Domain/CC0 coverage | 10% (3/30) |
| CC BY coverage | 0% |
| Generation success | 10% (3/30) |
| First-attempt QA pass | 33.3% (1/3) |
| Final QA pass | 100% (3/3 generated) |
| Mean correction retries | 1.33 |
| Exact-illustration coverage | 6.7% (2/30) |
| Conservatively labelled family fallback | 3.3% (1/30) |
| Human time per approved asset | not measured; no asset approved |

The conservative ГАЗ-24-02 family label is the third generated asset and is reported separately
from the two exact-modification illustrations.

## Tooling and artifacts

The `smc-illustration-poc` operator commands initialize/resume state, discover references, build
packets, record an externally generated candidate, run QA, exclude a visually unsuitable reference,
render the review bundle, and print aggregate metrics. State is saved after each vehicle or action;
repeated initialization/discovery is idempotent and generated vehicles are not overwritten.

Runtime state, downloaded references, generated PNG/WebP files, QA inputs, and the HTML review bundle
live under the ignored `artifacts/catalogue-illustration-poc/` directory. They are deliberately not
source-controlled. The committed manifest contains factual identity metadata only. No private
Collection image, collection metadata, token, secret, copied site page, or generated/reference
binary is committed.

## Database and security

No migration is required. The POC module has no application database dependency and cannot create
Catalogue, CatalogueMedia, contribution, review, merge, or ingestion rows. It uses bounded remote
fetching, a fixed user agent, explicit host/MIME/size/pixel limits, fail-closed licence parsing, and
escaped local HTML output. The manual development database is checked before and after execution.

## Non-goals and P3.6B criteria

Deferred work includes production scheduling, bulk generation, P3.6 submission/publication,
Catalogue browser UI, private-photo reuse, arbitrary web scraping, SA/NC/ND licensing, exact-model
claims from family references, persistent POC database state, and P3.7 provenance.

Before P3.6B can proceed, it needs:

1. an image-level reference-quality classifier/gate for watermarks, conversions, decorations,
   isolation, and modification correctness;
2. a source strategy that materially improves the 10% eligible-reference coverage without relaxing
   the rights allowlist;
3. calibrated QA against a larger generated sample and recorded human review time;
4. an explicit human approval and rights handoff into the existing P3.6 workflow;
5. confirmation that conservative exact/family labels remain visible through publication.

Until those conditions are tested, the correct recommendation is **REVISE POC**, not production
bulk publication.
