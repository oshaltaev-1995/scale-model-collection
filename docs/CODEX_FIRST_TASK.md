# Codex First Task — Specification Audit

Use this as the first Codex task after the repository is connected.

## Goal

Audit the documentation and turn the current product/architecture drafts into a coherent implementation-ready planning baseline.

**Do not build the application yet.**

## Required Reading

Read completely:

- `AGENTS.md`
- `README.md`
- `docs/PRODUCT.md`
- `docs/DOMAIN_MODEL.md`
- `docs/MVP_SCOPE.md`
- `docs/ARCHITECTURE.md`
- `docs/SECURITY.md`
- `docs/DEPLOYMENT.md`

## Task

1. Audit for:
   - contradictions;
   - duplicate concepts with different names;
   - missing domain invariants;
   - unsafe assumptions;
   - MVP scope leakage;
   - deployment/security contradictions;
   - premature over-specification;
   - decisions too vague to implement safely.

2. Do not silently resolve product-policy questions.

3. Create `docs/OPEN_QUESTIONS.md` containing:
   - only genuine unresolved decisions;
   - why each matters;
   - 2–3 options where useful;
   - a recommended option clearly marked as recommendation, not final decision.

4. Create `docs/IMPLEMENTATION_PLAN.md` with ordered milestones, dependencies, suggested tests and explicit exit criteria.

5. Keep these out of MVP:
   - AI;
   - billing;
   - global catalogue;
   - marketplace;
   - community/social features.

6. Implementation plan must contain Phase 0 foundation before feature coding:
   - repo scaffolding;
   - backend/frontend test harness;
   - environment/config strategy;
   - DB/migration setup;
   - health checks;
   - CI;
   - local Docker development;
   - initial tenant-isolation/security test pattern.

7. Review coherence of:
   - `PackagingRecord`;
   - `Disposition`;
   - `ItemEvent`;
   - future catalogue relationship.

8. Review PostgreSQL-backed durable job queue sufficiency for MVP and specify minimum locking/concurrency semantics. Do not add Redis unless requirements truly need it.

9. Ensure responsive/mobile requirements are represented in implementation milestones.

10. Do not create Angular/FastAPI product code in this task.

## Output

Commit documentation changes only.

Final report should include:

- contradictions found;
- decisions needing owner approval;
- files created/changed;
- recommended next Codex task after owner review.
