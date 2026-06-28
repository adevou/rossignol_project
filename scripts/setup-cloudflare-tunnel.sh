#!/usr/bin/env bash
# Un seul tunnel Cloudflare (token) - hostnames vers Rossignol + hub wa-hub-sedana.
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
HUB_PORT="${HUB_ODOO_HOST_PORT:-4310}"

echo "=== SEDANA - Cloudflare Tunnel (Rossignol + Hub) ==="
echo ""

if [[ -z "$TOKEN" ]]; then
  cat <<'EOF'
CLOUDFLARE_TUNNEL_TOKEN manquant.

Un seul tunnel / un seul token expose toutes les applis via des hostnames
différents (Public Hostname dans Cloudflare Zero Trust).

1. Zero Trust → Networks → Tunnels → votre tunnel (ex. rossignol-booking)
2. Public Hostnames - service URL interne côté connecteur cloudflared :

   Hostname                         Service
   ─────────────────────────────────────────────────────────────
   wa-api.sedana.cc                 http://host.docker.internal:4310
   wa-portal.sedana.cc              http://host.docker.internal:4310
   api-rossignol.sedana.cc          http://web:8069
   rossignol.sedana.cc              http://frontend:3000
   www.rossignol.sedana.cc          http://frontend:3000
   ws-rossignol.sedana.cc           http://creneaux-ws:3001
   docs-rossignol.sedana.cc         http://docs:5173
   docs-wa-portal.sedana.cc         http://wa-portal-docs:5174
   wa-manage.sedana.cc              http://host.docker.internal:18069
   chat.sedana.cc                   http://host.docker.internal:3020

3. Hub local : cd ../wa-hub-sedana && docker compose up -d  (port 4310)
4. PWA CHAT  : cd ../wa-hub-sedana && ./scripts/deploy-chat-pwa.sh

4. .env rossignol-booking :

   CLOUDFLARE_TUNNEL_TOKEN=...
   PUBLIC_WA_API_URL=https://wa-api.sedana.cc
   (360dialog : configurer WHATSAPP_CLOUD_API_KEY dans wa-hub-sedana/.env)

5. Relancez : ./scripts/setup-cloudflare-tunnel.sh

Ne lancez PAS un second cloudflared avec le même token dans wa-hub-sedana.
EOF
  exit 1
fi

echo "→ Démarrage stack Rossignol + tunnel (un seul connecteur)…"
docker compose --profile tunnel up -d db redis web frontend creneaux-ws docs wa-portal-docs cloudflared

echo ""
echo "→ Hub wa-hub-sedana (port hôte ${HUB_PORT})…"
if curl -sf "http://localhost:${HUB_PORT}/api/v1/whatsapp/health" >/dev/null 2>&1; then
  echo "   OK - hub local :4310"
else
  echo "   ATTENTION - hub injoignable sur :${HUB_PORT}"
  echo "   Lancez : cd ../wa-hub-sedana && ./scripts/deploy.sh"
fi

echo ""
echo "→ Santé API Rossignol locale…"
for _ in $(seq 1 30); do
  if curl -sf "http://localhost:4300/api/v1/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo ""
WA_HEALTH="${PUBLIC_WA_API%/}/api/v1/whatsapp/health"
if curl -sf --max-time 20 "$WA_HEALTH" >/dev/null; then
  echo "   OK - $WA_HEALTH"
else
  echo "   ATTENTION - $WA_HEALTH (vérifiez hostnames wa-api → host.docker.internal:${HUB_PORT})"
fi

HEALTH_URL="${PUBLIC_API%/}/api/v1/health"
if curl -sf --max-time 15 "$HEALTH_URL" >/dev/null; then
  echo "   OK - $HEALTH_URL"
else
  echo "   ATTENTION - $HEALTH_URL injoignable"
  docker compose logs cloudflared --tail=20
fi

HUB_ROOT="${ROOT}/../wa-hub-sedana"
HUB_CLOUD_KEY=""
if [[ -f "${HUB_ROOT}/.env" ]]; then
  HUB_CLOUD_KEY="$(grep -E '^WHATSAPP_CLOUD_API_KEY=' "${HUB_ROOT}/.env" 2>/dev/null | cut -d= -f2- | tr -d '"' || true)"
fi
if [[ -f "${HUB_ROOT}/scripts/whatsapp-cloud-register-webhook.sh" ]] \
   && [[ -n "$HUB_CLOUD_KEY" ]] && [[ "$HUB_CLOUD_KEY" != CHANGE_ME* ]]; then
  echo ""
  echo "→ Webhook 360dialog → wa-api (via wa-hub-sedana)…"
  "${HUB_ROOT}/scripts/whatsapp-cloud-register-webhook.sh" "$PUBLIC_WA_API"
fi

echo ""
echo "=== Stack exposé (même tunnel) ==="
echo "  Hub WA    ${PUBLIC_WA_API}  → hub :${HUB_PORT}"
echo "  WA Portal ${PUBLIC_WA_PORTAL_URL:-https://wa-portal.sedana.cc}"
echo "  API RK    ${PUBLIC_API}"
echo "  Frontend  ${PUBLIC_FRONTEND_URL:-https://rossignol.sedana.cc}"
echo ""
docker compose ps web cloudflared