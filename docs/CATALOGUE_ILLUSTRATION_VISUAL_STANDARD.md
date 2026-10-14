# Catalogue Illustration Visual Standard

## Status and authority

`catalogue-illustration-visual-standard-v1` is the single active visual contract for future OMA
VERSTAS Catalogue illustration work. It recovers the accepted late V2/R4 factory presentation; it
does not introduce a new art direction or reopen the completed illustration factory.

The historical evidence is:

- `docs/PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md`: V2 fixed the museum-catalogue viewpoint,
  complete-vehicle framing, ivory backdrop, archival studio lighting and restrained rendering;
- `docs/PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`: R4 resolved viewpoint ambiguity to
  nose-left / rear-right / driver-side-visible, prohibited raster mirroring and retained 176
  canonical images plus one documented near-frontal exemption;
- `artifacts/catalogue-illustration-factory/r4-audit/approved-index.json`: ignored local evidence
  for accepted late-campaign examples and their checksums;
- `reference/catalogue/catalogue-illustration-style-audit-v1.json`: source-controlled read-only
  classification of the latest Saratov and related candidates.

Older V1 outputs and early experiments remain immutable evidence, not active style authority. This
contract is forward-only: it does not rewrite, demote or silently normalize historical approved
media.

## Canonical contract

### Canvas and background

- PNG master: exactly **1536 × 1024 pixels**, opaque, 3:2 landscape.
- The source master is 3:2; the frontend's 4:3 presentation frame is a separate display concern.
- Background: visually uniform warm museum ivory **`#F3EAD8`**.
- No scenery, road, showroom, floor texture, horizon, gradient, vignette or coloured background
  variation.
- Only a restrained, realistic contact shadow below the vehicle.

### Orientation and camera

- Front three-quarter at approximately headlamp height.
- Nose/front on the **left** of the canvas; rear on the **right**.
- Driver's longitudinal side visible.
- Natural perspective without wide-angle distortion.
- Never horizontally mirror a completed raster. A genuine exception requires an explicit recorded
  reason and approval.

### Scale and framing

- One complete, visually centred vehicle with balanced breathing room.
- All bumpers, wheels, mirrors, overhangs, roof signs, beacons, antennas and service equipment must
  remain visible.
- For ordinary passenger cars, start at 80–88% canvas width and 68–78% canvas height.
- Those percentages are calibration guidance, not blind hard-rejection thresholds. Vehicle type,
  genuine proportions and tall equipment take priority, but extreme whitespace, clipping and
  oversized subjects require review.

### Lighting and rendering

- Neutral, restrained archival catalogue lighting and consistent colour temperature.
- Clean paint, legible detail and realistic full-size vehicle proportions.
- No cinematic contrast, HDR, excessive gloss, dramatic reflections, filters or toy-like finish.
- Historically verified factory/service palette only; no invented graphics, letters or symbols.

Historical identity remains independent of style conformance. Body, generation, fascia, lamps,
grille, bumpers, trim, wheels/hubcaps, windows, service livery and equipment still require factual
evidence review. A technically perfect image does not become historically verified automatically.

## Reusable generation instruction block

The application appends the following versioned block to every active V2, R4 and research-grounded
text-only packet. The implementation is
`backend/src/scale_model_collection/catalogue_illustration_visual_standard.py`.

```text
Canonical visual standard: catalogue-illustration-visual-standard-v1
Canvas: 1536×1024 pixels exactly, 3:2 landscape; no crop
Viewpoint: front three-quarter at approximately headlamp height; vehicle nose on canvas left, rear on canvas right, driver's longitudinal side visible; never mirror a finished raster
Framing: one complete vehicle, visually centred; ordinary passenger-car starting target 80–88% canvas width and 68–78% canvas height; preserve all mirrors and service equipment
Background: uniform warm museum ivory #F3EAD8; no gradient, vignette, horizon, floor texture, scenery, showroom, road or coloured variation
Lighting: neutral restrained archival studio illumination with one soft realistic contact shadow; no dramatic reflections, cinematic contrast or HDR
Rendering: precise premium museum-catalogue illustration, realistic full-size vehicle proportions, clean paint and consistent restrained detail; never toy-like
```

Historically sensitive work must additionally separate geometry references from livery references,
bind every generation-conditioning input to the existing licence allowlist and record factual
uncertainties. Owner-supplied or third-party images may be consulted as verification evidence, but
their pixels may be supplied to generation only when the existing rights policy permits it.

## Reconciled prompt discrepancies

Before this recovery, active prompt builders repeated similar but non-identical fragments:

| Previous active behavior | Recovered behavior |
| --- | --- |
| `1536×1024 landscape preferred` | exact 1536×1024 opaque 3:2 contract |
| V2 used approximately 78% width; no common height band | shared 80–88% width / 68–78% height calibration guidance |
| R4 added orientation metadata but did not guarantee that the prompt contained the full style block | R4 now carries the common version, style anchor, output specification and idempotently appended prompt block |
| Text-only research duplicated weaker scene/framing wording | text-only packets consume the same canonical style/output helpers |
| Technical QA accepted any raster with a minimum dimension of 768 and treated transparent or broadly neutral backgrounds as acceptable | factory imports now require the exact canvas and canonical ivory border/background |
| Crop QA only checked an approximate 2% margin | canonical QA records scale and margins, rejects clipping and routes borderline cases to review |
| High average semantic score could hide missing orientation/style review | a missing or uncertain canonical manual review can no longer auto-pass |

The original V1 feasibility path remains historical and unchanged. New factory candidate imports and
R4 replacements enforce the recovered standard. Previously recorded binaries and QA are not
retroactively rewritten.

## Enforcement boundary

Reliable automated checks:

1. exact width, height, opacity and aspect contract;
2. border/corner consistency against `#F3EAD8`;
3. coarse foreground bounding box, scale and margins;
4. clipping and excessive-whitespace warning/failure.

Mandatory structured visual review:

1. nose-left orientation or documented exemption;
2. camera height and natural perspective;
3. complete-vehicle visibility and balanced framing;
4. restrained lighting, uniform background and consistency against late V2/R4 examples;
5. historical identity and release-specific execution.

Subject segmentation is intentionally advisory: pale paint, soft shadows and roof equipment make a
fully automatic geometric verdict unreliable. The manual assessment is stored separately from
semantic vehicle scores so visual style cannot masquerade as factual verification.

## Recent-candidate audit

The exact checksums, raster metrics and reasons are in
`reference/catalogue/catalogue-illustration-style-audit-v1.json`. The compact ignored owner-review
sheet is:

`artifacts/catalogue-recovery-saratov-continuation/visual-standard-audit-v1/catalogue-style-drift-contact-sheet-v1.jpg`

Summary:

- `STYLE_PASS`: A14 GAZ-24, retained as a late V2/R4 calibration example.
- `TECHNICAL_NORMALIZATION_POSSIBLE`: A17 VAZ-2101 GAI, A13 GAZ-24-02, A23 GAZ-24-02
  Aeroflot Escort and A26 GAZ-24 GAI. Any normalization must create a new append-only asset and
  still pass identity review.
- `STYLE_REGEN_REQUIRED`: A2/A8 Moskvich-412, A3 Moskvich-426, A4 Moskvich-427, A5
  Moskvich-433, A6 Moskvich-434, A19 pickup and A12 IZH-2125. Their useful corrected geometry is
  preserved as evidence; no candidate was regenerated in this package.
- A19 also violates the nose-left orientation contract. Mirroring is not an allowed fix.
- Every release-specific service/civilian identity remains `HISTORICAL_REVIEW_REQUIRED`; prior
  owner visual acceptance is not promoted to `VERIFIED_EXACT`.

No production media, mapping, approval, checksum, derivative, storage object or database row was
changed. Public Catalogue media remain fail-closed under the Recovery 1 policy.

## Operational use

Future bounded generation must:

1. start from the candidate's factual dossier and lawful inputs;
2. use accepted late V2/R4 assets as visual calibration without overwriting them;
3. include the shared instruction block automatically;
4. record raster QA plus the structured manual visual assessment;
5. preserve every prior attempt, checksum and moderation decision;
6. stop for evidence review when style and identity evidence conflict.

This document does not authorize a new batch, unrestricted planner, normalization run, media
publication, production change, push or deployment.
