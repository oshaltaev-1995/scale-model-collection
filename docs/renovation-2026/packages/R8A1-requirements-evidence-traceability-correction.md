# R8A.1 — requirements/evidence traceability correction

**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`
**R8A material base:** `683d2670242d4442a9c183b24bd34424b1990163`
**Scope:** documentation/evidence only; no application, test, schema, dependency, budget or release-tooling change.

## Independent finding and bounded correction

R8A keeps its historical local PASS and authentic `36/36` backend plus `255/255` Angular evidence.
Independent review nevertheless set R8A to `NEEDS FIX`: several compound parent requirements were
treated as if one spot-check proved every condition, inherited evidence lacked exact scenario/SHA
links, and the R7 role table conflated Reviewer and exact-job Owner capabilities.

R8A.1 corrects only that evidence model:

- 152 stable parent IDs remain; 23 compound parents now expose 116 child conditions, for 245
  testable conditions in total;
- parent totals are recalculated to 4 `VERIFIED ON RC1`, 145 `INHERITED — APPLICABLE`, 0
  `NOT PROVEN`, 0 `CONTRADICTED`, and 3 `DEFERRED BY DECISION`;
- the 11 formerly fresh-verified rows have exact testcase, assertion, storage/database environment
  and corrected status;
- OWNER-UX-016/017/019/020/021, R5D.1, PRD-05 and mixed R7 rollback/runtime-role requirements are
  decomposed explicitly;
- the R7 matrix separates Reviewer-only, exact Owner-only, combined flags and unrelated Owner,
  without widening any permission;
- `R2-BUILD-001` points to the genuine optimized build at `5effca2...`; production frontend build
  inputs have an empty diff through RC1.

No additional test was necessary: the independently accepted R8A JUnit, exact source, accepted
package logs and Git input diffs supply the missing mapping. No prior package is retroactively
rewritten; the old report and ZIP remain historical evidence.

## Boundaries

R8A.1 does not certify physical devices, assistive technology, production roles, Cloud rollback,
live providers, legal rights conclusions or production deployment. The unchanged `npm ci` result
contains 23 advisories (1 low, 18 moderate, 4 high); disposition remains a Phase-B/security gate
input and no `audit fix` is authorized.

**R8B NOT STARTED. Production NOT TESTED / NOT DEPLOYED.**
