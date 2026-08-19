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
- `docs/TECHNICAL_DECISIONS_RESEARCH.md` — evidence-backed technical recommendations, not approvals
- `docs/IMPLEMENTATION_PLAN.md` — approved ordering, dependencies and exit criteria

If documents conflict, stop and report the conflict before implementation.

Document authority is: `MVP_SCOPE.md` for delivery scope, `DOMAIN_MODEL.md` for
domain names and invariants, `SECURITY.md` for security controls, and
`DEPLOYMENT.md` for operational requirements. `ARCHITECTURE.md` integrates those
decisions but does not override them. Recommendations in `OPEN_QUESTIONS.md` and
`TECHNICAL_DECISIONS_RESEARCH.md` are not decisions until the owner approves them.

## Current Product State

Implementation has not started.

The project is intentionally in architecture/specification phase.

Do not create a large application implementation merely because the repository is empty.

First tasks should improve/validate the specification, identify contradictions, propose implementation plans and scaffold only what has been explicitly approved.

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
- A CollectionItem must not require a global catalogue record.
- Sold/exchanged/gifted items remain historical records.
- Valuation history must not be silently overwritten.
- Important multi-record lifecycle changes are transactional.
- User data is private by default.
- User financial/seller information is private by default.
- User photos are private by default.
- Users must be able to export their data.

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

## First Recommended Repository Task

Before feature code:

1. Audit all current Markdown documents for contradictions.
2. Create `docs/OPEN_QUESTIONS.md` containing only genuine unresolved decisions.
3. Create `docs/IMPLEMENTATION_PLAN.md` with milestones and dependencies.
4. Propose repository scaffolding and development-tool choices.
5. Do not implement product features yet.
6. Commit the documentation changes in one focused change.

When proposing framework/library versions, verify current stable versions from official primary documentation at implementation time.
