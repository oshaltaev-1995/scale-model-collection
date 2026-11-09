# R8B4.1 standard E2E skip registry

The supported project Playwright command seeds and executes the R1B guest Catalogue case. It does
not seed the other specialized PostgreSQL/Garage fixtures. The 60 guarded real-stack cases below
remain opt-in because each owns fixture setup/cleanup and some require a worker or exact storage
objects. Their capability evidence is inherited from the named package run on commits contained in
RC1 ancestry; R8B4.1 did not reinterpret a skipped test as a pass.

| Guard                                |  Count | Capability / retained candidate evidence                                                                         |
| ------------------------------------ | -----: | ---------------------------------------------------------------------------------------------------------------- |
| `SMC_R1B_REAL_CATALOGUE`             |      1 | **Executed by the supported project runner**, not part of its remaining skip total; R1B guest Catalogue real API |
| `SMC_R1D_REAL_NAVIGATION`            |      3 | R1D notification/logout/history navigation package evidence                                                      |
| `SMC_R2B2A_REAL_REVIEWER`            |      1 | R2B.2A Reviewer role/API evidence                                                                                |
| `SMC_R2B2B_REAL_OWNER`               |      3 | R2B.2B manual publication/replacement/Reviewer evidence                                                          |
| `SMC_R2B2C_REAL_OWNER`               |      4 | R2B.2C durable Quick Publish/replacement/role evidence                                                           |
| `SMC_R2C1_REAL_QUEUE`                |      3 | R2C.1 media queue/filter/role evidence                                                                           |
| `SMC_R2C2_REAL_BATCH`                |      2 | R2C.2 selective batch publication evidence                                                                       |
| `SMC_R2D2A_REAL_MERGE`               |      3 | R2D.2A real merge/stale preview evidence                                                                         |
| `SMC_R2D2B_REAL_LOGOS`               |      3 | R2D.2B/B.1 logo mutation/recovery evidence                                                                       |
| `SMC_R2D2C_REAL_TIMELINE`            |      3 | R2D.2C/C.1/C.2 timeline/navigation evidence                                                                      |
| `SMC_R2D2D_REAL_AUDIT`               |      3 | R2D.2D final media-audit evidence                                                                                |
| `SMC_R3B_REAL_PERSONAL_IMAGE`        |      1 | R3B personal-photo priority/fallback evidence                                                                    |
| `SMC_R3C_LOCAL_WORKSPACE`            |      1 | R3C browser-storage/offline photo continuity evidence                                                            |
| `SMC_R3C_REAL_WORKSPACE`             |      1 | R3C physical-item/photo continuity evidence                                                                      |
| `SMC_R3D_REAL_NAVIGATOR`             |      1 | R3D single-Collection navigator evidence                                                                         |
| `SMC_R3D1_REAL_NAVIGATOR`            |      1 | R3D.1 corrective navigator evidence                                                                              |
| `SMC_R3E_REAL_NAVIGATOR`             |      1 | R3E/E.1 selected-owned navigator evidence                                                                        |
| `SMC_R3F_REAL_ANALYTICS`             |      1 | R3F/F.1 selected-owned Analytics evidence                                                                        |
| `SMC_R4B_REAL_REMOVAL`               |      1 | R4B recoverable removal evidence                                                                                 |
| `SMC_R4D_REAL_EXCHANGE`              |      4 | R4D public Exchange eligibility/action evidence                                                                  |
| `SMC_R5B_REAL_SAVED`                 |      4 | R5B/B.1 Unified Saved/source-parity evidence                                                                     |
| `SMC_R5C_REAL_DIRECTORY`             |      2 | R5C/C.1/C.2 directory/search evidence                                                                            |
| `SMC_R5D_REAL_SOCIAL`                |      4 | R5D/D.1 followers/message-policy evidence; R8B4.1 also reused its isolated fixture for the live priority run     |
| `SMC_R5E_REAL_SOCIAL`                |      4 | R5E end-to-end social return/navigation evidence                                                                 |
| `SMC_R7F_REAL_REVIEW` + fixture path |      6 | R7F reviewer/Owner, candidate integrity and role evidence, retained through cumulative R7 acceptance             |
| **Guarded real-stack inventory**     | **61** | One R1B case executes; 60 specialized cases remain skipped; no new skip added                                    |

The standard inventory also contains one separate opt-in visual capture test guarded by
`SMC_CAPTURE_PHASE2`. It generates review PNGs and has no additional behavioral assertion. Thus the
supported project command reports 61 skips: 60 specialized real-stack cases plus this pre-existing
capture-only test. A direct Playwright invocation without the project runner's R1B seed/guard reports
62 skips; that direct diagnostic run is not the final supported gate. Neither set was broadened by
RC2.
