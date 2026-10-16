#!/usr/bin/env bash
set -euo pipefail

repository_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
environment_file="${SMC_PRODUCTION_ENV_FILE:-/etc/omaverstas/env/production.env}"
secret_root="${SMC_PRODUCTION_SECRET_ROOT:-/etc/omaverstas/secrets}"

if [[ ! -f "$environment_file" ]]; then
  echo "production environment file is missing: $environment_file" >&2
  exit 2
fi
environment_mode="$(stat -c '%a' "$environment_file")"
if [[ "$environment_mode" != "640" && "$environment_mode" != "600" ]]; then
  echo "production environment file must have mode 0640 or 0600" >&2
  exit 2
fi
if [[ "$(stat -c '%U:%G' "$environment_file")" != "root:omaverstas" ]]; then
  echo "production environment file must be owned by root:omaverstas" >&2
  exit 2
fi
feature_gate_lines="$(grep -c '^SMC_MESSAGING_EXCHANGE_ENABLED=false$' "$environment_file" || true)"
if [[ "$feature_gate_lines" -ne 1 ]]; then
  echo "INFRA-1 requires exactly SMC_MESSAGING_EXCHANGE_ENABLED=false" >&2
  exit 2
fi
community_gate_lines="$(grep -c '^SMC_COMMUNITY_NETWORK_ENABLED=false$' "$environment_file" || true)"
if [[ "$community_gate_lines" -ne 1 ]]; then
  echo "COMMUNITY-1 requires exactly SMC_COMMUNITY_NETWORK_ENABLED=false" >&2
  exit 2
fi
alpha_gate_lines="$(grep -c '^SMC_CLOSED_ALPHA_ENFORCED=true$' "$environment_file" || true)"
if [[ "$alpha_gate_lines" -ne 1 ]]; then
  echo "ALPHA-1 requires exactly SMC_CLOSED_ALPHA_ENFORCED=true" >&2
  exit 2
fi
if [[ ! -d "$secret_root" || "$(stat -c '%a' "$secret_root")" != "700" ]]; then
  echo "production secret root must exist with mode 0700" >&2
  exit 2
fi
if [[ "$(stat -c '%U:%G' "$secret_root")" != "root:root" ]]; then
  echo "production secret root must be owned by root:root" >&2
  exit 2
fi
if find "$secret_root" -type f ! -perm 0600 -print -quit | grep -q .; then
  echo "every production secret file must have mode 0600" >&2
  exit 2
fi
if find "$secret_root" -type f ! -user root -print -quit | grep -q .; then
  echo "every production secret file must be owned by root" >&2
  exit 2
fi
if find "$secret_root" -type f ! -group root -print -quit | grep -q .; then
  echo "every production secret file must be in group root" >&2
  exit 2
fi

exec docker compose \
  --project-name omaverstas-production \
  --env-file "$environment_file" \
  --file "$repository_root/compose.postgres.contract.yaml" \
  --file "$repository_root/compose.secrets.contract.yaml" \
  --file "$repository_root/compose.production.yaml" \
  "$@"
