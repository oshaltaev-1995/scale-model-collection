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
# Accept one canonical declaration per switch in the protected file. Compose
# would otherwise prefer a same-named variable inherited from the shell.
gate_declaration() {
  grep -E "^[[:space:]]*(export[[:space:]]+)?$1([[:space:]=]|$)" "$environment_file" || [[ $? -eq 1 ]]
}
if [[ "$(gate_declaration SMC_MESSAGING_EXCHANGE_ENABLED)" != "SMC_MESSAGING_EXCHANGE_ENABLED=false" ]]; then
  echo "INFRA-1 requires exactly SMC_MESSAGING_EXCHANGE_ENABLED=false" >&2
  exit 2
fi
if [[ "$(gate_declaration SMC_COMMUNITY_NETWORK_ENABLED)" != "SMC_COMMUNITY_NETWORK_ENABLED=false" ]]; then
  echo "COMMUNITY-1 requires exactly SMC_COMMUNITY_NETWORK_ENABLED=false" >&2
  exit 2
fi
if [[ "$(gate_declaration SMC_CLOSED_ALPHA_ENFORCED)" != "SMC_CLOSED_ALPHA_ENFORCED=true" ]]; then
  echo "ALPHA-1 requires exactly SMC_CLOSED_ALPHA_ENFORCED=true" >&2
  exit 2
fi
# Older files omit the admission switch. Only an explicit false opens signup.
case "$(gate_declaration SMC_REGISTRATION_INVITE_ONLY)" in
  ""|SMC_REGISTRATION_INVITE_ONLY=true) export SMC_REGISTRATION_INVITE_ONLY=true ;;
  SMC_REGISTRATION_INVITE_ONLY=false) export SMC_REGISTRATION_INVITE_ONLY=false ;;
  *)
    echo "Expected at most one SMC_REGISTRATION_INVITE_ONLY=true or false" >&2
    exit 2
    ;;
esac
export SMC_CLOSED_ALPHA_ENFORCED=true
export SMC_MESSAGING_EXCHANGE_ENABLED=false
export SMC_COMMUNITY_NETWORK_ENABLED=false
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
