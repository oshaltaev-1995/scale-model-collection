# RELEASE-CLOSURE-2 Mailganer transactional email

Status: **LIVE DOMAIN, DELIVERY AND REPLACEMENT EXACT-IMAGE GATES VERIFIED**.

On 2026-10-11 the owner stopped the unactivated Yandex Cloud Postbox path and selected Mailganer
for production transactional email. Brevo and Postbox are retired production candidates. No new
Postbox identity, service account, static key, DNS record or support work is permitted. Existing
Postbox resources, if any, are cleaned up only after Mailganer is fully verified; cleanup is not an
activation prerequisite.

## Transport decision

The production adapter calls Mailganer's documented direct transactional HTTPS endpoint:

```text
POST https://api.samotpravil.ru/api/v2/mail/send
Authorization: <Mailganer SMTP API key>
```

Mailganer documents this endpoint in its current SMTP-transport API collection. HTTPS keeps the
production prohibition on generic SMTP, while local/test continue to use Mailpit SMTP. The request
contains inline EN/RU text and HTML, the canonical sender/recipient/subject and the existing
logical intent UUID as `x_track_id`. Open/click tracking is disabled and `raw=true` is explicit.
Provider `message_id` proves API acceptance, not inbox delivery. The durable PostgreSQL queue,
logical intent uniqueness and retry state remain authoritative; `x_track_id` is correlation, not a
claim of provider idempotency.

HTTP 429/5xx and documented throttling states are transient. Connect failures are transient.
Post-send transport uncertainty, invalid JSON and successful-looking responses without a message
ID are ambiguous. Authentication, invalid-recipient, stop-list and unauthorized-domain failures
are permanent. Provider response bodies and credentials are never logged.

Authoritative provider references:

- [Mailganer API](https://mailganer.com/documentation/api)
- [Transactional delivery](https://mailganer.com/explanation/otpravka-tranzakcionnyh-pisem-ot-kotoryh-ne-nuzhno-otpisyvatsya)
- [Integration options](https://mailganer.com/explanation/integraciya-s-mailganer)
- [Current API collection](https://documentation.samotpravil.ru/)
- [Sender-domain verification](https://mailganer.com/explanation/verifikaciya-domena-otpravitelya)

## Runtime and secret boundary

Production accepts only `SMC_EMAIL_PROVIDER=mailganer`. The worker alone receives
`SMC_EMAIL_API_KEY_FILE=/run/secrets/mailganer_api_key`; API, edge, database and migration do not.
The host source is `/etc/omaverstas/secrets/mailganer_api_key`, root-owned mode 0600, installed by
`scripts/install_mailganer_credentials.py` through two hidden prompts. The script never prints or
overwrites the key. Validation accepts the provider-issued 18-character SMTP key while retaining a
bounded minimum, placeholder rejection and one-line-only storage; it does not impose password-length
policy on an external credential format. The canonical visible sender is
`OMA VERSTAS <noreply@omaverstas.com>`.

## Account and DNS activation boundary

An operator must create or use the Mailganer account, add `omaverstas.com` to the transactional
list, request/enable SMTP transport API access if the account does not already have it, and create
an API key. The key stays in the operator password manager and is installed on the VPS through the
hidden-prompt installer; it is never pasted into chat or committed.

Mailganer's account UI is authoritative for the actual verification and DKIM names/values. Do not
copy example selectors. Cloudflare DNS now contains:

- the exact Mailganer verification and DKIM records;
- exactly one apex SPF TXT record, merged to include `include:spf.mailganer.com`;
- `_dmarc` with the provider-presented initial policy `v=DMARC1; p=quarantine`.

Do not enable Cloudflare Email Routing and do not add MX records unless Mailganer's actual account
contract explicitly requires inbound routing. Preserve unrelated legitimate DNS records. Keep web
origin records DNS-only during first-deployment acceptance.

## Live proof

P7.8 remains open until all of these are retained as non-secret evidence:

1. Mailganer reports the real `omaverstas.com` sender domain verified/authenticated.
2. Public authoritative and recursive DNS return the exact DKIM, one merged SPF and DMARC records.
3. The root-owned worker key is installed and offline production config/Compose validation passes.
4. Controlled EN/RU verification and password-reset messages plus each enabled Notification kind
   are accepted and delivered to operator-controlled recipients.
5. Received headers prove the canonical From identity and DKIM/SPF/DMARC alignment; tracking and
   return-path behavior match the declared policy.
6. Controlled rejection/throttle evidence proves permanent/transient/ambiguous queue behavior.
7. The final backend/worker image built from the Mailganer source commit passes the exact-image
   Critical/High gate and is referenced by immutable digest.

The controlled send is executed by `scripts/release_closure_mailganer_live_smoke.py` as root on the
production host. It requires the reviewed immutable backend digest, explicit confirmation of ten
messages, mounts only the Mailganer credential plus ephemeral synthetic configuration, publishes no
ports, removes its work directory and retains a root-only result without the recipient address.

Item 7 passed for source commit `01b5c14efef606c9f52d83c0274207b362641f21`. The accepted
deployment authority is
`ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d`;
the immutable registry scan reported 0 Critical / 0 High.

Items 1–6 passed on 2026-10-11. Cloudflare authoritative and public recursive DNS returned the
provider verification, single SPF, DKIM selector `out` and DMARC records. The worker key is
root:root mode 0600. Mailganer accepted ten controlled messages covering EN/RU verification,
password reset, item-comment, reply and mention templates, and the operator confirmed their inbox
delivery. Received headers proved canonical From, SPF, DKIM and DMARC pass plus TLS transport.
Rendered content used only canonical `https://omaverstas.com` links and contained no open-tracking
pixel or rewritten click-tracking link. Isolated failure tests prove permanent, transient and
ambiguous queue classification without deliberately breaking the live provider. P7.8 is closed.

No public deployment, edge start or feature activation is part of this work.

## Object-storage incident follow-up

The failed Yandex Object Storage connectivity observed during the abandoned Postbox activation was
an operational warning, not an email-provider defect. The final RELEASE-CLOSURE-2 checkpoint reran
the production application-credential smoke: private bucket, KMS-backed write, read, byte/SHA-256
equality, signed POST/GET and deletion of the unique temporary object all passed without mutating
the authoritative corpus. Existing Yandex storage and Cloud.ru backup/journal resources remain
unchanged.
