# Dataset validation report — SOVA / 2026-11-20

- Raw observations: **258** across 25 source pages from 10 seller/collector groups.
- Unique raw code candidates (excluding retailer modifiers): **82**.
- Research-review / scope-review: **73**. HOLD: **9**.
- Hungarian-origin Ikarus scope review: **42**.
- EAN-13 check-digit valid among candidate code strings: **23**. *Not manufacturer SKU proof.*
- Retailer `DEF` or variant suffix observations excluded: **14**, 14 distinct shop codes.
- Cross-brand / reissue / store-suffix comparison prompts: **25**.
- Not present: manufacturer package-verified code, photo match, repo crosscheck, production database import, exact commercial completeness.
- XLSX produced with `artifact_tool`, code values passed as strings; manual dataset validator checks content keys, statuses, source URLs, EAN checksum assertions and all SHA-256 files.
- The archive is safe to hand to Codex for read-only research, **not direct production ingest**.
