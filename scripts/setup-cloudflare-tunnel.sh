#!/usr/bin/env bash
# Configure et démarre le tunnel Cloudflare nommé (token) pour tout le stack.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

TOKEN="${CLOUDFLARE_TUNNEL_TOKEN:-}"
PUBLIC_API="${PUBLIC_API_URL:-https://api-rossignol.sedana.cc}"
PUBLIC_WA_API="${PUBLIC_WA_API_URL:-https://wa-api.sedana.cc}"

echo "=== SEDANA / Rossignol — Cloudflare Tunnel ==="
echo ""

if [[ -z "$TOKEN" ]]; then
  cat <<'EOF'
CLOUDFLARE_TUNNEL_TOKEN manquant.

1. Cloudflare Dashboard → Zero Trust → Networks → Tunnels
2. Create a tunnel → Cloudflared → nommez-le (ex. rossignol-booking)
3. Copiez le token affiché à l'étape « Install connector »
4. Ajoutez les Public Hostnames (voir config/cloudflared/config.yml.example) :

   Hostname                         Service (URL interne Docker)
   ─────────────────────────────────────────────────────────────
   wa-api.sedana.cc                 http://web:8069
   wa-portal.sedana.cc              http://web:8069
   api-rossignol.sedana.cc          http://web:8069
   rossignol.sedana.cc              http://frontend:3000
   www.rossignol.sedana.cc          http://frontend:3000
   ws-rossignol.sedana.cc           http://creneaux-ws:3001
   docs-rossignol.sedana.cc         http://docs:5173
   docs-wa-portal.sedana.cc         http://wa-portal-docs:5174

5. Créez .env à la racine du projet :

   CLOUDFLARE_TUNNEL_TOKEN=votre_token_ici
   PUBLIC_WA_API_URL=https://wa-api.sedana.cc
   PUBLIC_WA_PORTAL_URL=https://wa-portal.sedana.cc
   PUBLIC_API_URL=https://api-rossignol.sedana.cc
   WHATSAPP_CLOUD_ENABLED=true
   WHATSAPP_CLOUD_API_KEY=votre_cle_360dialog

6. Relancez : ./scripts/setup-cloudflare-tunnel.sh

EOF
  exit 1
fi

echo "→ Démarrage du stack + tunnel nommé..."
docker compose --profile tunnel up -d db redis web frontend creneaux-ws docs wa-portal-docs cloudflared

echo ""
echo "→ Attente santé API Odoo..."
for _ in $(seq 1 30); do
  if curl -sf "http://localhost:4300/api/v1/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo ""
echo "→ Vérification tunnel hub WA..."
WA_HEALTH="${PUBLIC_WA_API%/}/api/v1/whatsapp/health"
if curl -sf --max-time 15 "$WA_HEALTH" >/dev/null; then
  echo "   OK — $WA_HEALTH"
else
  echo "   ATTENTION — $WA_HEALTH injoignable (ajoutez wa-api.sedana.cc au tunnel)"
fi

echo ""
echo "→ Vérification tunnel API Rossignol..."
HEALTH_URL="${PUBLIC_API%/}/api/v1/health"
if curl -sf --max-time 15 "$HEALTH_URL" >/dev/null; then
  echo "   OK — $HEALTH_URL"
else
  echo "   ATTENTION — $HEALTH_URL injoignable"
  docker compose logs cloudflared --tail=20
fi

if [[ "${WHATSAPP_CLOUD_API_KEY:-}" != "" ]]; then
  echo ""
  echo "→ Enregistrement webhook WhatsApp Cloud 360dialog sur wa-api..."
  "${ROOT}/scripts/whatsapp-cloud-register-webhook.sh" "$PUBLIC_WA_API"
fi

echo ""
echo "=== Stack exposé ==="
echo "  WA API    ${PUBLIC_WA_API}"
echo "  WA Portal ${PUBLIC_WA_PORTAL_URL:-https://wa-portal.sedana.cc}"
echo "  API RK    ${PUBLIC_API}"
echo "  Frontend  ${PUBLIC_FRONTEND_URL:-https://rossignol.sedana.cc}"
echo "  WS        ${PUBLIC_WS_URL:-wss://ws-rossignol.sedana.cc}"
echo "  Docs RK   ${PUBLIC_DOCS_URL:-https://docs-rossignol.sedana.cc}"
echo "  Docs WA   ${PUBLIC_WA_PORTAL_DOCS_URL:-https://docs-wa-portal.sedana.cc}"
echo ""
docker compose ps web frontend creneaux-ws docs wa-portal-docs cloudflared