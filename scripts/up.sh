#!/usr/bin/env sh
set -e
cd "$(dirname "$0")/.."
echo "→ Rebuild & start all containers..."
docker compose up -d --build
echo ""
docker compose ps
echo ""
echo "Services:"
echo "  Frontend     http://localhost:3000"
echo "  Odoo API     http://localhost:4300"
echo "  Docs         http://localhost:5173"
echo "  API health   http://localhost:4300/api/v1/health"