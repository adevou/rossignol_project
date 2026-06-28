#!/usr/bin/env sh
set -e
cd "$(dirname "$0")/.."

if [ -f docker-compose.override.server.yml ]; then
  export COMPOSE_FILE="docker-compose.yml:docker-compose.override.server.yml"
fi
FRONTEND_PORT="${ROSSIGNOL_FRONTEND_PORT:-3000}"
if [ "$COMPOSE_FILE" != "" ]; then
  FRONTEND_PORT="${ROSSIGNOL_FRONTEND_PORT:-4302}"
fi

echo "→ Redéploiement frontend (cache Next.js isolé)..."
docker compose up -d --build frontend

echo "→ Vérification CSS..."
sleep 8
CSS_URL=$(curl -sf "http://localhost:${FRONTEND_PORT}/reservation" \
  | grep -oE 'href="/_next/static/css/[^"]+"' \
  | head -1 \
  | sed 's/href="//;s/"$//')

if [ -z "$CSS_URL" ]; then
  echo "✗ Lien CSS introuvable dans la page /reservation"
  exit 1
fi

STATUS=$(curl -sI -o /dev/null -w "%{http_code}" "http://localhost:${FRONTEND_PORT}${CSS_URL}")
if [ "$STATUS" != "200" ]; then
  echo "✗ CSS HTTP $STATUS - purge du cache .next..."
  docker compose exec frontend rm -rf /app/.next
  docker compose restart frontend
  sleep 10
  STATUS=$(curl -sI -o /dev/null -w "%{http_code}" "http://localhost:${FRONTEND_PORT}${CSS_URL}")
fi

if [ "$STATUS" = "200" ]; then
  echo "✓ CSS OK (HTTP 200) - $CSS_URL"
else
  echo "✗ CSS toujours en échec (HTTP $STATUS)"
  exit 1
fi