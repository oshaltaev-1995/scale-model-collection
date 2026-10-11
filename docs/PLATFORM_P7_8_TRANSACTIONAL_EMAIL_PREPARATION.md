# P7.8A — Transactional email preparation

Research and offline implementation: 2026-09-19 (Europe/Helsinki). This is **not P7.8 live
closure**. `omaverstas.com` is not controlled, Brevo is not activated, and no real DNS record, API
key, external send or webhook exists. P7.9 subsequently established the worker-only file-backed
key contract, but no real Brevo key was installed; see `PLATFORM_P7_9_PRODUCTION_SECRETS.md`.

> **RELEASE-CLOSURE-2 amendment (2026-10-11):** the owner explicitly replaced this historical,
> never-activated Brevo target with Yandex Cloud Postbox. The Brevo analysis below remains
> implementation history; it is not the production activation plan. The current provider/API,
> credentials, DNS, smoke and exact-image requirements are authoritative in
> [`RELEASE_CLOSURE_2_YANDEX_POSTBOX.md`](RELEASE_CLOSURE_2_YANDEX_POSTBOX.md). No Brevo
> credentials or DNS records are to be created.

## Roadmap authority and reconciliation

The [master roadmap](PLATFORM_MASTER_ROADMAP.md) states:

> P7.8 — Transactional email
>
> Configure real provider, initially Brevo unless changed by explicit decision.
>
> Complete:
>
> - sending domain;
> - SPF;
> - DKIM;
> - DMARC strategy;
> - sender identity;
> - API credentials;
> - verification email;
> - reset email;
> - notification email;
> - bounce/error handling where supported.
>
> Do not use provider delivery as application idempotency truth.

| Requirement | Starting state | P7.8A result |
| --- | --- | --- |
| Provider choice | Brevo preferred, adapter partial | **Brevo selected target**; no approved contrary decision or documented material incompatibility |
| Email abstraction / durable jobs | Complete | Preserved `EmailService`, encrypted account jobs and P6.10 delivery/job identity |
| Verification/reset delivery | Partial Brevo template-ID adapter; local SMTP complete | Shared EN/RU inline text/HTML renderer, same content through local SMTP and Brevo |
| Notification email | P6.10 local SMTP complete; Brevo method rejected it | Brevo adapter sends the same privacy-minimal EN/RU copy |
| Synchronous API errors/retries | Partial | Bounded permanent/transient/ambiguous mapping, tested offline |
| Sending domain, sender, SPF/DKIM/DMARC | Planned identity only | Exact strategy and fail-closed verification check; **live records blocked** |
| API key and live test | Missing | P7.9 now supplies file-backed delivery/rotation; **real key and live test remain blocked by external activation** |
| Asynchronous bounces/webhook | Missing | Secure event contract defined; **live secret, endpoint and suppression blocked** |

This is a preparation/activation split, not a roadmap exception that permits a false `CLOSED`
status. The existing Phase 6 email classes remain exactly account verification, password reset and
default-off Notification copies—no marketing, digest or moderation mail.

## Provider and application boundary

Brevo's current [transactional send API](https://developers.brevo.com/reference/send-transac-email)
supports authenticated `POST /v3/smtp/email`, inline subject, `textContent`, `htmlContent`, sender,
recipient and a response `messageId`. The [domain-configuration API](https://developers.brevo.com/reference/get-domain-configuration)
exposes `verified` and `authenticated` flags. Brevo's [idempotency guidance](https://developers.brevo.com/docs/heterogenous-versions-batch-emails)
describes a short-lived request header; it is only an extra provider hint, never application truth.
Official sources were accessed 2026-09-19. Their live behavior remains to be checked at activation.

The architecture remains `domain/service → EmailService → BrevoEmailService` and
`Notification → NotificationEmailDelivery → encrypted BackgroundJob → worker → EmailService`.
The FastAPI request path enqueues account mail rather than sending synchronously. The worker-only
Brevo key is not in jobs. Auth jobs retain single-use hashed token and TTL rules; notification
email remains prospective/default-off and rechecks current eligibility before sending. A provider
message ID is diagnostic metadata, not proof of exactly-once external delivery. The
send-success/process-crash window remains P7.10's explicit reliability issue.

The earlier provider-managed template-ID design was not activated and could not prove branding,
text/HTML parity or escaping offline. P7.8A replaces it with one application-owned renderer used
by SMTP/Mailpit and Brevo. The obsolete template-ID settings are removed; there are no external
template assets to keep in sync. The API sends one recipient and no BCC/CC, Reply-To, attachment,
tracking tag or marketing field. The provider may still apply account-level tracking defaults;
activation must disable open/click tracking or document a privacy-reviewed equivalent before
sending. Brevo [documents tracking settings](https://help.brevo.com/hc/en-us/articles/11643306229906-Can-I-anonymize-the-tracking-of-opens-and-clicks-for-my-emails),
but anonymization is not the same as turning tracking off; verify actual account settings.
Brevo [states that transactional logs and previews have indefinite default retention](https://help.brevo.com/hc/en-us/articles/360021533839-Manage-your-transactional-logs-and-email-previews).
Because verification/reset messages carry single-use links, set the shortest suitable provider
retention and review preview access before live activation; do not rely on token expiry alone to
make provider-held content irrelevant.

## Identity, DNS and activation gate

The approved **intended, unverified** visible From identity is `OMA VERSTAS
<noreply@omaverstas.com>`. Its sending domain is the apex `omaverstas.com`, because Brevo
[requires authentication of the domain after `@` in From](https://help.brevo.com/hc/en-us/articles/12163873383186-Authenticate-your-domain-with-Brevo-Brevo-code-DKIM-DMARC).
P7.4's `mail.omaverstas.com` is a **technical branded/return-path namespace candidate**, not a
substitute for authenticating the visible From domain. Brevo's [new domain setup](https://help.brevo.com/hc/en-us/articles/35337929909778-Set-up-your-domain-in-Brevo)
is account-dependent; on shared IP, a branded subdomain is optional, and without it Brevo may use
its generic return path. Confirm whether the future account can map `mail.omaverstas.com` to the
branded/return-path role; never claim an aligned return path before observing delivered headers.
Do not change the visible From identity silently if the account offers a different setup.

The future DNS worksheet is intentionally **types and purposes, not invented record values**:

| Record / hostname | Purpose | Source of actual value |
| --- | --- | --- |
| TXT on Brevo-specified name under `omaverstas.com` | Domain ownership/verification code | Future account's domain setup (`<BREVO_VERIFICATION_VALUE>`) |
| One or two CNAME **or** TXT on Brevo-specified DKIM selector(s) | DKIM signing and aligned From-domain authentication | Future account (`<BREVO_DKIM_HOST/VALUE>`); do not mix alternatives |
| One TXT at `_dmarc.omaverstas.com` | DMARC monitoring and later enforcement | Owner-selected policy/report destination after DNS audit |
| Conditional SPF TXT on Brevo-specified envelope/technical host | SPF authorization/alignment if provider flow or dedicated IP requires it | Future account; do not add a guessed apex include |
| Conditional branded/return-path records under `mail.omaverstas.com` | Technical return path and optional branding | Future account's supported flow and exact records |

Brevo's [authentication guidance](https://help.brevo.com/hc/en-us/articles/12163873383186-Authenticate-your-domain-with-Brevo-Brevo-code-DKIM-DMARC)
currently says SPF and MX are **not** required to authenticate a shared-IP sending domain; the
new branded flow may establish SPF alignment separately. Audit any existing SPF TXT first. At any
one hostname, merge authorized senders into **one** SPF record rather than publishing a second
record or overwriting another sender's policy. Do not delegate apex DNS or apply an account's
automatic records without reviewing their effect on the web origin.

Start DMARC at `p=none` with a controlled/approved aggregate-report destination after confirming
DKIM and SPF alignment; then consider `p=quarantine`, and only later `p=reject` after real
deliverability evidence. Do not invent a live `rua` mailbox, publish a second DMARC TXT, or jump
to enforcement blind. Sender verification and final record values are **blocked by domain control
and a real Brevo account**. A production/staging worker validates its own sender/key configuration
offline and, before each non-local send, calls the authenticated Brevo domain-status endpoint. It
refuses to POST if `verified` and `authenticated` are not both true or the status cannot be safely
obtained. This is a runtime guard, not a claim that DNS is configured today. Production accepts
only the approved From identity; staging must use a separate sender/domain and controlled
synthetic recipients. API processes do not need the provider key. P7.9 must deliver and rotate the
real key; the non-runnable env examples contain no value.

Absolute verification/reset/notification links still come from `SMC_PUBLIC_APP_URL` and the
recipient's saved `en`/`ru` locale, never request Host or geography. The future production value
is `https://omaverstas.com` only after domain/TLS activation. Account HTML escapes link attributes;
Notification HTML escapes the actor, handle, Item title and link. Plain text preserves useful
content. Notification mail never receives comment/reply/Mention body, private Media, financial
fields, Report evidence, moderation notes or ShareLink tokens.

## Failure and bounce contract

The adapter maps authentication/ordinary provider 4xx to permanent job failure; 429 and 5xx,
including bounded `Retry-After`, to existing transient retry/backoff; connection refusal to
transient failure; and a timeout/read failure after a possible POST, malformed success response,
or short-window `duplicate_parameter` response to **ambiguous** outcome. It does not log raw
provider response bodies or API keys. No second queue or retry engine was added. An acceptance
response does not mean recipient delivery. P7.10 still owns crash/lease/dead-job hardening.

Brevo supports [transactional hard/soft bounce, blocked, invalid, spam and deferred events](https://developers.brevo.com/docs/transactional-webhooks).
At activation, first inspect provider event/report and blocklist behavior. If asynchronous local
suppression is required, register only the necessary transactional events to a narrow HTTPS
callback. Brevo [supports bearer-authenticated webhook calls](https://developers.brevo.com/docs/secured-webhooks):
use a dedicated P7.9-managed high-entropy bearer secret, exact endpoint, payload bounds, event
allowlist, provider event/message identity, replay-safe/idempotent processing, and an optional
provider IP allowlist as defense in depth. Never use a URL-embedded credential, generic
unauthenticated callback or public report feed. Match a bounce to the **current** verified address
and internal delivery before any suppression; a stale event must not suppress a new address.
Hard bounce/invalid/blocked require an explicit suppression/recovery policy; a soft bounce may be
transient. The present `NotificationEmailDelivery` records accepted/suppressed attempts but does
not model asynchronous bounces. No webhook route or speculative analytics schema is added before
the actual account secret, payload and deletion policy can be verified. This remains a live P7.8
activation requirement, not a claimed completed capability. P7.12 later observes provider errors,
bounce signals and retry exhaustion.

## Offline proof and future owner activation

Focused `httpx.MockTransport` contract tests execute the real adapter's HTTPS request path without
external network: domain status before send; method/path/secret-header presence; exact sender and
recipient; all EN/RU account and three Notification types; text/HTML and XSS escaping; 400/401/
403/422 permanent, 429/5xx transient, connection/timeout ambiguity, duplicate and malformed
success handling. Existing isolated integration tests exercise auth tokens, Notification privacy,
retry/idempotency and opt-in Mailpit. Ordinary CI never contacts Brevo. The manual database and
Mailpit are read-only baselines, not test fixtures. No migration; Alembic remains `20261003_0040`.

Closure verification on 2026-09-19 used disposable `smc-p78` PostgreSQL, Garage and Mailpit
volumes, which were removed after testing: 564 backend tests passed (two opt-in Mailpit tests
skipped in that run), then both Mailpit tests passed separately. Frontend: 249 unit tests,
1,804/1,804 EN/RU messages, localized build and 108/108 Playwright tests including bounded
responsive/Axe coverage. Ruff, MyPy, Compose parsing, local Markdown links, `git diff --check`,
one Alembic head/check, production npm audit and Python dependency audit passed. The manual
development database stayed at 311 jobs, zero Notification email deliveries/preferences and two
users; its Mailpit stayed at two messages. No manual-user mail was sent.

Future **explicit opt-in**, owner-authorized activation checklist (do not run in ordinary CI):

1. Obtain/control `omaverstas.com`, and approve a Brevo account and its data-processing/price
   terms; keep staging credentials and recipient policy separate.
2. Create/authenticate the apex sending domain and sender; obtain account-generated verification,
   DKIM, conditional SPF/branded-return-path records; merge with audited DNS; begin DMARC
   monitoring. Do not guess record values.
3. Observe Brevo `verified=true` and `authenticated=true`; verify delivered DKIM/SPF/DMARC and
   actual return-path headers. Confirm no unwanted open/click tracking or provider templates,
   and set a reviewed transactional-log/preview retention period.
4. Inject the production API key by P7.9, never through source or CI. Run the existing config
   validator offline with production worker settings before starting the worker.
5. With an **explicitly supplied safe recipient**, run a one-message provider/adapter smoke, then
   verification, reset and default-off Notification paths using synthetic accounts only. Confirm
   EN/RU, direct URLs, sender, plain/HTML, no leakage, and provider acceptance versus actual inbox
   delivery. No bulk send or real manual-user mail.
6. Test 401, 429, provider outage and a controlled bounce; implement/secure the webhook and
   suppression policy if required by observed provider semantics. Verify retries/dead jobs and
   operator visibility before claiming P7.8 live closure.

**Blocked now:** domain registration/control; real DNS values and SPF/DKIM/DMARC publication;
sender/domain verification; real P7.9-delivered key; live provider acceptance/deliverability;
actual return-path/tracking inspection; activated authenticated bounce/error path. P7.8 remains
**IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING**, not CLOSED. P7.9's offline secrets
contract does not satisfy these live activation requirements.
