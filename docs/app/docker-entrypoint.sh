#!/bin/sh
set -e

cd /app

# Ensure docs-apps symlink exists (volume mount may hide build artifacts)
if [ ! -e node_modules/docs-apps ]; then
  echo "Installing dependencies (docs-apps link missing)..."
  npm install
fi

exec "$@"