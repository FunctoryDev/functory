#!/usr/bin/env bash
set -euo pipefail

# ========= Affichage =========
info(){ echo -e "\033[1;34m[INFO]\033[0m $*"; }
warn(){ echo -e "\033[1;33m[WARN]\033[0m $*"; }
ok(){   echo -e "\033[1;32m[DONE]\033[0m $*"; }
err(){  echo -e "\033[1;31m[ERROR]\033[0m $*"; }

# ========= Paramètres =========
CONTAINER_NAME="${CONTAINER_NAME:-fastapi-app}"
HOST_PORT="${HOST_PORT:-8090}"

KILL_BY_NAME="${KILL_BY_NAME:-1}"      # 1 = supprimer par nom
KILL_BY_PORT="${KILL_BY_PORT:-1}"      # 1 = supprimer les conteneurs qui publient HOST_PORT
REMOVE_VOLUMES="${REMOVE_VOLUMES:-0}"  # 1 = docker rm -v
REMOVE_IMAGE="${REMOVE_IMAGE:-0}"      # 1 = docker rmi IMAGE_NAME après suppression des conteneurs
IMAGE_NAME="${IMAGE_NAME:-${CONTAINER_NAME}:latest}"
STOP_TIMEOUT="${STOP_TIMEOUT:-10}"     # docker stop -t
DRY_RUN="${DRY_RUN:-0}"                # 1 = ne fait qu'afficher

# ========= Docker up ? =========
require_docker() {
  if docker info >/dev/null 2>&1; then return 0; fi

  # Colima
  if command -v colima >/dev/null 2>&1; then
    info "Docker injoignable. Tentative de démarrage Colima…"
    colima start >/dev/null 2>&1 || true
    docker context use colima >/dev/null 2>&1 || true
    docker info >/dev/null 2>&1 && { ok "Colima opérationnel."; return 0; }
  fi

  # macOS: Docker Desktop
  if [[ "${OSTYPE:-}" == darwin* ]]; then
    if ! pgrep -f "Docker Desktop" >/dev/null 2>&1; then
      info "Ouverture de Docker Desktop…"
      open -ga Docker || true
      for i in {1..30}; do
        docker info >/dev/null 2>&1 && { ok "Docker Desktop opérationnel."; return 0; }
        sleep 1
      done
    fi
  fi

  err "Docker daemon injoignable. Lance Docker (Desktop/Colima) et réessaie."
  exit 1
}
require_docker

# ========= Collecte des conteneurs à retirer =========
declare -a TO_REMOVE=()

# Par nom exact
if [[ "$KILL_BY_NAME" == "1" ]]; then
  CID_BY_NAME="$(docker ps -a --filter "name=^/${CONTAINER_NAME}$" --format '{{.ID}}' || true)"
  if [[ -n "${CID_BY_NAME}" ]]; then
    info "Conteneur trouvé par nom: ${CONTAINER_NAME} -> ${CID_BY_NAME}"
    TO_REMOVE+=("$CID_BY_NAME")
  fi
fi

# Par port publié (ex: 0.0.0.0:8090->8080/tcp)
if [[ "$KILL_BY_PORT" == "1" ]]; then
  while IFS= read -r cid; do
    [[ -z "$cid" ]] && continue
    # Évite les doublons
    if ! printf '%s\n' "${TO_REMOVE[@]}" | grep -q "^${cid}$"; then
      info "Conteneur utilisant le port ${HOST_PORT} détecté: ${cid}"
      TO_REMOVE+=("$cid")
    fi
  done < <(docker ps -a --format '{{.ID}} {{.Ports}}' \
            | awk -v p=":${HOST_PORT}->" '$0 ~ p {print $1}')
fi

if [[ "${#TO_REMOVE[@]}" -eq 0 ]]; then
  ok "Aucun conteneur à supprimer (nom='${CONTAINER_NAME}', port='${HOST_PORT}')."
  exit 0
fi

# ========= Arrêt + suppression =========
RM_FLAGS=()
[[ "$REMOVE_VOLUMES" == "1" ]] && RM_FLAGS+=("-v")

for CID in "${TO_REMOVE[@]}"; do
  # Affiche le nom pour info
  NAME="$(docker inspect --format '{{.Name}}' "$CID" 2>/dev/null | sed 's#^/##' || true)"
  PUBLISHED="$(docker ps -a --filter "id=${CID}" --format '{{.Ports}}' || true)"
  info "Cible: ${CID} (${NAME:-no-name}) Ports: ${PUBLISHED:-n/a}"

  if [[ "$DRY_RUN" == "1" ]]; then
    echo "  (dry-run) docker stop -t ${STOP_TIMEOUT} ${CID}"
    echo "  (dry-run) docker rm -f ${RM_FLAGS[*]:-} ${CID}"
    continue
  fi

  # Stop (si en cours d'exécution)
  if docker ps --filter "id=${CID}" --format '{{.ID}}' | grep -q . ; then
    docker stop -t "${STOP_TIMEOUT}" "${CID}" >/dev/null 2>&1 || true
  fi

  # Remove (forcé pour garantir la suppression)
  docker rm -f "${RM_FLAGS[@]}" "${CID}" >/dev/null 2>&1 || true
  ok "Supprimé: ${CID} (${NAME:-})"
done

# ========= Option : supprimer l'image =========
if [[ "$REMOVE_IMAGE" == "1" ]]; then
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "  (dry-run) docker rmi -f ${IMAGE_NAME}"
  else
    info "Suppression de l'image ${IMAGE_NAME}…"
    docker rmi -f "${IMAGE_NAME}" >/dev/null 2>&1 || true
    ok "Image supprimée (si présente)."
  fi
fi

ok "Nettoyage terminé."

# ======== Aide rapide ========
# Exemples :
#   ./stop_docker.sh
#   CONTAINER_NAME=fastapi-app HOST_PORT=8090 ./stop_docker.sh
#   HOST_PORT=8090 KILL_BY_PORT=1 ./stop_docker.sh
#   DRY_RUN=1 ./stop_docker.sh           # juste voir ce qui serait fait
#   REMOVE_VOLUMES=1 REMOVE_IMAGE=1 ./stop_docker.sh
