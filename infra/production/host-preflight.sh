#!/usr/bin/env bash
set -euo pipefail

require_docker=false
if [[ "${1:-}" == "--require-docker" ]]; then
  require_docker=true
  shift
fi
if (($#)); then
  echo "usage: $0 [--require-docker]" >&2
  exit 2
fi

if [[ "$(id -u)" -eq 0 ]]; then
  echo "run as the normal administrative user; this check uses sudo -n" >&2
  exit 2
fi
if ! sudo -n true; then
  echo "passwordless/non-interactive sudo is required for this preflight" >&2
  exit 2
fi

# shellcheck disable=SC1091 -- fixed OS-owned file
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "expected Ubuntu 24.04; found ${PRETTY_NAME:-unknown}" >&2
  exit 2
fi
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "expected x86_64 host" >&2
  exit 2
fi

echo "== identity =="
id
hostnamectl --static
echo "== operating system =="
printf '%s\n' "$PRETTY_NAME"
uname -r
echo "== resources =="
nproc
free -h
df -h /
echo "== swap =="
swapon --show
sysctl vm.swappiness
echo "== time =="
timedatectl show -p NTPSynchronized -p Timezone
echo "== listeners =="
sudo -n ss -ltnp
echo "== firewall =="
sudo -n ufw status verbose
echo "== effective SSH policy =="
sudo -n sshd -T | grep -E \
  '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication) '
echo "== failed systemd units =="
systemctl --failed --no-pager

failed_units="$(systemctl --failed --no-legend --plain --no-pager || true)"
if [[ -n "${failed_units//[[:space:]]/}" ]]; then
  echo "failed systemd units require review" >&2
  exit 2
fi

ssh_policy="$(sudo -n sshd -T)"
grep -qx 'permitrootlogin no' <<<"$ssh_policy"
grep -qx 'passwordauthentication no' <<<"$ssh_policy"
grep -qx 'kbdinteractiveauthentication no' <<<"$ssh_policy"
grep -qx 'pubkeyauthentication yes' <<<"$ssh_policy"
sudo -n ufw status | grep -q '^Status: active$'
[[ "$(sysctl -n vm.swappiness)" == "10" ]]
swapon --noheadings --show=NAME | grep -q .
[[ "$(timedatectl show -p NTPSynchronized --value)" == "yes" ]]
cpu_count="$(nproc)"
memory_kib="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
available_disk_kib="$(df -Pk / | awk 'NR == 2 {print $4}')"
swap_bytes="$(swapon --bytes --noheadings --show=SIZE | awk '{total += $1} END {print total + 0}')"
((cpu_count >= 4))
((memory_kib >= 7 * 1024 * 1024))
((available_disk_kib >= 10 * 1024 * 1024))
((swap_bytes >= 1536 * 1024 * 1024))

if $require_docker; then
  echo "== Docker =="
  sudo -n docker version --format 'engine={{.Server.Version}}'
  sudo -n docker compose version
  sudo -n docker buildx version
  [[ "$(systemctl is-enabled docker)" == "enabled" ]]
  [[ "$(systemctl is-active docker)" == "active" ]]
  [[ "$(systemctl is-enabled containerd)" == "enabled" ]]
  [[ "$(systemctl is-active containerd)" == "active" ]]
  if id -nG | tr ' ' '\n' | grep -qx docker; then
    echo "administrative user must not be a member of the root-equivalent docker group" >&2
    exit 2
  fi
  if sudo -n ss -ltn | awk '{print $4}' | grep -Eq '(^|:)(2375|2376)$'; then
    echo "Docker TCP socket is listening" >&2
    exit 2
  fi
  sudo -n python3 - <<'PY'
import json
from pathlib import Path

configuration = json.loads(Path("/etc/docker/daemon.json").read_text(encoding="utf-8"))
if configuration.get("log-driver") != "json-file":
    raise SystemExit("Docker json-file logging driver is required")
options = configuration.get("log-opts", {})
if options.get("max-size") != "10m" or options.get("max-file") != "5":
    raise SystemExit("Docker log rotation must remain 10m x 5")
if configuration.get("iptables") is False:
    raise SystemExit('Docker "iptables": false is forbidden')
PY
  for path in \
    /opt/omaverstas \
    /opt/omaverstas/repository \
    /opt/omaverstas/releases \
    /etc/omaverstas \
    /etc/omaverstas/env \
    /etc/omaverstas/tls; do
    [[ "$(sudo -n stat -c '%U:%G:%a' "$path")" == "root:omaverstas:750" ]]
  done
  [[ "$(sudo -n stat -c '%U:%G:%a' /etc/omaverstas/secrets)" == "root:root:700" ]]
  [[ "$(sudo -n stat -c '%U:%G:%a' /var/lib/omaverstas/backup)" == "root:root:700" ]]
  [[ "$(sudo -n stat -c '%U:%G:%a' /var/lib/omaverstas/deployments)" == "root:omaverstas:700" ]]
  [[ "$(sudo -n stat -c '%U:%G:%a' /run/lock/omaverstas)" == "root:omaverstas:750" ]]
fi

echo "INFRA-1 host preflight passed"
