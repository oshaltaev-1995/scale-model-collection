# R8 Phase B, block 2 — integrated run report

**Run date:** 2026-11-09  
**Materials branch:** `codex/renovation-r8b2`  
**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Accepted material base:** `bf8dc555ac2230b69ca8fe7ea6270a62c18ea575`  
**Application changes:** none

## Verdict

**R8 PHASE B BLOCK 2: LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING**

**R7 OPERATOR PATH: LOCAL PASS — official CLI executed by Codex after explicit Owner authorization;
literal command entry by Oleg was not observed.**

The block passed every functional boundary exercised on the isolated stack. No RC1 application
defect was established. Two original historical Playwright assertions were stale against the current
R6 copy/order; their nonzero logs remain evidence, and the same real operations completed through
materials-only semantic runners without changing RC1.

## Environment

Compose project `smc-r8b2` used PostgreSQL database `smc_r8b2_test`, Garage bucket
`smc-r8b2-private-media-test`, FastAPI, the real worker, Mailpit and optimized localized Angular
assets. Local ports were 55510, 13960, 18160, 11160, 18060 and 14360. Guest, ordinary participants,
Reviewer, task Owner and a different Owner were distinct synthetic identities. Alembic remained
`20261108_0077`.

Closed Alpha stayed enabled. Community/Exchange ON stories ran independently from the explicit
Community/Exchange OFF Saved subcase. Recreating that subcase initially used Compose defaults
because the automation interpolation variables were omitted; readiness failed closed and no browser
action ran. The stack was immediately recreated with the exact package variables, the expected
database/bucket/ports remained intact, the OFF scenario passed, and the ON configuration was
restored before R7. This orchestration correction did not mutate RC1.

## Result matrix

| Story / role                                               | Flags and initial state                                         | Visible action                                                                                                                                    | Expected / actual UI                                                                                                                                                     | API/data effect and refusal                                                                                                                             | Evidence                                                                         |
| ---------------------------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Publicity — owner, other participant, Guest                | Community ON; profile, Collection and item private              | Owner created an item share link, then explicitly activated profile/Collection/item and later revoked each                                        | Private canonical pages were absent; share link worked independently; activated public pages opened; old canonical URLs and then the explicitly revoked share URL closed | other participant private item `404`; public Guest DTO `200`; after revoke profile/Collection/item/share all `404`; no public private-marker            | logs `40`, results `publicity-privacy.json`, screenshots `r8b2-01`–`03`          |
| DTO privacy runner                                         | real public profile/item plus owner item; unique private marker | validate nested allowlists and string values                                                                                                      | real schemas passed                                                                                                                                                      | unannounced nested key and marker-in-string failed as expected; ordinary `generation` text accepted                                                     | log `42`, `dto-privacy-contract.json`                                            |
| Unified Saved — ordinary participant                       | Community ON; public Collection/item/Post                       | Save by visible keyboard controls; filter, return, remove                                                                                         | three types visible; Post later neutral and removable; pagination/return preserved                                                                                       | `4/4` real browser scenarios; source parity and exact removal verified                                                                                  | log `17`, screenshots Saved set                                                  |
| Saved with Community OFF — ordinary participant            | exact saved Post survived; Community/Exchange OFF               | open `/saved?kind=posts`, remove neutral reference                                                                                                | one neutral unavailable row, no title/author/link; usable at 320 px                                                                                                      | source Community API `404`; aggregate relationship removable without content                                                                            | logs `66`–`71`, result `community-off-saved.json`, screenshot `community-off/01` |
| Wishlist — ordinary participant                            | R7 model publicly available                                     | add through Catalogue detail, inspect Wishlist, then remove                                                                                       | model appeared in Wishlist and not in Saved                                                                                                                              | exact Wishlist cleanup succeeded; Saved stayed independent                                                                                              | log `79`, result `wishlist-separate.json`, screenshot `wishlist/01`              |
| Directory — ordinary participants                          | collector initially not discoverable                            | opt in, search, return; narrow no-results/error                                                                                                   | later-page return and RU/EN narrow states truthful                                                                                                                       | `2/2` browser scenarios; verify recorded 17 discoverable fixtures, owner opt-out restored by cleanup                                                    | logs `21`–`23`                                                                   |
| Follow/Followers/Block — ordinary participants             | Community ON                                                    | Follow, private Followers, remove and block in both directions                                                                                    | private list and neutral state remained navigable                                                                                                                        | relationship direction and symmetric block effects verified; no public followers disclosure                                                             | log `10`, R5D screenshots                                                        |
| Messages/Exchange — ordinary participants                  | policies people-I-follow / anyone-with-profile / nobody         | discover compose, Send, continue existing dialog; exact active Exchange invitation                                                                | first Send followed recipient-current policy; existing dialog continued; stale policy/offer failed closed                                                                | `4/4` R5D; no rejected message/social effect; R5E return/focus tests `4/4` inside preliminary combined run                                              | logs `05`, `10`–`15`                                                             |
| Manual/Quick Owner Catalogue                               | Owner; no factory; synthetic draft and bytes                    | Save as candidate or one Save and publish action; reload                                                                                          | candidate remained deferred; Quick state survived reload and reached Image published                                                                                     | exact public DTO/derivative verified; browser emitted no factory request; Reviewer/ordinary/Guest cannot create/execute Owner intent                    | logs `48`, `54`; owner-quick screenshots                                         |
| Safe replacement                                           | public A, uploaded B                                            | Quick replacement with interrupted transfer, then successful command                                                                              | A and B shown distinctly; A remained visible while B uploaded; final public image became B                                                                               | publication cutover occurred only after successful worker pipeline                                                                                      | log `48`; screenshots `14`–`17`                                                  |
| Selective batch — Owner/Reviewer/lower roles               | two ready (one already public), one blocked                     | select three, preview, confirm once, reload                                                                                                       | `Published 1`, `Already current 1`, `Blocked 1`, total `3/3`; RU dark 320 no overflow                                                                                    | blocked item remained `never`; deferred/unselected items remained `never`; Reviewer history `200`, ordinary `403`, Guest `401`                          | logs `50`, `53`, `62`; `owner-batch.json`; batch screenshots                     |
| Timeline and Media Audit — Owner                           | exact Quick-published items                                     | open item history and Images/History audit views                                                                                                  | loaded ordinary-language events and exact current candidates                                                                                                             | 15 Timeline events in four families; audit returned 3 candidate rows and 25 filtered history rows                                                       | log `60`, result `owner-history-audit.json`, screenshots `owner-history-audit/*` |
| R7 handoff — operator, worker, Reviewer, two Owners, Guest | provider-free Owner-guided packet, state `prepared`             | official CLI export then ingress; real worker; QA; Reviewer recommendation; exact-task Owner decision; separate selection/suitability/publication | CLI reported dispatched/result receipt; final Guest DTO exposed exact registered media                                                                                   | after registration `0/0/0`; after recommendation/approval `0/0/0`; Reviewer decision `403`; different Owner `404`; final separate Owner effects `1/1/1` | logs `55`–`57`, `72`–`74`, `77`; results `r7-human-*.json`                       |

## Catalogue administration inventory

Only evidence-backed routes are marked exercised.

| Surface                                                       | Route / guard                                                              | Block-2 disposition                                                                               |
| ------------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Public Catalogue/detail/maker/series                          | `/catalogue`, `/catalogue/items/:id`, maker and series routes              | public detail exercised; general maker/series inventory only                                      |
| Record list and one-item workspace                            | `/catalogue/manage`, `/catalogue/manage/items/:id`; Owner/workspace guards | exercised for draft, Quick, replacement and Timeline                                              |
| Global image audit / selective queue / prepared R7 candidates | `/catalogue/media-review`; Catalogue manager guard                         | Images, History, item queue and batch exercised; R7 browser presentation not separately exercised |
| Legacy media administration                                   | `/catalogue/media`; Owner guard                                            | route/source inventoried only                                                                     |
| Duplicates                                                    | `/catalogue/duplicates`; manager guard                                     | inventoried only                                                                                  |
| Logos                                                         | `/catalogue/logos`; Owner guard                                            | inventoried only                                                                                  |
| Contributions                                                 | `/catalogue/contributions`; authenticated guard                            | inventoried only                                                                                  |
| General administration                                        | `/admin`; Owner guard                                                      | inventoried only                                                                                  |

Source route inventory is retained in `logs/64-admin-route-inventory-source.txt`. Route presence is
not reported as runtime acceptance.

## R7 authority and product-effect proof

The provider-free packet used evidence mode `owner_guided_visual_reconstruction`. Codex invoked the
official `smc-r7-handoff export` and `ingress` commands only after the Owner explicitly delegated
those commands in the conversation. The safe PNG was synthetic; no provider/model/research call or
third-party reference pixels were used.

The real worker accepted the exact checksum and dimensions, technical and factual/visual QA both
returned `pass`, and registration produced one ordinary `CatalogueMedia` candidate. Reviewer could
read and recommend but its decision mutation returned `403`. A different active Owner could read
the review context but `owner_decision_allowed=false` and exact R7 approval returned non-disclosing
`404`. The task-bound Owner approval returned `200`.

Registration, recommendation and Owner R7 review each left selection, suitability and publication
counts at zero. Only later ordinary Catalogue endpoints selected, marked suitable and published the
candidate. The Guest public DTO then identified the exact registered media. The R7 job remains in
the documented running umbrella state while its attempt is completed and its candidate is
registered/published; this package did not invent an additional job-completion transition.

The R7 target had no pre-existing public A, so same-item A-retention is not claimed from this R7
case. The separate real Owner replacement scenario proves A remains public until B completes.

## Executed checks and harness findings

- R5D: `4/4` final real browser scenarios.
- R5E: `4/4` scenarios passed in the preliminary combined run; the combined command was nonzero
  because a separate R5D screenshot helper raced before the final R5D rerun. Counts are not summed
  into a false green command total.
- R5B: `4/4`; R5C: `2/2`.
- publicity runner: 27 named checks; DTO contract: four schema evaluations, two expected-negative
  controls and ordinary-text acceptance.
- Quick Publish unique functional scenarios: deferred/one-action, safe replacement and role matrix;
  the first was deliberately rerun to supply serial state to the role test.
- selective batch: one real 3-item command and three final runner assertions.
- all materials runners passed syntax/compile checks.

Original stale-harness evidence is retained:

1. Quick recovery visual expected `Review required`, while current RC1 uses a later R6 status label.
   The preceding real Quick and replacement tests passed. No product state was changed to satisfy it.
2. Batch expected `2 ready` / `1 unchanged`; the actual accessible text was `Ready: 2` /
   `Already published: 1`. The external runner asserts these semantic values and completed the same
   real batch.

These are acceptance-harness maintenance findings, not established RC1 defects.

## Visual observations and limitations

Representative originals were inspected at source resolution across RU/EN, Light/Dark and
1440/768/390/320 CSS widths. Public/private sharing, neutral Saved, message policy/compose, Quick
completion/replacement, batch outcome, Timeline/Media Audit and Wishlist were readable without
horizontal page overflow in the asserted narrow states.

Non-blocking observations:

- specialist Timeline and Media Audit remain intentionally denser than the collector surfaces;
- a Quick Timeline automation row may display “Historical actor unavailable” where no performer
  identity is asserted; authorization/outcome remain truthful;
- viewport emulation is Chromium only; Firefox/WebKit, screen reader and physical devices remain
  outside this block.

## Cleanup and production boundary

R5B cleanup reported zero remaining users, Collections, items, Posts and Saved relationships.
R2B.2C exact fixture cleanup passed after both Owner and Wishlist checks. The remaining random R7
graph belongs solely to the disposable package database/bucket and was removed by deleting the
entire package-owned Compose stack/volumes/network. Package ports were checked free; the unrelated
`smc-r7g2-result-audit-postgres` container was not touched.

RC1 remained clean and unchanged. Production is **NOT TESTED / NOT DEPLOYED**. No live provider,
RC2, next Phase-B block, PR, merge, tag, registry push, migration or deployment was started.

## Evidence binding

The Git-derived evidence snapshot is
`dcfc5700074211cc1a1f18d38e57ef3ad44f0ebb`. The verified archive is
`artifacts/renovation-2026/R8B2-20261109-01-evidence.zip`, SHA-256
`d48395857c11dc0d1535c43b70c29e24fffe0161f9a8796dd191c85feded4d35`, with `97/97` payload
entries passing after separate extraction. The ZIP contains only selected final/diagnostic primary
logs, sanitized results, inspected screenshots, sanitized materials runners, Git state and payload
hashes; credentials, session/share tokens, signed URLs, private originals, the exported R7 packet
body and the synthetic operator raster are excluded. The final documentation SHA is reported in the
handoff because a Git commit cannot embed its own object ID.
