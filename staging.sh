#!/bin/bash
set -e

# Paramètres VPS
USER="ubuntu"
HOST="51.77.137.50"
DEST="/home/ubuntu/content"

# Nom du dossier courant
DIRNAME=$(basename "$PWD")
ARCHIVE="$DIRNAME.tar.gz"

# Python du venv (backend)
PY="./.venv/bin/python"

# Script de sync Caddy
CADDY_SYNC_SCRIPT="./caddy/sync-caddyfile.sh"

echo "🌍 Chargement de l'environnement .env.prod ..."
if [ -f ".env.prod" ]; then
  set -a
  source .env.prod
  set +a
else
  echo "⚠️  .env.prod introuvable, on continue avec les variables d'environnement actuelles."
fi

echo "📊 Analyse de l’espace disque dans $DIRNAME ..."

# Top 3 des dossiers les plus lourds (niveau 1)
TOP_DIRS=$(du -sh --exclude=".git" --exclude="$ARCHIVE" --exclude="sdks_generator" -- * .[!.]* 2>/dev/null | sort -hr | head -n 6 | head -n 3)

echo "📦 Top 3 des répertoires les plus lourds :"
echo "$TOP_DIRS"

# Pour chaque dossier du top 3, afficher son top 3 interne
echo
echo "🔍 Détails du contenu des top 3 :"
echo "$TOP_DIRS" | awk '{print $2}' | while read -r d; do
  if [ -d "$d" ]; then
    echo "➡️  $d"
    du -sh --exclude=".git" --exclude="$ARCHIVE" --exclude="sdks_generator" "$d"/* "$d"/.[!.]* 2>/dev/null | sort -hr | head -n 6 | head -n 3
    echo
  fi
done

echo "📦 Build client + SSR (vite-plugin-ssr)"
npm --prefix frontend run build:ssr

echo "🗺  Génération des sitemaps (avec .env.prod) ..."
$PY -m scripts.generate_sitemaps

echo "📦 Compression du dossier $DIRNAME ..."
tar \
  --exclude="$ARCHIVE" \
  --exclude='.git' \
  --exclude='sdks_generator' \
  -czf "$ARCHIVE" .

ARCHIVE_SIZE=$(du -h "$ARCHIVE" | cut -f1)
echo "🚀 Transfert vers $USER@$HOST:$DEST ... (taille: $ARCHIVE_SIZE)"
scp "$ARCHIVE" "$USER@$HOST:$DEST/"

echo "🗂️ Décompression sur le VPS ..."
ssh "$USER@$HOST" "cd $DEST && tar -xzf $ARCHIVE && rm $ARCHIVE"

echo "🧹 Nettoyage archive locale ..."
rm "$ARCHIVE"

echo "✅ Déploiement terminé : $DIRNAME est dispo dans $DEST/$DIRNAME"


echo "🔧 Vérification et synchronisation du Caddyfile staging..."
if [ -x "$CADDY_SYNC_SCRIPT" ]; then
  "$CADDY_SYNC_SCRIPT" staging || echo "⚠️  Sync Caddy a rencontré une erreur (non bloquant)"
else
  echo "⚠️  Script de sync Caddy introuvable: $CADDY_SYNC_SCRIPT"
fi

echo "🚀 Lancement du run distant..."
ssh "$USER@$HOST" "cd $DEST && bash ./run.sh"


echo "🎉 ✅ Run terminé avec succès !"