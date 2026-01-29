#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="functory-gw"

if docker ps -a --format '{{.Names}}' | grep -Eq "^${CONTAINER_NAME}\$"; then
  echo "🛑 Arrêt du conteneur $CONTAINER_NAME..."
  docker rm -f "$CONTAINER_NAME"
  echo "✅ Conteneur $CONTAINER_NAME supprimé."
else
  echo "ℹ️ Aucun conteneur nommé $CONTAINER_NAME n'est en cours."
fi
