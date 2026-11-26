# Materials, storage and verification

Prepared26 November2026. Original source files, old chat records and working copies are retained. The package itself is outside application Git repositories and Codex-managed temporary worktrees, at `$HOME/Code/OMA-VERSTAS-HANDOFF-20261126` (owner-only directory).

## Independent material storage

`manifest/files.jsonl` is the source-to-copy map. Each row includes original source path, independent package path, purpose/criticality, byte size, SHA-256, snapshot date, source-stability check, independent-inode check and copy method. Objects live in `private/objects/sha256/<first-two-hex>/<sha256>` and are immutable archive files. Identical bytes from multiple source paths are stored once; their provenance rows remain separate.

APFS clonefile was verified with different source/target inodes. Large files are ordinary independent file copies sharing immutable storage extents; they are **not hardlinks or symlinks to old sources**. Deleting an original filename cannot delete its package copy. This is independence from the old chat/worktree lifecycle, not protection from failure of this same physical disk. Copying the full package onto another filesystem requires its reported logical unique size in free space.

Because original data is retained and only about12GiB was initially free, large native logs use a mixture of verified gzip and APFS snapshots. A2GiB free-space reserve halted redundant compression; only newly created failed/redundant package gzip copies were replaced after byte verification. No original was removed. Do not interpret `du` on APFS clones as exclusive newly consumed physical storage, or promise that deleting the old chat immediately frees its entire apparent size.

## History and Git

- `private/history/<thread>-items.jsonl.gz`: documented App Server paginated full-item exports, retaining original items rather than only summaries. Receipts give counts, pages, hashes and exact source relations.
- `manifest/related-thread-api-export.json`: all discovered scoped descendant exports and any unavailable IDs. No unrelated chat content was exported.
- `manifest/native-history-archive.json`: independent native source-log snapshots for the scoped logs that exist locally, with original/archived hashes and round-trip or independent-prefix verification.
- `private/history/owner-messages.jsonl.gz`: a convenience index of actual Owner text messages, not a substitute for full history.
- `private/repository-all-refs.bundle`: complete referenced Git history. Original working-tree changes/untracked lists are separate in `private/git-worktree-state/`; untracked substantive files have manifest object copies.
- `FINAL-EXPORT.md`: required after the current old-chat turn completes. Internal preparation does not claim that an unsent final answer was already exported.

## Checks and how to repeat them

Run `python3 tools/verify_package.py` from the package root. It reads only the package and verifies all unique objects, manifest mappings, critical source-copy closure, history gzip readability/record counts, native snapshot hashes, source-archive readability and directly viewable quality anchors. It writes a verification report inside `manifest/`; it does not touch original materials or production. Git restore verification has its own retained receipt.

Check `manifest/package-verification.json`, `manifest/package-inventory.json`, `manifest/critical-closure.json`, `manifest/documentation-publication.json`, and, after final capture, `manifest/final-history-export.json`. A hash proves byte preservation, not the completeness or correctness of the instruction set. The independent acceptance chat must explain the workflow, inspect the actual anchors and report semantic gaps.

Dependency/build/language caches and credential-bearing stores are deliberately excluded in `manifest/excluded-materials.json`. Restore locked dependencies with the pinned source instructions. Keychain, global authentication stores, cookies, SSH private keys and secret env values are not exported. Preserve the permanent Docker disk until its saved DB/media volumes have been separately verified; its image cache and user data are different categories.

## Missing originals and qualified recovery

`manifest/missing-original-inputs.json` and `staging/missing-original-reconciliation.json` retain the original findings. `staging/source-recovery-addendum.json` and `staging/conversation-input-images-recovery.json` supersede the earlier finding that the Start reference content was unavailable: exact transmitted images were subsequently recovered from source history. Desktop byte identity is still not asserted.

The latest15Nov/16Nov/NAP22 source image payloads are preserved and match19/19,19/19,26/26 recorded hashes. Their original ZIP containers are missing. Four Best covers and the remaining48 JSON have exact independent copies. A historical R8B41 ZIP was recovered as a single verified nested member. Four initial Bootstrap/Archives1–3 original containers and some old temporary screenshots were not located. The actual RKN letter is not available; only the Owner's excerpt is preserved.

**Full original-input completeness remains qualified. Do not recommend deleting the old chat on the basis of this package alone.** First finish the final history export, complete new-chat acceptance and resolve or explicitly accept the listed original-material gaps with the Owner.
