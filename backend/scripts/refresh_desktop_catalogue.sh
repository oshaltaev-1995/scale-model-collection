#!/bin/bash
# Called by a single publishing worker after public catalogue changes.
set -euo pipefail
: "${OMA_CATALOGUE_CHANNEL:?absolute channel directory required}"
: "${OMA_CATALOGUE_SIGNING_KEY:?absolute path to signing key required}"
[[ "$OMA_CATALOGUE_CHANNEL" = /* && "$OMA_CATALOGUE_SIGNING_KEY" = /* ]]
root="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$OMA_CATALOGUE_CHANNEL"
lock="$OMA_CATALOGUE_CHANNEL/.publishing"
mkdir "$lock" || { echo "Catalogue publishing already in progress" >&2; exit 1; }
scratch=''
trap 'if [[ -n "$scratch" ]]; then rm -rf -- "$scratch"; fi; rmdir "$lock"' EXIT
scratch="$(mktemp -d)"
cd "$root/backend"
env -u OMA_CATALOGUE_SIGNING_KEY -u OMA_CATALOGUE_CHANNEL "${OMA_PYTHON:-.venv/bin/python}" scripts/export_desktop_catalogue.py "$scratch/pack"
cd "$root"
OMA_CATALOGUE_DIR="$scratch/pack" node frontend/tools/publish-desktop-catalogue.mjs
