#!/bin/sh
set -e

cd /app

if [ ! -e node_modules/docs-apps ]; then
  echo "Installing dependencies (docs-apps link missing)..."
  npm install
fi

exec "$@"