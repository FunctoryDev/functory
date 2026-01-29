#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="functory-gateway"
CONTAINER_NAME="functory-gw"

# Charger .env pour récupérer SK_GATEWAY_PORT (sinon 8787)
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi
PORT="${SK_GATEWAY_PORT:-8787}"

docker build --no-cache -t "$IMAGE_NAME" .

docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

docker run -d --name "$CONTAINER_NAME" \
  --env-file .env \
  -p "${PORT}:${PORT}" \   # <<<<<< map hôte:conteneur sur le même port
  --restart unless-stopped \
  "$IMAGE_NAME"

echo "✅ $CONTAINER_NAME sur http://localhost:${PORT}"
