#!/usr/bin/env bash
set -euo pipefail

log(){ echo -e "\033[1;34m[switch]\033[0m $*"; }
fail(){ echo -e "\033[1;31m[ERR]\033[0m $*" >&2; exit 1; }

# ---- Paramètres (ENV) -------------------------------------------------------
APP_NAME="${APP_NAME:-fastapi-app}"             # doit matcher ce que tu mets dans run.sh
DOMAIN="${DOMAIN:?DOMAIN requis (ex: api.mondomaine.com)}"
TRAEFIK_STACK_DIR="${TRAEFIK_STACK_DIR:-$HOME/traefik-stack}"
DYN_DIR="${DYN_DIR:-${TRAEFIK_STACK_DIR}/dynamic}"  # dossier host monté dans /etc/traefik/dynamic
TTL_SECS="${TTL_SECS:-7200}"                    # 2h par défaut

# ---- Marqueurs (fichiers) ---------------------------------------------------
COLOR_FILE="${COLOR_FILE:-/home/ubuntu/.functory_active_color}"
CAND_COLOR_FILE="${CAND_COLOR_FILE:-${COLOR_FILE}.candidate}"
CAND_NAME_FILE="${CAND_NAME_FILE:-${COLOR_FILE}.candidate_name}"
CURRENT_NAME_FILE="${CURRENT_NAME_FILE:-/home/ubuntu/.functory_current_name}"

# ---- Lire le candidat (écrit par run.sh) -----------------------------------
NEW_COLOR="$(cat "$CAND_COLOR_FILE" 2>/dev/null || true)"
NEW_SERVICE_NAME="$(cat "$CAND_NAME_FILE" 2>/dev/null || true)"  # ex: fastapi-app-green-20251025...
[[ -n "$NEW_COLOR" && -n "$NEW_SERVICE_NAME" ]] || fail "Fichiers candidats manquants: $CAND_COLOR_FILE / $CAND_NAME_FILE"

# Vérifie que le conteneur cible existe
if ! docker ps -a --format '{{.Names}}' | grep -qx "$NEW_SERVICE_NAME"; then
  fail "Conteneur cible introuvable: $NEW_SERVICE_NAME"
fi

# Ancien actif (si connu)
OLD_COLOR="$(cat "$COLOR_FILE" 2>/dev/null || true)"
OLD_SERVICE_NAME="$(cat "$CURRENT_NAME_FILE" 2>/dev/null || true)"

CFG="${DYN_DIR}/${APP_NAME}.yml"
mkdir -p "$DYN_DIR"

# ---- Écriture config Traefik (weighted 100% → new, 0% → old) ---------------
if [[ -n "${OLD_SERVICE_NAME}" && "$OLD_SERVICE_NAME" != "$NEW_SERVICE_NAME" ]]; then
  cat > "$CFG" <<YAML
http:
  routers:
    ${APP_NAME}:
      rule: "Host(\`${DOMAIN}\`)"
      entryPoints: ["websecure"]
      tls:
        certResolver: le
      service: "${APP_NAME}-weighted"
  services:
    ${APP_NAME}-weighted:
      weighted:
        services:
          - name: "${NEW_SERVICE_NAME}@docker"
            weight: 100
          - name: "${OLD_SERVICE_NAME}@docker"
            weight: 0
        sticky:
          cookie: {}
YAML
else
  # Premier déploiement ou re-switch identique → un seul service à 100%
  cat > "$CFG" <<YAML
http:
  routers:
    ${APP_NAME}:
      rule: "Host(\`${DOMAIN}\`)"
      entryPoints: ["websecure"]
      tls:
        certResolver: le
      service: "${APP_NAME}-weighted"
  services:
    ${APP_NAME}-weighted:
      weighted:
        services:
          - name: "${NEW_SERVICE_NAME}@docker"
            weight: 100
        sticky:
          cookie: {}
YAML
fi

# Traefik watchera ce fichier et rechargera tout seul
touch "$CFG"

# ---- Mettre à jour les pointeurs "actifs" ----------------------------------
echo "$NEW_COLOR" > "$COLOR_FILE"
echo "$NEW_SERVICE_NAME" > "$CURRENT_NAME_FILE"
rm -f "$CAND_COLOR_FILE" "$CAND_NAME_FILE" 2>/dev/null || true

# ---- Suppression différée de l'ancien conteneur (si différent/existant) ----
if [[ -n "${OLD_SERVICE_NAME}" && "$OLD_SERVICE_NAME" != "$NEW_SERVICE_NAME" ]]; then
  if docker ps -a --format '{{.Names}}' | grep -qx "$OLD_SERVICE_NAME"; then
    nohup bash -c "sleep ${TTL_SECS}; docker rm -f '${OLD_SERVICE_NAME}' >/dev/null 2>&1 || true" >/dev/null 2>&1 & disown
    log "Planifié: suppression de ${OLD_SERVICE_NAME} dans ${TTL_SECS}s"
  fi
fi

log "Bascule effectuée → ${NEW_SERVICE_NAME} (100%). Fichier: ${CFG}"
