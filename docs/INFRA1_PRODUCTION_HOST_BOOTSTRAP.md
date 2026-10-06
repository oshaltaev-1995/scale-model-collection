# INFRA-1 — Production Host Bootstrap

**Evidence date:** 2026-10-06 (Europe/Helsinki)
**Status:** repository foundation complete; VPS execution blocked by unavailable SSH resolution

## 1. Boundary and current result

INFRA-1 prepares the Ubuntu host foundation only. It does not deploy OMA VERSTAS, publish an edge,
configure a domain/TLS/provider/backup/erasure journal, run a production migration, enable
Messaging/Exchange, or start Closed Alpha. `SMC_MESSAGING_EXCHANGE_ENABLED=false` remains an
enforced production Compose input.

The execution environment could not resolve the configured `omaverstas-prod` SSH host. No IP was
guessed or copied into the repository, and no VPS command or mutation is claimed. The scripts and
Compose contract below were instead validated locally and are ready for a later operator run after
SSH resolution is restored.

The canonical layout remains the accepted P7.18 `/opt`/`/etc`/`/var` layout. `/srv/omaverstas` was
not introduced as a competing convention.

## 2. Host assumptions and safe preflight

The reviewed target is Ubuntu 24.04 LTS x86_64, 4 vCPU, 8 GiB RAM, 80 GiB NVMe and 2 GiB swap with
`vm.swappiness=10`. SSH must remain key-only, root/password/keyboard-interactive login disabled,
UFW active, time synchronized, and no unexpected public listener present.

Transfer or obtain the exact committed release without placing secrets in it. From that checkout,
run as the normal `oleg` account:

```bash
./infra/production/host-preflight.sh
```

The script is read-only, authenticates sudo once for protected inspection, prints OS/resource/
listener/firewall/SSH/systemd evidence, and fails if the accepted SSH, UFW, swap, NTP, OS or
architecture contract differs. Its later protected reads are non-interactive and reuse that sudo
credential. Review `ss -ltnp` output manually before any installation. Do not modify SSH or UFW
merely to make bootstrap pass.

## 3. Docker installation

Run only after preflight review:

```bash
sudo ./infra/production/bootstrap-host.sh --operator oleg
```

The bootstrap follows Docker's official Ubuntu stable APT repository procedure. It installs the
resolved stable `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, and
`docker-compose-plugin`; enables Docker/containerd at boot; and records exact installed versions
under `/var/lib/omaverstas/deployments/infra1-docker-packages.txt` without credentials.

Safety behavior is deliberate:

- no convenience installer, Docker TCP socket, insecure registry, privileged container or
  `"iptables": false` setting;
- `oleg` is not added to the root-equivalent `docker` group; routine Docker commands use `sudo`;
- conflicting distribution packages, pre-existing containers, or a non-matching
  `/etc/docker/daemon.json` stop the script for review instead of being removed/overwritten;
- default `json-file` logs rotate at 10 MiB × 5, matching per-service Compose limits.

After installation, log out/in once for the non-privileged `omaverstas` file-access group, then:

```bash
./infra/production/host-preflight.sh --require-docker
```

This additionally verifies Engine/Compose/Buildx, enabled/active Docker and containerd, daemon log
rotation, absence of Docker TCP listeners, and absence of `docker` group membership.

Official references: [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/),
[Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/), and
[json-file rotation](https://docs.docker.com/engine/logging/drivers/json-file/).

## 4. Canonical filesystem contract

Bootstrap creates only empty host foundations:

```text
/opt/omaverstas/repository/                root:omaverstas 0750
/opt/omaverstas/releases/                  root:omaverstas 0750
/etc/omaverstas/env/                       root:omaverstas 0750
/etc/omaverstas/tls/                       root:omaverstas 0750
/etc/omaverstas/secrets/                   root:root       0700
/var/lib/omaverstas/deployments/            root:omaverstas 0700
/var/lib/omaverstas/backup/                 root:root       0700
/run/lock/omaverstas/                       root:omaverstas 0750
```

Later packages install exact releases under `/opt/omaverstas/releases/<40-char-sha>`. Non-secret
configuration belongs at `/etc/omaverstas/env/production.env` (`root:omaverstas 0640`), TLS only at
`/etc/omaverstas/tls`, and P7.9 secrets only as root-owned 0600 files under the 0700 secret root.
INFRA-1 creates no real environment file, secret, certificate or provider credential.
`/etc/tmpfiles.d/omaverstas.conf` recreates the lock directory with the same ownership/mode after
every reboot.

## 5. Compose topology and exposure

The production graph remains the merge of:

```text
compose.postgres.contract.yaml
compose.secrets.contract.yaml
compose.production.yaml
```

| Service | Networks | Host ports | Activation |
| --- | --- | --- | --- |
| PostgreSQL | internal `database` | none | normal runtime |
| FastAPI backend | internal `database`, `application` | none | normal runtime |
| worker | internal `database`, `application` | none | normal runtime |
| migration | internal `database` | none | `maintenance` profile only |
| edge | internal `application` + `edge-ingress` | eventual 80/443 only | explicit `public` profile |
| db-client/dbtools | internal `database` | none | isolated `verify` profile only |

Backend/worker/migration now reject local production builds through the merged overlay and require
the same digest-pinned backend image; edge also requires a digest-pinned image. Only edge contains a
published-port contract, and its explicit `public` profile prevents an unqualified `compose up`
from starting it. INFRA-1 does not start that profile. No service mounts the Docker socket, uses host
networking, or runs privileged.

Validate without starting containers or reading secret contents:

```bash
python3 scripts/infra1_compose_preflight.py --synthetic
sudo python3 scripts/infra1_compose_preflight.py \
  --env-file /etc/omaverstas/env/production.env
```

The first form uses ephemeral local placeholders; the second is for a later configured host.

## 6. Configuration and normal operator path

[`.env.production.example`](../.env.production.example) is the single non-runnable contract. It
distinguishes host-side secret paths from container `/run/secrets` paths, requires immutable image
digests, and keeps the capability false. Never copy a runnable environment into Git.

The canonical Compose wrapper is:

```bash
sudo ./infra/production/compose.sh config --quiet
sudo ./infra/production/compose.sh ps
sudo ./infra/production/compose.sh logs --tail 100 backend
```

It enforces environment/secret path permissions and the stable `omaverstas-production` project.
For this package it also refuses any environment file that does not contain exactly one explicit
`SMC_MESSAGING_EXCHANGE_ENABLED=false`; a later approved activation package must deliberately
review that brake.
Later deployment uses the already approved single migrator path:

```bash
sudo ./infra/production/compose.sh --profile maintenance run --rm migration
```

Do not run that command until the deployment package has provided provider configuration, a fresh
verified backup and an approved release. Ordinary stop/restart uses `stop`/`up --no-build`; never
use `down -v` as a deployment or rollback operation.

## 7. Health, reboot, and evidence still required on the VPS

INFRA-1 intentionally starts no application container. Once SSH works, the operator must capture:

1. pre-bootstrap host preflight;
2. exact package versions and Docker repository origin;
3. post-bootstrap `--require-docker` preflight;
4. `systemctl is-enabled/is-active docker containerd`;
5. filesystem ownership/modes;
6. `ss -ltnp`, UFW and effective SSH policy showing no new public application listener;
7. a controlled reboot, reconnect as `oleg`, and the same checks again.

An internal application smoke is deferred because production configuration still legitimately lacks
domain/TLS, Yandex, Brevo, independent backup and fixed security-approved images. Existing isolated
automation evidence is not relabelled as a VPS deployment test.

## 8. Remaining gates

- restore SSH alias resolution and execute/review host bootstrap;
- later security-gate rebuild/rescan eliminating the unfixed backend/worker Debian High findings;
- immutable registry publication and release installation;
- domain/DNS/TLS and explicit public-profile start;
- Yandex storage, Brevo, off-host backup, monitoring and erasure journal;
- feature-OFF deployment, migration/health smoke, P7.17 and deployed rollback rehearsal;
- P7.19/P7.20 and explicit Closed-Alpha/feature enable approval.

Until the host execution and reboot evidence exist, INFRA-1 remains **BLOCKED**, not production
ready.
