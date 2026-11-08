# R7H sanitized pilot ledger

**Schema:** `r7h-controlled-pilot-ledger-v1`

**Status:** `NEEDS FIX`

**Hard subject limit:** `8`

**Logical cases attempted:** `1`

**Synthetic subject instances:** `2`

The local evidence archive contains exact package-owned UUIDs and checksums. This tracked ledger
keeps stable case identities and outcomes without turning temporary synthetic identifiers into a
long-lived product contract.

| Subject key                                               | Mode                                                                  | References/rights | Expected                        | Actual                                               | Downstream effects                                                | Final disposition          |
| --------------------------------------------------------- | --------------------------------------------------------------------- | ----------------- | ------------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------- | -------------------------- |
| `P2-research-grounded-text-only-required-success`         | `research_grounded_text_only`; exact modification; no supplied pixels | none by contract  | seal and proceed to handoff     | service rejected `packet_reference_ordinals_invalid` | none                                                              | blocked before packet seal |
| `P2-research-grounded-text-only-fail-closed-verification` | same canonical packet                                                 | none by contract  | independent postcondition proof | service and PostgreSQL both rejected                 | zero handoff/result/QA/registration/media/job/storage/publication | fail closed before handoff |

Common packet facts:

- packet version `1`;
- deterministic packet checksum
  `2bc85c83a9a2bce39f65980edf8189f96d7611609b6597243513a8b1e818c16e`;
- complete package-owned synthetic factual dossier;
- `reference_pixels_supplied=false`;
- no fabricated provider/model request or response;
- no source-reference or rights row invented solely to bypass minimum membership.

P1 and P3–P8 were not executed after the mandatory P2 capability blocker. Live provider/research
calls, storage mutations, candidate/media creation and publication/revocation operations are all
zero. Exact fixtures were removed by isolated-test teardown; the database and bucket inventories
were verified empty before isolated-stack removal.
