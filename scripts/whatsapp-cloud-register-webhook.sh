#!/usr/bin/env bash
# Délègue au hub - la clé 360dialog n'est plus sur Rossignol.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HUB_ROOT="${ROOT}/../wa-hub-sedana"
HUB_SCRIPT="${HUB_ROOT}/scripts/whatsapp-cloud-register-webhook.sh"

if [[ ! -x "$HUB_SCRIPT" ]]; then
  echo "Script hub introuvable : $HUB_SCRIPT" >&2
  echo "Enregistrez le webhook depuis wa-hub-sedana avec WHATSAPP_CLOUD_API_KEY dans son .env" >&2
  exit 1
fi

PUBLIC_BASE="${1:-}"
if [[ -z "$PUBLIC_BASE" ]] && [[ -f "${ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT}/.env"
  set +a
  PUBLIC_BASE="${PUBLIC_WA_API_URL:-https://wa-api.sedana.cc}"
fi

exec "$HUB_SCRIPT" "${PUBLIC_BASE:-https://wa-api.sedana.cc}"