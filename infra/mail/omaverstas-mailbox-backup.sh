#!/usr/bin/env bash
set -euo pipefail

umask 077
config=/etc/omaverstas/backup.env
state_root=/var/lib/omaverstas/mailbox-backup/state
staging=/var/lib/omaverstas/mailbox-backup/staging
lock=/run/lock/omaverstas-mailbox-backup.lock
mailbox=support@omaverstas.com

[[ "${EUID}" -eq 0 ]] || { echo "run as root" >&2; exit 2; }
[[ -f "${config}" && ! -L "${config}" ]] || { echo "backup configuration is missing" >&2; exit 2; }

# shellcheck disable=SC1090
set -a
. "${config}"
set +a

required=(
  SMC_BACKUP_REPOSITORY
  SMC_BACKUP_S3_REGION
  SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE
  SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE
  SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE
)
for name in "${required[@]}"; do
  [[ -n "${!name:-}" ]] || { echo "missing backup setting: ${name}" >&2; exit 2; }
done

export RESTIC_REPOSITORY="${SMC_BACKUP_REPOSITORY}"
export RESTIC_PASSWORD_FILE="${SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE}"
export AWS_ACCESS_KEY_ID="$(<"${SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE}")"
export AWS_SECRET_ACCESS_KEY="$(<"${SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE}")"
export AWS_DEFAULT_REGION="${SMC_BACKUP_S3_REGION}"
export RESTIC_CACHE_DIR=/var/lib/omaverstas/mailbox-backup/cache

install -d -o root -g root -m 0700 \
  "${state_root}" "${RESTIC_CACHE_DIR}" "$(dirname "${lock}")"
exec 9>"${lock}"
flock -n 9 || { echo "mailbox backup is already running" >&2; exit 2; }

rm -rf -- "${staging}"
install -d -o omaverstas-mail -g omaverstas-mail -m 0700 "${staging}"
cleanup() {
  rm -rf -- "${staging}"
}
trap cleanup EXIT

doveadm backup -f -u "${mailbox}" "maildir:${staging}/Maildir"
output="$(restic backup --json --host omaverstas-production --tag omaverstas-mailbox-v1 "${staging}")"
snapshot_id="$(python3 -c 'import json,sys
for line in sys.stdin:
 value=json.loads(line)
 if value.get("message_type")=="summary": print(value["snapshot_id"])' <<<"${output}")"
[[ "${snapshot_id}" =~ ^[0-9a-f]{64}$ ]] || { echo "restic did not return a snapshot id" >&2; exit 2; }

verified_at="$(date -u +%FT%TZ)"
temporary="$(mktemp "${state_root}/.latest.XXXXXXXX")"
python3 - "${snapshot_id}" "${verified_at}" >"${temporary}" <<'PY'
import json
import sys

json.dump(
    {
        "host": "omaverstas-production",
        "mailbox": "support@omaverstas.com",
        "snapshot_id": sys.argv[1],
        "status": "verified",
        "tag": "omaverstas-mailbox-v1",
        "verified_at": sys.argv[2],
    },
    sys.stdout,
    sort_keys=True,
    separators=(",", ":"),
)
sys.stdout.write("\n")
PY
chown root:root "${temporary}"
chmod 0600 "${temporary}"
mv -f -- "${temporary}" "${state_root}/latest.json"
echo "mailbox backup verified: ${snapshot_id}"

