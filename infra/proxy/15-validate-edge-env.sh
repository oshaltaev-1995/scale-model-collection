#!/bin/sh
set -eu

: "${SMC_EDGE_CANONICAL_HOST:?Set the explicit canonical edge hostname}"
: "${SMC_EDGE_ALIAS_HOST:?Set the explicit redirect-only edge hostname}"

if [ "$SMC_EDGE_CANONICAL_HOST" = "$SMC_EDGE_ALIAS_HOST" ]; then
    echo 'Canonical and redirect-only edge hostnames must differ' >&2
    exit 1
fi

for edge_host in "$SMC_EDGE_CANONICAL_HOST" "$SMC_EDGE_ALIAS_HOST"; do
    case "$edge_host" in
        *[!a-z0-9.-]*|.*|*..*|*.|localhost|*.localhost|*.invalid|*.test)
            echo 'Edge hostnames must be explicit non-local DNS names' >&2
            exit 1
            ;;
        *.*) ;;
        *)
            echo 'Edge hostnames must be fully qualified' >&2
            exit 1
            ;;
    esac
done

if [ ! -r /etc/nginx/tls/fullchain.pem ] || [ ! -r /etc/nginx/tls/privkey.pem ]; then
    echo 'Edge TLS certificate and private key must be runtime-mounted' >&2
    exit 1
fi
