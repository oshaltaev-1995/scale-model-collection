# Platform P7.5 — Reverse Proxy / TLS

**Status:** CLOSED. P7.6 has not started.

## Authority, purpose, and reconciliation

The [master roadmap](PLATFORM_MASTER_ROADMAP.md) requires exactly:

> P7.5 — Reverse proxy / TLS
>
> Implement:
>
> - HTTPS;
> - HSTS where appropriate;
> - secure proxy headers;
> - trusted proxy configuration;
> - upload limits;
> - request timeouts;
> - compression where appropriate;
> - static asset caching.
>
> Validate real client IP handling for rate limits/audit logs.

P7.1 approved one public edge, compiled localized Angular static assets, one internal FastAPI app,
and a separate worker. P7.4 selected the *intended*, still unregistered `omaverstas.com` origin,
redirect-only `www`, and same-origin `/api/v1`. P7.3 provides fail-closed deployed application
settings but intentionally no proxy. Reconciliation: application/worker/DB separation and Angular
builds were **complete conceptually**; local Node development proxy was **local-only**; production
edge/TLS, token-safe edge logs, and exact trusted-proxy startup were **missing**. No approved
conflict was found. P7.2's measured one-backend-process/one-worker topology remains unchanged.

## Decision and artifact map

Use the official versioned Nginx Alpine slim image as the sole normal public ingress.
Nginx is small and directly supports static serving, bounded proxying, redirects, gzip, TLS,
cache and log policy without another runtime service. `infra/docker/edge.Dockerfile` builds the
EN/RU Angular artifact and copies it into the Nginx image. No Node server runs in production.
The versioned image tag was checked against the [official Docker image listing](https://hub.docker.com/_/nginx/tags?name=1.30.6-alpine)
on 2026-10-23; the configuration follows Nginx's [TLS](https://nginx.org/en/docs/http/ngx_http_ssl_module.html),
[access-log](https://nginx.org/en/docs/http/ngx_http_log_module.html) and
[gzip](https://nginx.org/en/docs/http/ngx_http_gzip_module.html) directives. The exact image
should be refreshed under normal security review before actual deployment. The 16 December
2026 release candidate updates the runtime to the digest-pinned `nginx:1.30.9-alpine-slim`
after the scan rejected 1.30.6. The new release still requires the exact-image scan and
offline edge checks. See the [Nginx security advisories](https://nginx.org/en/security_advisories.html).
`infra/proxy/nginx.conf` contains global safe logging, gzip and timeout policy;
`infra/proxy/default.conf.template` contains host/TLS/routing policy; two small included files
hold upstream and response headers. Official image entrypoint substitutes only defined
`SMC_EDGE_CANONICAL_HOST` and `SMC_EDGE_ALIAS_HOST` into the template.

The standalone `compose.edge-test.yaml` is **offline test infrastructure**, not a deployable
production Compose: it publishes only loopback test ports, has an isolated internal network,
uses an ASGI probe instead of product data, and has no DB, Garage, worker or mail service.
The future reviewed production Compose must reuse this edge image/config, mount real certificate
material, give the edge a known private peer IP, run the backend through
`backend/scripts/run_behind_proxy.py`, and publish **only** edge ports 80/443. It must not publish
backend 8000, worker, or PostgreSQL. The current local `compose.yaml` and guarded automation
Compose remain development/test-only and do not require HTTPS.

## Host, TLS, and network policy

- Canonical host: `omaverstas.com`. `www.omaverstas.com` redirects with 308 to the apex, preserving
  path/query. Unknown HTTP Host returns neutral 421; unknown TLS SNI is rejected at handshake.
  The configured public application URL, never a request Host, remains the authority for absolute
  auth/notification links. Staging can reuse the template with its own explicit canonical/alias
  host values and separate certificate; no staging hostname is activated here.
- Port 8080 in the image maps to future public 80; port 8443 maps to public 443. Known-host HTTP
  redirects to HTTPS (308, path/query preserved); no application page is served on plaintext.
  External proxy/CDN headers are not trusted. No IPv6 claim or AAAA record is made.
- TLS allows only 1.2/1.3. Nginx/OpenSSL-maintained cipher defaults are retained instead of a
  brittle custom list. Production cert and key are runtime-mounted at
  `/etc/nginx/tls/fullchain.pem` and `/etc/nginx/tls/privkey.pem`. Neither is in the image or Git.
  The offline smoke generates a one-day self-signed two-host certificate in a temporary directory
  and deletes it afterward. No public ACME call, account, or live certificate is made.
- HTTPS canonical responses carry `Strict-Transport-Security: max-age=86400`, without preload or
  `includeSubDomains`; plaintext does not. A one-day policy is deliberately conservative until
  the real domain, certificate renewal and rollback path are operational. Do not expose HSTS on
  the real domain until HTTPS has been verified. A later deployment package must select and
  monitor either ACME renewal with durable, protected account/certificate state or another
  certificate-management mechanism.

## Trusted forwarding and client address

The public edge overwrites `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`,
`X-Forwarded-For`, and `X-Real-IP` from the actual connection; it clears inbound `Forwarded`.
No client-supplied chain is appended. The production backend launcher refuses missing, wildcard,
CIDR, DNS-name, loopback and public trusted-proxy values, then starts Uvicorn with
`--proxy-headers --forwarded-allow-ips` for **one exact private edge peer**. The production
network must assign that peer address explicitly and ensure no other workload can use it; trust
is not granted to the whole container subnet. The offline network proves the pattern with edge
`172.29.77.2` and backend `172.29.77.3`. This is an isolated test address, **not** a production
IP assignment. Backend Uvicorn access logging is disabled because its default request-line log
would expose bearer paths; safe application JSON logs and the Nginx log remain.

P6.9 community limits remain account/User-scoped, unchanged. The verified edge-derived address
supports safe operational/audit context; it does not silently change quota identity to IP. A
future CDN would require an explicit new trust-chain decision; provider headers such as
`CF-Connecting-IP` have no authority here.

## Routing, body limits, timeouts, and cache

`/api/*` and existing `/health/*` proxy to FastAPI without path rewrite. `/api` itself returns
404 rather than an SPA document. `/` serves the existing locale-selector shell; `/en/` and
`/ru/` serve localized Angular builds; their history routes fall back to the corresponding
locale's `index.html`. Non-localized public route prefixes may redirect to `/en/` while
preserving path/query; public ShareLink generation already emits locale-qualified URLs. A
missing `.js`, `.css`, image, or other static asset is 404, never an HTML shell.

Current private-photo JPEG/PNG/WebP/HEIC uploads and Phase 6 XLSX/CSV uploads use server-issued,
exact-key **direct S3-compatible grants** with a 20-MiB object limit. Portable export downloads
also use private storage, not a large FastAPI request body. FastAPI's normal inbound requests are
bounded JSON/form metadata; no `UploadFile`/multipart application route receives the 20-MiB
object. The edge therefore allows **2 MiB** on `/api/*` and **64 KiB** elsewhere. This leaves
substantial metadata overhead while rejecting oversized API traffic with 413 before backend
mutation. If a future app route receives object bodies, its limit must be reconciled with the
application/worker 20-MiB contract and granted a narrowly scoped exception. The offline test
probes a near-2-MiB request and a larger rejected request on an existing API route shape; the
probe does not alter product route behavior.

Nginx bounds header receipt at 15 seconds, body receipt at 60 seconds, upstream connection at
5 seconds, upstream send at 30 seconds, upstream read and downstream send at 45 seconds, and
idle keepalive at 30 seconds. These are appropriate to P7.2's asynchronous heavy-job model; no
multi-minute synchronous web request is assumed. Proxy request buffering remains on; S3 grants
handle large media/transfers directly. No WebSocket/SSE upgrade path is introduced.

- Dynamic `/api` and `/health` responses: edge `Cache-Control: no-store`, no proxy cache, no edge
  gzip. This prevents private/authenticated responses from entering a public cache and avoids
  needless compression of security-sensitive dynamic data.
- Angular `index.html` and root locale shell: `no-cache` (revalidation, not immutable).
- Build-hashed JS/CSS/font assets: one-year public `immutable`, safe because the hash changes with
  content. Non-hashed favicon/metadata/assets: one-hour finite cache. Missing static assets are
  not replaced with index HTML.
- Gzip applies to suitable static text (HTML, CSS, JS, SVG, plain text), not PNG/JPEG/WebP/ZIP or
  dynamic API responses. No Brotli plugin is needed.

## Security headers and log privacy

HTTPS responses receive HSTS, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
and `X-Frame-Options: SAMEORIGIN`. The global no-referrer rule is at least as strict as the P4
ShareLink page policy. No obsolete X-XSS-Protection is added. There is no tested Angular CSP to
extend; introducing one without browser validation is deferred to P7.16, not misrepresented as
completed. Existing exact-origin CSRF and secure host-only `__Host-` cookie semantics remain in
FastAPI; `www` is not an authenticated app origin.

The Nginx access format includes timestamp, actual edge client IP, method, **sanitized path**,
status, response bytes, duration and the backend-generated/validated request ID when present. It
never includes `$request`, `$request_uri`, query strings,
headers, cookies, body or URL fragments. The path map replaces localized/unlocalized ShareLink
paths, `/api/v1/shared/{token}`, and reset/verification routes with neutral labels. Raw reset and
verification query tokens are omitted for every path by design. Nginx error logging is limited to
critical startup/failure events because default upstream error messages can include a raw request
line; P7.12 must add a richer token-safe error pipeline before raising that level. Uvicorn's
request-line access log is disabled by the trusted-edge launcher. Backend structured logs retain
request IDs where already supported; P7.5 does not invent a new public request-ID system. No
proxy/API response snapshots or caches contain private data.

## Verification and activation boundary

Run `python3 scripts/p7_5_edge_smoke.py` with Docker, curl and OpenSSL installed. It builds a
disposable official-image edge/static artifact and isolated Uvicorn observation fixture, validates
Nginx syntax, exercises redirects, TLS, headers, routing, cache, gzip, spoof rejection, upload
limits and bearer-token log suppression, then stops only its own edge-test Compose project.
Temporary test keys are generated outside the repository and removed. The fixture touches no
manual or automation DB/media; no domain or public endpoint is contacted. Unit tests cover
backend exact-peer validation. Existing backend/frontend/Playwright regressions remain required.
With Node/Playwright and Chromium installed, `SMC_EDGE_BROWSER_SMOKE=1` adds a bounded real-browser
check that EN, RU and an EN SPA history route load through the isolated HTTPS proxy. Its synthetic
ASGI probe intentionally cannot exercise a real authenticated product session; the ordinary
Playwright suite covers application behavior separately.

Closure verification on 2026-09-19: 520 backend tests passed (two Mailpit-gated tests skipped in
the default run), both opt-in Mailpit tests passed, 249 frontend unit tests and all 108 ordinary
Playwright cases passed, including responsive/Axe checks. EN/RU production builds and 1804/1804
translation parity passed. The edge curl/browser smoke passed; Ruff, strict MyPy, frontend
format/lint, dependency audits, Compose parsing, Markdown links, `git diff --check`, one Alembic
head and `alembic check` passed. Manual development data and Alembic schema remained unchanged.

**Future activation checklist — document only, not executed:**

1. Owner registers/controls `omaverstas.com`; production host and private networks exist.
2. Apex and `www` DNS point to the correct ingress; only edge ports 80/443 are public.
3. Production release builds edge and backend/worker from one commit; backend launcher receives
   the exact private edge peer and no backend/worker/DB port is publicly published.
4. Real certificate is issued/loaded from protected runtime storage; if ACME is used, issuance,
   renewal and expiry alarms are verified. No key is baked into an image or repo.
5. HTTPS, HTTP/www redirects, unknown Host, cookie/CSRF, safe forwarding, client IP, cache,
   uploads, security headers, token-safe logging and localized routes pass on the controlled host.
6. Only after real HTTPS and rollback are confirmed may the conservative HSTS policy reach users.

Live DNS/registration, certificate issuance, production database, S3/email providers, secrets,
monitoring/alerting and public deployment did **not** happen in P7.5. P7.6 owns production
PostgreSQL. P7.10 owns worker reliability; P7.12 owns operational log/metric/alert collection;
P7.16 owns broader CSP and application hardening. The Alembic head remains `20261003_0040`.

## C2 delta

Fresh exact-image edge smoke after Angular 22.2.1 revalidated localized EN/RU content, HSTS, CSP,
frame denial, health proxying and the runtime capability. No CSP source, Host/proxy trust or TLS
boundary was broadened.
