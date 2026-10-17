# OMA VERSTAS production domain mailbox

This runbook describes the bounded single-mailbox service on the existing
Selectel production VPS. It does not change the application database or the
outbound transactional-email worker.

## Contract

- `support@omaverstas.com` is the canonical mailbox and authenticated login.
- `privacy@omaverstas.com` is delivered into the same mailbox and is an allowed
  reply identity.
- Postfix accepts inbound SMTP only for those two addresses.
- Dovecot exposes IMAPS on TCP/993; plaintext IMAP is disabled.
- Authenticated client submission uses STARTTLS on TCP/587.
- Every outbound reply is relayed over implicit TLS to the dedicated Mailganer
  SMTP access on `api.samotpravil.ru:1127`.
- The application worker's Mailganer credential is not reused.
- Rspamd, Redis and fail2ban provide spam scoring, attachment-risk scoring and
  authentication-abuse protection. Messages are capped at 20 MiB and the
  mailbox at 5 GiB. Executable attachment extensions receive a reject-level
  Rspamd score. Mail logs rotate daily and retain 14 compressed rotations.
- Mail is stored under `/var/lib/omaverstas-mail`, isolated from application
  data and secrets.

Mailganer has no additional recurring subscription for this access under the
current account tariff. Sending remains usage-based under the existing account
balance and therefore is not represented as zero marginal cost.

## DNS activation

Cloudflare remains authoritative and DNS-only for the mail host:

```text
A   mail                 161.104.32.136       DNS only
MX  @      priority 10   mail.omaverstas.com
```

The existing single SPF record, `out._domainkey` DKIM record and `_dmarc`
record must remain unchanged. The mailbox installer never edits DNS. Publish
the MX only after local configuration checks, TLS, firewall, external relay,
backup/restore and unknown-recipient/open-relay checks pass.

## Client settings

```text
Username:          support@omaverstas.com
Incoming server:  mail.omaverstas.com, IMAPS, TCP/993, TLS
Outgoing server:  mail.omaverstas.com, submission, TCP/587, STARTTLS
From addresses:    support@omaverstas.com or privacy@omaverstas.com
```

The randomly generated client password is stored only at
`/etc/omaverstas/secrets/mailbox_client_password` as root-owned mode `0600`.
It must be transferred directly into an approved password manager or mail
client and never committed, logged or pasted into project chat.

## Backup and restore

`omaverstas-mailbox-backup.timer` runs after the daily application backup.
Dovecot creates a consistent one-way `dsync` staging copy and Restic writes it
to the existing encrypted independent Cloud.ru repository with tag
`omaverstas-mailbox-v1`. Status is stored at
`/var/lib/omaverstas/mailbox-backup/state/latest.json`.

Restores must target a fresh root-only temporary directory first. Verify the
snapshot and Maildir content before using `doveadm backup` to reconcile it into
the live mailbox. Never restore over application, database or media paths.

After end-to-end activation, the root-only marker
`/etc/omaverstas/monitoring/mailbox-enabled` makes the existing host heartbeat
require Postfix, Dovecot, Rspamd, Redis, fail2ban, the mailbox backup timer, a
fresh mailbox snapshot and the `mail.omaverstas.com` certificate SAN.

## Rollback

1. Remove the Cloudflare MX record; keep the mail A record until queues drain.
2. Close UFW ports 25, 587 and 993.
3. Stop and disable Postfix, Dovecot, Rspamd, Redis, fail2ban and the mailbox
   backup timer.
4. Preserve `/var/lib/omaverstas-mail` and the latest Restic snapshot.
5. Restore the pre-install `/etc` configuration archive if configuration
   rollback is required.

Application containers, PostgreSQL, production media and the existing backup
timer are outside this rollback boundary.
