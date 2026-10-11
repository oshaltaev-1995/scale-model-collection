# RELEASE-CLOSURE-2 Yandex Cloud Postbox amendment

Decision date: 2026-10-11. Status: **IMPLEMENTED OFFLINE / LIVE ACTIVATION PENDING**.

The owner replaced the earlier unactivated Brevo target with **Yandex Cloud Postbox** for OMA
VERSTAS transactional email. Brevo must not receive production credentials or DNS records. This is
a bounded provider replacement behind the existing `EmailService`; it does not change account,
Notification, job, retry or product behavior and does not authorize the first deployment.

## Production contract

The production provider code is `yandex_postbox`. Generic SMTP remains local/test-only and is
still rejected in staging/production. The worker uses Postbox's SES-compatible HTTPS API at the
fixed `https://postbox.cloud.yandex.net` endpoint with SigV4 region `ru-central1`. It uses:

- `SendEmail` with one recipient and application-rendered UTF-8 text/HTML;
- a non-secret `X-OMA-VERSTAS-Intent-ID` header for bounded correlation;
- the existing application job/intent ID as retry and idempotency authority.

The runtime service account has only `postbox.sender`. It therefore does not call
`GetDomainIdentity`, which belongs to the separate Postbox viewer/editor permission set. Identity
creation and verification are explicit one-time operator operations; the worker health diagnostic
reports the local sender-only contract as `configured`, not a fabricated live identity check. The
authoritative activation evidence is a successful API identity verification followed, after
removing provisioning access, by the controlled live send.

Postbox acceptance is not proof of inbox delivery. A timeout after a send may be an ambiguous
outcome; the existing worker policy remains authoritative. The adapter does not use bulk mail,
templates, marketing fields, attachments, CC/BCC or generic SMTP. Provider response bodies and
credentials are never logged.

Official Postbox documentation confirms the SES-compatible API, static access-key authentication,
`postbox.sender` role and fixed endpoint:

- [Amazon-compatible API](https://yandex.cloud/en/docs/postbox/aws-compatible-api/)
- [CreateDomainIdentity](https://yandex.cloud/en/docs/postbox/aws-compatible-api/api-ref/create-domain-identity)
- [SendEmail](https://yandex.cloud/en/docs/postbox/aws-compatible-api/api-ref/send-email)
- [GetDomainIdentity](https://yandex.cloud/en/docs/postbox/aws-compatible-api/api-ref/get-domain-identity)
- [Postbox roles](https://yandex.cloud/en/docs/postbox/security/)

## Identity and fail-closed readiness

The approved visible identity remains `OMA VERSTAS <noreply@omaverstas.com>`. The authenticated
sending domain is the apex `omaverstas.com`; `mail.omaverstas.com` is not invented as a second
identity. Production configuration rejects Brevo, file and SMTP transports, a different endpoint
or region, placeholder credentials and any different sender identity. Staging must use a separate
domain and sender.

Activation readiness, checked by the separate operator identity command, requires all of:

- `VerifiedForSendingStatus=true`;
- DKIM signing enabled;
- DKIM status `SUCCESS`.

No live-send acceptance is attempted until that activation check passes. The sender-only worker
does not repeat the identity read before each message. The API process receives no Postbox
credential; only the worker mounts the static access-key ID and secret-key files.

## Credentials

Create a dedicated service account in the **same Yandex Cloud folder** as the Postbox address and
grant only `postbox.sender`. Create a static access key for the SES-compatible API. Do not create an
SMTP API key. The two values are installed interactively on the VPS by
`scripts/install_yandex_postbox_credentials.py` as:

- `/etc/omaverstas/secrets/yandex_postbox_access_key_id`;
- `/etc/omaverstas/secrets/yandex_postbox_secret_access_key`.

Both files are root-owned mode 0600 and are mounted read-only only into the worker. Values must not
appear in chat, Git, argv, shell history, images or normal logs. Rotation means install a new pair,
restart/revalidate the worker, perform one controlled send, and revoke the old pair only after the
new pair succeeds.

`postbox.sender` cannot manage or inspect identities. Provisioning therefore uses one bounded
privilege window: add `postbox.editor` temporarily to the same dedicated account, create and verify
the identity through the API, then remove `postbox.editor` and prove that only `postbox.sender`
remains before any live send. This avoids a second long-lived management credential and leaves the
runtime key least-privileged. The window must not overlap public application operation.

## DNS activation worksheet

Create the Postbox address for `omaverstas.com` with Easy DKIM through
`python -m scale_model_collection.postbox_identity_ops create-easy-dkim` in the exact backend
image. The command intentionally omits `DkimSigningAttributes`, which requests the documented
RSA-2048 Easy DKIM default. It is idempotent: it inspects an existing identity and never deletes or
replaces one.

The API returns the **actual two selector tokens**. The tool validates that response and prints the
exact Cloudflare worksheet only:

```text
type: CNAME
name: <API token>._domainkey
target: <same API token>.dkim.pstbx.ru
proxy: DNS only
TTL: Auto
```

The `dkim.pstbx.ru` target is the contract used by Yandex Cloud's official Easy DKIM Terraform
example. No selector is guessed. Both CNAMEs must remain because Postbox uses them for DKIM key
rotation. Cloudflare proxying does not apply to these DNS records. After public propagation,
`postbox_identity_ops verify` must return `verified_for_sending=true`, `dkim_status=SUCCESS` and
`ready_for_sending=true`; pending state exits nonzero without modifying anything.

After auditing the live zone, publish exactly one apex SPF record:

```text
v=spf1 include:spf.postbox.yandexcloud.net ~all
```

If another sender later exists, merge it into that single record rather than adding a second SPF
TXT. Start DMARC at `_dmarc.omaverstas.com` with `v=DMARC1; p=none`; do not add a `rua` destination
until a controlled mailbox exists. No MX record is required merely to send through Postbox.
Postbox documents Easy DKIM, SPF and DMARC in its
[DNS record guide](https://yandex.cloud/en/docs/postbox/concepts/dns-records).

## Controlled live acceptance

After DNS verification and credential installation:

1. verify the identity through the exact new backend image while temporary `postbox.editor` is
   still present;
2. remove temporary `postbox.editor` and prove the dedicated account retains only
   `postbox.sender`;
3. put one operator-controlled recipient address in a temporary root-owned 0600 file;
4. run `python -m scale_model_collection.email_ops live-smoke --confirm-live-send` through the
   worker contract with that recipient file;
5. verify four accepted messages: verification/reset in EN/RU;
6. inspect the inbox for sender, rendering, links and DKIM/SPF/DMARC results;
7. remove the temporary recipient file.

The smoke links point only to the canonical localized OMA VERSTAS origin; they contain no real
account/reset token. The command reports only bounded states and counts, never recipient, message
ID, credential or provider response body.

## Security-image consequence

The provider decision changed backend source after RELEASE-CLOSURE-1. Therefore the previous
backend/worker digest remains historical evidence but is no longer deployment authority. The
replacement linux/amd64 image must be built from the committed source, pushed by immutable digest,
scanned as the exact registry artifact with zero Critical/High findings, and recorded in
`RELEASE_SECURITY_GATES.md`. The accepted edge image is unchanged and must not be rebuilt.

Community and Messaging/Exchange remain explicitly false. This amendment does not start
PostgreSQL, backend, worker, edge, monitoring, Closed Alpha, P7.17 or P7.18.
