# Active-work snapshot and retained old intents

**CONFIRMED 26 November 2026, 13:54:15 EET / 11:54:15 UTC**, using the existing authorized migration role in PostgreSQL **REPEATABLE READ / READ ONLY**, schema `20261117_0080`. No job, image, queue, state, worker or visibility was changed.

| Observed scope                                      | Current observation                                                                                       |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Illustration generation/render queued/running/retry | 0 active                                                                                                  |
| CatalogueMedia upload/quarantine/processing         | 0 active                                                                                                  |
| Related worker queued/running/retry jobs            | 0 active                                                                                                  |
| R7 nonterminal jobs/handoffs                        | 0                                                                                                         |
| QuickPublish intents still labelled awaiting_upload | 26 historical intents; every associated CatalogueMedia is failed and its upload expiry was 16–18 November |

The 26 intents are **not 26 live byte uploads**, new missing images or permission to resume a batch. Exact intent/item/media UUIDs, states and expiry boundaries are retained privately in `staging/factory-active-work-readback.json`, SHA-256 `a588f851521be151fd169e36d9ace5cf811e74b271b15b11fa6a68803edde15d`.

Other durable legacy candidate/review states remain in that receipt, including pending-review material. Such rows are not equivalent to active processing or public primary-image gaps. Do not approve/retry/delete them automatically, and do not treat unreviewed/user-supplied media as free to replace.

Production stayed online. This transaction provides a coherent read boundary for these queues, not a freeze of future traffic or a full database backup. Before any future publication/replacement/naming operation, re-read the exact target UUIDs, current media/job/intents and applicable guards. Use the current application API and a positive allowlist; no direct database repair is authorized by the handoff.

The package's old root chat and preparation children were the mutable local work during snapshot creation. Their final turn/tails remain covered by `FINAL-EXPORT.md`. The absent local Docker daemon and retained saved-volume boundary are documented separately in PROJECT-STATE.md.
