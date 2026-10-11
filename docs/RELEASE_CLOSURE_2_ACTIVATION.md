# RELEASE-CLOSURE-2 External Activation

Status: **CLOSED / PASS — READY FOR THE EXPLICITLY AUTHORIZED FIRST PRODUCTION DEPLOYMENT**.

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

There is no apex or `www` AAAA record. The parent publishes no DS and the Cloudflare zone publishes
no DNSKEY, so DNSSEC is coherently disabled rather than broken. The old Domainhotelli nameservers
are absent from registry and recursive answers. Domainhotelli remains the registrar only.

Mailganer activation subsequently added the provider-issued apex verification TXT, one apex SPF
record containing `include:spf.mailganer.com`, the provider-issued DKIM TXT at `out._domainkey`,
and `_dmarc` with `p=quarantine`. Authoritative Cloudflare nameservers and the Cloudflare and Google
public recursive resolvers returned the same records. No Mailganer MX record or Cloudflare Email
Routing was added. The verification token and DKIM public key are DNS data, not repository config;
their exact values remain provider-managed.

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

On 2026-10-11 the owner stopped both never-activated Brevo and Yandex Cloud Postbox paths and
selected Mailganer. Production uses Mailganer's direct transactional HTTPS API; generic SMTP
remains local/test-only. No Brevo or new Postbox credentials/DNS/resources are to be created. The
worker-only key, DNS, live-smoke and replacement exact-image requirements are in
[`RELEASE_CLOSURE_2_MAILGANER.md`](RELEASE_CLOSURE_2_MAILGANER.md).

## 5. Transactional email result

Mailganer reports `omaverstas.com` authenticated. The dedicated provider-issued 18-character key is
installed at `/etc/omaverstas/secrets/mailganer_api_key`, root:root mode 0600. The reviewed immutable
backend/worker authority is
`ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d`;
its exact registry artifact passed the release gate with zero Critical and zero High findings.

The bounded live smoke was accepted for ten messages covering EN/RU verification, password reset,
item comment, reply and mention. The operator confirmed inbox delivery. Received Gmail headers
proved the canonical `OMA VERSTAS <noreply@omaverstas.com>` identity, SPF pass, DKIM pass with
`d=omaverstas.com` and selector `out`, DMARC pass, and TLS transport. Canonical links use
`https://omaverstas.com`; the rendered messages contained neither an open-tracking pixel nor a
rewritten click-tracking URL. Root-only evidence is retained at
`/var/lib/omaverstas/email-activation/mailganer-live-smoke-20261011.json` without the recipient.
P7.8 is therefore closed for the amended Mailganer provider.

## 6. Observability and backup activation design

UptimeRobot supplies the paused external HTTP health checks. Better Stack supplies the host
heartbeat because UptimeRobot's current free plan does not include cron/heartbeat monitoring;
Better Stack's free allowance covers this single heartbeat and email alerts. The operator accounts
exist. `scripts/install_release_closure_monitoring.py` accepts the provider-neutral heartbeat URL through two hidden
prompts, stores it only as root:root mode 0600, installs the existing P7.12 resource checker plus a
bounded host orchestrator, and enables a five-minute systemd timer. Healthy runs check sustained
disk/RAM/load evidence, meaningful swap pressure, Docker/containerd enabled and active state,
failed systemd units and at least 14 days of TLS validity before sending the heartbeat. The URL is
never printed or written into evidence.

Small incidental swap use below 256 MiB remains visible in evidence but does not manufacture a host
outage; larger swap use or another P7.12 warning withholds the heartbeat. Local root-only evidence
explicitly marks application checks and backup freshness as waiting for RELEASE-CLOSURE-3. The
external `/health/live` and `/health/ready` checks must remain paused until the first deployment.

The same installer places the reviewed daily backup service/timer but keeps the timer disabled. The
unit forces `full_bucket` scope. The backup tool retains 7 daily, 4 weekly and 6 monthly snapshots
and writes freshness state into the protected host backup directory. RELEASE-CLOSURE-3 enables it
only after the production database and application are healthy, then proves the first live backup.

The real five-minute host timer is enabled and active. Its first production check reported healthy
Docker/containerd, no failed units, valid TLS, bounded incidental swap use, and delivered the
Better Stack heartbeat. A controlled `/fail` signal produced a real incident and operator email;
the next healthy host run resolved it and produced the recovery email. Secret and evidence files
are root:root modes 0600 beneath a root:root 0700 evidence directory. The UptimeRobot liveness and
readiness checks remain paused because the public edge is intentionally not running.

Final Compose reconciliation found and repaired one hard deployment contradiction: the trusted
proxy launcher existed in the accepted backend image but the production overlay had not selected
it or pinned the edge peer. Production now starts the API through the fail-closed launcher, assigns
the edge `172.29.77.2` on the private `172.29.77.0/28` application network, and requires the exact
same peer in `SMC_TRUSTED_PROXY_IP`. This configuration-only fix does not rebuild or change either
accepted image digest.

`scripts/install_release_closure_production_config.py` generates only missing platform-owned DB,
CSRF and encrypted-job secrets, validates all provider-owned secret files without reading them into
output, installs the final root:omaverstas mode-0640 environment, requires both feature flags OFF,
and runs core plus backup Compose configuration preflight. It never starts a service. The exact
first-deployment sequence is prepared in
[`RELEASE_CLOSURE_3_FIRST_DEPLOY.md`](RELEASE_CLOSURE_3_FIRST_DEPLOY.md).

## 7. Package closure

The final operator-run VPS checkpoint passed on 2026-10-11 against deployment-candidate commit
`ce4bd9e84b2ebf4180cb918653d0a07430e64460`:

- the private Cloud.ru bucket passed authenticated list/write/read/delete, anonymous denial,
  checksum and temporary-object cleanup;
- `restic cat config` proved the existing encrypted Cloud.ru repository reachable without printing
  its credentials or repository data;
- the Yandex application credential passed private-bucket, KMS-backed round-trip, checksum,
  signed-POST/GET and temporary-object cleanup checks;
- `/etc/omaverstas/env/production.env` was installed root:omaverstas mode 0640 with the accepted
  image digests, canonical origin, exact private edge peer, `SMC_DB_HOST=postgres` and both feature
  flags exactly `false`;
- platform-owned secrets are root:root mode 0600 and provider credentials remain file references;
- the core and backup Compose configurations plus production preflight passed without starting a
  service;
- Docker has no containers, only SSH and loopback DNS listen, and UFW remains active;
- the host-monitor timer is enabled/active and healthy with heartbeat delivery; application and
  backup checks truthfully remain waiting for RELEASE-CLOSURE-3;
- the production backup timer is installed but disabled/inactive until the first production
  database, verified live backup and restore exist.

GHCR read-only pull and exact linux/amd64 digest/platform proof, the Better Stack heartbeat and
outage/recovery emails already passed. P7.12 is activated at the host/alert layer while public
application endpoints remain waiting for RELEASE-CLOSURE-3. P7.13's independent off-host recovery
evidence remains valid; only its live production schedule is deployment-gated. No PostgreSQL,
backend, worker, migration or public edge was started, and RELEASE-CLOSURE-3 was not begun.
