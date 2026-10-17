#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "run as root" >&2
  exit 2
fi

certificate_name="omaverstas.com"
source_root="/etc/letsencrypt/live/${certificate_name}"
target_root="/etc/omaverstas/tls"
operator_group="omaverstas"

for path in fullchain.pem privkey.pem cert.pem chain.pem; do
  if [[ ! -s "${source_root}/${path}" ]]; then
    echo "Certbot certificate material is missing: ${source_root}/${path}" >&2
    exit 2
  fi
done

openssl x509 -in "${source_root}/cert.pem" -noout -checkend 86400 >/dev/null
subject_names="$(openssl x509 -in "${source_root}/cert.pem" -noout -ext subjectAltName)"
grep -Fq "DNS:omaverstas.com" <<<"${subject_names}"
grep -Fq "DNS:www.omaverstas.com" <<<"${subject_names}"
grep -Fq "DNS:mail.omaverstas.com" <<<"${subject_names}"
openssl verify -CAfile "${source_root}/chain.pem" "${source_root}/cert.pem" >/dev/null

install -d -o root -g "${operator_group}" -m 0750 "${target_root}"
temporary="$(mktemp -d "${target_root}/.tls-install.XXXXXXXX")"
cleanup() {
  rm -rf -- "${temporary}"
}
trap cleanup EXIT

install -o root -g "${operator_group}" -m 0640 \
  "${source_root}/fullchain.pem" "${temporary}/fullchain.pem"
install -o root -g root -m 0600 \
  "${source_root}/privkey.pem" "${temporary}/privkey.pem"
mv -f -- "${temporary}/fullchain.pem" "${target_root}/fullchain.pem"
mv -f -- "${temporary}/privkey.pem" "${target_root}/privkey.pem"

mapfile -t edge_containers < <(
  docker ps \
    --filter label=com.docker.compose.project=omaverstas-production \
    --filter label=com.docker.compose.service=edge \
    --filter status=running \
    --format '{{.ID}}'
)
if [[ "${#edge_containers[@]}" -gt 1 ]]; then
  echo "multiple production edge containers are running; refusing ambiguous reload" >&2
  exit 2
fi
if [[ "${#edge_containers[@]}" -eq 1 ]]; then
  docker exec "${edge_containers[0]}" nginx -s reload
fi

for service in postfix.service dovecot.service; do
  if systemctl is-active --quiet "${service}"; then
    systemctl reload "${service}"
  fi
done

echo "installed verified omaverstas.com TLS certificate material"
