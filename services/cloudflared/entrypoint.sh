#!/bin/sh
set -e

if [ -n "$TUNNEL_TOKEN" ]; then
  echo "Cloudflare tunnel nommé (token)…"
  exec cloudflared tunnel --no-autoupdate run --token "$TUNNEL_TOKEN"
fi

if [ -f /etc/cloudflared/config.yml ]; then
  echo "Cloudflare tunnel local (config.yml)…"
  exec cloudflared tunnel --no-autoupdate --config /etc/cloudflared/config.yml run
fi

echo "Cloudflare quick tunnel → Odoo uniquement (URL change à chaque redémarrage)"
exec cloudflared tunnel --no-autoupdate --url http://web:8069