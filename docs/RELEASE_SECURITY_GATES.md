# Release Security Gates

Status: **PASS — Mailganer backend exact image and live erasure-aware recovery verified**.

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
| Source Git commit | `01b5c14efef606c9f52d83c0274207b362641f21` |
| Dockerfile base | `python:3.14.8-alpine3.23` |
| Resolved base digest | `sha256:e7cff362a12454395f8dc99607c21a602ea880cdce03538877b90c2ba932b16f` |
| GHCR OCI index | `sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d` |
| Linux/amd64 runtime manifest | `sha256:0ee7a1ab99c68abe0ae95cda2bb09fef771e91ae65404a6a785a4e93fd0c2f8d` |
| Runtime config | `sha256:773ba158204487cb71ed600137d8234b7ae78da6254390c7d9b0a708d29f9c29` |
| Registry tag for discovery | `ghcr.io/oshaltaev-1995/oma-verstas-backend:release-closure-01b5c14` |
| Deployment authority | `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d` |
| Indexed runtime size | 171 MB |

The release image was built for `linux/amd64` with `--pull --no-cache` after the final Mailganer
adapter change. Its provenance names the exact source commit above. A direct GHCR read returned
the accepted OCI index, linux/amd64 runtime manifest and runtime config. The
registry index bytes hashed to the same digest reported by the push; the image was not rebuilt
between scanning and publication.

Docker Scout CLI `v1.18.3` indexed 655 packages from the attached SBOM and reported **0 Critical /
0 High** without `--ignore-base`. The scan ran after publication on 2026-10-11 against the immutable
GHCR index digest and also reported zero Medium/Low with provenance naming the exact source commit.

The superseded pre-provider-key-fix Mailganer OCI index
`sha256:44cabdf2a7ee2e6c42202b85dbabd004361bcbd7f12325b07458d19e23ff66b7`, the Postbox-era OCI index
`sha256:84107ae5a3d745f5f3bdb26441fd6bf12227055f51e70fd620e61c205ccc4f5e`
and the earlier backend OCI index
`sha256:1745266f794afb71a51905e051c77269aa95844b10489466beb7294b20965dc3`
remain historical evidence and are no longer deployment authority because backend source changed.
The earlier Debian `python:3.14.7-slim-trixie` candidate and its real gcc-14/zlib High findings were
never accepted. The current Alpine build includes zlib `1.3.2-r1`; the exact accepted runtime has
no Scout Critical/High result. This is remediation and revalidation, not suppression or a waiver.

### Edge

| Evidence | Accepted value |
| --- | --- |
| Source Git commit | `141bd1dce9f259a98d9a482e3c46913625b26b5a` |
| GHCR OCI index | `sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847` |
| Linux/amd64 runtime manifest | `sha256:4db70a2d81316e2ca2bf06bb5035df2951476c5c0ab16892f6bb8da7680ab5f5` |
| Runtime config | `sha256:72818c4088ac08af06c4a8609827e089100a09ed0a81949de3ce2709412f0ecd` |
| Registry tag for discovery | `ghcr.io/oshaltaev-1995/oma-verstas-edge:release-closure-141bd1dce9f259a98d9a482e3c46913625b26b5a` |
| Deployment authority | `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847` |

The predecessor edge artifact was rebuilt for `linux/amd64` after disabling Angular's deferred
inline stylesheet activation so the production CSP no longer blocked the application stylesheet.
GitHub Actions run `38146621337` built it with `--pull --no-cache`, attached provenance and an SBOM,
and enforced **0 Critical / 0 High** on its immutable digest. It was valid deployment authority
until the health-probe correction below superseded it.

The edge was rebuilt once more after production monitoring proved that the free UptimeRobot
contract uses `HEAD`: the original exact edge forwarded that method to GET-only FastAPI health
routes and returned 405. The replacement changes only exact `/health/live` and `/health/ready`
proxying so the upstream authoritative GET determines the status while Nginx preserves normal
HEAD response semantics. GitHub Actions run `38156278944` built the immutable artifact above with
`--pull --no-cache`, provenance and SBOM, then scanned that exact digest with Trivy and enforced
**0 Critical / 0 High**. The superseded edge digest
`sha256:86064e3bc81003d8017494994cbb18b1d1de74417c591cd1b0ad80d4cc0b7f7e` remains historical
deployment evidence and is no longer deployment authority.

### Supporting dependency checks

- `uv run pip-audit`: no known Python dependency vulnerabilities;
- `npm audit --omit=dev --audit-level=high`: zero vulnerabilities;
- backend and edge scans include base/runtime packages and did not use `--ignore-base`;
- no scanner exception or discretionary alpha waiver closes this gate.

Any rebuild, dependency/base change or registry digest change invalidates this evidence. The new
exact artifact must be scanned again before acceptance.

### December 30 web release exception

The owner accepted the residual risk of [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
on Pillow 13.0.0 for the web release through 2027-01-02 UTC. The full audit
still runs and reports the finding. Only that exact, single result may produce
a warning during the exception. The image severity gates remain unchanged.
No direct use of ImageMath was found in the backend. This does not rule out
indirect exposure. Upgrade to the fixed version when available, rerun the audit,
rebuild both images, and remove this exception. From 2027-01-03 UTC any finding
blocks CI again, including this one.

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

This gate does not start or close P7.17 production smoke, the real P7.18 deployment/rollback
rehearsal, P7.19 Closed-Alpha review or P7.20 phase exit. It does not activate transactional email,
monitoring or the public edge. Both
`SMC_COMMUNITY_NETWORK_ENABLED=false` and `SMC_MESSAGING_EXCHANGE_ENABLED=false` remain explicit.
Mailganer identity/DNS/live delivery, replacement backend image security evidence and the remaining RELEASE-CLOSURE-2 monitoring and
backup-schedule work are still activation gates; this image evidence alone does not close them.

Follow-up status (2026-10-11): RELEASE-CLOSURE-2 subsequently activated TLS, Mailganer and
monitoring, and RELEASE-CLOSURE-3 deployed the public edge, activated the verified live backup
schedule and passed the real P7.18 rollback rehearsal. This section remains the historical boundary
of RELEASE-CLOSURE-1 rather than retroactively claiming those later actions. P7.17 subsequently
passed against the bounded canonical 1,042-item Catalogue import and a verified fresh backup.
P7.19/P7.20 and RELEASE-LEGAL remain open; both feature flags remain false.

Legal follow-up status (2026-10-13): the operator reported submitting the OMA VERSTAS operator
notification to Roskomnadzor through ESIA/Gosuslugi. Status is **SUBMITTED — registry inclusion
pending**. This is not approval and does not close RELEASE-LEGAL, P7.19 or P7.20; Privacy Policy,
Terms, lawful-basis/consent review and the remaining legal-readiness work stay open. No sensitive
submission details are stored in the repository, and both production feature flags remain false.
