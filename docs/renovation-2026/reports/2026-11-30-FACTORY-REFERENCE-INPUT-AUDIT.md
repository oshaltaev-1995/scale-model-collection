# Factory: actual reference-input audit

The Owner expected the factory to find vehicle/model photographs and pass them as visual geometry
references for a newly rendered catalogue illustration. Review of actual saved tool arguments shows
that the recent batches used a different workflow: initial generation received text only, while
later edits received a previous generated image. Reference photographs were inspected by the
operator but were not passed to those initial generation calls.

| Saved batch | Actual calls | No image inputs | One previous generated image |
| --- | ---: | ---: | ---: |
| `work/next-four-images-20261129` | 115 | 54 | 61 |
| `work/elecon-images-20261129` | 130 | 54 | 76 |
| `work/minigrad-images-20261129` | 74 | 34 | 40 |
| `work/minigrad-corrections-20261130` | 7 | 3 | 4 |

The numbers come from each production ledger's generation receipts and the referenced actual
argument JSON, not from image quality scores or publication totals. Neither `referenced_image_paths`
nor `num_last_images_to_include` supplied photographs in the zero-input calls. The recorded batch
contracts explicitly set initial conditioning and foreign conditioning to zero and allowed later
correction against one previous own native. Therefore the MiniGrad correction work also retained
the text-first method; its individual geometry review did not restore photo-conditioned generation.

The preserved 26 November `FACTORY-RUNBOOK.md`, section 3, describes recent NAP work as own-image
editing or factual text reconstruction with zero foreign input pixels. The historical
[`PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`](../../PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md)
also supports visual conditioning and prefers it when qualified generation inputs exist; text-only
is a separate fallback. These facts do not establish the exact earlier conversation turn when the
Owner's intended workflow diverged. They do establish that blanket zero-input batch contracts
continued the divergence and that saying “references were reviewed” did not disclose it clearly.

Two distinct failures occurred: the generation mode departed from the Owner's intended workflow,
and visual acceptance missed defining body/fascia/window differences. Increasing semantic checks
alone does not restore the missing image inputs. This audit is not a benchmark proving a change
in the underlying generation model, nor a factual rejection of every earlier published master.

The active [visual operating contract](../../CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md#actual-reference-inputs-and-generation-mode)
now explicitly requires actual geometry-image inputs for the Owner's reference-redraw workflow,
records input paths/SHA/roles, distinguishes style inputs and own-image edits, and forbids silently
substituting text-only. Unusable inputs require an alternative or a stated input gap; a text-only
exception must be explicit before a call. Existing source/rights qualification and factual QA remain
separate checks. This clarification changes the operating procedure, not generator code, the PNG
format, the canonical style checksum or previously frozen evidence. No new generation or production
publication was performed for this audit.
