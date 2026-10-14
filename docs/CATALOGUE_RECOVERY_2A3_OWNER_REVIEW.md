# Catalogue Recovery 2A.3: owner decisions and targeted Saratov corrections

Status: three bounded internal candidates await owner review; nothing is public or approved.

Date: 2026-10-14.

This package records the owner's Recovery 2A.2 visual decisions and applies the late-campaign
V2/R4 discipline to exactly three initial correction candidates. The machine-readable record is
[`saratov-media-pilot-owner-review-v1.json`](../reference/catalogue/saratov-media-pilot-owner-review-v1.json).
It pins every current asset, geometry anchor and candidate by checksum. Candidate binaries and
contact sheets are local ignored artifacts; they are not approved Catalogue media and are not
committed.

## Owner decisions

| Release | Decision | Recorded consequence |
| --- | --- | --- |
| A8 Moskvich-412 GAI | `REQUIRES_CORRECTION` | Replace the four-round-headlamp fascia with the owner-selected rectangular-headlamp A2 geometry; retain the GAI identity. |
| A23 GAZ-24-02 Aeroflot Escort | `REQUIRES_CORRECTION` | Replace the four-headlamp fascia with coherent A13 station-wagon geometry: one round headlamp per side. |
| A26 GAZ-24 GAI | `REQUIRES_CORRECTION` | Replace the four-headlamp fascia with coherent A14 sedan geometry: one round headlamp per side. |
| A17 VAZ-2101 GAI | `OWNER_VISUALLY_ACCEPTED` | Preserve the checksum-pinned existing image. Do not regenerate it. This is not `VERIFIED_EXACT`, and it creates no ANS issue 18 reuse decision. |

All four records remain `public_eligible=false`. Owner visual acceptance is not independent factual
verification.

## Reused late-wave principles

The work follows the bounded Wave W/X/Y/Z and deep-R4 method rather than the unrestricted legacy
planner:

- exact source release first; a shared full-size prototype never proves identical scale-model
  execution;
- research pages are `visual_verification_only`; their pixels were not supplied to generation;
- only checksum-pinned project assets and already allowlisted CC BY generation inputs were used;
- service livery and equipment are identity-defining, not decorative afterthoughts;
- the correction is a coherent vehicle redraw, not headlamp paste, mirroring or blind compositing;
- canonical nose-left three-quarter view, ivory `#F3EAD8`, V2/R4 framing and studio light are kept;
- one initial request per release, zero automatic retries, and append-only history;
- a visually attractive result remains an internal candidate until factual and owner review pass.

## Historical evidence boundary

The Saratov production history confirms that the selected releases changed during production:

- A8 existed with several fascia, bonnet, decoration and lettering variants. The curated chronology
  records rectangular and round-light families and changes between painted stripe, decal and tampo
  executions. The owner-selected rectangular A2 geometry is therefore a chosen candidate variant,
  not a claim that every A8 had this front.
- A23 began with decal decoration and later used tampo printing; lightbox colour, rear-window text,
  mirrors and antenna details vary among surviving releases.
- A26 changed from drop-shaped to cup-shaped beacon near the 1986–1987 boundary, and decal/tampo
  execution also varies. The current twin-loudspeaker configuration still needs period-level proof.

Useful review sources are the collector chronology for
[A8](https://mossarincotex.forumbb.ru/viewtopic.php?id=30), the chronology for
[A23/A26](https://mossarincotex.forumbb.ru/viewtopic.php?id=32), the A23 model history at
[Rudiecast](https://rudiecast.wordpress.com/2018/04/13/gaz-24-02-escort-a23/) and the A26 summary at
[Дневник коллекционера СССР](https://model-ussr143.ru/2025/12/10/model-gaz-24-milicziya-s-katalozhnym-nomerom-a26-masshtab-1-43/).
They corroborate visible details but do not supply generation pixels or by themselves prove one
exact selected release.

## Candidate results

| Release | Visible correction | Preserved identity | Current classification | Open factual decision |
| --- | --- | --- | --- | --- |
| A8 | Four round lamps replaced by the A2-style rectangular fascia as a coherent front assembly. | Yellow body, blue stripe, Soviet GAI/Militsiya markings, single blue beacon. | `NEEDS_OWNER_REVIEW` | Which A8 production period and decoration variant is represented? |
| A23 | Four-lamp front replaced by an A13-derived GAZ-24-02 front with one round lamp per side. | Orange wagon, red belt line, Aeroflot roof lightbox, blue beacon and antenna. | `NEEDS_OWNER_REVIEW` | Decal or tampo period; lightbox, mirror, antenna and rear-window details. |
| A26 | Four-lamp front replaced by an A14-derived GAZ-24 front with one round lamp per side. | Yellow/blue Militsiya/GAI sedan, central blue beacon and two loudspeakers. | `NEEDS_OWNER_REVIEW` | Decal or tampo period; drop/cup beacon and roof equipment combination. |
| A17 | No new candidate; original checksum remains unchanged. | Existing yellow-blue GAI execution. | `OWNER_VISUALLY_ACCEPTED`, not `VERIFIED_EXACT` | Historical execution and any cross-series equivalence. |

No candidate has been rebound to a media row, imported, reviewed as approved, or made public.

## Local review artifacts

- High-resolution three-release contact sheet:
  `artifacts/catalogue-recovery-2a3/saratov-three-corrections-contact-sheet.png`
- Unchanged A17 owner reference:
  `artifacts/catalogue-recovery-2a3/A17-unchanged-owner-reference.png`
- Candidate masters:
  `A8-candidate-1.png`, `A23-candidate-1.png`, `A26-candidate-1.png` in the same ignored directory.

The source-controlled manifest stores candidate checksums so a later owner decision can identify the
reviewed bytes without committing them as approved media.

## Explicit non-actions

- Recovery 1 `complete-reviewed-series-v1` remains fail-closed.
- The eight-release pilot is not promoted to a complete 52-release Saratov cohort.
- Existing media, originals, derivatives, checksums, provenance, jobs and moderation decisions are
  untouched.
- A17 is not rebound to ANS issue 18; A23 is not rebound to ANS issue 21; A26 is not rebound to
  Police special issue 1.
- No production database/storage change, migration, deployment, push, bulk planning or retry was
  performed.

## Owner checklist

1. A8: accept or reject the rectangular-headlamp vehicle geometry.
2. A8: choose the intended painted/decal/tampo period and confirm stripe/door/trunk markings.
3. A8: confirm bonnet colour and single-beacon execution.
4. A23: accept or reject the corrected one-headlamp-per-side wagon geometry.
5. A23: choose the intended decal or tampo period.
6. A23: confirm lightbox colour/text, rear-window text, mirrors, antenna and beacon.
7. A26: accept or reject the corrected one-headlamp-per-side sedan geometry.
8. A26: choose the intended decal or tampo period.
9. A26: confirm drop/cup beacon and the twin-loudspeaker configuration for that period.
10. Confirm A17 remains unchanged and that this decision still does not authorize ANS issue 18 reuse.

After those decisions, the smallest safe reconciliation package is an append-only, candidate-only
replacement record for each accepted image, with independent factual evidence and owner approval.
That later package must retain the previous approved binary and must not change public eligibility.
