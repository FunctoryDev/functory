#!/usr/bin/env bash
# repair_and_restart_postgres.sh
set -eo pipefail

# ---- 1) Localiser brew ----
if   command -v brew &>/dev/null; then BREW_BIN=$(command -v brew)
elif [ -x "/opt/homebrew/bin/brew" ];    then BREW_BIN="/opt/homebrew/bin/brew"
elif [ -x "/usr/local/bin/brew" ];       then BREW_BIN="/usr/local/bin/brew"
else
  echo "🚨 Homebrew non trouvé ! Vérifiez install/PATH." >&2
  exit 1
fi

# ---- 2) Détecter la formule PostgreSQL ----
SERVICE=$("${BREW_BIN}" services list | awk '/postgresql(@[0-9]+)?[[:space:]]/ { print $1; exit }')
[ -n "$SERVICE" ] || { echo "🚨 Aucun postgresql@X détecté." >&2; exit 1; }
echo "ℹ️  Service = $SERVICE"

# ---- 3) Chemins ----
PREFIX=$("${BREW_BIN}" --prefix)
LEGACY_DATA="$PREFIX/var/postgres"
VERSIONED_DATA="$PREFIX/var/$SERVICE"
LOCK1="$LEGACY_DATA/postmaster.pid"
LOCK2="$VERSIONED_DATA/postmaster.pid"
PLIST="$HOME/Library/LaunchAgents/homebrew.mxcl.$SERVICE.plist"
LOG="$PREFIX/var/log/$SERVICE.log"

echo "   legacy   = $LEGACY_DATA"
echo "   versioned= $VERSIONED_DATA"
echo "   plist    = $PLIST"
echo "   log      = $LOG"

# ---- 4) Stop & unload ----
echo "🛑  Arrêt $SERVICE…"
"${BREW_BIN}" services stop "$SERVICE" || true
echo "❎  Unload LaunchAgent…"
launchctl unload "$PLIST" 2>/dev/null || true
sleep 2

# ---- 5) Kill tous les process postgres ----
echo "🔪  Kill tous les processus postgres…"
pgrep -f 'postgres' | xargs -r sudo kill -9 || true

# ---- 6) Supprimer tous les postmaster.pid ----
for F in "$LOCK1" "$LOCK2"; do
  if [ -f "$F" ]; then
    echo "🗑️  Suppression de $F"
    rm -f "$F"
  fi
done

# ---- 7) (Re)créer le symlink legacy → versioned ----
if [ -d "$VERSIONED_DATA" ]; then
  if [ -e "$LEGACY_DATA" ] && [ ! -L "$LEGACY_DATA" ]; then
    echo "⚠️  $LEGACY_DATA existe, suppression…"
    rm -rf "$LEGACY_DATA"
  fi
  if [ ! -L "$LEGACY_DATA" ]; then
    echo "🔗  ln -s $VERSIONED_DATA → $LEGACY_DATA"
    ln -s "$VERSIONED_DATA" "$LEGACY_DATA"
  fi
fi

# ---- 8) Vérif droits ----
echo "🔧  chown -R $(whoami):$(id -gn) $VERSIONED_DATA"
sudo chown -R "$(whoami):$(id -gn)" "$VERSIONED_DATA"

# ---- 9) Restart ----
echo "🔄  Restart $SERVICE…"
"${BREW_BIN}" services start "$SERVICE"
echo "✅  LaunchAgent load…"
launchctl load "$PLIST" 2>/dev/null || true

# ---- 10) Statut & logs ----
echo
echo "📋  brew services list | grep $SERVICE"
"${BREW_BIN}" services list | grep "$SERVICE" || true
echo
echo "📝  Dernières 20 lignes du log :"
if [ -f "$LOG" ]; then
  tail -n 20 "$LOG"
else
  echo "    (fichier de log introuvable : $LOG)"
fi

echo
echo "🎉 Fin du script."
