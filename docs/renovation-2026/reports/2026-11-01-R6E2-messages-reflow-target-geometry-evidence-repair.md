# R6E.2 — Messages Reflow, Target Geometry & Evidence Repair run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r6e2`

**Exact base:** `772eb336107dc2b39a91493e18c620f265462b0d`

**Inherited tested application:** `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`

**Tested application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Final documentation SHA:** recorded in the evidence metadata and final handoff; this tracked
report cannot embed the hash of the commit that contains itself.

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

The inherited 720×450 CSS/DPR 2 Messages failure is closed with a two-file frontend change. The
red checkout put Report beneath the composer: its centre resolved to `#message-draft`, its own
42.28×19.34 px box failed direct size, and corrected circle-versus-rectangle geometry proved the
collision. Final Report is 47.06×24 px, visible in 182 px of usable history, has no composer
overlap, owns its centre hit and opens the report dialog by pointer and Enter.

No Messages file changed in the R6E/R6E.1 application chain before this package. The defect is
therefore inherited. Messaging authorization, API behavior and event context are unchanged.

## Exact verification

| Gate                   | Result                                                                             |
| ---------------------- | ---------------------------------------------------------------------------------- |
| Messages red           | expected non-zero; centre hit textarea and collision reproduced                    |
| Messages green         | pass; 182 px history, no overlap/overflow, pointer and keyboard action             |
| geometry unit          | `9/9`                                                                              |
| reflow                 | `194/194`; 14 routes; 895 records; 0 failures                                      |
| Menu baseline/final    | `16/17`; then Chromium `68/68`, Firefox `34/34`, WebKit `34/34`                    |
| Axe                    | 14 scans, 0 violations; 240 → 175 pass / 65 N/A / 0 unresolved                     |
| PhotoViewer            | `45/45`; real Garage/worker; guest `401`, other user `404`; `11/11` deletion calls |
| Community              | `12/12`; real `201`; same-card Open post return; residual `0/0/0`                  |
| focused/full Angular   | `8/8`; `779/779` in `102/102` files                                                |
| lint / Prettier / i18n | pass; `3784/3784`                                                                  |
| web/native             | both `692.87 kB / 162.10 kB`; 24 warnings each; limits unchanged                   |
| PostgreSQL privacy     | exact two node IDs, `2 passed in 2.58s`                                            |
| schema                 | sole/current `20261031_0071`; no drift; no migration                               |
| cleanup                | zero synthetic rows/storage objects; stack removed; six ports free                 |

The final original groups are exact Messages red/green, 14 reflow routes, 32 Menu states, 14 Axe
states and three PhotoViewer captures. Every original was inspected. The final and earlier green
Messages PNGs are byte-identical at SHA-256
`cf6a74634c6fe6adb6a8acc69adadb59e9769a9a832270c72d6fd406ff758dc8`; only the final-named
copy is required by the portable screenshot manifest.

The first atomic PhotoViewer execution completed real upload/processing/privacy checks and exact
cleanup but timed out on the following exact-opener focus wait. The raw attempt remains. A
diagnostic rerun and final canonical rerun, on unchanged application code, each completed `45/45`.
Final media `d74104fd-c311-4a3d-bc09-08b04650da6e` and every known object were removed.

Community evidence now states the source-backed contract: origin `Discuss`, restored action
`Open post` on the same exact post/card. It does not claim exact source-control restoration.

The method is **200%-equivalent geometry**, not browser/text zoom. Physical Safari/iPhone/touch,
VoiceOver, NVDA, native-device runtime, production, release and deployment remain `NOT TESTED`.

Evidence directory: `artifacts/renovation-2026/R6E2-20261101-01/`

Archive: `artifacts/renovation-2026/R6E2-20261101-01.zip`

The external ZIP SHA-256 and post-extraction payload count are recorded in the final handoff and
adjacent `.sha256` file. No PR, merge, production access/migration, deployment, R7A or R8 occurred.
