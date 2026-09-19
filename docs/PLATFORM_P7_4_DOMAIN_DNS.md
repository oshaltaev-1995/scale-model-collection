# Platform P7.4 — Domain and DNS

**Status:** CLOSED as a product-identity and future DNS contract; no domain or infrastructure was purchased, configured, or deployed.

## Authority and reconciliation

The authoritative [master roadmap](PLATFORM_MASTER_ROADMAP.md) says:

> ## P7.4 — Domain and DNS
>
> Choose:
>
> - final brand;
> - `.com` domain if available/preferred;
> - app hostname;
> - API routing;
> - sending domain.
>
> Configure DNS only after the production candidate is ready.

Starting classification: **PARTIAL**. [P7.1](PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md) had already approved one public reverse-proxy ingress and a same-origin Angular/FastAPI modular monolith. [P7.3](PLATFORM_P7_3_ENVIRONMENT_SEPARATION.md) already provided one typed, environment-specific `SMC_PUBLIC_APP_URL`, relative Angular `/api/v1`, exact-origin CSRF, and host-only secure deployed cookies. The [pre-P7.4 screening](BRAND_CLEARANCE_OMA_VERSTAS_PRE_P7_4.md) established a preliminary YELLOW risk assessment and point-in-time unregistered-domain observation. The owner has now selected the name for the present experimental/closed-alpha stage. No conflicting approved technical or roadmap amendment was found. This package records the identity and hostname decisions, reuses existing configuration, and changes only public-facing brand copy/metadata and tests.

## Brand and rights boundary

The owner-selected public brand is **OMA VERSTAS**, in exactly that casing in both EN and RU. It is not translated. Russian explanatory prose may use “Ома Верстас” as a pronunciation aid, not a second primary brand. The category descriptor is **«Коллекции масштабных моделей»** (EN: “Scale model collections”) where an existing description slot naturally calls for one; no new tagline component is created. The Finnish phrase suggests “one's own workshop”; the descriptor helps ready-made-model collectors understand the scope.

This is a project-stage brand selection, **not** legal clearance, a registered trademark, or an exclusivity claim. No ™/® is used. The earlier screening found no directly conflicting collector-platform name in its bounded searches, but recorded an exact-title Finnish craft blog, ordinary Finnish phrase usage, nearby marks, and incomplete professional similarity review. Trademark registration and paid counsel are not prerequisites for this experimental package; professional Finland/EU/Russia review remains prudent before commercial lock-in. Historical research evidence is preserved unchanged.

The repository, Python modules, Docker services, databases, migrations, and internal `Scale Model Collection` technical identifiers retain their names. Public headers, auth caption, browser/profile titles, public return links, local transactional-email sender/copy, and API documentation title now use the selected brand. The approved favicon, visual system, layout and EN/RU locales are unchanged. No manifest, OpenGraph, canonical-tag, robots or sitemap facility previously existed, so none was invented. In particular, local/test builds do not emit a hard-coded production canonical URL.

## Host and environment decisions

| Concern | Approved intent | Current operational state |
| --- | --- | --- |
| Primary domain | `omaverstas.com` | Selected, **not registered or controlled by this project** |
| Canonical production public origin | `https://omaverstas.com` | Configuration intent only; no HTTPS or public service |
| `www` | `www.omaverstas.com` redirects to canonical apex | Future P7.5 behavior only; not a second application origin |
| API | Same origin, `/api/v1/...` | Existing Angular relative base and backend route retained; no `api` hostname |
| Staging | `https://staging.omaverstas.com` as conceptual host | No DNS/deployment; staging remains isolated and uses synthetic data |
| `.ru` | Optional future redirect/entry alias | Not selected as a second canonical origin; no purchase |
| Worker and PostgreSQL | No public hostnames | Internal/private services only |
| Object storage | Private, provider-neutral | No public media hostname chosen; P7.7 owns provider/delivery |
| Transactional sending namespace | `mail.omaverstas.com` | DNS/provider configuration deferred to P7.8 |

The earlier [preliminary registry check](https://rdap.verisign.com/com/v1/domain/omaverstas.com) found no `.com` object on 2026-09-19 at 05:41:05 UTC. A fresh authoritative Verisign RDAP request returned **HTTP 404 at 2026-09-19 08:47 UTC**. These are point-in-time observations only. Registration can change at any moment; 404 does not reserve, control or guarantee a domain. The exact domain must be rechecked before any later authorized registration. No domain purchase, registrar account, DNS record or provider resource was created here.

`SMC_PUBLIC_APP_URL` remains the **sole** backend/worker public-base-URL setting. The P7.3 production template deliberately keeps its `.invalid` non-runnable placeholder rather than pretending the unregistered hostname is ready for deployment. Future production configuration will set `https://omaverstas.com` only after domain control and HTTPS are operational. Local retains `http://localhost:4200`; test uses isolated loopback origins. Neither calls the intended domain. Staging and production remain separate resources and must each set an explicit HTTPS URL; P7.3 validation remains authoritative.

## Routing, security and link behavior

The intended public route is `https://omaverstas.com/{locale}/...` for Angular EN/RU assets, with `https://omaverstas.com/api/v1/...` on the same origin. A later reverse proxy routes `/api/*` to the internal FastAPI service and UI/static requests to Angular. No public API, worker or database subdomain is introduced. The API remains a modular monolith; P7.5 owns actual proxy/TLS/redirect behavior.

Existing verification and password-reset links use `SMC_PUBLIC_APP_URL` plus configured `/en` or `/ru` locale paths. P6.10 notification email links use the same setting and current public Item route; their in-app Notification and job semantics do not change. Tests exercise the intended origin **offline**. No literal production host is scattered into domain services, and no ShareLink bearer token is added to these emails.

Production will trust the **exact** canonical origin for unsafe-request Origin/Referer and session-bound CSRF checks; neither `*.omaverstas.com` nor redirect-only `www` becomes a blanket trusted origin. Same-origin routing requires no wildcard credentialed CORS. Deployed session cookies stay `__Host-`, Secure, HttpOnly, SameSite=Lax, Path `/`, and **host-only**; no `Domain=.omaverstas.com` sharing is needed. P7.5/P7.16 must validate real proxy and HTTPS behavior without weakening these checks.

A future ShareLink may resolve as `https://omaverstas.com/s/{token}` only after the domain is live. The token remains a bearer secret, not a canonical public identifier or metadata field. Production proxy/telemetry must redact or suppress `/s/{token}` and `/api/v1/shared/{token}` paths, plus signed URLs where applicable; P7.5/P7.12/P7.16 own implementation.

## Transactional email and future DNS plan

The intended visible sender is **OMA VERSTAS &lt;noreply@omaverstas.com&gt;**. `mail.omaverstas.com` is the dedicated future technical sending namespace, not a separate application origin. A provider may use it for envelope/return-path or domain-authentication records while preserving the visible identity, subject to P7.8 verification. The current local Mailpit sender stays at its local-only address but now displays OMA VERSTAS. P6.10 retains `Notification → NotificationEmailDelivery → BackgroundJob → worker → EmailService`; no provider, template, live mail, or DNS integration was added. Future P7.8 must verify sender/domain, SPF, DKIM, DMARC, return path and bounce handling; external provider-managed templates must also carry the selected brand before use.

| Future DNS purpose | Intended name | Owner of activation |
| --- | --- | --- |
| App ingress | Apex `omaverstas.com`, A/AAAA or provider-equivalent | Separate owner-authorized registration; P7.5 proxy/TLS and deployment packages |
| Redirect alias | `www.omaverstas.com`, redirect to apex | P7.5 |
| Staging ingress | `staging.omaverstas.com`, isolated staging endpoint | Later staging deployment, with P7.5 controls |
| Transactional mail | `mail.omaverstas.com`, provider-specific authentication/return-path records | P7.8 |

No IP addresses, MX/SPF/DKIM/DMARC values, records or registrar settings are invented. **LIVE DNS NOT CONFIGURED. TLS NOT ACTIVE. PRODUCTION NOT DEPLOYED.** DNS activation is deferred until the production candidate and domain control are ready, as the roadmap requires. P7.7 selects storage, P7.8 configures email, P7.9 supplies secrets, and P7.5 implements ingress/TLS. No P7.5 implementation has begun.

## Verification and non-goals

Focused tests cover selected brand text, configured production origin and localized auth links; existing Notification/email tests cover the same config-driven link path. Full repository regression, EN/RU extraction parity and builds, browser smoke, Alembic and documentation checks are run for closure. There is **no schema migration**; Alembic head remains `20261003_0040`. Manual development database/media are not mutated. Domain ownership, live DNS, TLS, public hosting, real email delivery, trademarks, SEO tooling, favicon redesign, Finnish UI, and physical infrastructure are outside P7.4.
