#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -f "${ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT}/.env"
  set +a
fi

API_KEY="${WHATSAPP_CLOUD_API_KEY:-}"
API_BASE="${WHATSAPP_CLOUD_API_BASE:-https://waba-v2.360dialog.io}"
PUBLIC_BASE="${1:-${PUBLIC_WA_API_URL:-${PUBLIC_API_URL:-}}}"

if [[ -z "$API_KEY" ]]; then
  echo "WHATSAPP_CLOUD_API_KEY manquant dans .env" >&2
  echo "Générez la clé dans 360dialog → Channel Details → Generate API key" >&2
  exit 1
fi

if [[ -z "$PUBLIC_BASE" ]]; then
  echo "Usage: $0 https://wa-api.sedana.cc" >&2
  echo "  ou définissez PUBLIC_WA_API_URL dans .env" >&2
  exit 1
fi

WEBHOOK_URL="${PUBLIC_BASE%/}/api/v1/whatsapp/cloud/webhook"

echo "Enregistrement webhook 360dialog → $WEBHOOK_URL"
echo "API base: ${API_BASE}"

curl --fail --silent --show-error --request POST \
  --url "${API_BASE%/}/v1/configs/webhook" \
  --header 'Content-Type: application/json' \
  --header "D360-API-KEY: ${API_KEY}" \
  --data "{\"url\": \"${WEBHOOK_URL}\"}" | python3 -m json.tool

echo ""
echo "OK — testez : GLOBAL MENU puis ROSSIGNOL MENU depuis un téléphone externe"