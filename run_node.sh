#!/usr/bin/env bash
set -euo pipefail

# =========================
#  Helpers (affichage)
# =========================
info() { echo -e "\033[1;34m[INFO]\033[0m $*"; }
warn() { echo -e "\033[1;33m[WARN]\033[0m $*"; }
ok()   { echo -e "\033[1;32m[DONE]\033[0m $*"; }
err()  { echo -e "\033[1;31m[ERROR]\033[0m $*"; }

# =========================
#  Config par défaut
# =========================
# CHANGED: nom par défaut orienté frontend SSR (purement cosmétique)
APP_NAME="${APP_NAME:-functory-frontend-ssr}"

IMAGE_NAME="${IMAGE_NAME:-${APP_NAME}:latest}"
CONTAINER_NAME="${CONTAINER_NAME:-${APP_NAME}}"

# Blue/Green & Caddy
BLUE_GREEN="${BLUE_GREEN:-1}"
APP_NETWORK="${APP_NETWORK:-web}"
CADDY_CONTAINER="${CADDY_CONTAINER:-caddy}"
if [[ -z "${CADDYFILE:-}" ]]; then
  CADDYFILE="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/etc/caddy/Caddyfile"}}{{.Source}}{{end}}{{end}}' "${CADDY_CONTAINER}" 2>/dev/null || true)"
fi
if [[ -z "${CADDYFILE}" || ! -f "${CADDYFILE}" ]]; then
  BASE_HOME="${HOME}"
  if [[ -n "${SUDO_USER:-}" ]]; then
    BASE_HOME="$(getent passwd "${SUDO_USER}" | cut -d: -f6 2>/dev/null || echo "${HOME}")"
  fi
  CADDYFILE="${BASE_HOME}/caddy/Caddyfile"
fi
if [[ ! -f "${CADDYFILE}" ]]; then
  err "Caddyfile introuvable: ${CADDYFILE}. Exporte CADDYFILE=/chemin/vers/Caddyfile (ex: /home/ubuntu/caddy/Caddyfile)"
  exit 1
fi
info "Caddyfile (host) détecté: ${CADDYFILE} -> (container) /etc/caddy/Caddyfile"

# CHANGED: par défaut on NE force PLUS uvicorn (laisse le CMD de l'image → SSR Node)
UVICORN_PROXY_AWARE="${UVICORN_PROXY_AWARE:-0}"
UVICORN_APP="${UVICORN_APP:-main:app}"
UVICORN_TRUSTED_IPS="${UVICORN_TRUSTED_IPS:-*}"

HOST_PORT="${HOST_PORT:-8090}"

# CHANGED: par défaut, le conteneur écoute sur 3000 (ton server.js SSR)
CONTAINER_PORT="${CONTAINER_PORT:-3000}"

DOCKERFILE="${DOCKERFILE:-Dockerfile}"

REBUILD_IMAGE="${REBUILD_IMAGE:-1}"
NO_CACHE_BUILD="${NO_CACHE_BUILD:-1}"
PULL_BASE="${PULL_BASE:-1}"

RUN_MIGRATIONS="${RUN_MIGRATIONS:-0}"

ENV="${ENV:-prod}"
if [[ -z "${ENV_FILE:-}" ]]; then
  if [[ -f ".env.${ENV}" ]]; then
    ENV_FILE=".env.${ENV}"
  elif [[ -f ".env.prod" ]]; then
    ENV_FILE=".env.prod"
  else
    ENV_FILE=".env"
  fi
fi
info "ENV_FILE utilisé: ${ENV_FILE} (ENV=${ENV})"

HEALTH_URL_PATH="${HEALTH_URL_PATH:-}"

STOP_CONFLICTING_CONTAINER="${STOP_CONFLICTING_CONTAINER:-1}"

EXTRA_RUN_ARGS="${EXTRA_RUN_ARGS:-}"

# NEW: commande par défaut vide → laisse le CMD de l'image quand on n'active pas Uvicorn
START_CMD=()

# =========================
#  Utils
# =========================
exists_container() { docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$" ; }
exists_image()     { docker images --format '{{.Repository}}:{{.Tag}}' | grep -q "^${IMAGE_NAME}$" ; }
envfile_is_kv()    { grep -Eq '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=' "$1"; }

port_in_use_host() {
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"${HOST_PORT}" -sTCP:LISTEN >/dev/null 2>&1
  else
    ss -ltn "sport = :${HOST_PORT}" | grep -q ":${HOST_PORT} " || return 1
  fi
}

conflicting_container_ids() {
  docker ps --format '{{.ID}} {{.Names}} {{.Ports}}' \
    | awk -v p=":${HOST_PORT}->" '$0 ~ p {print $1}'
}

# =========================
#  Docker dispo ?
# =========================
require_docker() {
  if [[ "${DOCKER_HOST:-}" != "" ]]; then
    warn "DOCKER_HOST est défini (${DOCKER_HOST}). Tentative sans cette variable…"
    unset DOCKER_HOST
  fi
  if docker info >/dev/null 2>&1; then
    return 0
  fi

  if command -v colima >/dev/null 2>&1; then
    info "Daemon indisponible. Tentative de démarrage Colima…"
    colima start >/dev/null 2>&1 || true
    docker context use colima >/dev/null 2>&1 || true
    if docker info >/dev/null 2>&1; then
      ok "Colima opérationnel."
      return 0
    fi
  fi

  if [[ "$OSTYPE" == "darwin"* ]]; then
    if ! pgrep -f "Docker Desktop" >/dev/null 2>&1; then
      info "Ouverture de Docker Desktop…"
      open -ga Docker || true
      for i in {1..30}; do
        if docker info >/dev/null 2>&1; then
          ok "Docker Desktop opérationnel."
          return 0
        fi
        sleep 1
      done
    fi
  fi

  err "Docker daemon injoignable. Vérifie que Docker Desktop/Colima est lancé."
  docker context ls || true
  exit 1
}
require_docker

# =========================
#  Lire la cible reverse_proxy actuelle dans le Caddyfile
# =========================
if [[ "${BLUE_GREEN}" == "1" && -f "${CADDYFILE}" ]]; then
  CURR_TARGET="$(awk '/reverse_proxy/ {for (i=NF;i>=1;i--) if ($i ~ /:[0-9]+$/) {gsub(/[; ]/,"",$i); print $i; exit}}' "${CADDYFILE}" || true)"
  if [[ -n "${CURR_TARGET}" ]]; then
    CURR_SVC="${CURR_TARGET%%:*}"
    CURR_PORT="${CURR_TARGET##*:}"
  fi
fi

if [[ "${BLUE_GREEN}" == "1" ]]; then
  TS="$(date +%Y%m%d%H%M%S)"
  CONTAINER_NAME="${APP_NAME}-${TS}"
  info "Blue/Green: nouveau conteneur ${CONTAINER_NAME} (ancien via Caddy: ${CURR_SVC:-?}:${CURR_PORT:-?})"
  USE_TRAEFIK=0
fi

# =========================
#  Charge l'ENV_FILE
# =========================
if [[ -f "${ENV_FILE}" ]]; then
  if envfile_is_kv "${ENV_FILE}"; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
  else
    warn "Le fichier ${ENV_FILE} n'est pas au format KEY=VALUE. Ignoré pour --env-file."
  fi
fi

if [[ -n "${APP_INTERNAL_PORT:-}" ]]; then
  CONTAINER_PORT="${APP_INTERNAL_PORT}"
fi

if [[ -n "${APP_IMAGE:-}" ]]; then
  case "${APP_IMAGE}" in
    nginx:*|*nginx*)
      err "APP_IMAGE='${APP_IMAGE}' pointe vers nginx → pas de SSR Node ici. Mets l'image de TON app SSR."
      exit 1
      ;;
  esac
fi

info "Ports: HOST_PORT=${HOST_PORT} → CONTAINER_PORT=${CONTAINER_PORT}"

USE_PREBUILT_IMAGE=0
if [[ -n "${APP_IMAGE:-}" ]]; then
  USE_PREBUILT_IMAGE=1
  info "Mode image pré-existante détecté: APP_IMAGE=${APP_IMAGE}"
else
  info "Mode build local (IMAGE_NAME=${IMAGE_NAME}, DOCKERFILE=${DOCKERFILE})"
fi

if [[ -z "${HEALTH_URL_PATH}" ]]; then
  HEALTH_URL_PATH="/healthz"
fi

# =========================
#  Port déjà utilisé ?
# =========================
if port_in_use_host; then
  CIDS="$(conflicting_container_ids || true)"
  if [[ -n "${CIDS:-}" ]]; then
    if [[ "${STOP_CONFLICTING_CONTAINER}" == "1" ]]; then
      warn "Le port ${HOST_PORT} est déjà publié par: $(echo "$CIDS" | tr '\n' ' ')"
      info "Suppression des conteneurs en conflit…"
      while read -r CID; do
        [[ -z "$CID" ]] && continue
        docker rm -f "$CID" >/dev/null 2>&1 || true
      done <<< "$CIDS"
      ok "Conflits de port résolus."
    else
      err "Le port ${HOST_PORT} est déjà publié par un conteneur Docker.
(Exporter STOP_CONFLICTING_CONTAINER=1 pour le supprimer automatiquement, ou choisis un autre HOST_PORT)"
      docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Ports}}' | grep ":${HOST_PORT}->" || true
      exit 1
    fi
  else
    err "Le port ${HOST_PORT} est déjà utilisé par un processus local."
    echo "Processus en écoute:"
    if command -v lsof >/dev/null 2>&1; then
      lsof -nP -iTCP:"${HOST_PORT}" -sTCP:LISTEN || true
    else
      ss -ltn "sport = :${HOST_PORT}" || true
    fi
    echo "=> Lance avec un autre port, ex: HOST_PORT=$((HOST_PORT+1)) ./run.sh"
    exit 1
  fi
fi

# =========================
#  Stop & clean conteneur précédent
# =========================
if exists_container; then
  info "Arrêt et suppression du conteneur existant: ${CONTAINER_NAME}"
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
  ok "Conteneur supprimé."
fi

# =========================
#  Build local OU pull
# =========================
IMAGE_TO_RUN=""
if [[ "${USE_PREBUILT_IMAGE}" -eq 1 ]]; then
  IMAGE_TO_RUN="${APP_IMAGE}"
  info "Pull de l'image ${IMAGE_TO_RUN}…"
  docker pull "${IMAGE_TO_RUN}" >/dev/null
  ok "Image prête."
else
  if [[ "${REBUILD_IMAGE}" == "1" ]] && exists_image; then
    info "Suppression de l'image ${IMAGE_NAME} pour rebuild from scratch…"
    docker rmi -f "${IMAGE_NAME}" >/dev/null || true
    ok "Image supprimée."
  fi

  build_flags=()
  [[ "${NO_CACHE_BUILD}" == "1" ]] && build_flags+=(--no-cache)
  [[ "${PULL_BASE}" == "1" ]] && build_flags+=(--pull)

  info "Construction de l'image ${IMAGE_NAME} ${build_flags[*]:-}"
  docker build -f "${DOCKERFILE}" -t "${IMAGE_NAME}" "${build_flags[@]}" .
  ok "Image construite."
  IMAGE_TO_RUN="${IMAGE_NAME}"
fi

# =========================
#  Migrations (ignorées pour SSR Node)
# =========================
run_env=()
if [[ -f "${ENV_FILE}" ]] && envfile_is_kv "${ENV_FILE}"; then
  run_env+=(--env-file "${ENV_FILE}")
  DB_DSN_VALUE="$(grep -E '^DB_DSN=' "${ENV_FILE}" | head -n1 | cut -d= -f2- || true)"
  [[ -n "${DB_DSN_VALUE}" ]] && run_env+=(-e "DATABASE_URL=${DB_DSN_VALUE}")
fi

if [[ -n "${DOMAIN:-}" ]]; then
  run_env+=(-e "WAITLIST_PUBLIC_BASE_URL=https://${DOMAIN}")
fi

run_env+=(-e "PROXY_HEADERS=True" -e "FORWARDED_ALLOW_IPS=${UVICORN_TRUSTED_IPS}")

if [[ "${RUN_MIGRATIONS}" == "1" ]]; then
  warn "RUN_MIGRATIONS=1 mais ce script est utilisé pour SSR Node — migrations ignorées."
else
  info "Skipping Alembic migrations (RUN_MIGRATIONS=0)."
fi

# =========================
#  Démarrage de l'app
# =========================
info "Image à lancer: ${IMAGE_TO_RUN}"
if [[ "${BLUE_GREEN}" == "1" ]]; then
  info "Démarrage du conteneur ${CONTAINER_NAME} derrière Caddy (réseau ${APP_NETWORK})…"
else
  info "Démarrage du conteneur ${CONTAINER_NAME} (Traefik ou autre)…"
fi

# Si UVICORN_PROXY_AWARE=1 → garde le comportement précédent (backend Python)
if [[ "${UVICORN_PROXY_AWARE}" == "1" ]]; then
  EXTRA_RUN_ARGS+=" --entrypoint /bin/sh"
  START_CMD=(-c "exec uvicorn ${UVICORN_APP} --host 0.0.0.0 --port ${CONTAINER_PORT} \
                 --proxy-headers --forwarded-allow-ips=${UVICORN_TRUSTED_IPS}")
fi

run_labels=()
if [[ "${BLUE_GREEN}" != "1" && "${USE_TRAEFIK:-1}" == "1" ]]; then
  if [[ -n "${DOMAINS:-}" ]]; then
    IFS=',' read -ra _hosts <<< "${DOMAINS}"
    _host_list=""
    for h in "${_hosts[@]}"; do
      h="$(echo -n "$h" | xargs)"; [[ -z "$h" ]] && continue
      _host_list="${_host_list},\`${h}\`"
    done
    HOST_RULE="Host(${_host_list#,})"
  elif [[ -n "${DOMAIN:-}" ]]; then
    HOST_RULE="Host(\`${DOMAIN}\`)"
  else
    err "Ni DOMAINS ni DOMAIN n'est défini (requis pour Traefik)."
    exit 1
  fi
  run_labels+=(
    --label "traefik.enable=true"
    --label "traefik.http.routers.${CONTAINER_NAME}.rule=${HOST_RULE}"
    --label "traefik.http.routers.${CONTAINER_NAME}.entrypoints=websecure"
    --label "traefik.http.routers.${CONTAINER_NAME}.tls=true"
    --label "traefik.http.routers.${CONTAINER_NAME}.tls.certresolver=le"
    --label "traefik.http.routers.${CONTAINER_NAME}.middlewares=gzip@file,security-headers@file"
    --label "traefik.http.services.${CONTAINER_NAME}.loadbalancer.server.port=${CONTAINER_PORT}"
  )
fi

docker run -d \
  --name "${CONTAINER_NAME}" \
  --network "${APP_NETWORK}" \
  "${run_labels[@]}" \
  ${EXTRA_RUN_ARGS} \
  "${run_env[@]}" \
  "${IMAGE_TO_RUN}" \
  "${START_CMD[@]}" >/dev/null

# =========================
#  Blue/Green + Caddy
# =========================
if [[ "${BLUE_GREEN}" == "1" ]]; then
  : "${HEALTH_URL_PATH:=/healthz}"
  info "Health check (réseau Docker) sur http://${CONTAINER_NAME}:${CONTAINER_PORT}${HEALTH_URL_PATH} …"
  okhc=0
  for i in {1..40}; do
    if docker run --rm --network "${APP_NETWORK}" curlimages/curl:8.7.1 \
         -fsS "http://${CONTAINER_NAME}:${CONTAINER_PORT}${HEALTH_URL_PATH}" >/dev/null 2>&1; then
      okhc=1; break
    fi
    sleep 1
  done
  if [[ "${okhc}" != "1" ]]; then
    err "Healthcheck KO sur ${CONTAINER_NAME}. Abandon du switch Caddy."
    docker logs --tail 200 "${CONTAINER_NAME}" || true
    exit 1
  fi
  ok "Healthcheck OK."

  info "Mise à jour ${CADDYFILE} → reverse_proxy ${CONTAINER_NAME}:${CONTAINER_PORT}"
  cp "${CADDYFILE}" "${CADDYFILE}.bak.$(date +%Y%m%d%H%M%S)"
  sed -i.bak -E "0,/reverse_proxy/s#(reverse_proxy[[:space:]]+)[^[:space:];]+#\1${CONTAINER_NAME}:${CONTAINER_PORT}#" "${CADDYFILE}"
  rm -f "${CADDYFILE}.bak"
  info "Host Caddyfile → $(grep -m1 -E 'reverse_proxy[[:space:]]+' "${CADDYFILE}")"

  host_sum="$(sha256sum "${CADDYFILE}" | cut -d' ' -f1)"
  cont_sum="$(docker exec "${CADDY_CONTAINER}" sh -lc 'sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d" " -f1' || true)"

  if [[ -n "${cont_sum}" && "${cont_sum}" != "${host_sum}" ]]; then
    warn "Caddyfile différent dans le conteneur → utilisation de /tmp/Caddyfile"
    docker cp "${CADDYFILE}" "${CADDY_CONTAINER}:/tmp/Caddyfile"
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /tmp/Caddyfile >/dev/null 2>&1 || true'
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /tmp/Caddyfile'
  else
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /etc/caddy/Caddyfile >/dev/null 2>&1 || true'
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /etc/caddy/Caddyfile'
  fi

  cont_sum_after="$(docker exec "${CADDY_CONTAINER}" sh -lc 'sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d" " -f1' || true)"
  if [[ -n "${cont_sum_after}" && "${cont_sum_after}" != "${host_sum}" ]]; then
    warn "Le Caddyfile dans le conteneur diffère encore après reload."
  fi
  ok "Caddy rechargé → trafic basculé sur ${CONTAINER_NAME}."

  docker cp "${CADDYFILE}" "${CADDY_CONTAINER}:/tmp/Caddyfile"
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /tmp/Caddyfile >/dev/null 2>&1 || true'
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /tmp/Caddyfile'
  ok "Caddy rechargé avec /tmp/Caddyfile (forcé)."

  if [[ -n "${CURR_SVC:-}" && "${CURR_SVC}" != "${CONTAINER_NAME}" && -n "$(docker ps -aq -f name="^${CURR_SVC}$")" ]]; then
    info "Ancien conteneur ${CURR_SVC} sera supprimé dans ~2h."
    nohup bash -c "sleep 7200; docker rm -f ${CURR_SVC} >/dev/null 2>&1 || true" >/dev/null 2>&1 &
  fi
  exit 0
fi

# =========================
#  Health check local / Traefik
# =========================
if [[ "${USE_TRAEFIK:-1}" == "1" ]]; then
  ok "App démarrée derrière Traefik → https://${DOMAIN}"
  echo "Test rapide:"
  echo "  curl -sS -I -H 'Host: ${DOMAIN}' http://127.0.0.1 | head -n1"
  exit 0
fi

HEALTH_URL="http://127.0.0.1:${HOST_PORT}${HEALTH_URL_PATH:-/healthz}"
ALT_URL="http://127.0.0.1:${HOST_PORT}/docs"
info "Health check sur ${HEALTH_URL} (fallback ${ALT_URL})…"
for i in {1..40}; do
  if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1 || curl -fsS "${ALT_URL}" >/dev/null 2>&1; then
    ok "Service prêt."
    exit 0
  fi
  sleep 1
done
warn "Le health check n'a pas validé le démarrage. Derniers logs:"
docker logs --tail 200 "${CONTAINER_NAME}" || true

sudo chmod -R 777 /home/ubuntu/content || true
info "✅ Permissions 777 appliquées sur /home/ubuntu/content"

info "Nettoyage Docker post-déploiement…"
{
  docker image prune -af >/dev/null 2>&1 || true
  docker container prune -f >/dev/null 2>&1 || true
  docker volume prune -f >/dev/null 2>&1 || true
  docker builder prune -af >/dev/null 2>&1 || true
} && ok "Nettoyage terminé." || warn "Nettoyage partiel."

exit 1
