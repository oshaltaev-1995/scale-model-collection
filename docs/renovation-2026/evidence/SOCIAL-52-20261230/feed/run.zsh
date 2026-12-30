#!/bin/zsh
set -eu
umask 077
kit="${0:A:h}"
export R="${R:-$(git -C "$kit" rev-parse --show-toplevel)}"
export H="${H:-$R/work/saratov-local-2612/full28}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ "${1:-}" == "local" ]]; then
  (cd "$R" && test -f "$H/polish/env.sh")
  source "$H/polish/env.sh"
fi
cd "$R/backend"
export PYTHONDONTWRITEBYTECODE=1
exec .venv/bin/python "$kit/seed.py" "$@"
