# Platform P7.16 — Security Hardening

Date: 2026-09-25 (Europe/Helsinki)

Status: **CLOSED**. This is a focused pre-alpha review and offline verification record, not a
penetration-test report or a claim that production infrastructure is active.

## 1. Authoritative roadmap wording

> P7.16 — Security hardening
>
> Perform focused security review:
>
> - session cookies;
> - CSRF;
> - origin/referrer;
> - rate limits;
> - auth enumeration;
> - reset/verification tokens;
> - object access;
> - public/private authorization;
> - SSRF/file handling;
> - upload validation;
> - moderation permissions;
> - secrets;
> - dependency audit;
> - proxy trust.
>
> Fix critical/high findings before alpha.

`docs/PLATFORM_MASTER_ROADMAP.md` is authoritative. This package changes no public DNS, provider
account, credential or deployed environment and does not start P7.17 or P7.18.

## 2. Scope and method

The review followed data and authorization boundaries rather than performing an undirected source
scan. It inspected authentication/session/token code, write-route CSRF/origin gates, public and
private read paths, storage grants and media processing, spreadsheet import/export, discussions
and moderation roles, operator CLIs, configuration/secrets, Nginx/Uvicorn trust, containers and
production dependency artifacts. Existing focused tests were treated as evidence only after their
implementation path was inspected; new tests cover the gaps found here.

Verification is offline and isolated. It uses disposable PostgreSQL, Garage, Mailpit, API, worker
and TLS-edge fixtures. It neither reads nor mutates production services, and the manual local
database/storage are not test targets.

## 3. Threat model

### Protected assets

- account credentials, opaque sessions, CSRF tokens and verification/reset capabilities;
- private Collection, CollectionItem, Media and object-storage bytes;
- non-public profile, social, notification, moderation and report data;
- Catalogue publication state, provenance and rights evidence;
- encrypted background-job payloads and provider credentials;
- migration, backup, admin-recovery and moderation authority;
- availability of the API, worker, database, edge and upload pipeline.

### Relevant actors

- unauthenticated internet clients and automated abuse;
- authenticated collectors attempting cross-account access;
- a user supplying hostile text, URL, image or spreadsheet content;
- a client spoofing proxy/Host/origin headers or replaying bearer links;
- a compromised low-privilege application/container credential;
- a trusted operator making an unsafe or mistaken recovery/deploy action;
- a compromised dependency or stale vulnerable runtime artifact.

### Trust boundaries

Browser -> Nginx -> Uvicorn; API/worker -> PostgreSQL; API/worker/browser grants -> private S3;
worker -> transactional email; untrusted uploads/imports -> quarantine/validation; host-only
operator tools -> database/provider contracts; and Git/image inputs -> production containers.
Nginx is the only intended public ingress. PostgreSQL, worker and operator CLIs are not public.

## 4. Reconciliation

| Area | Before P7.16 | Result |
| --- | --- | --- |
| Session cookies | COMPLETE | Opaque DB-backed sessions; Secure/HttpOnly/SameSite=Lax host-only cookies in deployed environments; logout/reset revoke server state. |
| CSRF | COMPLETE | Double-submit token plus exact Origin/Referer and accepted write content types; bearer ShareLink reads remain separate. |
| Origin/referrer | COMPLETE | Canonical parsed origin comparison and global `no-referrer`; confusing origin forms now have explicit adversarial tests. |
| Rate limits | COMPLETE | Account/IP/action-scoped bounded database counters; race-safe update and no client-controlled proxy identity. |
| Auth enumeration | COMPLETE | Generic registration, resend and reset responses; unknown-login dummy password verification. |
| Reset/verification tokens | COMPLETE | CSPRNG token, SHA-256 digest at rest, TTL, one-time consumption and non-logging; reset revokes sessions. |
| Object access | COMPLETE | Opaque server keys, authorization-derived short grants, private S3 and cross-object/cross-user tests. |
| Public/private authorization | COMPLETE | Public projections are explicit and private domain objects are owner-gated; ShareLinks disclose only allowlisted data. |
| SSRF/file handling | COMPLETE | No arbitrary user-controlled fetch endpoint; operator catalogue fetch uses an allowlist, HTTPS and no redirects. Files are streamed/bounded. |
| Upload validation | COMPLETE | Quarantine, byte/decode/MIME/dimension/size checks, server keys, safe derivatives and malformed/oversized coverage. |
| Moderation permissions | COMPLETE | Separate reviewer/moderator capabilities, server-side queue filtering and append-only audits; admin-recovery remains host-only. |
| Secrets | COMPLETE | P7.9 file-backed least-secret mounts and redaction remain authoritative; no secret was added. |
| Dependency audit | PARTIAL | Language production audits were clean; the Bookworm runtime base had current distro advisories. Fixed by moving to Trixie and rebuilding. |
| Proxy trust | COMPLETE | Exact trusted proxy peer, forwarding-header overwrite, Host/SNI rejection and query/token log suppression. |
| Browser policy | MISSING | No enforced CSP; framing allowed same-origin; production OpenAPI UI was exposed. Narrow policies were added. |

## 5. Finding register and disposition

Severity is based on exploitability in the intended topology, confidentiality/integrity/availability
impact and whether the affected artifact ships to production. Scanner labels are evidence inputs,
not automatic application severity.

| ID | Initial severity | Finding | Disposition | Final |
| --- | --- | --- | --- | --- |
| P7.16-01 | HIGH | Backend used Debian 12/Bookworm. Current official Debian tracking showed runtime-package issues fixed in Trixie, including Perl CVE-2026-13221 and CVE-2026-12087. | `python:3.14.7-slim-trixie`; rebuilt edge/backend evidence; language audits rerun. | FIXED |
| P7.16-02 | MEDIUM | The edge had no CSP and permitted same-origin framing. | Enforce a self-only CSP, deny framing, deny unused browser capabilities; browser smoke verifies both locales without CSP violations. | FIXED |
| P7.16-03 | LOW | Swagger/ReDoc/OpenAPI routes were present in staging/production. They are not debug execution, but unnecessarily expose an inventory. | Disable all three only in staging/production; retain local/test developer workflow. | FIXED |
| P7.16-04 | LOW | No Permissions-Policy declared an explicit browser-capability boundary. | Disable camera, geolocation, microphone, payment and USB. | FIXED |
| P7.16-05 | INFO | Full npm audit reports advisories in development-only tooling; `npm audit --omit=dev` is clean and these packages are absent from the static edge runtime. | ACCEPT for this release; update through normal Angular toolchain maintenance, not an unrelated P7.16 upgrade. | ACCEPTED |
| P7.16-06 | INFO | Container scanners include upstream build-attestation packages that are not installed in the final runtime and may differ from Debian's supported-package status. | Verify installed packages and official distro status; retain exact-image rescan as a deployment gate. No reachable unresolved Critical/High application finding. | ACCEPTED |

Final application finding count: **Critical 0; High 0; Medium 0; Low 0; Informational 2
accepted with explicit owners/gates**. No finding is hidden by sizing, provider activation or an old
CI result.

Official distro evidence accessed 2026-09-25:

- <https://security-tracker.debian.org/tracker/CVE-2026-13221>
- <https://security-tracker.debian.org/tracker/CVE-2026-12087>

## 6. Authorization matrix

| Resource/action | Anonymous | Authenticated non-owner | Owner | Reviewer | Moderator/operator |
| --- | --- | --- | --- | --- | --- |
| Private Collection/Item/Media | denied | denied | allowed | denied unless separately public | no implicit access |
| Published public profile/Item projection | allowed, allowlisted fields | allowed | allowed | allowed | allowed |
| ShareLink projection | valid bearer token only | same | same | same | revocation remains owner action |
| Private media grant/delete | denied | denied | object-scoped grant/delete | denied | no implicit bypass |
| Catalogue approved derivative | published route/grant only | same | same | review actions if reviewer | moderation actions if moderator |
| Discussion write | denied | authenticated subject to policy/rate/restriction | same | same | moderator may resolve through audited action |
| Reports/moderation queue | create through narrow report flow | no queue access | no queue access | reviewer-only rights workflow | moderator-only moderation workflow |
| Recovery/role repair | none | none | normal self-service only | none | host-only CLI, named-access/MFA activation still required |

Role checks are performed server-side from database state. Hiding UI controls is never the
authorization boundary. Cross-tenant, ShareLink revocation, private-media and role-matrix tests
remain required release evidence.

## 7. Authentication, sessions, CSRF and enumeration

Passwords use Argon2 and existing policy/rehash behavior. Sessions are random opaque identifiers;
only digests and server-side state are authoritative. Deployed cookies remain Secure, HttpOnly,
SameSite=Lax, Path `/`, without a broad Domain. CSRF uses a cookie/header match plus exact parsed
canonical Origin (or bounded Referer fallback), and write content types are allowlisted. New tests
reject attacker suffixes, URL-in-query tricks, `null`, paths and userinfo while accepting only the
configured origin.

Registration, resend and password-reset request responses do not reveal account existence. Login
uses a dummy hash for unknown accounts. Verification/reset tokens are random 32-byte capabilities,
stored as digests, expire, are consumed once and are absent from normal logs; password reset revokes
all existing sessions. Rate limits remain account/IP/action scoped and do not trust public
forwarding headers.

## 8. Object, public/private and bearer-link security

Private CollectionItem media and moderated CatalogueMedia remain distinct domain objects even if
they share a provider bucket. Storage keys are opaque and server-controlled. A key is not authority:
the application checks owner/publication state before issuing a short method/object-scoped URL.
Anonymous bucket operations remain denied. ShareLinks are explicit bearer capabilities with a
minimal projection, revocation and no-referrer/query-log protections. Guessing database UUIDs,
media keys or Catalogue identifiers does not cross the authorization boundary.

## 9. Input, file, import and output safety

Media enters quarantine and is accepted only after byte-size, detected format, decode and dimension
limits. Derivatives are regenerated without private EXIF metadata. Mismatch, malformed HEIC/image,
oversize, partial and late-recreated quarantine cases remain covered. Original client filenames are
metadata, never paths or authority.

XLSX/ZIP imports are bounded before parsing and worksheet data is schema/type validated. Exported
spreadsheet text is formula-safe. HTML rendering uses Angular binding/escaping; there is no
user-controlled `innerHTML` path. Email HTML escapes user-controlled values. JSON/HTML responses
retain safe media types and `nosniff`.

No normal user route accepts an arbitrary remote URL. The operator-only catalogue illustration
fetcher restricts HTTPS hosts, disables redirects and applies byte/type limits. Subprocess calls use
fixed executables and argument arrays; no untrusted `eval`, unsafe deserialization or shell-string
execution was found.

## 10. Edge, browser and cache policy

Production traffic terminates at Nginx with exact Host/SNI, TLS 1.2/1.3, HSTS, overwritten
forwarding headers and one trusted Uvicorn proxy peer. API responses are `no-store`; the Angular
shell is not immutable; only fingerprinted static assets receive immutable caching. Missing static
assets do not fall through to SPA HTML.

The enforced CSP is:

```text
default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none';
form-action 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';
img-src 'self' data: blob: https://storage.yandexcloud.net;
connect-src 'self' https://storage.yandexcloud.net; font-src 'self';
manifest-src 'self'; worker-src 'self' blob:
```

There is no `unsafe-eval`, wildcard origin or arbitrary `https:` allowance. Inline style remains a
documented Angular compatibility concession; inline scripts are not permitted. Direct private S3
presigned operations are limited to the selected future Yandex endpoint. If P7.7's provider changes,
the CSP must be reviewed rather than broadened generically. Framing is denied in both CSP and
`X-Frame-Options`; Permissions-Policy disables unused powerful features.

Interactive API docs/schema remain available in local/test and are absent in staging/production.
This does not replace API authorization.

## 11. Secrets and operator boundaries

P7.9 remains authoritative: `/etc/omaverstas/secrets`, mode-0700 directory, mode-0600 files,
service-specific read-only mounts, `_FILE` resolution and no production fallback/placeholder.
Backend/worker do not receive the migration credential; Nginx receives no DB/S3/Brevo credential;
provider keys remain activation-pending. The review found no real private key/provider credential
in tracked content or current high-risk history patterns.

Admin recovery, migration, backup and operational commands remain host-only, bounded, confirmed
and redacted. The operator label is not authentication. Named production access and a strong second
factor are still mandatory before external alpha; they cannot be proven without a deployed host.

## 12. Dependency and container policy

- Python runtime dependencies: `pip-audit --local` reports no known vulnerabilities (the local
  unpublished project itself is skipped).
- Frontend shipped production dependencies: `npm audit --omit=dev` reports zero vulnerabilities.
- Development-only npm advisories are accepted as P7.16-05 and remain normal maintenance work.
- The backend base is now `python:3.14.7-slim-trixie`; the exact release image must be rebuilt,
  scanned and pinned by digest at deployment time. Docker Scout completed its Trixie base review
  during this package; its later exact application-image indexing attempt was blocked by local
  temporary-disk exhaustion and is not misreported as a clean result. Installed runtime packages,
  official Debian dispositions and the clean Python production audit provide the closure evidence;
  the exact immutable release scan remains a deployment gate. A mutable tag scan is point-in-time
  evidence, not permanent assurance.
- Dockerfiles use a non-root application user and no production secret build arguments. Runtime
  installation is locked; production images exclude source-time secret files and frontend tooling.

## 13. Verification evidence

Focused evidence includes 17 authentication/origin/schema-route tests and the full P7.5 edge smoke.
The edge evidence confirms both localized applications load under CSP, no CSP browser event is
raised, the API is reached through Nginx, bad Host/SNI/forwarding input fails, cache policy is
preserved, and token/query material is absent from logs.

Closure results on 2026-09-25:

- backend: Ruff format/check clean, strict MyPy clean over 99 source files, 658 passed and the two
  expected Mailpit-gated skips; the explicit Mailpit run passed 2/2;
- real PostgreSQL/S3 paths: the full suite exercised Garage including HEIC/media integrity, while
  the P7.6 smoke passed role/network/pool, fresh and previous-head migration, backup/restore,
  persistence and reconnect checks;
- health/deploy contracts: the P7.11 DB outage returned readiness 503 in 0.255 seconds while
  liveness stayed available, then recovered; P7.14 migration rollback, worker replacement,
  readiness and authenticated collection smoke passed (strict production remains correctly false
  until off-host backup activation);
- frontend: format/lint clean, 249/249 unit tests, 1804/1804 EN/RU messages, localized production
  build and 108/108 Playwright tests including responsive and Axe coverage. Tests ran in supported
  Node 24 with two Vitest workers because host Node 20 is unsupported and the Docker VM is 4 GiB;
- hygiene: 663 tracked paths scanned, bounded history patterns clean, Compose contract fixtures,
  Markdown links and `git diff --check` pass;
- migration: exactly one head, `20261004_0041`; `alembic check` reports no new operations;
- dependencies: `pip-audit --local` and `npm audit --omit=dev` report no known production
  vulnerability. Full npm audit's development-only findings are P7.16-05.

Final GitHub CI is checked after the closure commit and recorded in the final execution report.

## 14. Manual-data and migration result

No schema change is needed. The Alembic head remains `20261004_0041`. Outage, migration and
adversarial fixtures use disposable databases and storage. The manual database is checked only with
read-only aggregate queries before and after; its intentionally older local revision is not upgraded
by this package.

## 15. Remaining activation gates and handoff

This package does not claim that externally blocked systems are live:

- P7.8 remains **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING** for domain control, DNS mail
  authentication, Brevo credentials/sender verification, live smoke and bounce/webhook activation.
- P7.12 remains **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING** for the real monitoring host,
  transport/recipient and live drill.
- P7.13 remains **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING** for independent off-host
  backup storage, escrow and the real restore drill.
- P7.17 requires a deployed production-like environment and dedicated synthetic smoke identities;
  it remains NOT STARTED.

Before external alpha, build/pin/rescan exact images, activate named operator access plus MFA,
activate and verify the blocked email/observability/backup contracts, complete P7.17 against the
deployed environment, and execute P7.18 deployment/rollback rehearsal. The next local package is
P7.18 offline preparation; this document does not start it.

## 16. Non-goals

No WAF/bot platform, SIEM, CSP reporting service, generic admin console, new session/token scheme,
new queue/cache, public deployment, domain/provider activation, production credential or database
migration was introduced. No product feature or user-facing UI was changed.

## 17. C2 release-image and dependency delta (2026-10-06)

Angular moved coherently to 22.2.1 and the Router advisory is resolved. Full npm audit and Python
`pip-audit` are clean after `urllib3 2.8.0`; edge image
`sha256:65e036c92cba2454150da13d908565f9a6714dfce83d763613f4fd07a1d6b372`
is also clean. Backend/worker image
`sha256:58e6f1b003a6d5d8d28aa998f24a7751f755fcf0ab33a3191c5fc6b26363ad38`
still reports three real unfixed Debian High findings (`gcc-14` twice and `zlib`) plus five inherited
base-SBOM High records for packages absent/fixed in the runtime environment. The application layer
is clean under `--ignore-base`, but the exact-image zero-High cutover gate is not waived. Build a
fresh compatible fixed base and rescan before deployment.
