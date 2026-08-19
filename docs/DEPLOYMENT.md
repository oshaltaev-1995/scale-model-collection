# Scale Model Collection — Deployment & Operations

**Status:** Draft v1

## 1. Goal

Run the MVP securely and simply enough for a micro-SaaS, with a clear growth path.

Initial shape:

```text
Linux VPS
├── reverse proxy
├── frontend
├── backend
├── worker
└── PostgreSQL

External
├── DNS
├── private S3-compatible media storage
├── transactional email
└── off-server backups
```

No Kubernetes for MVP.

## 2. Environments

```text
local
staging
production
```

### Local
Development, tests, migrations, UI work.

### Staging
Production-like release/migration/auth/media/smoke validation. May run only when needed early on.

### Production
Real user data. No normal development against production DB; no manual schema edits.

## 3. Public Routing

Preferred:

```text
brand.com         -> marketing/landing
app.brand.com     -> application
app.brand.com/api/v1/ -> API
```

Same-origin API simplifies cookie auth/CORS.

Preferred TLD `.com`; brand/domain TBD.

## 4. Containers

Initial Docker Compose:

```text
reverse-proxy
frontend
backend
worker
postgres
```

External managed services:

```text
S3-compatible object storage
transactional email
DNS
off-server backup storage
```

Redis not required initially.

## 5. Networking

Production PostgreSQL private only.

```text
Internet -> Reverse Proxy -> Frontend/Backend -> Private Docker network -> PostgreSQL
```

## 6. Reverse Proxy

Candidate: Caddy / Nginx / Traefik. Final TBD.

Responsibilities:

- TLS;
- HTTP->HTTPS;
- SPA routing;
- `/api/v1/` routing;
- compression;
- request/upload limits;
- security headers;
- access logs.

## 7. Frontend

Production serves compiled Angular assets, not dev server.

Environment config should support same-origin API and RU/EN deployment strategy.

## 8. Backend

FastAPI production container requirements:

- no debug mode;
- env-driven config;
- health endpoints;
- structured logs;
- graceful shutdown.

Worker runs separately.

## 9. Worker

Initial jobs:

```text
transactional email
image processing
import
export
```

Future: AI/catalogue/notifications.

API restart must not lose queued work.

## 10. PostgreSQL

Rules:

- maintained version selected at implementation time;
- private network;
- persistent volume;
- Alembic migrations;
- backups;
- health monitoring.

## 11. Object Storage

Provider TBD.

Evaluate:

- Cloudflare R2;
- Backblaze B2;
- Wasabi;
- other S3-compatible providers.

Criteria:

- target-geography availability;
- pricing/egress;
- S3 compatibility;
- private/signed access;
- versioning/lifecycle;
- operational/legal suitability.

Keep domain models provider-neutral.

## 12. Transactional Email

Preferred initial provider: Brevo.

Use only as transport. Application owns account/verification/reset/session state.

Before public launch:

- authenticated sending domain;
- verification/reset test;
- retry/failure test.

## 13. CI/CD

Preferred:

```text
PR/push
 -> backend tests/lint
 -> frontend tests/lint
 -> build
 -> merge main
 -> versioned images
 -> registry
 -> deploy
```

Production deploy may remain manual initially for safety.

## 14. Versioning

Use immutable tags: release version and/or commit SHA. Do not depend on `latest` only.

Keep previous known-good images.

## 15. Deploy Sequence

```text
CI passes
 -> build/publish
 -> backup/recovery point
 -> pull images
 -> Alembic migration
 -> update services
 -> readiness
 -> smoke test
 -> monitor
```

## 16. Rollback

Application rollback: previous image tag.

Database rollback cannot assume every migration downgrades safely. Prefer backward-compatible expand/contract where practical; destructive migration needs explicit plan and backup.

## 17. Health

```text
GET /health/live
GET /health/ready
```

Health responses must not expose secrets.

## 18. Monitoring

Before launch monitor:

- domain/API availability;
- CPU/RAM/disk;
- PostgreSQL health;
- backup success;
- worker failed/dead jobs;
- TLS state where relevant.

Simple initial tooling may include Uptime Kuma + system/container metrics + structured logs.

## 19. Backups

Database minimum:

- automated daily backup;
- off-server copy;
- retention;
- restore test.

Possible starting retention:

```text
7 daily
4 weekly
several monthly
```

Media protection depends on object-storage provider.

## 20. Restore Test

```text
select backup
 -> restore isolated DB
 -> integrity checks
 -> isolated backend
 -> smoke test
 -> record result
```

## 21. VPS Capacity Assessment

Current VDSina capacity is unknown.

Previous command output was from Mac/Docker Desktop, not the real Linux VPS.

Run after SSH into VDSina:

```bash
nproc
free -h
df -h /
lsblk
docker ps
docker stats --no-stream
docker system df
```

Also inspect current reverse proxy, DBs, volumes, free disk, RAM headroom, swap, OS and open ports.

Decision `shared existing VPS vs dedicated new VPS` remains TBD until real measurements exist.

## 22. Shared VPS Criteria

Share only if:

- safe CPU/RAM headroom;
- adequate disk growth room;
- clean ports/networking;
- DB isolation;
- backup coverage;
- one app deploy cannot break the other;
- reverse proxy remains maintainable.

Otherwise use separate VPS.

## 23. Firewall / Ports

Typical public exposure:

```text
22  SSH (restricted/admin)
80  redirect
443 HTTPS
```

DB ports not public.

## 24. Secrets

Environment-specific:

```text
DB credentials
session secret/key material
email provider key
S3 credentials/bucket
future AI keys
future billing webhook secrets
```

Commit `.env.example`, not real secrets.

## 25. Staging Data

Use synthetic/test data by default. Do not casually clone production financial/seller/photo data.

## 26. Domain Independence

Do not hardcode final commercial domain into persistence.

Config controls e.g.:

```text
PUBLIC_APP_URL
API_BASE_URL
EMAIL_FROM_DOMAIN
```

## 27. Growth Path

Stage 1:

```text
single VPS
single PostgreSQL
single backend deployment
single worker
external object storage
```

Stage 2 when measured:

```text
more CPU/RAM
multiple API workers
additional job workers
query/index tuning
media CDN optimisation
```

Stage 3 only if justified:

```text
dedicated DB
Redis
multiple app nodes
load balancer
dedicated workers
```

Microservices are not a goal.

## 28. Production Readiness Checklist

- DNS;
- HTTPS;
- production secrets;
- private DB;
- migrations current;
- private object storage;
- verification/reset mail tested;
- backups automated;
- restore tested;
- monitoring active;
- worker retries tested;
- cross-user tests pass;
- image validation tested;
- mobile smoke test;
- RU/EN smoke test;
- export tested;
- rollback documented.

## 29. Open Deployment Decisions

- final brand/domain;
- VDSina capacity;
- shared vs dedicated VPS;
- reverse proxy;
- object-storage provider;
- backup destination;
- monitoring stack;
- registry/deployment method;
- manual vs automatic production deploy;
- sending domain.

Codex may research/propose, not silently assume final choices.
