#!/usr/bin/env bash
set -e

# Dossier racine du projet (Functory/)
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRONTEND_DIR="$ROOT_DIR/frontend"
PY="$ROOT_DIR/.venv/bin/python"

echo "🧱 Build SSR..."
cd "$FRONTEND_DIR"
# adapte si ton script s’appelle 'build' et pas 'build:ssr'
npm run build:ssr

echo "🗺️  Génération du sitemap..."
cd "$ROOT_DIR"
"$PY" -m scripts.generate_sitemaps

echo "🚀 Lancement SSR..."
cd "$FRONTEND_DIR"
npm run serve:ssr
