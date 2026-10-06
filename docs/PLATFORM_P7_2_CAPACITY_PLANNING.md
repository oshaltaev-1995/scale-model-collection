# Platform P7.2 — Capacity Planning

**Status:** CLOSED on 2026-09-18.

## Purpose and authoritative requirement

P7.2 replaces the provisional host assumptions from P7.1 with repeatable measurements and an
initial Closed-Alpha compute recommendation. It does not provision infrastructure or configure a
production environment.

The authoritative roadmap wording is:

> ## P7.2 — Capacity planning
>
> Use real measurements.
>
> Known current reference VPS:
>
> - 2 vCPU;
> - ~4 GB RAM;
> - 80 GB disk.
>
> This server is already used by other workloads and should not be assumed to be the final
> Collector production host.
>
> Before deployment:
>
> - choose production VPS size/provider;
> - benchmark image processing;
> - benchmark imports/exports;
> - check worker concurrency;
> - check PostgreSQL memory;
> - establish reasonable resource limits.
>
> A separate Collector production machine is preferred.

No approved amendment conflicts with that requirement.

## Decision summary

- **Primary candidate:** Hetzner Cloud CAX21, Helsinki (`HEL1`), 4 shared Ampere vCPU, 8 GB RAM,
  80 GB NVMe and 20 TB included EU traffic.
- **Price checked 2026-09-18:** EUR 10.49/month excluding VAT and Primary IPv4; EUR 10.99 with
  the EUR 0.50 Primary IPv4. Provider VM backups add 20% (EUR 2.10), for EUR 13.09/month excluding
  VAT or about EUR 16.43 including Finland's current 25.5% VAT. Provider VM backup is operational
  convenience, not the independent P7.13 PostgreSQL/object backup.
- **Availability caveat:** Hetzner labels the cost-optimized shared range capacity-limited. Confirm
  order-time availability and current price before P7.3/P7.6 implementation; nothing was ordered.
- **Fallback:** UpCloud Starter 4 CPU / 8 GB in Helsinki at EUR 20/month, public IPv4 and 40 GB
  included, plus 40 GB Standard block storage at EUR 0.085/GB/month (about EUR 23.40/month before
  tax for the required 80 GB total).
- **Minimum acceptable host:** 2 vCPU, 4 GB RAM, 60 GB SSD/NVMe. This is a constrained recovery or
  very-small-alpha floor, not the recommended purchase.
- **Recommended host:** 4 vCPU, 8 GB RAM, 80 GB NVMe, small emergency swap, external private S3,
  and off-host backup.
- **PostgreSQL:** colocate initially. The measured database and connection demand are small enough;
  backups and separation triggers compensate for the shared failure domain.
- **Processes:** one FastAPI/Uvicorn process and one separate worker process with effective heavy-job
  concurrency one. Do not overlap heavy image jobs initially.

The existing shared 2-vCPU/~4-GB/80-GB server is not selected because it already runs unrelated
workloads. The recommendation is a dedicated Collector machine.

## P7.1 topology baseline and reconciliation

P7.1 remains authoritative: reverse proxy/static Angular, one FastAPI modular monolith, separate
durable worker, one PostgreSQL authority/job queue, private external S3-compatible storage,
provider-neutral email, monitoring and off-host backups. P7.2 found no reason for microservices,
Redis, RabbitMQ or Kubernetes.

| Evidence area | Starting state | P7.2 result |
| --- | --- | --- |
| API/runtime | Partial | Production-like non-reload Uvicorn measured through nine real routes |
| Worker | Partial | Sequential execution confirmed; image, import, export and email work measured |
| PostgreSQL | Partial | RSS, CPU, active connections, database and relation sizes measured |
| Image processing | Missing | JPEG, PNG and HEIF plus two-job overlap measured |
| Import/export | Missing | 100/500/1,000 rows, 5,000-row preview and photo-bearing export measured |
| Frontend | Partial | Localized production static build footprint measured |
| Provider/host | Missing | Three official current offerings compared; primary/fallback selected |

## Isolation and reproducibility

The committed harness is `scripts/p7_2_capacity_benchmark.sh`, backed by
`backend/scripts/p7_2_capacity_benchmark.py`. It uses the separate Compose project
`scale-model-collection-capacity`, unique loopback ports, database `smc_capacity_test`, bucket
`smc-capacity-private-media-test`, and separate Docker volumes. The Python process refuses to run
unless all of these conditions and `SMC_CAPACITY_CONFIRM=isolated-capacity-benchmark` agree.

The harness creates only deterministic synthetic identities, Items, tabular files and images. It
never imports manual records. An exit trap destroys only the named capacity stack and its volumes.
The normal development stack remained running and its before/after table-count snapshots matched.

Reproduce the complete suite from repository root:

```bash
SMC_CAPACITY_OUTPUT_DIR=/tmp/smc-p7-2-capacity \
SMC_CAPACITY_LOAD_SECONDS=60 \
./scripts/p7_2_capacity_benchmark.sh
```

The output directory is deliberately restricted to `/tmp/smc-p7-2-capacity`. Raw images, exports,
load samples and Mailpit messages remain temporary. The committed compact aggregate is
`docs/evidence/p7_2_capacity_results.json`.

## Benchmark environment and limitations

Measurements were captured 2026-09-18 at commit
`562d99e39ba4094ddc0fa30f485a8a1b50bcd2ff`.

| Property | Value |
| --- | --- |
| Host | macOS 26.6.2, Apple arm64, 8 logical CPUs, 8 GiB physical RAM |
| Container VM | Docker Desktop 28.5.2, Linux 6.12.54, arm64, 8 CPUs, 3.827 GiB RAM |
| Backend | Python 3.14.7, production-like Uvicorn without reload |
| Frontend build | Node 24.19.0 |
| Database | PostgreSQL 18.6 Alpine; default 128 MB shared buffers / 100 max connections |
| Synthetic scale | 5,000 API Items plus 1,600 applied import Items; 6,600 at DB inventory |

These are relative sizing measurements on a developer Mac/container VM, not Linux VPS throughput
claims. CPU scheduling, storage, network and shared-vCPU behavior will differ in production. Memory
peaks, relative workload classes, connection pressure, data footprint and concurrency effects are
still directly useful. The host recommendation therefore retains substantial safety margin.

Planning scenarios, not adoption forecasts:

| Scenario | Registered accounts | Concurrent active users | Use |
| --- | ---: | ---: | --- |
| A — very small | 25 | 5 | launch floor |
| B — bounded expected | 100–250 | 10–25 | sizing target |
| C — headroom | 1,000 | 50 | stress/review trigger, not promised capacity |

## Current aggregate application scale

The manual environment contains 990 CatalogueItems, 990 SourceLinks, 161 CollectionItems, 260
CatalogueMedia, 750 CatalogueMediaDerivatives, 177 approved prototype illustrations and 4,829
CatalogueFactAssertions. Its PostgreSQL database is 31,504,063 bytes (30.0 MiB); the largest
relations are Catalogue illustration jobs (3.48 MiB), source records (2.80 MiB), fact assertions
(2.42 MiB) and illustration references (2.02 MiB). The local Garage volume occupies 619.4 MB,
including provider metadata. Only aggregates are recorded.

## Idle and startup measurements

After a ten-second warm period:

| Component | Warm RSS | Sample CPU | Notes |
| --- | ---: | ---: | --- |
| FastAPI | 156.2 MiB | 8.30% transient sample | one process |
| Worker | 141.3 MiB | 0.65% | idle polling process |
| PostgreSQL | 53.9 MiB | 0.18% | fresh synthetic DB |
| Garage | 8.0 MiB | 0.02% | benchmark-only local provider |

Backend plus worker reached healthy state in seven seconds after dependencies were ready.

## API workload

One authenticated client rotated through Collection listing, Item detail, Catalogue listing,
public profile, public Item, discussion, Feed and Notifications. Each tier ran for 60 seconds after
the dataset and services were warm.

| Clients | Requests | req/s | p50 | p95 | p99 | Errors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10,467 | 174.43 | 5.34 ms | 9.96 ms | 13.61 ms | 0 |
| 5 | 16,561 | 275.56 | 16.69 ms | 29.87 ms | 46.63 ms | 0 |
| 10 | 14,869 | 247.70 | 35.73 ms | 69.98 ms | 148.99 ms | 0 |
| 25 | 15,108 | 251.56 | 86.66 ms | 202.33 ms | 307.86 ms | 0 |
| 50 | 13,708 | 227.80 | 177.92 ms | 500.09 ms | 752.07 ms | 0 |

Across 70,713 requests the error rate was zero. The 50-client tier is a stress/headroom case and
lands at the provisional ~500 ms p95 boundary, while the expected 10–25-client case remains well
below it. The backend reached 108.7% of one CPU and 204.4 MiB; PostgreSQL reached 75.1% CPU and
106.6 MiB. The workload saturated one application process near 250 requests/second rather than
exhibiting connection or memory failure.

## Image processing

All fixtures are deterministic synthetic noise and use the real validation, full decode,
orientation/colour normalization and three-WebP-derivative pipeline.

| Fixture | Input | Wall / CPU | Peak RSS | Derivatives / bytes |
| --- | ---: | ---: | ---: | ---: |
| JPEG 4032×3024 | 6.93 MiB | 1.826 / 1.807 s | 336.8 MiB | 3 / 828,904 |
| JPEG 6000×4000 | 13.65 MiB | 1.854 / 1.842 s | 529.0 MiB | 3 / 569,946 |
| PNG 3000×2000 | 13.45 MiB | 1.330 / 1.328 s | 241.3 MiB | 3 / 864,908 |
| HEIF 3000×2000 | 5.09 MiB | 1.610 / 1.608 s | 235.8 MiB | 3 / 866,032 |

A diagnostic `cProfile` pass over the large JPEG attributed 0.0046 seconds to open/header checks,
0.2505 cumulative seconds to decode/load, 0.9492 cumulative seconds to three WebP saves, and about
0.5646 seconds to orientation/copy/resampling and other pipeline work. Cumulative profiler values
may overlap; the unprofiled end-to-end wall/CPU results above are the capacity authority.

Two overlapping large JPEG processes completed in 4.003 seconds with a combined child peak of
1,017.6 MiB. That is nearly twice the one-job memory cost and provides no justification for risking
DB/API headroom. **Initial heavy-job concurrency is one.**

## Import measurements

The real CSV/XLSX inspection and preview paths and the transactional apply path were used. The
5,000-row tier intentionally measures inspect/preview only; apply was measured through 1,000 rows
and retains exactly-once/owner/validation behavior.

| Rows | CSV inspect / preview | XLSX inspect / preview | Apply | Peak RSS |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.0006 / 0.0033 s | 0.0159 / 0.0022 s | 0.128 s | 134.2 MiB |
| 500 | 0.0012 / 0.0104 s | 0.0271 / 0.0098 s | 0.530 s | 140.1 MiB |
| 1,000 | 0.0020 / 0.0193 s | 0.0443 / 0.0195 s | 0.906 s | 148.2 MiB |
| 5,000 preview | 0.0107 / 0.1404 s | 0.2741 / 0.1034 s | not applied | 171.2 MiB |

No unsafe fast path was added. The existing 10,000-row product bound remains authoritative.

## Export measurements

| Items | Readable XLSX | Portable ZIP | Peak RSS | Media case |
| ---: | ---: | ---: | ---: | --- |
| 100 | 0.120 s / 20,477 B | 0.067 s / 33,704 B | 149.6 MiB | relational only |
| 500 | 0.178 s / 72,759 B | 0.134 s / 124,064 B | 154.0 MiB | relational only |
| 1,000 | 0.277 s / 138,069 B | 0.250 s / 1,239,264 B | 170.8 MiB | 1,005,701-B original fetched from S3 |

The photo-bearing tier exercised authoritative storage retrieval and ZIP inclusion. It does not
pretend to benchmark the product's maximum 5-GiB media export ceiling; that ceiling makes bounded
temporary disk and monitoring mandatory.

## Worker and queue findings

Measured classification:

- **Heavy:** large image processing (up to 529 MiB per process; ~1 GiB for two overlaps).
- **Medium:** imports/exports (134–171 MiB in measured tiers; duration grows with rows/media).
- **Light:** notification/account email and missing-object idempotent media jobs.

The worker implementation is sequential. A bounded backlog of 20 media no-op/idempotency cases and
20 SMTP messages reached 40/40 `succeeded`; Mailpit received exactly 20 messages. Including a
concurrent 30-second, 10-client API run, the suite took 34 seconds. The API served 8,003 requests at
266.6 req/s, 62.61 ms p95 and zero errors. The queue drained before the observer's first 250-ms
poll, confirming these particular jobs are light, not that every job will be instant.

Recommendation: one worker replica, one effective job at a time, explicit 1.25-GiB memory budget.
P7.10 should retain workload-aware operational signals before any concurrency increase.

## PostgreSQL findings

At final inventory the synthetic database was 23,082,687 bytes (22.0 MiB), held 6,600 Items and
reported seven active connections. Largest relations were `collection_items` (3.58 MiB),
`import_rows` (2.35 MiB), `acquisitions` (1.06 MiB) and `valuations` (0.71 MiB). Under API load RSS
peaked at 106.6 MiB. Defaults were 128 MB `shared_buffers` and 100 maximum connections.

One backend process and one worker currently use separate SQLAlchemy engines with default pools.
P7.3/P7.6 should make the pools explicit: backend 5 persistent + 5 overflow, worker 3 + 2 overflow,
and ten connections reserved for migrations/operations. A PostgreSQL `max_connections` target of 50
provides margin without inviting excessive per-connection memory.

**Decision: COLOCATE POSTGRESQL INITIALLY.** Measured memory/storage/connection demand is small,
local latency and operational simplicity help Closed Alpha, and an 8-GB dedicated host can reserve
1.5 GiB for PostgreSQL. This accepts one host failure domain; daily independent off-host backups and
restore drills remain mandatory. Separate/managed PostgreSQL when DB memory or I/O contends with
image work, connections exceed 70% of budget, database availability needs diverge from the app, or
operational isolation justifies the cost.

## Growth models: measured versus projected

Measured facts are the 22.0-MiB/6,600-Item synthetic DB, 30.0-MiB current manual DB and image byte
results above. The following are transparent planning estimates, not forecasts:

- budget **10 KiB relational storage per personal Item** including history, social/moderation rows,
  indexes and slack—deliberately above the synthetic gross average;
- 25 collectors × 200 Items ≈ 49 MiB personal relational growth;
- 250 × 500 Items ≈ 1.2 GiB;
- 1,000 × 1,000 Items ≈ 9.5 GiB;
- add shared Catalogue, audits, job history, free space/WAL and backup overhead separately.

For media, the typical JPEG plus derivatives measured 8.10 MB and the large case 14.88 MB. Using a
rounded **10 MB/photo** object-storage assumption and 50 photos/collector gives about 50 GB for 100
collectors, 125 GB for 250, and 500 GB for 1,000. Bulk media is external S3 and does not determine
host disk size. P7.7 must price actual originals, derivatives, Catalogue media and protection.

## Frontend and container footprint

The Node 24 localized production build completed in 10.667 seconds. EN static files occupy 2,536
KiB, RU 2,616 KiB, and the complete localized build 5,180 KiB. Each locale's initial bundle is
469.53 KiB raw / 118.09 KiB estimated transfer. A production proxy serving these files needs
negligible steady RAM.

The backend image's content size is 267,875,339 bytes (Docker's unpacked display: 1.16 GB). The
current frontend Dockerfile is a **development Node image**, 199,818,711 content bytes / 807 MB
displayed, and is not the future static production image. Keep current plus previous release images
and cleanup policy in the host disk budget; P7.5/P7.14 will build the actual proxy/static artifact.

## Resource budgets

Expected normal operation should retain at least 30–40% RAM headroom and avoid sustained swap.

| Component | Measured idle | Measured peak | Proposed memory budget |
| --- | ---: | ---: | ---: |
| Proxy + static frontend | not production-built | static build 5.1 MiB | 128 MiB |
| FastAPI, one process | 156 MiB | 204 MiB | 512 MiB |
| Worker, concurrency 1 | 141 MiB | 529 MiB | 1.25 GiB |
| PostgreSQL | 54 MiB | 107 MiB | 1.5 GiB |
| OS/Docker/log/monitor reserve | estimated | not isolated | 2.0 GiB |
| Uncommitted safety headroom | — | — | ~2.6 GiB on 8-GB host |

CPU budget: one FastAPI process can consume about one core at saturation; a heavy image consumes
about one core; PostgreSQL reached 0.75 core in the stress run. Four vCPU lets web, DB and one heavy
job coexist without planning to saturate every core. Two vCPU is the minimum and may show latency
spikes during image work.

Host disk budget (80 GB recommended): 15 GB OS/Docker/runtime, 15 GB current+previous app images and
pull/unpack headroom, 15 GB PostgreSQL/WAL/growth, 10 GB bounded worker temporary area, 5 GB rotated
logs/monitoring, and at least 20 GB free reserve. The measured 1,000-row inputs were at most 69.5 KiB
CSV/37.3 KiB XLSX; outputs were at most 1.18 MiB with one photo. The 10-GB temp budget, not these
small observations, protects the approved 5-GiB portable-export ceiling and simultaneous staging.

A 1–2-GiB encrypted swap file is useful as emergency/OOM diagnostic protection. It is not capacity
and sustained swap is a scaling incident.

## Provider research (checked 2026-09-18)

All prices are official-page list prices and should be reconfirmed before ordering.

| Provider / region | Candidate | Resources | Price and caveats | Assessment |
| --- | --- | --- | --- | --- |
| Hetzner Cloud / Helsinki HEL1 | CAX21 cost-optimized shared Arm | 4 vCPU, 8 GB, 80 GB NVMe, 20 TB EU traffic | EUR 10.49/mo ex VAT + EUR 0.50 IPv4; 20% VM backup; capacity-limited shared CPU | **Primary:** exact resource/disk fit, arm64 pipeline already measured |
| UpCloud / Helsinki | Starter 4 CPU / 8 GB | 40 GB included, IPv4 included; add 40 GB Standard storage | EUR 20 + ~EUR 3.40 storage/mo ex tax; zero-cost egress/fair-transfer policy | **Fallback:** local region, mature operational option, higher cost |
| Scaleway / Paris | DEV1-L | 4 vCPU, 8 GB, 400 Mbps | ~EUR 31.27/mo compute; storage and IPv4 excluded | viable EU fallback, less attractive price/region fit |

Official sources:

- [Hetzner June 2026 price table](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/)
- [Hetzner cost-optimized plan specifications](https://www.hetzner.com/cloud/cost-optimized/)
- [Hetzner Primary IPv4 pricing](https://docs.hetzner.com/general/infrastructure-and-availability/ipv4-pricing/)
- [Hetzner backup billing](https://docs.hetzner.com/cloud/billing/faq/)
- [UpCloud Helsinki calculator](https://calc.upcloud.com/cloud-servers?currency=EUR)
- [UpCloud compute/storage/backup pricing](https://upcloud.com/pricing/)
- [Scaleway virtual-instance pricing](https://www.scaleway.com/en/pricing/virtual-instances/)

Shared-vCPU plans are appropriate for bounded, nonconstant Closed-Alpha load; provider-side noisy
neighbor variance is a monitoring concern. If Hetzner CAX21 is unavailable, use UpCloud rather than
placing Collector on the already-shared reference VPS. A dedicated-vCPU plan is a later evidence
trigger, not an initial requirement.

## Review and scaling triggers

P7.12 should alert or initiate review on:

- sustained RAM above 70%, any repeated swap, or an OOM;
- sustained CPU above 70% or expected-tier API p95 materially above 500 ms;
- DB/application connection use above 70% of the 50-connection budget;
- local disk above 70% or temp area below the largest permitted job requirement;
- durable worker backlog that does not drain within the accepted workload window;
- image jobs measurably destabilizing web latency;
- PostgreSQL memory/I/O contention or backup/restore duration exceeding targets.

First response is vertical resize. Separate PostgreSQL for demonstrated DB contention/availability
needs. Add worker concurrency/replicas only when backlog latency is material and each additional
heavy slot has at least ~1.25 GiB plus CPU headroom. None of these triggers implies Kubernetes.

## Handoffs

- **P7.3:** express host class, process count, pool budgets, temp paths and environment-dependent
  settings; do not provision.
- **P7.6:** implement colocated PostgreSQL memory/connection/WAL/disk budgets and private access;
  reconcile a 50-connection cap.
- **P7.10:** retain one heavy job at a time, add reliability/heartbeat/dead-work controls, and expose
  queue age by job class before scaling.
- **P7.12:** observe memory, swap, CPU, API latency/errors, DB connections/I/O, disk/temp and queue
  drain triggers.
- **P7.13:** independent off-host logical/base backup and object-storage protection; provider VM
  backup alone is insufficient.
- **P7.14/P7.18:** keep current and previous artifacts, explicit migrations and coordinated
  frontend/backend/worker rollback within the disk budget.

## Non-goals and closure

P7.2 purchased nothing, created no provider account/resource, configured no production value,
changed no application behavior and added no migration. The single Alembic head remains
`20261003_0040`. P7.3 environment separation and all later production implementation remain
deferred.

## C2 bounded Messaging/Exchange delta (2026-10-06)

An isolated PostgreSQL 18 fixture with 251 Conversations, 10,252 Messages and 1,001 DM Reports
measured inbox 0.210 ms, unread 0.053 ms, a 51-message history page 0.564 ms, a 50-report queue
0.357 ms, send DB primitives about 1.8 ms and a 10,002-message Account Data Export query 14.319 ms
with about 3 MB sort memory. Composite history/idempotency indexes were used; small all-matching
inbox/unread sets rationally used a five-page sequential scan. Messages occupied 5,176 KiB and
reports 400 KiB including indexes. X2's existing 4,000-Offer evidence remains authoritative. No
new index, migration, host class, Redis or broker is justified.
