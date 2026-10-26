# Renovation Roadmap R0–R8

**Status:** additive programme roadmap, established by R0 on 2026-10-26.

The roadmap is ordered by risk and dependency. It is not a promise that every listed behaviour is
already approved. The decision register and the repository's authoritative documents govern any
conflict.

## Programme packages and recurring acceptance

| Package | Objective | Entry gate | Exit evidence |
|---|---|---|---|
| R0 — Discovery | Reconcile code, contracts, migrations, owner evidence, and audit history. | Clean canonical repository and supplied evidence available. | Baseline, normalized backlog, decisions, source index, and run report. |
| R1 — Safety and public entry | Restore continuous guest Catalogue access; settle contribution/reviewer rights; correct and independently verify publication-consent predicates/revocation; close essential navigation/session safety gaps. | R0 accepted; R1 slices explicitly approved. | Focused API/UI/browser tests, two-account privacy evidence where applicable, no private projection regressions. |
| R2 — Catalogue administration | Consolidate owner Catalogue authoring, review, duplicate, media, and publication work without weakening role enforcement. | Catalogue role contract approved. | Owner/reviewer authorization matrix, audit-history preservation, responsive workflow evidence. |
| R3 — Item and media workspace | Make the physical item workspace coherent while preserving private media, acquisition, packaging, tags, categories, characteristics, and separate notes. | Item/media privacy contract unchanged or amended by ADR. | Owner-item regression matrix, media priority/fallback tests, mobile/desktop evidence. |
| R4 — Lifecycle and removal | Unify disposition, archive, restore, and recoverable mistaken-entry removal. | Mistaken-entry ADR approved. | State-transition tests, 30-day recovery evidence, import/export and history invariants. |
| R5 — Discovery, connections, and Saved | Add opt-in collector discovery, subscriptions/followers presentation, DM initiation policy, social simplification, and an aggregated Saved experience. | Discoverability/DM and Saved ADRs approved. | Multi-account privacy matrix, block/opt-out coverage, data-preserving aggregate Saved UI. |
| R6 — Shared design and accessibility | Reconcile navigation, theme glyphs, footer, responsive layouts, analytics presentation, localization, and accessibility. | R1–R5 interaction contracts stable enough to avoid rework. | RU/EN responsive matrix, keyboard/focus/screen-reader checks, visual regression evidence. |
| R7 — Controlled media recovery | Assess and, only after owner approval, repair catalogue illustration gaps under the approved visual and rights standard. | R2 review tooling sufficient; explicit cohort/source approval; backup and dry-run ready. | Candidate manifest, rights/provenance, owner review, bounded mutation log, rollback evidence. |
| R8 — Independent release acceptance | Gate every authorized small release and, eventually, the public-launch candidate. | A specific reviewable release candidate and explicit deploy authorization; no blocker for that candidate. | Candidate-scoped backend/frontend/browser/i18n/security gates, backup/rollback proof, production smoke, residual register. |

## R1 decomposition

R1 should be delivered as independently reviewable slices rather than one broad change:

1. **R1A — Publication-consent fail-closed correction.** Treat `AUD4-001` as the first security
   gate: reconcile the correlated predicate's missing optional-`location` requirement, add a central
   predicate contract test, and use isolated two-account cases across every current call site —
   direct profile, follow, feed/activity, Community interests/posts/comments/mentions/Saved,
   notifications, messaging, public Exchange, ShareLinks, and exchange-offer projections.
2. **R1B — Guest Catalogue continuity.** Prevent anonymous Catalogue detail from being invalidated
   by an authenticated Exchange request; cover protected offers and list → detail → back/refresh in
   RU and EN without weakening unrelated session expiry.
3. **R1C — Catalogue contribution access contract.** The owner brief records PRD-01 as prior
   direction; after explicit package approval, reviewer scope, and source-of-truth amendment,
   remove ordinary-user write entry points server-side first, preserve existing records and audit
   history, then remove misleading UI.
4. **R1D — Essential navigation/session safety.** Address logout-all confirmation, scroll
   restoration, and the Community-notification deep-link defect with focused regressions.

R1A and R1B are complete work-branch packages with `PASS` package verdicts; neither is merged or
deployed. R1C and R1D remain queued until their separate entry conditions and owner authorizations
are met. No package begins automatically after R1B.

## Cross-package invariants

- A `CatalogueItem` is reference data; a `CollectionItem` is a user's physical object.
- Personal item media stays private unless a separate, explicit public-media contract is approved.
- `description` and `private_notes` remain distinct.
- Historical records, moderation decisions, rights/provenance, and lifecycle events are preserved.
- Money keeps amount and currency semantics; imports/exports and portable restore remain intact.
- Privacy is opt-in and fail-closed; block and revocation must apply to every projection.
- R7 never means unbounded generation or automatic publication.
- No package deploys itself. Production change needs an explicit release package and gate.

## Dependency outline

```text
R0 ── R1 safety/contracts
       ├─ R2 Catalogue administration ── R7 controlled media batches
       ├─ R3 item/media workspace ────── R4 lifecycle/removal
       └─ R5 discovery/connections/Saved
             └─ R6 shared design/accessibility

Any authorized small release from R1–R7 ── R8 independent acceptance
Final public-launch candidate ──────────── R8 full launch gate
```

R8 repeats after every release; it is not postponed until all R1–R7 work is complete. R7 depends
primarily on safe R2 review tooling and explicit media approval, not on completion of every R6 item.
