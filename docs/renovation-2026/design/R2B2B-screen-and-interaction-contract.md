# R2B.2B — Guided Owner Item Workspace Contract

**Status:** implemented by R2B.2B, refined by R2B.2B Polish and extended by R2B.2C plus its
Human-Friendly UX Polish; this contract remains the current guided-workspace UX baseline

**Date:** 2026-10-28

**Base:** R2B.2A `6151656e89dc9daa5829ce0b7d1eba4d64b1864e`

## Baseline audit

The repository at the R2B.2A checkpoint exposes the required backend operations, but not one
complete Owner task:

1. `/catalogue/manage` creates or edits the Catalogue record on a long master/detail page.
2. `/catalogue/media?catalogueItemId=...` starts upload, records rights, polls processing and can
   approve/select the uploader's candidate.
3. `/catalogue/media-review` requires the item to be found again before suitability can be saved.
4. The independent per-item publication API has no Angular caller, so the UI cannot complete or
   verify publication.

For a normal new-model task this is at least three administrative pages, two explicit cross-route
transitions before public verification, one repeated item search in the review grid, and no usable
final image-publication action. The upload screen also gates its review link on legacy
`is_primary`, although explicit `/select` is authoritative. The review detail presents media UUID,
selection fingerprint, checksum and complete-cohort state in the primary reading path. On a narrow
screen those values occupy several viewports while the next valid action remains unclear.

This baseline explains the open Audit 9 findings:

- `AUD9-004`: creation does not continue naturally into an image step;
- `AUD9-005`: decisions exist, but the Owner leaves the item context and finds it again;
- `AUD9-019`: raw IDs and hashes dominate the primary interface;
- `AUD9-020`: review/public wording does not express the independent record and image gates;
- `AUD9-021`: form, status and action geometry varies between the three pages.

R2A corrections `AUD9-003`, `AUD9-006`, `AUD9-007`, `AUD9-008` and `AUD9-009` remain mandatory:
required fields and disabled reasons stay visible, headings name the entity, canonical-name
immutability is explained before save, New reveals/focuses its form, and 320 px navigation remains
discoverable without page overflow.

## Target route and context

The guided workspace is part of the existing Catalogue administration, not a second admin system:

- `/catalogue/manage/items/new` creates one draft;
- `/catalogue/manage/items/{itemId}` resumes one exact item;
- an optional `return` query parameter carries the originating records/review URL;
- after draft creation the router replaces `new` with the created UUID without leaving the
  component or losing form/media state;
- direct URL, refresh and Back/Forward reload the same item from server state;
- Owner and Reviewer may inspect an existing item, but only Owner receives mutation controls;
  the new route remains protected by the existing Catalogue-manager guard and every write remains
  server-authorized.

The records page and review grid link to the exact workspace. Returning uses the preserved URL, so
the Owner never searches for the same model merely to continue its workflow.

## Screen composition

### Header

- Back to the preserved records/review context.
- Manufacturer, series and model name.
- Human editorial status; no UUID in the heading.
- A concise read-only notice for Catalogue Reviewer.

### Main workspace

Desktop uses two semantic columns; tablet/mobile stacks them:

- **Visual side:** current public image and selected/new candidate, clearly labelled. If no public
  image exists but a candidate does, that candidate is the primary image and no large empty public
  placeholder precedes it. If public and prepared images differ, both remain visible for
  replacement comparison. A truthful text empty state appears only when no candidate exists.
- **Task side:** the current blocker, one primary next action and subordinate safe actions. The
  primary action is derived from actual server state, not a cosmetic progress sequence.

### Compact state summary

One responsive row/grid exposes five independently labelled facts:

1. Catalogue record — draft, published or archived;
2. Media — absent, uploading, processing, technical review, approved, failed or duplicate;
3. Selection — none or selected;
4. Suitability — needs review, suitable or replacement required;
5. Public image — withheld, legacy cohort, active, replacement staged, update required or revoked.

This is not a progress bar. Record publication and image publication never collapse into “all
published”. Every withheld state includes the first actionable reason and the complete blocker list
is available in details. On 320/390 px the five facts live in one collapsed technical-status
disclosure after the current task/image; desktop retains the compact horizontal summary.

### Progressive details

Rights/provenance, source and attribution, alternative candidates, decision history, publication
state, UUIDs, checksums and fingerprints live in labelled disclosures. A legal confirmation needed
before upload and an error that blocks the current action remain visible outside the disclosure.

## State-driven next action

The workspace chooses at most one visual primary action in this order:

1. unsaved record → **Save draft**;
2. no candidate → **Add image**;
3. active upload/processing → **Refresh processing state**;
4. pending technical review → **Approve candidate**;
5. approved candidate not selected → **Select candidate**;
6. selected candidate without current suitability → **Confirm suitability**;
7. ready image on a draft record → **Publish Catalogue record**;
8. ready item checkpoint → **Publish public image**;
9. active and publicly verified → one secondary **Add replacement** action.

Each mutation is one explicit backend action. The workspace never silently chains approval,
selection, suitability or publication. A completed object upload only enters processing. A `409`
stale response refreshes preview/state and asks the Owner to inspect again; it never retries the
mutation with a new token.

Final record publication and item-image publication use a single inline confirmation each.
Revocation requires an explicit reason. Safe navigation, refresh and candidate comparison do not
open confirmation dialogs.

## Upload and processing

The existing CatalogueMedia intent/direct-upload/finalize worker path is reused. The form validates
JPEG/PNG/WebP and 20 MiB client-side, while the server remains authoritative. It captures content
kind, prototype granularity where relevant, rights basis, source/licence/permission evidence,
required public attribution and explicit rights confirmation.

Transfer, finalization and server processing are separate visible states. Polling is limited to the
new exact submission, uses bounded attempts, stops on terminal state/route destruction and always
offers manual refresh. Failure and duplicate are terminal honest states, not success.

## Quick Publish human surface

R2B.2C adds a second Owner path over the same CatalogueMedia form and processing pipeline:

- **Save as candidate** preserves the explicit-step workflow described above and never creates
  suitability or publication automatically;
- **Save and publish** records one exact durable Owner intent, after which the server performs the
  separately audited ADR-R2-003 operations without further browser clicks.

The primary form is an image editor, not a domain-operation log. Type and source basis start blank;
the user explicitly distinguishes photograph from illustration and sees only the source, licence,
permission, public-domain or generation/preparation fields required by that choice. No filename or
format infers own work or AI use. Optional caption/attribution is progressively disclosed.

Rights confirmation and, for a draft, exact model-card publication permission remain separate,
visible and unchecked. The latter gates only **Save and publish**, never candidate save. Optional
explanation lives in keyboard/touch accessible `(i)` disclosures with Escape dismissal and focus
restoration; legal consent, validation, blockers and publication consequences never move behind
help.

Normal intent states are **Uploading file**, **Preparing image**, **Publishing image** and **Image
published**. Interrupted, stale, blocked, failed and verification-failed states show their specific
reason and safe action. Automatic polling has no primary refresh action; after its bounded limit,
**Check status** becomes secondary. Completion is one result with a public link and optional
replacement, not a stack of success messages.

## Candidate, publication and verification

Existing candidates are listed before any upload prompt. Owner may inspect, technically approve,
select and decide suitability without re-uploading bytes. Selecting another candidate stages it;
the public image panel continues to show the valid prior image until the new exact checkpoint cuts
over. The candidate strip shows a labelled count, explicit previous/next navigation and scroll
affordance; an explicit choice is carried in the URL across refresh. Public and candidate images
open the shared keyboard-accessible PhotoViewer with Escape/focus restoration.

Publication sends the preview's exact `expected_readiness_fingerprint`. After a successful response
the workspace reloads both item readiness and the public Catalogue item. It reports public success
only when the public DTO contains the eligible image and the browser loads that image. Editorial
publication, checkpoint success and public-byte verification remain separate statements.

## Responsive and accessibility contract

- 1440 px: visual/task columns with compact state row.
- 768 px: balanced columns or a deliberate stack without clipped actions.
- 390/320 px: one column, full-width controls, natural RU/EN wrapping and no horizontal overflow.
- Logical heading order, labelled inputs, status/error live regions and visible focus.
- Keyboard access to candidate choice, disclosures, confirmations and Back navigation.
- Light/Dark use existing OMA VERSTAS tokens; no second design system.
- Reviewer read-only is expressed as information, not disabled Owner buttons.

## Measurable UX change

| Measure                                                             |                                                R2B.2A baseline |                                            R2B.2B target |
| ------------------------------------------------------------------- | -------------------------------------------------------------: | -------------------------------------------------------: |
| Pages needed after entering one item task                           | 3 administrative pages, then public page/API unavailable in UI |         1 exact-item workspace plus optional public link |
| Repeated item searches                                              |                                                     At least 1 |                                                        0 |
| Cross-route transitions for upload → suitability → item publication |                                 At least 2; final step missing |                              0 inside the item workspace |
| Safe-action confirmations                                           |                                    Inconsistent/route-specific |                                                        0 |
| Risk confirmations                                                  |                                  Final item publication absent | 1 inline confirmation per final publish; reasoned revoke |
| Technical identifiers in primary surface                            |                                   UUID/SHA/fingerprint visible |                                   0; retained in details |
| Public-result truth                                                 |                                  Inferred from separate states |          Public DTO and loaded image verified explicitly |

The target does not minimize clicks by removing legal or security decisions. It removes navigation,
search and repeated context acquisition while preserving every independent backend mutation.

## Implementation closeout

The functional target is implemented by commit `1a188dff775335574adea54834740a1e38a71640`; the
candidate-first/mobile/completion refinements are implemented by Polish commit
`8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`. Real isolated Owner/Reviewer API, PostgreSQL, Garage,
worker and browser evidence; before/after measurements; visual hashes; and residual scope are
recorded in the [R2B.2B report](../reports/2026-10-28-R2B2B-guided-owner-workspace.md) and
[Polish report](../reports/2026-10-28-R2B2B-visual-ux-polish.md).

The explicit-step interaction and one-intent **Save and publish** alternative now coexist under
[ADR-R2-003](../adr/ADR-R2-003-owner-quick-publish.md). R2B.2C implementation commit
`958ae32b28de0ca4b847aa1105eb9de21c2c33ad` supplies the durable workflow; Human-Friendly UX Polish
commit `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f` supplies the simplified presentation. R2C is not part
of either package and remains separately authorized.
