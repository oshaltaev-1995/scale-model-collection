# Validation report — «Наши Грузовики» / OMA VERSTAS

**Date:** 2026-11-20. **Scope:** local file integrity + internal consistency only, NOT independent authentication of model boxes.

- `VALIDATE_DATASET.py` checks the 45 rows (TR1001–TR1046 without TR1029), 37 REVIEW, 8 HOLD, 275 source observations and collector dates 2017–2019.
- Checks that HOLD reasons match the candidate statuses, URLs exist, model codes are unique, there are no invented factory SKU fields, and each candidate has at least three separately attributed *website* mentions.
- CSV and JSONL counterparts are compared as parsed records.
- `.xlsx` is checked as a valid XLSX package with 8 sheets.
- ZIP file integrity, inclusion and SHA-256 checksums are checked at packaging stage.

**Never infer from these checks:** that manufacturer packaging was inspected, a prototype matches the OMA database, a model was officially released on its collector-reported sale date, or that any seller image may be reused. Those questions are for read-only Codex evidence review and user authorization.

**Local execution:** `PASS` — 45 model candidates, 275 observations, 37 REVIEW / 8 HOLD, 1 unresolved gap; 17 source pages, 22 seller identifier/variant rows, all 8 XLSX sheets parsed; CSV and JSONL datasets agree after canonical string conversion.
