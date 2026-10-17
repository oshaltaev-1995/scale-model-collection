#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: sudo $0 --email <ACME-account-email>" >&2
  exit 2
}

if [[ "${EUID}" -ne 0 ]]; then
  echo "run as root" >&2
  exit 2
fi

email=""
while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --email)
      [[ "$#" -ge 2 ]] || usage
      email="$2"
      shift 2
      ;;
    *) usage ;;
  esac
done
if [[ ! "${email}" =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ ]]; then
  echo "a valid operational email is required for ACME expiry notices" >&2
  exit 2
fi

repository_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
credential="/etc/omaverstas/secrets/cloudflare_dns.ini"
deploy_hook="/usr/local/sbin/omaverstas-deploy-tls"
renewal_hook="/etc/letsencrypt/renewal-hooks/deploy/omaverstas-deploy-tls"

if [[ ! -f "${credential}" || -L "${credential}" ]]; then
  echo "protected Cloudflare Certbot credential is missing" >&2
  exit 2
fi
if [[ "$(stat -c '%U:%G %a' "${credential}")" != "root:root 600" ]]; then
  echo "Cloudflare Certbot credential must be root:root mode 0600" >&2
  exit 2
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends certbot python3-certbot-dns-cloudflare

install -o root -g root -m 0700 \
  "${repository_root}/infra/production/deploy-tls-certificate.sh" "${deploy_hook}"
install -d -o root -g root -m 0755 "$(dirname -- "${renewal_hook}")"
install -o root -g root -m 0700 "${deploy_hook}" "${renewal_hook}"

certificate="/etc/letsencrypt/live/omaverstas.com/cert.pem"
needs_issue=true
if [[ -f "${certificate}" ]] && \
  openssl x509 -in "${certificate}" -noout -ext subjectAltName | \
    grep -Fq "DNS:mail.omaverstas.com"; then
  needs_issue=false
fi

if [[ "${needs_issue}" == true ]]; then
  certbot certonly \
    --non-interactive \
    --agree-tos \
    --email "${email}" \
    --cert-name omaverstas.com \
    --dns-cloudflare \
    --dns-cloudflare-credentials "${credential}" \
    --dns-cloudflare-propagation-seconds 30 \
    --expand \
    -d omaverstas.com \
    -d www.omaverstas.com \
    -d mail.omaverstas.com
fi

"${deploy_hook}"
systemctl enable --now certbot.timer
certbot renew --dry-run
systemctl is-enabled certbot.timer
systemctl is-active certbot.timer
openssl x509 -in /etc/omaverstas/tls/fullchain.pem -noout -subject -issuer -dates
stat -c '%U:%G %a %n' \
  /etc/omaverstas/tls \
  /etc/omaverstas/tls/fullchain.pem \
  /etc/omaverstas/tls/privkey.pem \
  "${credential}"
