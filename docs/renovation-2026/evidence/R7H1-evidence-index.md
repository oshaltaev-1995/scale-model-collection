# R7H.1 correction evidence index

**Date:** 2026-11-08

**Branch:** `codex/renovation-r7h1-r7h-rerun`

**Base / RED / implementation:** `0b46fd1...` / `dcd4656...` / `8848b10...`

**Local evidence root:** `artifacts/renovation-2026/R7H1-20261108-01/`

**Archive:** `artifacts/renovation-2026/R7H1-20261108-01-evidence.zip`

The external archive SHA-256, payload count and frozen documentation checkpoint are recorded in
the Phase-B rerun report and final handoff after a separate extraction verifies every payload.

| Evidence | Purpose |
| --- | --- |
| `logs/phase-a-red.log` | committed `0076` RED with three exact expected failures |
| `logs/phase-a-focused.log` | evidence modes, historic P2, migration and handoff boundary |
| `logs/phase-a-r7-cumulative.log` | cumulative R7B–R7H.1 suite |
| `logs/phase-a-r7g-g4.log` | accepted recovery/retention compatibility |
| `logs/phase-a-media-compatibility.log` | manual/public/Quick Publish/campaign compatibility |
| `logs/phase-a-static.log` | Ruff and mypy |
| `logs/phase-a-alembic-cleanup.log` | sole/current head, drift and zero database inventory |
| `matrices/evidence-modes.md` | persisted shapes, actors and handoff boundaries |
| `matrices/gates.md` | exact Phase-A continuation gate results |
| `patches/` | RED and implementation commits for review |

The archive contains no credentials, production data, real storage keys or third-party reference
content. Historical R7H evidence is separate and unchanged.
