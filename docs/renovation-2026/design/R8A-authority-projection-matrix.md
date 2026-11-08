# R8A authority, rights and projection matrix

**Frozen candidate:** `081f41ea33e1694366652384b61279c0e219fff6`

This matrix reconciles the accepted R1/R2/R4/R5/R7 contracts with current RC1 source. It is a
Phase A authorization/projection audit, not a production role test.

## Actors and mutations

| Operation                                      | Guest | Ordinary participant                      | Catalogue Reviewer                | Owner Admin                                       | Bounded R7 service       | Worker                        | External/interactive provider         |
| ---------------------------------------------- | ----- | ----------------------------------------- | --------------------------------- | ------------------------------------------------- | ------------------------ | ----------------------------- | ------------------------------------- |
| Read published Catalogue list/detail/image     | yes   | yes                                       | yes                               | yes                                               | only exact need          | only exact need               | no                                    |
| Read protected media review/audit/history      | 401   | 403                                       | sanitized read                    | yes                                               | exact job only           | exact job only                | no                                    |
| Create/edit global Catalogue item              | no    | no                                        | no                                | yes                                               | no                       | no                            | no                                    |
| Upload manual global candidate                 | no    | no                                        | no                                | yes                                               | no                       | process exact accepted job    | no                                    |
| Recommend R7 candidate                         | no    | no                                        | append-only                       | only when the same account also has Reviewer role | no                       | no                            | no                                    |
| Approve/reject with product effect             | no    | no                                        | no                                | yes                                               | no                       | no                            | no                                    |
| Select / mark suitable                         | no    | no                                        | no                                | yes                                               | no                       | no                            | no                                    |
| Publish / revoke Catalogue media               | no    | no                                        | no                                | yes                                               | no                       | no                            | no                                    |
| Create/authorize/cancel R7 job                 | no    | no                                        | no                                | exact Owner                                       | consume exact grant only | execute allowlist             | no                                    |
| Export sanitized handoff / ingest exact result | no    | no                                        | protected read only               | authorizes exact operation                        | exact allowlist          | exact lease/receipt           | receives/returns bounded packet/bytes |
| Dry-run / exact cleanup                        | no    | no                                        | protected read only               | authorizes                                        | exact allowlist          | exact target only             | no                                    |
| Personal CollectionItem/photo writes           | no    | own resources only                        | own resources only as collector   | own resources only as collector                   | no                       | exact personal-media job only | no                                    |
| Unified Saved / Wishlist / Follow / message    | no    | own relationships under capability/policy | same ordinary account rights only | same ordinary account rights only                 | no                       | bounded delivery/maintenance  | no                                    |

The Reviewer and Owner global roles do not grant access to another collector's private collection,
photos, money, notes or relationships. R7 service/worker authority is a non-user operation
allowlist; neither possesses an Owner session or a general administrative endpoint credential.

## Exact R7 role composition (R8A.1 correction)

The generic table above describes product roles. R7F.1 adds an exact-job Owner binding only to the
R7 approve/reject decision and must not be flattened into “every Owner can decide every R7 job.”
`ReviewerAuth` permits protected reads to Reviewer or Owner; the recommendation POST additionally
checks `is_catalogue_reviewer`. Approve/reject calls `assert_r7_owner_action_current()`, which
refreshes the actor, locks the registration graph and compares `authorized_owner_user_id`.
Selection, suitability and publication/revocation are later ordinary Catalogue operations: they
use separate Owner endpoints and their own current-state/fingerprint checks, not the R7 exact-job
Owner comparison. This matches the controlled-recovery contract lines 448–451.

| Actor for one exact R7 registration            | Protected read                | Recommend                        | Approve/reject                 | Select                                                    | Suitable                                                  | Publish/revoke                                            |
| ---------------------------------------------- | ----------------------------- | -------------------------------- | ------------------------------ | --------------------------------------------------------- | --------------------------------------------------------- | --------------------------------------------------------- |
| Reviewer only                                  | yes, sanitized                | yes, append-only                 | no (`403`)                     | no                                                        | no                                                        | no                                                        |
| Exact authorized Owner, not Reviewer           | yes                           | no                               | yes, exact current fingerprint | yes via ordinary Owner route if its own checks pass       | yes via ordinary Owner route if its own checks pass       | yes via ordinary Owner route if its own checks pass       |
| Same account with Reviewer + exact Owner flags | yes                           | yes as Reviewer                  | yes as exact Owner             | yes via ordinary Owner route if its own checks pass       | yes via ordinary Owner route if its own checks pass       | yes via ordinary Owner route if its own checks pass       |
| Different Owner not bound to this job          | yes, sanitized                | no unless independently Reviewer | no (`404`, non-disclosing)     | not denied by that `404`; ordinary Owner checks govern it | not denied by that `404`; ordinary Owner checks govern it | not denied by that `404`; ordinary Owner checks govern it |
| Ordinary / Guest                               | `403` / `401`                 | no                               | no                             | no                                                        | no                                                        | no                                                        |
| Service / worker / provider                    | exact internal allowlist only | no                               | no                             | no                                                        | no                                                        | no                                                        |

Source and test reconciliation:

- `backend/src/scale_model_collection/api/r7_review.py::_detail` computes the two capabilities
  independently; the both-flags row is composition of those predicates, not a new grant.
- `create_r7_recommendation()` has the Reviewer POST guard, while
  `backend/src/scale_model_collection/r7_review.py::assert_fresh_r7_user_authority` refreshes the
  role at mutation time.
- `approve_catalogue_media()` and `reject_catalogue_media()` use `OwnerAdminUnsafeAuth` and
  `_assert_owner_review_current()`/`assert_r7_owner_action_current()`; this is the exact-job Owner
  boundary.
- `select_catalogue_media_candidate()` uses `OwnerAdminUnsafeAuth` plus `select_item_media()`;
  `decide_item()` uses `OwnerAdminUnsafeAuth` plus `set_item_decision()`; item publication/revoke
  use `OwnerAdminUnsafeAuth` plus `publish_item()`/`revoke_item_publication()`. None calls the R7
  exact-job Owner guard. Their own approval, selection, fingerprint, readiness and concurrency
  requirements remain mandatory.
- Exact RC1
  `test_r7f_role_matrix_recommendation_owner_approval_and_zero_product_effects` proves Reviewer
  approve `403`, unrelated Owner **approve** `404`, bound Owner decision success and zero automatic
  selection/suitability/publication. It does not call or deny later selection/suitability/
  publication endpoints for that unrelated Owner. The combined-flags row and late-Catalogue
  boundary are source-confirmed static conclusions, not new two-user runtime tests.
- The legacy campaign has a separate guard:
  `test_reviewer_apply_is_denied_before_replay_or_mutation`; it is not inferred from the R7F API
  test.

## Projection allowlists

| Projection                    | Allowed                                                                                               | Explicitly excluded                                                                                 | Current source/evidence                                                 |
| ----------------------------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| Public Catalogue              | published item facts; eligible exact derivative; required public attribution                          | originals, storage keys, rights evidence, prompts, worker payloads, selection grants, private media | Catalogue public projector; R2/R7 compatibility and Phase A media tests |
| Owner personal item           | personal facts; owner delivery reference; Catalogue fallback discriminator and required public credit | internal generation/research evidence; another user's media; public exposure of seller/price/notes  | R3 owner display resolver and DTO                                       |
| Public profile/share item     | allowlisted public facts and eligible Catalogue image only                                            | personal photos, private notes, Tags, characteristics, seller, price/currency, storage keys         | safe public item projector                                              |
| Unified Saved available row   | current safe target projection, private relationship ID/time and Remove                               | other users' counts, private media, former hidden snapshots, policy reason                          | R5 Saved aggregate DTO                                                  |
| Unified Saved unavailable row | type, relationship ID/time, `available=false`, Remove                                                 | former title/body/handle/target UUID/route/image/block direction/moderation reason                  | R5 neutral DTO contract                                                 |
| R7 protected Reviewer view    | sanitized job/candidate/current review facts                                                          | raw protected prompts/instructions, credentials, private media, unrestricted payloads               | R7 review DTO allowlist                                                 |
| R7 public/ordinary view       | existing public Catalogue projection only                                                             | all internal R7 graph/evidence, rights, service tokens and keys                                     | R7 API guards/public DTO comparison                                     |
| Provider handoff              | exact sanitized packet and receipt fields                                                             | production credentials, personal/private media, general storage/DB access, publication authority    | R7 handoff export/ingress schema                                        |

## Critical invariants and Phase A disposition

| Invariant                                                                                      | Phase A result                                                                                   |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Manual upload works without factory/R7 and uses the same technical/publication gates.          | Exact RC1 test passed.                                                                           |
| Replacement B cannot blank or replace public A before the new independent checkpoint succeeds. | Exact RC1 manual and Quick Publish replacement tests passed.                                     |
| Merge cannot transfer duplicate publication authority.                                         | Exact RC1 test passed.                                                                           |
| Private personal media never enters a public Catalogue or public personal DTO.                 | Source/DTO audit plus exact private-media tenant test; inherited projection suites applicable.   |
| Reviewer cannot perform global media product effects.                                          | Exact RC1 Catalogue and R7 role tests passed.                                                    |
| R7 registration/recommendation creates no selection, suitability or publication.               | Exact RC1 review/zero-effect test passed.                                                        |
| R7 outage does not remove manual/Quick Publish/batch fallback.                                 | Inherited compatibility evidence remains applicable; selected manual/Quick Publish tests passed. |
| Unknown/forbidden rights remain blocked.                                                       | Inherited R7E/H evidence applicable; no qualified legal judgment made.                           |

## Feature and environment boundaries

- RC examples keep Closed Alpha enabled and Community/messaging-exchange disabled by default.
- Community OFF does not erase existing private Saved Post relationships; it exposes only neutral
  relationship management, not Post content.
- No production role, current production feature flag, provider credential, real Catalogue image
  or private user record was inspected.
- Real Cloud restore, immutable versioned-object cleanup, human-operated R7 handoff, physical
  devices and assistive technologies remain outside Phase A.
