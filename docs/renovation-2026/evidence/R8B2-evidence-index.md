# R8B2 evidence index

## Binding

- frozen tested RC1: `081f41ea33e1694366652384b61279c0e219fff6`;
- accepted materials base: `bf8dc555ac2230b69ca8fe7ea6270a62c18ea575`;
- materials branch: `codex/renovation-r8b2`;
- evidence snapshot: `dcfc5700074211cc1a1f18d38e57ef3ad44f0ebb`;
- final documentation SHA: the commit containing this binding, reported in the final handoff (a
  Git commit cannot embed its own object ID);
- evidence ZIP: `artifacts/renovation-2026/R8B2-20261109-01-evidence.zip`;
- external ZIP SHA-256:
  `d48395857c11dc0d1535c43b70c29e24fffe0161f9a8796dd191c85feded4d35`;
- archive size: `1,734,438` bytes;
- payload verification: `97/97` SHA-256 entries passed after separate extraction.

## Primary payload groups

| Group             | Primary files                                                                                                           |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Publicity/privacy | `results/publicity-privacy.json`, `results/dto-privacy-contract.json`, three publicity screenshots, runners             |
| Saved/Wishlist    | `logs/17-r5b-browser.log`, `results/community-off-saved.json`, `results/wishlist-separate.json`, selected screenshots   |
| Social            | `logs/10-r5d-browser.log`, `logs/05-social-browser.log`, final fixture verify outputs and representative screenshots    |
| Owner Catalogue   | Quick/batch final and stale-harness logs, publication-state postconditions, Timeline/Audit results, inspected originals |
| R7 operator path  | preparation/status/export/ingress/finalization/postcondition logs and sanitized result JSON; no raster or packet body   |
| Reproducibility   | materials-only runners, command ledger, Git/source inventory, cleanup and port checks                                   |

Preliminary runner iteration logs not needed to understand a final result are excluded. Original
stale-harness logs `48` and `50` are included because they explain why materials-only semantic
runners were used without editing RC1.

## Privacy boundary

The archive must not contain:

- database/S3 credentials or full DSNs;
- session/CSRF cookies, share tokens or full share URLs;
- signed storage URLs, storage keys or private original bytes;
- the synthetic operator PNG or exported packet body;
- production or unrelated environment material.

The archive manifest is generated before compression and every payload hash is verified again after
separate extraction. The ZIP hash is external to the ZIP to avoid a circular manifest.

The post-extraction verification log is retained outside the ZIP at
`artifacts/renovation-2026/R8B2-20261109-01/logs/87-archive-payload-verification.log`. The synthetic
operator raster and exported packet body are deliberately absent from the 97-file inventory.
