# Platform P3.6A-R1 — Reference Coverage & Visual Consistency Revision

## Outcome

P3.6A-R1 is closed as a bounded revision of the P3.6A feasibility experiment. It answers the
remaining coverage question positively: the unchanged 30-vehicle set reached 30/30 lawful,
generation-ready reference coverage after deeper Wikimedia Commons discovery and an image-level
quality gate. The allowlist remains Public Domain, CC0, and CC BY; no SA, NC, ND, unknown, or
metadata-only licence claim was admitted.

This result does not reopen P3.6, start P3.6B, publish Catalogue media, or start P3.7. Every generated
file remains ignored experimental evidence requiring human review and, before any later publication,
the existing P3.6 rights, quarantine, moderation, derivative, and publication lifecycle.

## Relationship to the original POC

The fixed manifest remains `reference/catalogue/illustration-poc-v1.json`. Its identities and
ambiguity decisions were not rewritten. The original three successful illustrations, seven attempts,
generation packets, QA records, and provenance remain intact under the original ignored artifact
state. R1 uses a separate `r1-state.json` bound to the baseline state's SHA-256 and records the
original metrics for comparison.

R1 did not regenerate ВАЗ-2101, ВАЗ-2102, or the ГАЗ-24-02 family-labelled fallback. The new V2
batch covers the other 27 vehicles. The three baseline outputs are counted in overall coverage but
are not represented as members of the V2 consistency sample.

## Discovery and primary rights verification

R1 expands aliases with Cyrillic and Latin punctuation variants plus reviewed descriptive aliases.
The server-rendered Commons fallback prioritizes longer, more discriminating queries such as body
style names before short model codes. This prevents an adjacent body style from saturating a result
set. Discovery is resumable, can refresh selected vehicle keys, and saves state after each vehicle.

The implemented discovery paths are:

1. deep Commons category and full-text API discovery;
2. paginated Openverse discovery restricted to Wikimedia-hosted results;
3. Openverse-to-primary-Commons licence re-verification;
4. Commons licence-template search with verification on each primary Commons file page.

During the recorded run, Commons API and Openverse requests encountered broad HTTP 429 rate limits.
The run therefore completed through the fourth path without weakening the rights boundary. It
examined 468 candidates whose licence was verified on a primary Commons file page, downloaded a
bounded 236-candidate shortlist, and retained one image-level-approved reference for each vehicle.
Openverse-derived metadata was not accepted on its own, and the run records zero Openverse results
rather than fabricating successful coverage from the throttled requests.

The final selected set contains 27 CC BY references and three CC0 references. Every selected record
preserves the Commons page, original and bounded retrieval URLs, creator/attribution data, exact
licence, retrieval timestamp, dimensions, MIME type, and content SHA-256. A visual judgement is
bound to both vehicle key and checksum, because the same photograph can occur in adjacent vehicle
candidate sets.

## Image-level reference gate

Metadata eligibility is necessary but insufficient. Each downloaded candidate receives deterministic
decode, dimension, aspect-ratio, byte-limit, and checksum checks plus a structured visual assessment
of:

- requested identity and body type;
- one dominant vehicle and exterior visibility;
- sufficiently original factory configuration;
- unobstructed geometry and a useful angle;
- absence of a visible watermark;
- exact, base-vehicle, or family-level confidence.

Any score below 60 for identity, body, vehicle isolation, exterior view, original configuration,
geometry, or watermark safety is a hard rejection. A pass additionally requires a combined score of
at least 82 and exact or high confidence. Unassessed candidates remain `review`; they never become
generation inputs. The operator contact sheets and assessments are ignored artifacts rather than
published or version-controlled source images.

## Generation packet V2 and consistency

`COLLECTOR_CATALOGUE_ILLUSTRATION_V2` fixes a batch-wide visual contract:

- front-left three-quarter view at headlamp height;
- one complete, centred vehicle at approximately 78% of canvas width;
- uniform museum ivory `#F3EAD8` background;
- soft upper-left archival studio light and restrained ground shadow;
- realistic museum-catalogue detail and plausible muted factory colour;
- no scenery, people, registration text, random lettering, toy styling, tuning, special livery,
  watermark, checkerboard, or invented panels/badges.

Packets contain the canonical identity, body and period facts, ambiguity boundary, critical geometry,
selected checksum-bound references, reference QA, rights summary, provider/model provenance, output
contract, and deterministic prompt. R1 also adds a batch-consistency assessment for viewpoint,
framing/scale, background, lighting, detail, and palette.

## Measured results

| Metric | Original P3.6A | P3.6A-R1 |
| --- | ---: | ---: |
| Resolved identities | 30/30 | 30/30 unchanged |
| Generation-ready reference coverage | 3/30 (10%) | 30/30 (100%) |
| Primary-verified discovery candidates | not recorded at R1 depth | 468 |
| Downloaded bounded shortlist | not recorded at R1 depth | 236 |
| Selected references | 3 vehicles | 30 references / 30 vehicles |
| Newly generated vehicles | — | 27 |
| New generation attempts | — | 30 |
| New first-attempt QA pass | — | 25/27 (92.6%) |
| New final QA pass | — | 27/27 (100%) |
| Combined final QA coverage | 3/30 | 30/30 (100%) |
| V2 batch consistency | not measured | pass, 95/100 |

Three bounded corrections were made: removal of invented auxiliary lamps from ВАЗ-2103, correction
of the ИЖ-2125 Комби fastback/hatch profile, and alignment of РАФ-977 with the batch viewpoint. No
vehicle exceeded one correction retry.

The 30 outputs are labelled by evidence granularity rather than by visual plausibility alone:

- 23 exact-modification illustrations;
- three base-vehicle illustrations: Москвич-412, ИЖ-2125 Комби, and РАФ-977;
- four vehicle-family illustrations: ЗИЛ-115, ГАЗ-24-02, УАЗ-452, and ЗАЗ-968.

The family/base labels are intentional and must survive any future human approval or publication.

## Tooling and artifacts

The additive `smc-illustration-poc-r1` workflow supports initialization, deep discovery, selective
refresh, contact sheets, target-bound visual-reference assessment, V2 packet construction, bounded
generation recording, per-image QA, batch-consistency QA, metrics, and the revised review bundle.
The original `smc-illustration-poc` workflow remains available.

Downloaded references, generated PNG/WebP files, assessment inputs, state, contact sheets, and the
review bundle remain under ignored `artifacts/catalogue-illustration-poc/r1/`. No reference binary,
generated binary, copied web page, secret, private Collection image, or Collection metadata is
committed.

## Database and phase boundaries

R1 has no database dependency and performs no Catalogue or CatalogueMedia write. It adds no
migration and leaves Alembic at `20260905_0020`. It cannot publish a candidate or bypass P3.6 human
moderation. P3.6 remains closed, P3.6A remains the closed parent experiment, P3.6B is not started,
and P3.7 remains the next roadmap package.

## Conclusion

The approved free/open ecosystem can supply generation-ready evidence for all 30 selected vehicles
when discovery uses discriminating aliases, primary-page rights verification, and target-specific
image QA. The original 10% result measured the limits of shallow metadata selection, not the lawful
coverage ceiling. This closes the P3.6A-R1 question; it does not itself authorize production media.
