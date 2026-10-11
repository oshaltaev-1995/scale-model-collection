# RELEASE-CLOSURE-2 External Activation

Status: **IN PROGRESS — DNS AND TLS VERIFIED; POSTBOX/OBSERVABILITY ACTIVATION PENDING**.

This package prepares the external production dependencies immediately before the first OMA
VERSTAS deployment. It does not start PostgreSQL, backend, worker or edge; run Alembic against a
production database; enable Community or Messaging/Exchange; or perform P7.17/P7.18.

## 1. Live DNS evidence

On 2026-10-11 the `.com` registry delegated `omaverstas.com` only to:

- `jen.ns.cloudflare.com`;
- `lloyd.ns.cloudflare.com`.

Both authoritative servers and the Cloudflare, Google and Quad9 public recursive resolvers returned
the same web-origin state:

| Type | Name | Value | TTL | State |
| --- | --- | --- | --- | --- |
| A | `omaverstas.com` | `161.104.32.136` | 300 | direct origin / DNS-only |
| CNAME | `www.omaverstas.com` | `omaverstas.com.` | 300 | direct origin / DNS-only |

There is no apex or `www` AAAA record. No MX, TXT or CAA record is currently published, and no
record exists below `mail.omaverstas.com` or `_dmarc.omaverstas.com`. The parent publishes no DS and
the Cloudflare zone publishes no DNSKEY, so DNSSEC is coherently disabled rather than broken. The
old Domainhotelli nameservers are absent from registry and recursive answers. Domainhotelli remains
the registrar only.

Cloudflare proxying must remain OFF for apex and `www` through first-deployment direct-origin TLS,
Nginx, client-IP, rate-limit, header and smoke acceptance. A later explicit review may consider the
proxy; RELEASE-CLOSURE-2 does not enable it.

## 2. TLS activation design

The accepted edge image already consumes runtime-mounted
`/etc/omaverstas/tls/{fullchain.pem,privkey.pem}` and must not be rebuilt. TLS activation uses
Certbot DNS-01 through Ubuntu's `certbot` and `python3-certbot-dns-cloudflare` packages. It does not
need edge or another listener, and renewal does not interrupt port 80/443 after deployment.

The credential is a dedicated Cloudflare API token with only `Zone:DNS:Edit` for the single
`omaverstas.com` zone. Do not use the Global API Key, an all-zones token or account-wide edit
access. The token is entered twice through a hidden interactive prompt and stored only as
`/etc/omaverstas/secrets/cloudflare_dns.ini`, root:root mode 0600. It is not placed in Git, argv,
shell history, an image or normal logs.

`infra/production/activate-tls.sh`:

1. validates the protected credential;
2. installs the Ubuntu Certbot packages;
3. installs a root-only deployment hook;
4. requests one certificate for apex plus `www` through DNS-01;
5. copies only the certificate and key to the canonical edge TLS directory;
6. enables the existing Certbot systemd timer;
7. proves renewal against the ACME staging service;
8. prints certificate metadata and file permissions, never private-key contents.

The deployment hook validates the chain, at least one day of remaining validity and both required
SANs before per-file atomic replacement. If the production edge is running during a future renewal,
it reloads exactly the single Compose-labelled production edge container. It never starts edge.

## 3. TLS operator boundary

Create the Cloudflare token in **My Profile → API Tokens → Create Token → Custom token**:

- permission: `Zone` / `DNS` / `Edit`;
- zone resources: `Include` / `Specific zone` / `omaverstas.com`;
- no other permission or zone;
- use the default validity unless the operator has an approved rotation window.

Then stage the exact reviewed Git commit on the VPS. From a normal interactive SSH terminal run:

```text
cd <exact-release-closure-2-checkout>
sudo python3 scripts/install_cloudflare_dns_credentials.py
sudo ./infra/production/activate-tls.sh --email <controlled-operational-email>
```

Enter the token only at the hidden prompt. The operational email is used for ACME account and
expiry notices and is not an application sender. After the command succeeds, retain the complete
non-secret output for closure evidence. Do not start Compose or edge.

The operator completed this procedure on 2026-10-11. Let's Encrypt issued one certificate for
`omaverstas.com` and `www.omaverstas.com`, valid until 2027-01-09. The deployment files have the
canonical root ownership/modes, `certbot.timer` is enabled and active, and the staging renewal
drill passed. No edge or application service was started.

## 4. Transactional email amendment

On 2026-10-11 the owner explicitly replaced the never-activated Brevo target with Yandex Cloud
Postbox and authorized the necessary backend/worker rebuild plus repeat exact-image security gate.
Brevo credentials and DNS records must not be created. The bounded SES-compatible implementation,
worker-only static-key contract, DNS worksheet, live-smoke contract and image consequence are in
[`RELEASE_CLOSURE_2_YANDEX_POSTBOX.md`](RELEASE_CLOSURE_2_YANDEX_POSTBOX.md).

## 5. Remaining package work

After TLS passes, RELEASE-CLOSURE-2 still owns real Postbox domain/key/email evidence, external uptime
and alert transport, lightweight host checks, production-backup timer preparation, read-only GHCR
pull proof, final host configuration validation and the RELEASE-CLOSURE-3 first-deploy runbook.
Until those gates pass, P7.8 and P7.12 remain open and the live P7.13 schedule remains pending.
