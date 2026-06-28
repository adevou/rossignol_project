#!/usr/bin/env bash
# Wrapper - ajoute votre clé SSH sur le serveur de production.
set -euo pipefail

HUB_SCRIPT="$(cd "$(dirname "$0")/../../wa-hub-sedana" 2>/dev/null && pwd)/scripts/add-ssh-key.sh"
if [[ ! -f "$HUB_SCRIPT" ]]; then
  echo "wa-hub-sedana/scripts/add-ssh-key.sh introuvable" >&2
  exit 1
fi

exec "$HUB_SCRIPT" "${@:-ubuntu@172.81.177.125}"