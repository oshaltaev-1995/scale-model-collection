# Release Security Gates

Status: **PASS — exact images and live erasure-aware recovery verified on 2026-10-10**.

This document records the two security gates that must pass before OMA VERSTAS may proceed to a
public deployment: the exact production-image gate and the erasure-aware disaster-recovery gate.
It does not authorize deployment, DNS/TLS work, email activation, feature activation or Closed
Alpha.

## 1. Exact release artifacts

The production host is `linux/amd64`. Backend and worker use the same image. Production Compose
accepts only registry references containing `@sha256:`; a mutable tag is never deployment
authority.

### Backend and worker

| Evidence | Accepted value |
| --- | --- |
| Source Git commit | `030871166a74dd420cb4393df83c24fb24926b64` |
| Dockerfile base | `python:3.14.8-alpine3.23` |
| Resolved base digest | `sha256:e7cff362a12454395f8dc99607c21a602ea880cdce03538877b90c2ba932b16f` |
| GHCR OCI index | `sha256:1745266f794afb71a51905e051c77269aa95844b10489466beb7294b20965dc3` |
| Linux/amd64 runtime manifest | `sha256:0a67891587f3a88b9241d8417b355a33504cbc565c9477ec76f818d9d207caf1` |
| Runtime config | `sha256:eb233232f8d73724dee6ebf1b783239edd357286c3d72899d0c94d3a9d60d83c` |
| Registry tag for discovery | `ghcr.io/oshaltaev-1995/oma-verstas-backend:release-closure-0308711` |
| Deployment authority | `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:1745266f794afb71a51905e051c77269aa95844b10489466beb7294b20965dc3` |
| OCI index size | 171,332,403 bytes |

The release image was built for `linux/amd64` with `--pull --no-cache`. Its build provenance names
the exact source commit above. A direct GHCR Registry API read independently returned the accepted
OCI index and the accepted linux/amd64 runtime-manifest identity.

Docker Scout CLI `v1.18.3` indexed 635 packages in the exact locally accepted image and reported
**0 Critical / 0 High** without `--ignore-base`. The scan was completed on 2026-10-10. The image
was then pushed without rebuilding; GHCR returned the same OCI index digest.

The earlier Debian `python:3.14.7-slim-trixie` candidate and its real gcc-14/zlib High findings are
not accepted release artifacts. Commit `eaa0559aeeb57a763ae178d7205d79dc19e8389e` replaced that
runtime base with Alpine. The fresh build upgraded Alpine zlib from `1.3.2-r0` to `1.3.2-r1`; the
exact accepted runtime has no Scout Critical/High result. This is remediation, not suppression or
a risk waiver.

### Edge

| Evidence | Accepted value |
| --- | --- |
| Source Git commit | `eaa0559aeeb57a763ae178d7205d79dc19e8389e` (frontend/edge inputs unchanged at `0308711`) |
| GHCR OCI index | `sha256:17b326afdaa92c7dc7d28d8d4d61637214da6f8da05ccd064c3f968389eb60c1` |
| Linux/amd64 runtime manifest | `sha256:2f586a52793f22ac7b5d1bd9538332482f06da345fb5ff3a591fd56e8b192107` |
| Registry tag for discovery | `ghcr.io/oshaltaev-1995/oma-verstas-edge:release-closure-0308711` |
| Deployment authority | `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:17b326afdaa92c7dc7d28d8d4d61637214da6f8da05ccd064c3f968389eb60c1` |

The already accepted edge artifact was not rebuilt because its inputs did not change. Docker Scout
CLI `v1.18.3` reported **0 Critical / 0 High**. The exact OCI index bytes were copied inside GHCR
from the prior release tag to the `0308711` discovery tag. Registry reads proved that both the index
and its linux/amd64 child digest remained unchanged.

### Supporting dependency checks

- `uv run pip-audit`: no known Python dependency vulnerabilities;
- `npm audit --omit=dev --audit-level=high`: zero vulnerabilities;
- backend and edge scans include base/runtime packages and did not use `--ignore-base`;
- no scanner exception or discretionary alpha waiver closes this gate.

Any rebuild, dependency/base change or registry digest change invalidates this evidence. The new
exact artifact must be scanned again before acceptance.

## 2. Erasure-aware recovery gate

The implementation and operating procedure are in
[`ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md`](ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md). Passing this
gate requires all of the following against the dedicated live Cloud.ru journal resource:

1. bucket contract verification: private, versioned, Object Lock enabled, default COMPLIANCE
   retention at least 730 days;
2. a durable read-back-verified signed synthetic mandate;
3. anonymous access denial and delete denial for the writer credential;
4. an isolated pre-erasure backup, journal-backed erasure, old-backup restore, quarantine, replay,
   privacy verification and explicit release;
5. retained root-only evidence and an independently protected copy of the integrity key.

Unit/integration coverage cannot substitute for this live provider drill. The real VPS drill at
commit `5bb2388f57b8131e47132c0d20df1bb6c404a45f` completed with `status=verified` in 78.995
seconds. It verified four immutable signed synthetic mandates, delete and anonymous-access denial,
a 401,018-byte pre-erasure PostgreSQL backup, journal-backed live erasure, restoration of the old
state under HTTP quarantine, replay of one resurrected identity with three already absent, zero
journaled users remaining, current Alembic revision `20261010_0051`, retained-message semantics,
private-object removal, unrelated-user survival and explicit release only after reconciliation.
Root-only evidence is retained at
`/var/lib/omaverstas/erasure-journal/evidence/release-closure-5bb2388.json`.
The operator separately confirmed that the generated integrity-key recovery copy was transferred
outside the VPS to protected offline/password-manager storage. Its secret value was not sent to or
read by automation.

The three earlier synthetic mandates came from safely failed attempts after the initial IAM denial
had been corrected: one exposed a quarantine-probe syntax defect and two stopped on later transient
provider reads. The initial read-only IAM denial occurred before a mandate or erasure. No real
account was involved. COMPLIANCE retention correctly preserved the three conservative privacy
mandates, and the successful inventory/replay treated their absent synthetic users idempotently.

## 3. Gates deliberately still open

This package does not start or close P7.17 production smoke, the real P7.18 deployment/rollback
rehearsal, P7.19 Closed-Alpha review or P7.20 phase exit. It does not configure a domain, DNS, TLS,
Brevo, monitoring activation or public edge. Both
`SMC_COMMUNITY_NETWORK_ENABLED=false` and `SMC_MESSAGING_EXCHANGE_ENABLED=false` remain explicit.
