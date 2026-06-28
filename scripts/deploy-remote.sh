#!/usr/bin/env bash
# Wrapper - déploiement hub + Rossignol sur serveur distant.
set -euo pipefail

HUB_SCRIPTS="$(cd "$(dirname "$0")/../.." 2>/dev/null && pwd)/wa-hub-sedana/scripts/deploy-remote.sh"
if [[ ! -f "$HUB_SCRIPTS" ]]; then
  HUB_SCRIPTS="$(cd "$(dirname "$0")/../../wa-hub-sedana" 2>/dev/null && pwd)/scripts/deploy-remote.sh"
fi

if [[ ! -f "$HUB_SCRIPTS" ]]; then
  echo "wa-hub-sedana/scripts/deploy-remote.sh introuvable" >&2
  exit 1
fi

exec "$HUB_SCRIPTS" "${@:-ubuntu@172.81.177.125}"