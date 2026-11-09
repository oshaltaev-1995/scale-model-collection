# R8B2.1 — acceptance-evidence correction report

**Run date:** 2026-11-09  
**Branch:** `codex/renovation-r8b2-1`  
**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Materials base:** `85ba10b11ed4bfdcb23a3ffb7c24e4fa9c793bc0`  
**Alembic:** `20261108_0077`

## Status

**R8B2.1 LOCAL PASS / INDEPENDENT ACCEPTANCE PENDING**

R8B2 historical local `PASS` remains recorded. Independent review's R8B2 disposition is
`NEEDS FIX (acceptance evidence)`. No reproducible RC1 product defect was established in this
correction. No application, test, dependency, migration, budget or release-tooling file changed.

## Executed corrections

1. **Publicity:** one graph, 11 predeclared states, 88 independent observed requests. Profile,
   Collection and item canonical access changed only with their corresponding boundaries; the same
   share remained `200` through canonical revocation and became `404` only after share revocation.
2. **DTOs:** allowlists were transcribed from frozen Pydantic contracts. Real DTOs passed. Unknown
   paths `owner.acceptance_probe`, `links[].acceptance_probe`,
   `personal_media_summary.acceptance_probe`, Owner top-level `acceptance_probe`, and a private
   marker embedded in a public string all failed. Ordinary `generation` text passed.
3. **Saved:** Wishlist changed through UI while settled Unified Saved relationship keys remained
   identical. Community OFF yielded exactly one neutral `community_post` relation: no content,
   target identity or link; removal and page reload yielded total `0`.
4. **Batch:** the frozen test again failed only `/2 ready/` versus actual `Ready: 2` before command
   execution. The semantic runner completed batch `9a0a6b68-b6bc-46a0-8be9-6a990f71c482` with
   `1/1/1`. Reviewer history and valid preview returned `200`; a valid command POST returned `403`.
   Counts and hashes of the batch, its three result rows and exact item's publication event were
   identical before/after.
5. **Quick Publish:** the real candidate/durable/replacement subset passed `2/2`. Five current
   recovery states were separately asserted at 390 px using substituted responses and are labelled
   presentation-only. The real durable status before that presentation runner was `published`.
6. **Media Audit:** item `19ec2014-9400-41a6-b5c4-e11dfcfd7ca1`, media
   `1673b17e-5295-5d39-8e7d-bb431222a2e5` produced one exact Images row and 12 exact History
   events. Publication event/source `e288b067-8c43-48e7-aa7c-e4d2bcadd94e` and related media match
   the item Timeline.

## R7 evidence attribution and authority

No R7 operation was repeated. Original evidence is interpreted as follows:

- Codex invoked official export/ingress CLI after explicit delegation from Oleg; the worker accepted
  the result. The role and Catalogue calls used the application with ASGI transport.
- The contract at `R7-controlled-media-recovery-contract.md:448-451` separates Reviewer
  recommendation, exact authorized-Owner candidate review, ordinary Owner selection/suitability and
  ordinary Owner publication/revocation.
- Frozen routes enforce recommendation through `ReviewerUnsafeAuth` plus Reviewer role check
  (`api/r7_review.py:500-524`). Candidate approve/reject use `OwnerAdminUnsafeAuth` and the R7
  exact-owner guard (`api/catalogue_media.py:1335-1358,1423-1452`; `r7_review.py:748-773`). Selection,
  suitability, publication and revocation use their separate `OwnerAdminUnsafeAuth` routes
  (`api/catalogue_media.py:1724-1744`; `api/catalogue_illustration_review.py:1220-1250,1307-1368`).
- Therefore Reviewer `403`, different Owner `404`, assigned Owner `200` are retained for R7
  recommendation/decision scope. The other-Owner `404` is not projected onto a later Catalogue
  endpoint that was not tested with that actor.
- Product-effect snapshots are: after registration; after combined recommendation + task-bound
  Owner approval; after separate Catalogue selection/suitability/publication. A distinct snapshot
  immediately after recommendation was not taken and is not claimed.

## Command ledger

| Evidence                                                 | Exit/result        | Meaning                                                                       |
| -------------------------------------------------------- | ------------------ | ----------------------------------------------------------------------------- |
| original `logs/05-social-browser.log`                    | nonzero            | preliminary combined social run; not final R5D green evidence                 |
| original `logs/10-r5d-browser.log`                       | green `4/4`        | final independent R5D rerun                                                   |
| original `logs/50-owner-batch-browser.log`               | nonzero            | real fixture reached preview; obsolete copy/order assertion stopped execution |
| original `logs/53-owner-batch-material-runner-final.log` | green              | actual original semantic batch completion                                     |
| new `logs/24-owner-batch-original-preview.log`           | nonzero            | same frozen preview assertion reproduced                                      |
| new `logs/25-owner-batch-semantic.log`                   | green              | actual new semantic batch completion                                          |
| new `logs/27-reviewer-batch-denial.log`                  | green              | valid Reviewer preview + exact POST `403`                                     |
| new `logs/26`, `28`, `29`                                | equal / diff empty | no command/result/publication mutation from denied POST                       |

Runner-development failures in logs `11`, `17`–`19`, `21`, `30` and `33` are retained outside the
primary claim set where useful; they are materials-runner iteration findings, not RC1 failures.

## Visual inspection

Every new original was opened at source resolution. The final evidence selection includes settled
publicity, exact Community-OFF/Wishlist, real Quick and replacement, five presentation-only recovery
states, real batch preview/confirmation/results and exact Media Audit. The previous loading-only
Guest image and top-only History image were recaptured after explicit settled/event visibility.

The new real Quick run supplies an actual 768 px source. Other selected evidence is 1440, 390 and
320 px. No statement attributes a 768 image to the original 97-file R8B2 ZIP.

## Original evidence binding

The unchanged original ZIP was rehashed as
`d48395857c11dc0d1535c43b70c29e24fffe0161f9a8796dd191c85feded4d35`; its manifest passed
`97/97` after another separate extraction. Original snapshot remains
`dcfc5700074211cc1a1f18d38e57ef3ad44f0ebb`.

R8B2.1 evidence snapshot is `223e85fad5c4abe67b813c089ab31931416c2b93`. The new archive is
`artifacts/renovation-2026/R8B21-20261109-01-evidence.zip`, SHA-256
`e615d9f8912cf8873188443b60617751a103b90a2beb3701c0c07266564db642`; `97/97` payload hashes
passed after separate extraction. Final documentation SHA is reported in the handoff because a Git
commit cannot embed its own object ID.

## Cleanup

The R5B fixture reported zero users, Collections, items, Posts and both Saved relationship types.
The R2B.2C cleanup removed the exact fixture owner/reviewer/ordinary users and all items, media,
batch commands and Wishlist rows associated with its bounded manufacturer/accounts. Compose project
`smc-r8b21` then removed its five containers, three volumes and one network. Ports `55511`, `13961`,
`18161`, `11161`, `18061` and `14361` had zero listeners. The unrelated
`smc-r7g2-result-audit-postgres` container was observed and not touched.

Production remains **NOT TESTED / NOT DEPLOYED**. No next Phase-B block, RC, PR, merge, tag or
deployment was started.
