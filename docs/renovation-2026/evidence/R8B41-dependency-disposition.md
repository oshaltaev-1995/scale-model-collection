# R8B4.1 dependency disposition

## Python

| Path                                                    | Before |   RC2 | Result                                        |
| ------------------------------------------------------- | -----: | ----: | --------------------------------------------- |
| direct production + `email-validator` → `dnspython`     |  2.8.0 | 2.9.0 | CVE-2026-114605 fixed; production audit clean |
| dev `pip-audit[filecache]` → `cachecontrol` → `msgpack` |  1.2.1 | 1.2.3 | CVE-2026-114613 fixed; full audit clean       |

The backend lock remains frozen and `uv tree --frozen` proves both reverse paths. No compatibility
override or ignored vulnerability is used.

## npm

| Priority path                                |                   Before |    RC2 | Result                                |
| -------------------------------------------- | -----------------------: | -----: | ------------------------------------- |
| direct dev `@angular/cli` / `@angular/build` |                   22.2.1 | 22.2.6 | compatible patch line                 |
| Angular CLI → `@modelcontextprotocol/server` |                    2.0.0 |  2.3.0 | prior High findings removed           |
| Angular build → Vite                         |                    8.3.0 |  8.3.3 | prior High finding removed            |
| jsdom/Vitest → undici                        |                   7.30.0 | 7.30.1 | prior High finding removed            |
| direct dev Vitest                            | previous compatible line | 4.1.12 | resolves fixed transitive undici line |

Production-only npm audit remains **0**. Full audit changes from **23** (1 low, 18 moderate,
4 high) to **16 moderate, 0 high/critical**. The retained rows are development lint/schema paths:
ESLint/angular-eslint/typescript-eslint through `minimatch`, plus a development schema path through
`fast-uri`. npm's proposed resolutions require incompatible cross-major changes or downgrades
(for example ESLint 10 → 9 and angular-eslint 22 → 18). They are not applied with
`audit fix --force`; Owner may authorize a separately bounded tooling-line migration once upstream
compatible fixed versions exist. They are absent from the 10-component production SBOM and the
production audit.

The full frontend CycloneDX inventory contains 402 components after the narrow updates; the
production inventory contains 10. These are local composition facts only.
