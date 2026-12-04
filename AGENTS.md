# AGENTS.md

## Purpose

This repository is the source of truth for the Scale Model Collection product.

Codex must use the documentation map below before making architectural or product decisions.

Keep this file short. Detailed rules belong in `docs/`.

## Read First

For any non-trivial task, read the relevant documents:

- `docs/PRODUCT.md` — product purpose, users and boundaries
- `docs/DOMAIN_MODEL.md` — canonical entities, invariants and operations
- `docs/MVP_SCOPE.md` — what is and is not MVP
- `docs/ARCHITECTURE.md` — technical architecture
- `docs/SECURITY.md` — security baseline
- `docs/DEPLOYMENT.md` — environments and deployment
- `docs/OPEN_QUESTIONS.md` — decisions that still require owner approval
- `docs/TECHNICAL_DECISIONS_RESEARCH.md` — technical evidence for approved controls
- `docs/DATASET_OBSERVATIONS.md` — privacy-safe real-world domain/import observations
- `docs/IMPLEMENTATION_PLAN.md` — approved ordering, dependencies and exit criteria
- `docs/PLATFORM_MASTER_ROADMAP.md` — canonical forward-looking product roadmap

If documents conflict, stop and report the conflict before implementation.

Document authority is: `MVP_SCOPE.md` for delivery scope, `DOMAIN_MODEL.md` for
domain names and invariants, `SECURITY.md` for security controls, and
`DEPLOYMENT.md` for operational requirements. `ARCHITECTURE.md` integrates those
decisions but does not override them. Recommendations in `OPEN_QUESTIONS.md` are
not decisions until the owner approves them. `TECHNICAL_DECISIONS_RESEARCH.md`
records the basis for controls adopted in the source-of-truth documents.
`PLATFORM_MASTER_ROADMAP.md` governs forward roadmap sequencing while preserving
the source-of-truth authority above and the historical implementation records.

## Current Product State

Legacy Collection MVP Phases 0 through 7 are implemented. Legacy Phase 8 is not the immediate
execution plan; future product/platform packages follow `docs/PLATFORM_MASTER_ROADMAP.md` and
require separately reviewed requests.

Do not expand an approved phase into a larger application implementation.

## Non-Negotiable Architecture

- Private GitHub monorepo.
- Angular frontend.
- FastAPI backend.
- PostgreSQL.
- Alembic migrations.
- Modular monolith for MVP.
- Separate background worker.
- PostgreSQL-backed durable job queue initially.
- Private S3-compatible media storage.
- RU + EN from first implementation.
- Responsive mobile web is MVP.
- App-managed auth with server-managed sessions and Secure HttpOnly cookies.
- Global catalogue is post-MVP and optional for personal items.
- AI is post-MVP and may only suggest changes.
- Billing, marketplace and community are not MVP.

Do not introduce microservices, Kubernetes, Redis, RabbitMQ or another major infrastructure dependency without an approved architecture change.

## Product Rules

- `CollectionItem` represents one physical collectible.
- Multiple similar/identical items are allowed.
- A user may have multiple collections and must have exactly one default.
- Item creation explicitly requires only target collection and name.
- `holding_role` (`collection` or `duplicate`) is independent of ownership lifecycle.
- Archive is orthogonal to lifecycle and holding role; `archived` is not a lifecycle value.
- Disposition never auto-archives; only terminal items can be explicitly archived.
- Voiding a disposition restores `owned`, the recorded prior holding role, and clears archive.
- A CollectionItem must not require a global catalogue record.
- Sold/exchanged/gifted items remain historical records.
- Valuation history must not be silently overwritten.
- The timeline is assembled from specialised records plus `CustomEvent`, not duplicate authoritative event rows.
- Important multi-record lifecycle changes are transactional.
- User data is private by default.
- User financial/seller information is private by default.
- User photos are private by default.
- Users must be able to export their data.
- Portable export includes original accepted photos and supports multiple collections.

## Catalogue Illustration Matching

- Match the card's chosen colour, livery, body, modification and equipment. Historical permission
  to ignore ordinary colour differences is superseded by the Owner's 4 December 2026 instruction.
- Reuse an illustration only when those documented requirements agree. For a card with several
  documented executions, retain separate image-to-execution bindings; one image does not cover
  conflicting colours.
- Preserve existing Catalogue UUIDs and personal links. A shared prototype is not sufficient
  evidence for merging distinct base Items. Follow `DOMAIN_MODEL.md` for Item/Variant identity.
- See `docs/CATALOGUE_ILLUSTRATION_COLOUR_POLICY.md` for the transition and audit rules, alongside
  the existing visual standard and actual-reference-input requirements.

## Security Rules

- Never trust frontend authorisation.
- Every private resource must be tenant/owner scoped.
- UUIDs are not authorisation.
- Add cross-user tests for private resources.
- Do not store auth credentials in browser localStorage.
- Never expose PostgreSQL publicly in production.
- Never commit secrets.
- Validate uploaded files as untrusted.
- Do not log passwords, session tokens, reset tokens or provider secrets.
- Do not implement a security-sensitive shortcut because it is “only MVP”.

## Internationalisation Rules

Do not hardcode Russian business states in persistence or API contracts.

All new user-facing system strings must support both EN and RU. Do not hard-code visible
English strings in components when the Angular i18n mechanism applies. User-entered or imported
content is never translated. Check every new route, dialog, and action in both locales before
completion.

Use stable codes, for example:

```text
owned
sold
purchase
exchange
```

Angular translates them to RU/EN.

User-entered text remains as entered.

## Database Rules

- All schema changes use Alembic migrations.
- Use PostgreSQL constraints for important invariants where appropriate.
- Money uses NUMERIC/DECIMAL semantics, never float.
- Avoid destructive migrations without an explicit recovery plan.
- Use transactions for sale/exchange/wishlist conversion and similar aggregate operations.

## Local Development Isolation

- Automated tests, E2E runs, visual-review workflows, and synthetic-data seeding must never mutate or reset the normal manual local-development database or media store.
- Use the isolated automation/visual Compose projects and their documented `*_test` databases and `*-test` buckets.
- Before any destructive/reset command, verify the target is explicitly test/E2E/visual, or use the separately confirmed `make dev-reset` command for an intentional manual-development reset.
- Codex must not use the manual development database or Garage bucket as scratch/test state.

## Implementation Workflow

Before editing code:

1. Read relevant docs.
2. State the intended scope.
3. Identify unresolved decisions/TBDs.
4. Do not invent policy decisions hidden inside code.
5. Create a concise implementation plan.
6. Implement only the approved slice.
7. Add/update tests.
8. Run relevant checks.
9. Report deviations and remaining risks.

If a task is broader than a reviewable change, split it into milestones.

## Scope Control

If requested work is in `MVP_SCOPE.md -> Explicitly Not MVP`, do not silently implement it.

Instead:

- report the scope conflict;
- propose a design note or follow-up task;
- wait for approval to change scope.

## Codex-Friendly Changes

Prefer tasks that produce reviewable commits/PRs:

- one foundation package;
- one domain module;
- one workflow;
- one security control;
- one migration;
- one focused UI feature.

Avoid an unreviewable “build the whole SaaS” change.

## Standing Git Workflow

For every task that changes the repository:

1. Before editing, inspect `git status`, the current branch, its upstream, and `origin`.
2. Preserve all existing and published history.
3. Never force-push or use `--force-with-lease`.
4. Never rewrite, squash, rebase, or merge published history merely to make a task push.
5. If the remote has diverged, a normal push is rejected, credentials fail, or completion would require history manipulation, stop and report the exact problem.
6. Before committing, inspect the final diff and verify only intended changes are tracked.
7. After validation, create a concise conventional commit and push the current branch normally to its upstream on `origin`.
8. Verify the worktree is clean and the resulting local `HEAD` is present on the remote.
9. Do not leave successfully completed work only in the local repository.

## Roadmap Execution

Before implementing a package from `docs/PLATFORM_MASTER_ROADMAP.md`, reconcile it against the
current code, migrations, tests, and source-of-truth documentation. Classify requirements as
complete, partial, missing, or conflicting; do not rebuild working functionality to match roadmap
numbering. If a roadmap requirement conflicts with approved domain behaviour, stop and report it.
Never begin the next roadmap package automatically.

When proposing framework/library versions, verify current stable versions from official primary documentation at implementation time.
