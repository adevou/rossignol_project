#!/usr/bin/env bash
# Synchronise les clés API hub actives → client local Rossignol.
# Sources (par priorité) :
#   1. API admin hub GET /api/v1/whatsapp/tenants/<code>/backend-keys
#   2. ROSSIGNOL_BACKEND_API_KEY dans .env (legacy, une seule clé)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

DB="${ODOO_DB_NAME:-db-dev}"
TENANT_CODE="${WA_HUB_TENANT_CODE:-ROSSIGNOL}"
HUB_API_URL="${WA_HUB_API_URL:-https://wa-api.sedana.cc}"
HUB_ADMIN_KEY="${WA_HUB_ADMIN_API_KEY:-${ROSSIGNOL_BACKEND_API_KEY:-}}"

sync_from_env() {
  local key="${ROSSIGNOL_BACKEND_API_KEY:-}"
  if [[ -z "$key" ]]; then
    echo "ROSSIGNOL_BACKEND_API_KEY manquant dans .env" >&2
    echo "Générez une clé sur wa-hub-sedana (onglet Clés API) ou configurez WA_HUB_ADMIN_API_KEY." >&2
    exit 1
  fi
  docker compose exec -T -e ROSSIGNOL_BACKEND_API_KEY="$key" web odoo shell -d "$DB" --no-http <<'PY'
import os
env['sedana.whatsapp.client'].sync_hub_api_keys(os.environ['ROSSIGNOL_BACKEND_API_KEY'])
env.cr.commit()
print('Clé unique synchronisée (legacy .env)')
PY
}

if [[ -z "${HUB_ADMIN_KEY:-}" ]]; then
  sync_from_env
  exit 0
fi

KEYS_JSON="$(curl -sf \
  -H "X-API-Key: ${HUB_ADMIN_KEY}" \
  "${HUB_API_URL%/}/api/v1/whatsapp/tenants/${TENANT_CODE}/backend-keys" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(json.dumps(d.get('data',{}).get('keys',[])))" 2>/dev/null || echo '[]')"

if [[ "$KEYS_JSON" == "[]" || -z "$KEYS_JSON" ]]; then
  echo "Aucune clé récupérée depuis le hub (${HUB_API_URL}) - repli sur .env" >&2
  sync_from_env
  exit 0
fi

docker compose exec -T -e KEYS_JSON="$KEYS_JSON" web odoo shell -d "$DB" --no-http <<'PY'
import json, os
keys = json.loads(os.environ['KEYS_JSON'])
env['sedana.whatsapp.client'].sync_hub_api_keys(keys)
env.cr.commit()
print(f'{len(keys)} clé(s) hub synchronisée(s) sur Rossignol')
PY