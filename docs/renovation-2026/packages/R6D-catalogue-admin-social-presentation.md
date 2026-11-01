# R6D — Catalogue Administration & Social Presentation

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Accepted base:** `codex/renovation-r6c` at
`253ec4fc2e742b8968edeb98d1690109b5e08730`

**Package branch:** `codex/renovation-r6d`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R6D is the bounded presentation/accessibility slice for the existing Catalogue administration and
social journeys. It changes no product policy, backend DTO, authorization predicate, persistence,
schema, migration or public projection. R1/R2 Catalogue governance and cumulative accepted R5
Directory/Follow/block/message/Exchange/Saved/Community/Notification contracts remain
authoritative.

R6C is independently accepted at the package base. Its tested frontend application is
`0bb4dc37d4865770168a0721f9e68a72d2ef0587`; the documentation-only accepted checkpoint is the
base above. The accepted initial optimized bundle is `692.38 kB` raw / `162.02 kB` transfer and
the sole/current Alembic head is `20261031_0071`.

## Source-to-finding checklist

This checklist was recorded before application edits. It maps each requested presentation result
to the existing authoritative component and the functional regression that must remain intact.

| Finding / surface                         | Existing source of truth                                                         | Bounded presentation change                                                                    | Preserved regression boundary                                                                   |
| ----------------------------------------- | -------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| `R2-UI-001` current/published distinction | media audit relationship states and item publication preview                     | shared calm current-status treatment with text and non-color cue                               | exact technical/selection/suitability/publication states remain independent; Reviewer read-only |
| `R2-UI-003` mobile admin density          | media audit toolbar/cards, item workspace readiness disclosure, Logos/Duplicates | current task first, progressive filters/evidence, compact natural-height rows                  | blockers and publication prerequisites remain visible; all evidence remains reachable           |
| `AUD9-019/020/021`                        | item workspace, media audit/history, merge preview and Owner administration      | consistent status, label/value and technical-disclosure geometry                               | UUID/checksum/fingerprint/history retained without becoming an ordinary-task headline           |
| `AUD9-011` public name wrapping           | Directory, public profile, Following/Followers, Notifications                    | natural word-boundary wrapping for display names; emergency wrapping only for handles/URLs/IDs | handle and identity remain distinct; no profile policy change                                   |
| `OWNER-SOC-003/004`                       | Community, Following/Followers and Unified Saved                                 | compact social action groups and no-media rows; content-first Community composer               | R5 cursor/return/focus/removal and neutral-unavailable behavior unchanged                       |
| Messages                                  | inbox/conversation and R5E source-return component                               | clearer participant/message/composer priority and subordinate safety/context actions           | initiation, send-time policy, Exchange context and return key unchanged                         |
| `OWNER-UX-022`                            | visible R6D counters plus `localized-count.ts`                                   | complete EN/RU count forms for the affected noun inventory                                     | no translation framework replacement or server count change                                     |
| `OWNER-UX-023`                            | populated Notifications and preferences                                          | actor/action/object/time sentence flow, calm read/unread hierarchy                             | exact target/fragment and mark-read semantics unchanged                                         |
| shared primary carry-over                 | Community publish, message send, admin/Create, item/media/moderation actions     | consume the R6C semantic primary role and verify normal/hover/focus/disabled in both themes    | no route-local permission or action semantics                                                   |
| role matrix                               | existing guards, `isOwner()` branches and backend R1/R2 tests                    | Owner mutations visible; Reviewer inspection calm and read-only                                | Ordinary/Guest denial remains server/guard enforced; no hidden functional mutations             |

## Baseline style and build audit

The unmodified accepted base builds successfully with optimization and localization. Its initial
bundle is exactly `692.38 kB / 162.02 kB`. Relevant compiled warning sizes are: item workspace
`8.00 kB`, media review `8.00 kB`, Logos `7.98 kB`, public profile `7.25 kB`, Messages `6.41 kB`,
Moderation `5.81 kB`, Duplicate review `6.30 kB`, and media audit `6.71 kB`. The configured
component warning/error limits remain `4/8 kB`; no limit or optimization change is authorized.

## Implementation and verification

### Implemented presentation boundary

- Added a shared calm `ui-status-current` treatment: readable text, check cue, semantic green
  surface/border and Light/Dark contrast without reusing warning red or Wishlist terracotta.
- Reordered Media Review so Images / Attention / History and the current action lead; advanced
  filters and technical evidence remain accessible disclosures. Narrow cards keep relationship,
  selection, suitability and publication facts independent rather than inventing one status.
- Simplified Catalogue item, audit, media-review, Owner Admin and Moderation headings/actions.
  UUIDs, fingerprints, provenance, history and publication evidence remain available in their
  accepted protected projections.
- Natural human-name wrapping now applies to Directory, Profile, Following, Followers and
  Notification actor text. Handles retain emergency identifier wrapping.
- Made Community content-first with a compact, explicit composer disclosure while preserving its
  draft/audience/link/media form state. Following/Followers rows and neutral Private followers use
  compact mobile geometry and keep exact relationship removal semantics.
- Removed the oversized empty media reservation from text-first Saved rows. Image, no-image and
  neutral unavailable relationships retain distinct safe projections, removal, cursor and return
  behavior.
- Rebuilt populated Notification text as localized actor-first content rather than adjacent visual
  fragments. Unread state keeps text plus a non-color marker and exact target/fragment semantics.
- Centralized the affected EN/RU counter forms for follower, profile, item, collection and saved
  entry. Tests cover `0, 1, 2, 5, 11, 21, 22, 25` in Russian and natural English singular/plural.
  The pre-existing `record` and `variant` helper forms remain separate; R6D did not implement or
  claim post/comment/result/image counters.
- During real visual review, corrected the Owner Admin eyebrow contrast and added a bounded
  candidate-image failure set to the item workspace. Failed public/candidate delivery now leaves
  readable text and placeholders rather than broken-image icons or false verification.

Messages, Discussion, Logos and Duplicates already met the bounded hierarchy after the shared R6
roles were applied; they received real populated/narrow visual and keyboard inspection rather than
unnecessary product or domain rewrites. No backend application source, DTO, policy, schema,
migration or storage contract changed.

### Preserved contracts

- Owner-only Catalogue mutations and calm Reviewer read-only inspection remain server/guard
  authoritative. No hidden functional Owner control exists for Reviewer, Ordinary or Guest.
- Publication, selection, suitability, rights, merge, Quick Publish, batch, logo and history
  semantics are unchanged.
- Directory opt-in, private Followers, symmetric block effects, recipient-directed ordinary
  messaging, exact Exchange invitations, Saved neutrality, Community audience/moderation and
  Notification targets remain unchanged.
- No Catalogue/private media, source, actor, block direction, rights evidence, storage key or
  technical payload was added to an ordinary/public DTO.

### Verification contract and result

Tested frontend application: `93c5ad77e28d30f746d7428adea7bed440906306`.
The browser harness is retained in the evidence archive with SHA-256
`a7282b794716ad6b214a13f6b9fb3481574f61dfcde6898b1b94dce155010902`.

| Gate                         | Result                                                                                                                                                                                                       |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| behavior red baseline        | `12 failed / 59 passed`; later focused discovery exposed `3 failed / 61 passed` before correction                                                                                                            |
| final focused Angular        | `143/143`                                                                                                                                                                                                    |
| final full Angular           | `778/778` in `102` files                                                                                                                                                                                     |
| bounded PostgreSQL contracts | `10/10` across Catalogue roles/media, Follow/block, ordinary/Exchange messaging, Saved, Notifications and Community                                                                                          |
| browser                      | `53` assertions, `20` settled original captures, zero claimed horizontal-overflow/broken-image state                                                                                                         |
| accessibility                | `16` Axe scans, zero violations; `18` incomplete rule occurrences / `306` indeterminate nodes; `8` explicit primary/status contrast state sets                                                               |
| localization / lint          | RU/EN `3783/3783`; Angular lint pass                                                                                                                                                                         |
| formatting                   | all changed supported files pass except the two already-unformatted large Angular templates (`community-page.html`, item workspace); their diff remains bounded and no repository-wide rewrite was performed |
| optimized builds             | web/native pass; `692.57 kB / 162.02 kB`, a `+0.19 kB / +0.00 kB` delta from accepted R6C                                                                                                                    |
| schema                       | sole/current `20261031_0071`; `alembic check` reports no operations                                                                                                                                          |
| cleanup                      | exact R2D2D/R3B/R5B/R5C/R5D/R5E cleanup passed; six R3B objects removed; regression DB and `oma-r6d` stack/volumes/network removed; all six package ports absent                                             |

Existing component warnings remain honest: item workspace and media review compile at the unchanged
`8.00 kB` hard boundary, Logos `7.98 kB`, public Profile `7.38 kB`, Messages `6.41 kB`, Moderation
`5.81 kB` and Duplicates `6.30 kB`. No budget was raised and no route stylesheet was moved globally
to evade one.

### Evidence attribution and limits

The 20 originals cover EN/RU, Light/Dark and 1440/768/390/320 CSS px across Directory/Profile,
Following/Followers, Community/Discussion, Saved, Messages, Notifications/preferences, Catalogue
records/item/media Images/Attention/History, Logos, Duplicates, Reviewer and Owner Admin. Every
original was inspected. Chromium is the only runtime browser exercised. Firefox/WebKit executables
were not installed and were not downloaded for evidence inflation. Physical Safari/iPhone,
native-device runtime, screen readers and complete 200% zoom/reflow remain R6E/R8 work.
The Axe incomplete set is retained rather than promoted to a pass: `290` composited/gradient
contrast nodes, `15` prohibited-ARIA indeterminate nodes and one table-header association require
the broader R6E assistive/manual matrix. R6D manually reviewed every capture and the eight changed
primary/current contrast states, but does not claim exhaustive manual clearance of all `306` nodes.

Production remains unchanged, `NOT TESTED`, `NOT DEPLOYED`. R6E, R7 and R8 did not start.
