# R8A.1 requirements/evidence traceability correction — run report

**Run date:** 2026-11-08
**Branch:** `codex/renovation-r8a1`
**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`
**Base materials:** `683d2670242d4442a9c183b24bd34424b1990163`
**Previous evidence snapshot:** `6cd98d55edc8f378d21c4ea5bac0895df2b9e660`

## Outcome

Independent R8A review confirmed the original JUnit (`36/36`, `255/255`) and ZIP integrity, found no
application defect, and returned `NEEDS FIX` for traceability and authority presentation. R8A.1
retains the original R8A local PASS as history and replaces neither its report nor its ZIP.

### Finding → correction → evidence

| Independent finding                                     | Correction                                                                                                                                                                         | Evidence                                                                              |
| ------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| 152 parent IDs hid compound conditions                  | Counted 245 testable conditions and gave 23 compound parents stable child labels.                                                                                                  | R8A obligation registry condition ledger and arithmetic `129 + 116`.                  |
| OWNER/R3/R4/R5 corrective findings were over-compressed | Added exact scenario links for drafts, A→B, current Collection versus origin return, image recovery/credit, Portable commit/rollback/winner media and R5D.1 policy/follower races. | Exact source test names and tested SHAs in the registry.                              |
| 11 fresh VERIFIED rows were broader than their JUnit    | Added promise → testcase → assertion → environment mapping; downgraded seven parent rows to applicable inheritance.                                                                | Confirmed R8A JUnit XML plus accepted R7C/D/F/G/H sources.                            |
| Storage was inferred from a running container           | Identified R7C/R7F/H.1 as `MemoryStorage`/in-memory boundaries and R7G fresh cases as `ObservedMemoryStorage`; real Garage is cited only from the exact inherited Garage tests.    | Test fixtures/source and package reports.                                             |
| Mixed deferred rows hid local proof                     | Split R7-019, R7-035 and R7-046 into inherited local refusal/preflight versus deferred deployed-role/destructive/Cloud conditions.                                                 | Migration/tooling source and accepted G/H reports.                                    |
| R7 role table conflated roles                           | Added exact four-actor composition and read/recommend/decision/selection/suitability/publication columns.                                                                          | R7 review capability predicates, POST guard, exact-owner guard and negative RC1 test. |
| Build row lacked late-build applicability               | Used genuine G.3 web/native build and proved its production frontend inputs byte-identical to RC1.                                                                                 | Empty Git diff from `5effca2...` to RC1 over build inputs.                            |

## Recalculated status

| Denominator             |                                                                                                 Verified fresh | Applicable inheritance | Not proven | Contradicted | Deferred parent |
| ----------------------- | -------------------------------------------------------------------------------------------------------------: | ---------------------: | ---------: | -----------: | --------------: |
| 152 parent IDs          |                                                                                                              4 |                    145 |          0 |            0 |               3 |
| 245 testable conditions | condition-level evidence is recorded in the ledger; mixed parents are not flattened into one environment claim |                        |            |              |

The three fully deferred parents are optional blue-progress polish (`AUD9-016`), unknown production
factory/provider state (`R7-011`) and qualified legal resolution (`R7-012`). Physical/native,
deployed-role and destructive/cloud checks remain visible as deferred child conditions of otherwise
applicable parents.

## Execution and provenance

No new runtime test was run. This follows the authorization to run only where accepted logs, source
and diffs are insufficient. Inputs inspected:

- independently confirmed original JUnit and R8A ZIP at snapshot `6cd98d55...`;
- exact current source at frozen RC1;
- accepted R3B.3 `2a29b229...`, R3C.2 `6dfd3a2...`, R4B.3 `7471f434...`,
  R5D.1 `f6651cea...`, R7D `fe22f283...` and R7F/G/H evidence;
- genuine optimized web/native build source `5effca2...`, with no production frontend build-input
  change through RC1.

Documentation validation consists of `git diff --check`, Markdown-link validation, registry-count
checks, docs-only path enforcement and evidence-manifest verification. The exact final documentation
SHA and archive checksum are recorded after commit because a commit cannot contain itself.

The corrected material/evidence-source commit is
`e296d8278337bfd12a30ae8e808c057701111bf2`. The sanitized archive is
`artifacts/renovation-2026/R8A1-20261108-01-evidence.zip`, SHA-256
`1ba7d8cfa5fe5df9805380c751e8e12a285d8190ba977c90c73b840a4c2d5193`; all 13 payload hashes
passed after separate extraction. The later final documentation commit only records this immutable
checksum/provenance note.

## Boundaries and stop

RC1, tests, migrations, dependencies/locks and release tooling are unchanged. The original 23 npm
advisories remain assigned to Phase B/security disposition; no audit fix ran. No database, storage,
provider or production operation was performed.

**R8A.1 LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING**
**R8B NOT STARTED**
**PRODUCTION NOT TESTED / NOT DEPLOYED**
