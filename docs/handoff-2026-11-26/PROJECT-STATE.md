# Project state at handoff

All dates below are **26 November 2026, Europe/Helsinki**, unless explicitly historical. Status labels distinguish **CONFIRMED**, **ACCEPTED DECISION**, **PROPOSAL/DEFERRED**, and **REQUIRES VERIFICATION**. The exact runtime, source and item observations are timestamped in `staging/` and indexed by the package manifest.

## Client, chat and source locations

**CONFIRMED locally:** installed desktop bundle `com.openai.codex`, version `26.1117.41037`, build `29803`, located at `/Applications/ChatGPT.app`. Bundled CLI is `0.171.0-alpha.13`. Do not confuse the installed filename with a different product or assume a newer version.

Source chat: **`01a179a6-b916-7db2-9b4d-af3fc1e7e168`**, title **Изучить архивы проекта**, host `local`. Its associated cwd `$HOME/Documents/ChatGPT/scale-model-collection` now contains only a remaining `docs/` directory; it is not a Git checkout. Those remaining files are independently preserved. Open an actual Code checkout in the new chat.

`manifest/git-before.json` records all six existing project checkouts, branch/upstream/HEAD, status, origin and unpushed commit inspection before preparation. All existing source checkouts had no staged/unstaged tracked changes and no local commits missing from their remotes. The primary checkout had the untracked Figma pilot; its files are preserved. Missing/prunable old temporary worktree entries were recorded, not pruned.

| Ref / purpose                       | SHA                                        | Local location                                             |
| ----------------------------------- | ------------------------------------------ | ---------------------------------------------------------- |
| origin/main / running application   | `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1` | Use pinned Git object/current-main snapshot                |
| Primary checkout, older UAT branch  | `8239b49fbb027b2bb1b99ba45547ff48c74a96aa` | `$HOME/Code/scale-model-collection`                        |
| Existing UX branch                  | `774a5452cc09d2a3b69161aec2494c080d256a3e` | `$HOME/Code/scale-model-collection-ux-demo-pass1`          |
| Mila independent clone, same UX ref | `774a5452cc09d2a3b69161aec2494c080d256a3e` | `$HOME/Code/scale-model-collection-mila`                   |
| Collaboration setup docs            | `a969f767ed002ac3af734c9b733a63c330484592` | `$HOME/Code/scale-model-collection-collaboration-20261126` |
| NAP closeout/source records         | `e53ae3a57709b4caacefdf7ffc2c451bab6a484b` | `$HOME/Code/scale-model-collection-nap-final-20261120`     |
| RU/EN normalization records         | `59107d1b905c5a149c71b4a3e7c2d99c1d296538` | `$HOME/Code/scale-model-collection-names-20261126`         |

**CONFIRMED:** exact required remote refs matched on this pass. UX is zero commits behind main and four ahead; the difference is five documentation files, not an unintegrated alternative application. No history or author was rewritten. Mila clone remains clean with its original tracking branch. See `MILA-WORKFLOW.md` for isolated identity/authentication.

## Running production — fresh read-only observations

**CONFIRMED 13:05:44 EET:** an authorized existing SSH alias was used for a constrained read-only runtime probe. Backend and worker use accepted digest `d88af148…`; edge uses `4b912a47…`. Full immutable digests are in `staging/production-runtime-readback-20261126.json`. OCI revision on all three is exactly `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`. Containers and PostgreSQL were running/healthy, with zero application restart counts at observation.

The existing migration role executed SELECT only with `default_transaction_read_only=on`. The sole Alembic head was **`20261117_0080`**. The protected production deployment record was `committed`; its observed SHA-256 is in that receipt. No production database, media, runtime, registration flag or deployment was changed by this pass.

Fresh anonymous `/health/ready` returned 200/ready, and legal configuration reported open registration. These observations establish the stated boundaries; they are not a new release gate or backup/restore test. The earlier November release/gate evidence remains historical and is not relabelled as today's PASS.

**CONFIRMED public catalogue observation:** 1243 distinct public item UUIDs, all 548 NAP entries and all 640 DeAgostini entries with primary images. Three image gaps are outside those cohorts. The paginated observation is not an atomic database backup. See `CATALOGUE-STATE.md` for the manufacturer-group distinction, dates, media IDs, series status caveats and protected AL #28.

## Local stands and saved data

The previously saved isolated UX stand is `http://127.0.0.1:24302`; Mailpit is `http://127.0.0.1:28027`. Existing Compose/run commands and evidence remain in the canonical UX/release records; resolve their independent copies through the manifest. Do not seed/reset the normal manual development database or media bucket.

**REQUIRES VERIFICATION:** Docker context is `desktop-linux`, but the local daemon was not reachable. It was not started or restarted. Therefore this pass does not claim that the stand is running or that its saved database/media have been restored successfully.

The persistent Docker sparse disk remains at `$HOME/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw`; exact logical/allocated sizes are recorded in `staging/docker-preservation-status.json`. It was not copied because it is a permanent host store outside the chat, potentially very large and partly reproducible. **Its DB/media volumes may be non-reproducible. Retain this file until their contents and an independent volume backup are verified. Do not classify the entire disk as disposable cache.**

Environment access remains in its original secure local/production locations. The package records paths and purposes, not credential values. Keychain, global auth stores, cookies, SSH private keys and environment-secret files are not exported. Locked dependencies, frontend build output and language caches can be reconstructed using the pinned repository instructions; see `manifest/excluded-materials.json`.

## Processes and mutable snapshot boundary

No factory generation, catalogue publication, release gate, migration or deployment was initiated in this pass. Existing application/browser helpers were not stopped. Package preparation spawned only scoped history exporters, file hash/copy processes, read-only probes and documentation checks.

The old root chat and this pass's research children continued appending history during preparation. Native logs are independent point-in-time snapshots; supported App Server exports are separately timestamped. The last active-turn tail and final answers must be exported **after this response finishes**, using `FINAL-EXPORT.md`. That is an explicit remaining boundary, not an assertion that the final response was already archived.

A subsequent read-only production transaction at 13:54:15 EET found no active illustration/render/upload/R7/related worker jobs, but retained 26 old QuickPublish intents whose media are failed and whose upload expiries passed 16–18 November. See `ACTIVE-WORK.md` and its exact private receipt. These are not 26 active uploads or a new publication queue; no automatic retry or cleanup is authorized. Ordinary production traffic remains live outside each recorded observation boundary.

## Repository recovery and code state

`private/repository-all-refs.bundle` preserves the repository's complete referenced Git history, including 258 refs/worktree heads at the pre-documentation boundary. `private/git-worktree-state/` contains binary staged/unstaged patches (empty at baseline), the exact ref list and untracked file lists. Untracked/ignored substantive material is preserved separately in the content-addressed archive; a bundle alone would not include it.

No Git LFS usage was found in the inspected project attributes/object layout. The pinned current-main source archive is `private/source-origin-main-2d7afe9.tar.gz`. It is an ordinary source snapshot without dependencies or local secrets. Do not assume the bundle's default HEAD is main: it reflects the older primary checkout. Select `refs/remotes/origin/main` or the exact required SHA explicitly when restoring.

The new handoff documentation branch is `codex/oma-handoff-20261126`. Its exact published commit and proof are recorded in `manifest/documentation-publication.json` after the normal push. Main, the UX branch, names branch, factory branch and production remain at their recorded values. No PR is created by this preparation: the current CI workflow runs for every PR, and a full CI run is outside this pass.
