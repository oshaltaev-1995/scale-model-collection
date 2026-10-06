#!/usr/bin/env bash
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run with sudo; direct root SSH is neither required nor permitted" >&2
  exit 2
fi
if (($# != 2)) || [[ "$1" != "--operator" ]]; then
  echo "usage: sudo $0 --operator <existing-admin-user>" >&2
  exit 2
fi
operator="$2"
if ! id "$operator" >/dev/null 2>&1; then
  echo "operator account does not exist" >&2
  exit 2
fi

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
daemon_template="$script_dir/docker-daemon.json"
tmpfiles_template="$script_dir/omaverstas-tmpfiles.conf"

# shellcheck disable=SC1091 -- fixed OS-owned file
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "INFRA-1 supports only the reviewed Ubuntu 24.04 host" >&2
  exit 2
fi
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "INFRA-1 supports only the reviewed x86_64 host" >&2
  exit 2
fi

if [[ -s /etc/docker/daemon.json ]] && ! cmp -s "$daemon_template" /etc/docker/daemon.json; then
  echo "existing /etc/docker/daemon.json requires manual review; refusing overwrite" >&2
  exit 2
fi
if command -v docker >/dev/null 2>&1 && docker ps -aq | grep -q .; then
  echo "existing Docker containers require manual review; refusing bootstrap" >&2
  exit 2
fi

conflicting_packages=(
  docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc
)
for package_name in "${conflicting_packages[@]}"; do
  if dpkg-query -W -f='${db:Status-Abbrev}' "$package_name" 2>/dev/null | grep -q '^ii '; then
    echo "conflicting package installed: $package_name; review before proceeding" >&2
    exit 2
  fi
done

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl
install -d -m 0755 /etc/apt/keyrings
curl --fail --silent --show-error --location \
  https://download.docker.com/linux/ubuntu/gpg \
  --output /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

architecture="$(dpkg --print-architecture)"
codename="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
repository_file="$(mktemp)"
trap 'unlink "$repository_file" 2>/dev/null || true' EXIT
printf '%s\n' \
  'Types: deb' \
  'URIs: https://download.docker.com/linux/ubuntu' \
  "Suites: $codename" \
  'Components: stable' \
  "Architectures: $architecture" \
  'Signed-By: /etc/apt/keyrings/docker.asc' >"$repository_file"
install -m 0644 "$repository_file" /etc/apt/sources.list.d/docker.sources
unlink "$repository_file"
trap - EXIT

apt-get update
docker_version="$(apt-cache policy docker-ce | awk '/Candidate:/ && !found {print $2; found=1}')"
if [[ -z "$docker_version" || "$docker_version" == "(none)" ]]; then
  echo "Docker stable candidate is unavailable" >&2
  exit 2
fi
apt-get install -y --no-install-recommends \
  "docker-ce=$docker_version" \
  "docker-ce-cli=$docker_version" \
  containerd.io docker-buildx-plugin docker-compose-plugin

install -d -m 0755 /etc/docker
install -m 0644 "$daemon_template" /etc/docker/daemon.json
systemctl enable docker.service containerd.service
systemctl restart docker.service
systemctl is-active --quiet docker.service
systemctl is-active --quiet containerd.service

if ! getent group omaverstas >/dev/null; then
  groupadd --system omaverstas
fi
usermod -a -G omaverstas "$operator"

install -d -o root -g omaverstas -m 0750 \
  /opt/omaverstas \
  /opt/omaverstas/repository \
  /opt/omaverstas/releases \
  /etc/omaverstas \
  /etc/omaverstas/env \
  /etc/omaverstas/tls
install -d -o root -g root -m 0700 \
  /etc/omaverstas/secrets \
  /var/lib/omaverstas/backup
install -d -o root -g omaverstas -m 0700 /var/lib/omaverstas/deployments
install -m 0644 "$tmpfiles_template" /etc/tmpfiles.d/omaverstas.conf
systemd-tmpfiles --create /etc/tmpfiles.d/omaverstas.conf

evidence_file=/var/lib/omaverstas/deployments/infra1-docker-packages.txt
{
  printf 'recorded_at_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  dpkg-query -W -f='${binary:Package}=${Version}\n' \
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  apt-cache policy \
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  docker version --format 'docker_engine={{.Server.Version}}'
  docker compose version
  docker buildx version
} >"$evidence_file"
chown root:omaverstas "$evidence_file"
chmod 0600 "$evidence_file"

if getent group docker | cut -d: -f4 | tr ',' '\n' | grep -qx "$operator"; then
  echo "operator unexpectedly belongs to docker group" >&2
  exit 2
fi

echo "INFRA-1 host foundation installed; log out/in before relying on omaverstas group membership"
