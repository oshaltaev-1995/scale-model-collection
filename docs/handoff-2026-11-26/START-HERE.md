# OMA VERSTAS — start here

Prepared **26 November 2026, Europe/Helsinki**. **Package prepared; independent acceptance in a new chat is required.** This package is not authorization to generate, publish, deploy, or delete anything.

## Read in this order

1. `PROJECT-STATE.md` — exact application/repository/runtime state and evidence dates.
2. `FACTORY-RUNBOOK.md` — highest priority: exact contract, accepted visual anchors, actual dispatched prompts, model identity, publication/replacement rules and blocked master hashes.
3. `CATALOGUE-STATE.md` — fresh census, closed historical waves, protected records and unimported research.
4. `PRODUCT-DIRECTION.md`, `MILA-WORKFLOW.md`, `RELEASE-RUNBOOK.md`, `LEGAL-STATE.md`.
5. `ACTIVE-WORK.md`, `DECISIONS-AND-OPEN-ITEMS.md` and `MANIFEST-AND-VERIFICATION.md` — active/legacy queue distinctions, limits, missing original containers and the acceptance procedure.

## Locate the independent materials

Package root: `$HOME/Code/OMA-VERSTAS-HANDOFF-20261126`.

- `private/` contains the original history snapshots/exports, repository bundle, content-addressed source materials and recovered original conversation images. Never upload this directory to GitHub or another service.
- `manifest/files.jsonl` maps an original absolute source path to its independent stored file, size and SHA-256. Original source paths in runbooks are provenance, not a requirement that those files remain in the old chat's folders.
- Resolve a material using `python3 tools/resolve_material.py --source '/exact/original/path' --verify` from the package root. Read the printed file. Use `--materialize /new/target/name.ext` only when a tool requires the original extension; existing files are never overwritten.
- `working/quality-anchors/` provides directly viewable copies of the approved angle anchor and latest framing examples. Its index records their exact checksums and provenance.
- `private/history/` contains the documented App Server export and independent native snapshots. `FINAL-EXPORT.md` explains the final active-turn tail capture required after the old chat finishes.

## Source and branch boundaries

Repository: `https://github.com/oshaltaev-1995/scale-model-collection`.

Production application and `origin/main`: **`2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`**. The primary local folder `$HOME/Code/scale-model-collection` is checked out on the **older** `codex/prod-uat-closeout-20261110` at `8239b49fbb027b2bb1b99ba45547ff48c74a96aa`. Do not infer current application behavior from that checkout.

Use the preserved UX worktree `$HOME/Code/scale-model-collection-ux-demo-pass1` at `774a5452cc09d2a3b69161aec2494c080d256a3e`, the factory closeout worktree at `e53ae3a57709b4caacefdf7ffc2c451bab6a484b`, or the source bundle/current-main snapshot as appropriate. No automatic merge/rebase is authorized by this handoff.

Mila setup documentation is in the **separate** ref `codex/mila-collaboration-setup-20261126`, commit **`a969f767ed002ac3af734c9b733a63c330484592`**. It is not in main/UX. Its files and Git objects are preserved here. Do not recreate her 21 issues, 14 Clockify tasks, or 9h.

## Immediate next actions after acceptance

- Mila: [#1 — Define the sitemap and guest/member flows](https://github.com/oshaltaev-1995/scale-model-collection/issues/1), Ready. #9 now explicitly includes homepage HTML/SCSS.
- Catalogue: all **548 NAP entries have a primary illustration**, freshly observed on 26 November. Do not resume an obsolete missing-48/16-HOLD/next-100 wave. Audit the 21 new research datasets before any future import; keep unresolved identity bridges open.
- Factory: preserve the approved Katyusha angle and late native framing; verify the actual model/variant against references, then use the runbook and the current ledger. No automatic family-image substitution.
- Storage: retain the old chat and every original. Accept this package independently first; source completeness has qualified gaps. Cleanup is a later, separately reviewed action.

This pass changes documentation and one explicitly authorized GitHub issue only. It is not a release or new catalogue publication.
