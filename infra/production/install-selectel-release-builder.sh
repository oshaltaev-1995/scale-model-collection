#!/usr/bin/env bash
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run with sudo; the builder itself remains unprivileged" >&2
  exit 2
fi
if (($#)); then
  echo "usage: sudo $0" >&2
  exit 2
fi

# shellcheck disable=SC1091 -- fixed OS-owned file
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "Selectel release builder supports only the reviewed Ubuntu 24.04 host" >&2
  exit 2
fi
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "Selectel release builder supports only x86_64" >&2
  exit 2
fi

builder=omaverstas-builder
builder_home=/var/lib/omaverstas-builder
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
gate_source="$(cd -- "$script_dir/../.." && pwd)/scripts/selectel_release_gate.py"

export DEBIAN_FRONTEND=noninteractive
apt-get update
docker_version="$(dpkg-query -W -f='${Version}' docker-ce 2>/dev/null || true)"
if [[ -z "$docker_version" ]]; then
  echo "the reviewed Docker CE host must exist before builder installation" >&2
  exit 2
fi
apt-get install -y --no-install-recommends \
  git jq make uidmap slirp4netns fuse-overlayfs dbus-user-session \
  "docker-ce-rootless-extras=$docker_version"

if ! id "$builder" >/dev/null 2>&1; then
  useradd --create-home --home-dir "$builder_home" --shell /bin/bash "$builder"
  passwd --lock "$builder" >/dev/null
fi
builder_uid="$(id -u "$builder")"
builder_gid="$(id -g "$builder")"

if id -nG "$builder" | tr ' ' '\n' | grep -Eq '^(sudo|docker|omaverstas)$'; then
  echo "builder must not have sudo, root Docker or production group access" >&2
  exit 2
fi
if [[ "$(stat -c '%U:%G' "$builder_home")" != "$builder:$builder" ]]; then
  echo "existing builder home ownership requires manual review" >&2
  exit 2
fi
chmod 0700 "$builder_home"

if ! grep -q "^${builder}:" /etc/subuid; then
  usermod --add-subuids 231072-296607 "$builder"
fi
if ! grep -q "^${builder}:" /etc/subgid; then
  usermod --add-subgids 231072-296607 "$builder"
fi

install -d -o "$builder" -g "$builder" -m 0700 \
  "$builder_home/.ssh" \
  "$builder_home/evidence" \
  "$builder_home/worktrees"
install -d -o root -g root -m 0755 /usr/local/libexec
install -o root -g root -m 0755 \
  "$gate_source" /usr/local/libexec/omaverstas-selectel-release-gate.py

# GitHub's published ED25519 host key. Updating it requires an explicit review of
# https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints
cat >"$builder_home/.ssh/known_hosts" <<'EOF'
github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl
EOF
chown "$builder:$builder" "$builder_home/.ssh/known_hosts"
chmod 0600 "$builder_home/.ssh/known_hosts"

if [[ ! -e "$builder_home/.ssh/id_ed25519_github" ]]; then
  runuser -u "$builder" -- ssh-keygen \
    -q -t ed25519 -N '' \
    -C 'omaverstas-selectel-release-builder' \
    -f "$builder_home/.ssh/id_ed25519_github"
fi
cat >"$builder_home/.ssh/config" <<EOF
Host github.com
  HostName github.com
  User git
  IdentityFile $builder_home/.ssh/id_ed25519_github
  IdentitiesOnly yes
  StrictHostKeyChecking yes
EOF
chown "$builder:$builder" "$builder_home/.ssh/config"
chmod 0600 "$builder_home/.ssh/config"

install -d -m 0755 "/etc/systemd/system/user-${builder_uid}.slice.d"
cat >"/etc/systemd/system/user-${builder_uid}.slice.d/50-omaverstas-builder.conf" <<'EOF'
[Slice]
CPUQuota=200%
MemoryHigh=4G
MemoryMax=5G
TasksMax=4096
IOWeight=25
EOF
systemctl daemon-reload

loginctl enable-linger "$builder"
systemctl start "user@${builder_uid}.service"
runtime_dir="/run/user/$builder_uid"
install -d -o "$builder" -g "$builder" -m 0700 "$runtime_dir"
builder_env=(
  "HOME=$builder_home"
  "USER=$builder"
  "XDG_RUNTIME_DIR=$runtime_dir"
  "DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime_dir/bus"
  "PATH=/usr/local/bin:/usr/bin:/bin"
)
if [[ ! -S "$runtime_dir/docker.sock" ]]; then
  runuser -u "$builder" -- env "${builder_env[@]}" \
    dockerd-rootless-setuptool.sh install
fi
runuser -u "$builder" -- env "${builder_env[@]}" \
  systemctl --user enable --now docker.service
runuser -u "$builder" -- env "${builder_env[@]}" \
  docker info >/dev/null

cat >/usr/local/sbin/omaverstas-release-gate <<EOF
#!/usr/bin/env bash
set -euo pipefail
if [[ "\$(id -u)" -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 2
fi
exec runuser -u $builder -- env -u DOCKER_CONTEXT \
  HOME=$builder_home \
  USER=$builder \
  XDG_RUNTIME_DIR=$runtime_dir \
  DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime_dir/bus \
  DOCKER_HOST=unix://$runtime_dir/docker.sock \
  PATH=/usr/local/bin:/usr/bin:/bin \
  python3 /usr/local/libexec/omaverstas-selectel-release-gate.py "\$@"
EOF
chmod 0755 /usr/local/sbin/omaverstas-release-gate

test ! -r /etc/omaverstas/secrets/monitoring_heartbeat_url || {
  if runuser -u "$builder" -- test -r /etc/omaverstas/secrets/monitoring_heartbeat_url; then
    echo "builder can unexpectedly read production secrets" >&2
    exit 2
  fi
}
if runuser -u "$builder" -- test -r /var/run/docker.sock; then
  echo "builder can unexpectedly read the production Docker socket" >&2
  exit 2
fi

printf '%s\n' \
  "Selectel rootless release builder installed." \
  "Add this public key to GitHub as a read-only repository deploy key:" \
  "$builder_home/.ssh/id_ed25519_github.pub" \
  "Then clone the repository and install the dedicated GHCR write credential."
