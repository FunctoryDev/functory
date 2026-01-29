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
APP_NAME="${APP_NAME:-fastapi-app}"
IMAGE_NAME="${IMAGE_NAME:-${APP_NAME}:latest}"   # tag utilisé si on build localement
CONTAINER_NAME="${CONTAINER_NAME:-${APP_NAME}}"

# Blue/Green & Caddy
BLUE_GREEN="${BLUE_GREEN:-1}"
APP_NETWORK="${APP_NETWORK:-web}"
# Résolution robuste du Caddyfile côté hôte :
# 1) si CADDYFILE est fourni, on l'utilise
# 2) sinon on récupère le chemin host monté sur /etc/caddy/Caddyfile dans le conteneur
# 3) sinon on déduit le HOME réel (y compris sudo) et on prend <HOME>/caddy/Caddyfile
CADDY_CONTAINER="${CADDY_CONTAINER:-caddy}"
if [[ -z "${CADDYFILE:-}" ]]; then
  CADDYFILE="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/etc/caddy/Caddyfile"}}{{.Source}}{{end}}{{end}}' "${CADDY_CONTAINER}" 2>/dev/null || true)"
fi
if [[ -z "${CADDYFILE}" || ! -f "${CADDYFILE}" ]]; then
  BASE_HOME="${HOME}"
  if [[ -n "${SUDO_USER:-}" ]]; then
    # Récupère le HOME de l'utilisateur appelant sudo
    BASE_HOME="$(getent passwd "${SUDO_USER}" | cut -d: -f6 2>/dev/null || echo "${HOME}")"
  fi
  CADDYFILE="${BASE_HOME}/caddy/Caddyfile"
fi
if [[ ! -f "${CADDYFILE}" ]]; then
  err "Caddyfile introuvable: ${CADDYFILE}. Exporte CADDYFILE=/chemin/vers/Caddyfile (ex: /home/ubuntu/caddy/Caddyfile)"
  exit 1
fi
info "Caddyfile (host) détecté: ${CADDYFILE} -> (container) /etc/caddy/Caddyfile"

# Uvicorn override (peut être désactivé avec UVICORN_PROXY_AWARE=0)
UVICORN_PROXY_AWARE="${UVICORN_PROXY_AWARE:-1}"
UVICORN_APP="${UVICORN_APP:-main:app}"
UVICORN_TRUSTED_IPS="${UVICORN_TRUSTED_IPS:-*}"   # remplace par le CIDR du réseau Traefik si tu veux

HOST_PORT="${HOST_PORT:-8090}"                   # port machine hôte
CONTAINER_PORT="${CONTAINER_PORT:-8080}"         # port exposé dans le conteneur (sera écrasé par APP_INTERNAL_PORT si présent)
DOCKERFILE="${DOCKERFILE:-Dockerfile}"           # chemin vers le Dockerfile

# Rebuild propre par défaut (si on build localement)
REBUILD_IMAGE="${REBUILD_IMAGE:-1}"              # 1 = supprime l'image avant rebuild
NO_CACHE_BUILD="${NO_CACHE_BUILD:-1}"            # 1 = --no-cache
PULL_BASE="${PULL_BASE:-1}"                      # 1 = --pull

RUN_MIGRATIONS="${RUN_MIGRATIONS:-0}"

# Environnement: prod par défaut. Si .env.prod existe il est préféré.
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

# Endpoint health (par défaut sera /healthz)
HEALTH_URL_PATH="${HEALTH_URL_PATH:-}"

# Comportement si le port est déjà pris (par défaut: supprime les conteneurs fautifs)
STOP_CONFLICTING_CONTAINER="${STOP_CONFLICTING_CONTAINER:-1}"

# Args supplémentaires possibles pour docker run (réseau, add-host, etc.)
EXTRA_RUN_ARGS="${EXTRA_RUN_ARGS:-}"

# =========================
#  Config SSR (frontend SSR)
# =========================
# Active le déploiement SSR en plus du backend FastAPI
SSR_ENABLED="${SSR_ENABLED:-1}"
SSR_APP_NAME="${SSR_APP_NAME:-functory-frontend-ssr}"
SSR_IMAGE_NAME="${SSR_IMAGE_NAME:-${SSR_APP_NAME}:latest}"
# Port interne exposé par le conteneur SSR (utilisé par Caddy)
SSR_CONTAINER_PORT="${SSR_CONTAINER_PORT:-3000}"
SSR_HEALTH_URL_PATH="${SSR_HEALTH_URL_PATH:-/healthz}"
SSR_EXTRA_RUN_ARGS="${SSR_EXTRA_RUN_ARGS:-}"
SSR_APP_IMAGE="${SSR_APP_IMAGE:-}"             # si défini : image prébuildée pour le SSR
SSR_DOCKERFILE="${SSR_DOCKERFILE:-Dockerfile.ssr}"
SSR_BUILD_CONTEXT="${SSR_BUILD_CONTEXT:-.}"

# Dossier dist généré sur le VPS (build Vite + sitemaps)
DIST_HOST_DIR="${DIST_HOST_DIR:-/home/ubuntu/content/frontend/dist}"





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
#  (ex: "fastapi-app:8080") pour blue/green
# =========================
if [[ "${BLUE_GREEN}" == "1" && -f "${CADDYFILE}" ]]; then
  CURR_TARGET="$(awk '/reverse_proxy/ {for (i=NF;i>=1;i--) if ($i ~ /:[0-9]+$/) {gsub(/[; ]/,"",$i); print $i; exit}}' "${CADDYFILE}" || true)"
  if [[ -n "${CURR_TARGET}" ]]; then
    CURR_SVC="${CURR_TARGET%%:*}"
    CURR_PORT="${CURR_TARGET##*:}"
  fi
fi

# Si blue/green: utiliser un nom de conteneur unique pour garder l'ancien en ligne
if [[ "${BLUE_GREEN}" == "1" ]]; then
  TS="$(date +%Y%m%d%H%M%S)"
  CONTAINER_NAME="${APP_NAME}-${TS}"
  info "Blue/Green: nouveau conteneur ${CONTAINER_NAME} (ancien via Caddy: ${CURR_SVC:-?}:${CURR_PORT:-?})"
  USE_TRAEFIK=0
fi

# =========================
#  Charge l'ENV_FILE pour lire APP_IMAGE / APP_INTERNAL_PORT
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

# Si un APP_INTERNAL_PORT est défini dans .env, on l'utilise comme CONTAINER_PORT
if [[ -n "${APP_INTERNAL_PORT:-}" ]]; then
  CONTAINER_PORT="${APP_INTERNAL_PORT}"
fi

# Sécurité: empêcher de lancer par erreur une image nginx (sinon 'Welcome to nginx!')
if [[ -n "${APP_IMAGE:-}" ]]; then
  case "${APP_IMAGE}" in
    nginx:*|*nginx*)
      err "APP_IMAGE='${APP_IMAGE}' pointe vers nginx → tu verras la page 'Welcome to nginx!'. Mets l'image de TON app FastAPI ou laisse APP_IMAGE vide pour builder localement."
      exit 1
      ;;
  esac
fi

info "Ports: HOST_PORT=${HOST_PORT} → CONTAINER_PORT=${CONTAINER_PORT}"

# Détermine si on utilise une image pré-existante (APP_IMAGE) ou si on build localement
USE_PREBUILT_IMAGE=0
if [[ -n "${APP_IMAGE:-}" ]]; then
  USE_PREBUILT_IMAGE=1
  info "Mode image pré-existante détecté: APP_IMAGE=${APP_IMAGE}"
else
  info "Mode build local (IMAGE_NAME=${IMAGE_NAME}, DOCKERFILE=${DOCKERFILE})"
fi

# Détermine le endpoint health par défaut si non précisé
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
#  Stop & clean conteneur précédent (même nom)
# =========================
if exists_container; then
  info "Arrêt et suppression du conteneur existant: ${CONTAINER_NAME}"
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
  ok "Conteneur supprimé."
fi

# =========================
#  Build local OU pull de l'image
# =========================
IMAGE_TO_RUN=""
if [[ "${USE_PREBUILT_IMAGE}" -eq 1 ]]; then
  IMAGE_TO_RUN="${APP_IMAGE}"
  info "Pull de l'image ${IMAGE_TO_RUN}…"
  docker pull "${IMAGE_TO_RUN}" >/dev/null
  ok "Image prête."
else
  # Suppression image (optionnel) pour rebuild propre
  # ATTENTION: Ne pas supprimer l'image si elle est utilisée par un conteneur actif (blue/green)
  if [[ "${REBUILD_IMAGE}" == "1" ]] && exists_image; then
    # Vérifier si l'image est utilisée par un conteneur en cours d'exécution
    CONTAINERS_USING_IMAGE=$(docker ps -q --filter "ancestor=${IMAGE_NAME}" 2>/dev/null || true)
    if [[ -n "${CONTAINERS_USING_IMAGE}" ]]; then
      warn "Image ${IMAGE_NAME} en cours d'utilisation par des conteneurs actifs. Pas de suppression (zero-downtime)."
    else
      info "Suppression de l'image ${IMAGE_NAME} pour rebuild from scratch…"
      docker rmi -f "${IMAGE_NAME}" >/dev/null || true
      ok "Image supprimée."
    fi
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
#  Migrations Alembic (optionnel)
# =========================
run_env=()
if [[ -f "${ENV_FILE}" ]] && envfile_is_kv "${ENV_FILE}"; then
  run_env+=(--env-file "${ENV_FILE}")
  # Alias DB_DSN -> DATABASE_URL (utile si Alembic lit DATABASE_URL)
  DB_DSN_VALUE="$(grep -E '^DB_DSN=' "${ENV_FILE}" | head -n1 | cut -d= -f2- || true)"
  [[ -n "${DB_DSN_VALUE}" ]] && run_env+=(-e "DATABASE_URL=${DB_DSN_VALUE}")
fi

# Force la base publique pour les URLs générées par l'app
if [[ -n "${DOMAIN:-}" ]]; then
  run_env+=(-e "WAITLIST_PUBLIC_BASE_URL=https://${DOMAIN}")
fi

# Si jamais tu utilises l'image tiangolo/*, ces envs seront lues automatiquement.
run_env+=(-e "PROXY_HEADERS=True" -e "FORWARDED_ALLOW_IPS=${UVICORN_TRUSTED_IPS}")

if [[ "${RUN_MIGRATIONS}" == "1" ]]; then
  if [[ "${USE_PREBUILT_IMAGE}" -eq 1 ]]; then
    warn "RUN_MIGRATIONS=1 ignoré avec APP_IMAGE (image générique)."
  elif [[ -f "alembic.dev.ini" || -f "alembic.ini" ]]; then
    info "Exécution des migrations Alembic dans un conteneur éphémère…"
    set +e
    docker run --rm "${run_env[@]}" "${IMAGE_TO_RUN}" /bin/sh -lc '
      set -e
      if [ -f "alembic.dev.ini" ]; then
        echo "[INIT] alembic -c alembic.dev.ini upgrade head (fallback python -m)"
        (command -v alembic >/dev/null && alembic -c alembic.dev.ini upgrade head) \
          || python -m alembic -c alembic.dev.ini upgrade head
      elif [ -f "alembic.ini" ]; then
        echo "[INIT] alembic upgrade head (fallback python -m)"
        (command -v alembic >/dev/null && alembic upgrade head) \
          || python -m alembic upgrade head
      fi
    '
    rc=$?
    set -e
    if [[ $rc -ne 0 ]]; then err "Migrations KO (code=$rc)"; exit $rc; fi
    ok "Migrations OK."
  else
    warn "Aucun fichier Alembic trouvé, migrations sautées."
  fi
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
  info "Démarrage du conteneur ${CONTAINER_NAME} derrière Traefik (réseau ${APP_NETWORK})…"
fi

# Volume dist pour le backend (si présent sur l'hôte)
backend_vol_args=()
if [[ -d "${DIST_HOST_DIR}" ]]; then
  backend_vol_args=(-v "${DIST_HOST_DIR}:/app/frontend/dist:ro")
fi

# juste avant docker run (section START_CMD)
if [[ "${UVICORN_PROXY_AWARE}" == "1" ]]; then
  EXTRA_RUN_ARGS+=" --entrypoint /bin/sh"
  START_CMD=(-c "exec uvicorn ${UVICORN_APP} --host 0.0.0.0 --port ${CONTAINER_PORT} \
                 --proxy-headers --forwarded-allow-ips=${UVICORN_TRUSTED_IPS}")
fi


## Labels Traefik seulement si on n’est PAS en mode Caddy blue/green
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
  "${backend_vol_args[@]}" \
  "${run_labels[@]}" \
  ${EXTRA_RUN_ARGS} \
  "${run_env[@]}" \
  "${IMAGE_TO_RUN}" \
  "${START_CMD[@]}" >/dev/null

# =========================
#  Blue/Green avec Caddy : healthcheck interne réseau + switch
# =========================
if [[ "${BLUE_GREEN}" == "1" ]]; then
  : "${HEALTH_URL_PATH:=/healthz}"
  # Essais multiples : valeur fournie > /healthz > /health > /api/healthz > /api/health > /openapi.json > /docs
  HC_CANDIDATES=("${HEALTH_URL_PATH}" "/healthz" "/health" "/api/healthz" "/api/health" "/openapi.json" "/docs")
  info "Health check (réseau Docker) en cours sur ${CONTAINER_NAME}:${CONTAINER_PORT} …"
  okhc=0; used_path=""
  for i in {1..60}; do
    for p in "${HC_CANDIDATES[@]}"; do
      # Skip doublons éventuels
      [[ -z "$p" ]] && continue
      if docker run --rm --network "${APP_NETWORK}" curlimages/curl:8.7.1 \
           -fsS -o /dev/null -w "%{http_code}" \
           "http://${CONTAINER_NAME}:${CONTAINER_PORT}${p}" | grep -qE '^(2|3)[0-9][0-9]$'; then
        okhc=1; used_path="$p"; break
      fi
    done
    [[ "$okhc" = "1" ]] && break
    sleep 1
  done
  if [[ "${okhc}" != "1" ]]; then
    err "Healthcheck KO sur ${CONTAINER_NAME} (chemins testés: ${HC_CANDIDATES[*]}). Abandon du switch Caddy."
    docker logs --tail 200 "${CONTAINER_NAME}" || true
    exit 1
  fi
  ok "Healthcheck OK (path=${used_path})."

  # Sauvegarde + switch du reverse_proxy dans le Caddyfile
  info "Mise à jour ${CADDYFILE} (FASTAPI_UPSTREAM) → reverse_proxy ${CONTAINER_NAME}:${CONTAINER_PORT}"
  cp "${CADDYFILE}" "${CADDYFILE}.bak.$(date +%Y%m%d%H%M%S)"

  sed -i.bak -E '/# *FASTAPI_UPSTREAM/,/# *END_FASTAPI_UPSTREAM/ {
    0,/reverse_proxy/s#(reverse_proxy[[:space:]]+)[^[:space:];]+#\1'"${CONTAINER_NAME}:${CONTAINER_PORT}"'#
  }' "${CADDYFILE}"

  rm -f "${CADDYFILE}.bak"
  # Log de vérification côté hôte
  info "Host Caddyfile → $(grep -m1 -E 'reverse_proxy[[:space:]]+' "${CADDYFILE}")"

  # --- Sync de sécurité: s'assurer que le conteneur voit le même fichier (checksum)
  host_sum="$(sha256sum "${CADDYFILE}" | cut -d' ' -f1)"
  cont_sum="$(docker exec "${CADDY_CONTAINER}" sh -lc 'sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d" " -f1' || true)"

  if [[ -n "${cont_sum}" && "${cont_sum}" != "${host_sum}" ]]; then
    warn "Caddyfile dans le conteneur différent ou montage en lecture seule → utilisation de /tmp/Caddyfile"
    docker cp "${CADDYFILE}" "${CADDY_CONTAINER}:/tmp/Caddyfile"
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /tmp/Caddyfile >/dev/null 2>&1 || true'
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /tmp/Caddyfile'
  else
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /etc/caddy/Caddyfile >/dev/null 2>&1 || true'
    docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /etc/caddy/Caddyfile'
  fi

  # Reformat dans le conteneur puis reload
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /etc/caddy/Caddyfile >/dev/null 2>&1 || true'
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /etc/caddy/Caddyfile'

  # Recheck checksum après reload (tolère propagation FS lente)
  cont_sum_after="$(docker exec "${CADDY_CONTAINER}" sh -lc 'sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d" " -f1' || true)"
  if [[ -n "${cont_sum_after}" && "${cont_sum_after}" != "${host_sum}" ]]; then
    warn "Le Caddyfile dans le conteneur diffère encore du host après reload."
    warn "Vérifie le bind mount: ${CADDYFILE} -> /etc/caddy/Caddyfile"
  fi
  ok "Caddy rechargé → trafic basculé sur ${CONTAINER_NAME}."


  # --- Forçage final : copier le Caddyfile hôte et recharger depuis /tmp (garantie d'update)
  info "Forçage de mise à jour du Caddyfile dans le conteneur…"
  docker cp "${CADDYFILE}" "${CADDY_CONTAINER}:/tmp/Caddyfile"
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy fmt --overwrite /tmp/Caddyfile >/dev/null 2>&1 || true'
  docker exec "${CADDY_CONTAINER}" sh -lc 'caddy reload --config /tmp/Caddyfile'
  ok "Caddy rechargé avec /tmp/Caddyfile (forcé)."

  # Suppression différée de l'ancien conteneur (2h) si connu et présent
  if [[ -n "${CURR_SVC:-}" && "${CURR_SVC}" != "${CONTAINER_NAME}" && -n "$(docker ps -aq -f name="^${CURR_SVC}$")" ]]; then
    info "Ancien conteneur ${CURR_SVC} sera supprimé dans ~2h (rollback possible d'ici là)."
    nohup bash -c "sleep 7200; docker rm -f ${CURR_SVC} >/dev/null 2>&1 || true" >/dev/null 2>&1 &
  fi
  # IMPORTANT : on ne exit plus ici → on enchaîne avec le déploiement SSR.
fi

# =========================
#  Blue/Green SSR (frontend SSR)
# =========================
if [[ "${SSR_ENABLED}" == "1" ]]; then
  info "[SSR] Déploiement du serveur SSR (${SSR_APP_NAME}) avec blue/green…"

  SSR_CURR_TARGET=""
  if [[ -f "${CADDYFILE}" ]]; then
    # 1) Priorité : bloc balisé # SSR_UPSTREAM / # END_SSR_UPSTREAM
    SSR_CURR_TARGET="$(awk '
      /# *SSR_UPSTREAM/ {in_ssr=1; next}
      /# *END_SSR_UPSTREAM/ {in_ssr=0}
      in_ssr && /reverse_proxy/ {
        for (i=NF;i>=1;i--) if ($i ~ /:[0-9]+$/) {gsub(/[; ]/,"",$i); print $i; exit}
      }
    ' "${CADDYFILE}" || true)"
    # 2) Fallback : première reverse_proxy qui cible functory-frontend-ssr*
    if [[ -z "${SSR_CURR_TARGET}" ]]; then
      SSR_CURR_TARGET="$(awk '
        /reverse_proxy/ {
          for (i=1;i<=NF;i++) if ($i ~ /^functory-frontend-ssr.*:[0-9]+;?$/) {
            gsub(/[; ]/,"",$i); print $i; exit
          }
        }
      ' "${CADDYFILE}" || true)"
    fi
  fi

  if [[ -n "${SSR_CURR_TARGET}" ]]; then
    SSR_CURR_SVC="${SSR_CURR_TARGET%%:*}"
    info "[SSR] Upstream actuel détecté: ${SSR_CURR_TARGET} (service=${SSR_CURR_SVC})"
  else
    warn "[SSR] Aucun upstream SSR détecté dans ${CADDYFILE}. Le premier déploiement en créera un."
  fi

  SSR_TS="$(date +%Y%m%d%H%M%S)"
  SSR_CONTAINER_NAME="${SSR_APP_NAME}-${SSR_TS}"
  info "[SSR] Nouveau conteneur: ${SSR_CONTAINER_NAME}"

  # Build ou pull de l'image SSR
  if [[ -n "${SSR_APP_IMAGE}" ]]; then
    SSR_IMAGE_TO_RUN="${SSR_APP_IMAGE}"
    info "[SSR] Utilisation image prébuildée: ${SSR_IMAGE_TO_RUN}"
    docker pull "${SSR_IMAGE_TO_RUN}" >/dev/null 2>&1 || true
  else
    # --- PATCH: rebuild propre + no-cache pour éviter d'embarquer un ancien bundle
    SSR_REBUILD_IMAGE="${SSR_REBUILD_IMAGE:-1}"
    SSR_NO_CACHE_BUILD="${SSR_NO_CACHE_BUILD:-1}"
    SSR_PULL_BASE="${SSR_PULL_BASE:-1}"

    ssr_build_flags=()
    [[ "${SSR_NO_CACHE_BUILD}" == "1" ]] && ssr_build_flags+=(--no-cache)
    [[ "${SSR_PULL_BASE}" == "1" ]] && ssr_build_flags+=(--pull)

    # ATTENTION: Ne pas supprimer l'image SSR si elle est utilisée par un conteneur actif (zero-downtime)
    if [[ "${SSR_REBUILD_IMAGE}" == "1" ]]; then
      SSR_CONTAINERS_USING_IMAGE=$(docker ps -q --filter "ancestor=${SSR_IMAGE_NAME}" 2>/dev/null || true)
      if [[ -n "${SSR_CONTAINERS_USING_IMAGE}" ]]; then
        warn "[SSR] Image ${SSR_IMAGE_NAME} en cours d'utilisation par des conteneurs actifs. Pas de suppression (zero-downtime)."
      else
        docker rmi -f "${SSR_IMAGE_NAME}" >/dev/null 2>&1 || true
      fi
    fi

    info "[SSR] Build local SSR: image=${SSR_IMAGE_NAME}, Dockerfile=${SSR_DOCKERFILE}, ctx=${SSR_BUILD_CONTEXT}"
    docker build -f "${SSR_DOCKERFILE}" -t "${SSR_IMAGE_NAME}" "${ssr_build_flags[@]}" "${SSR_BUILD_CONTEXT}"
    SSR_IMAGE_TO_RUN="${SSR_IMAGE_NAME}"
  fi


  # Envs SSR (on réutilise ENV_FILE si c'est un .env en KEY=VALUE)
  ssr_run_env=()
  if [[ -f "${ENV_FILE}" ]] && envfile_is_kv "${ENV_FILE}"; then
    ssr_run_env+=(--env-file "${ENV_FILE}")
  fi

  # === Hardcode environment vars pour SSR ===
  ssr_run_env+=(
    -e "NODE_ENV=production"
    -e "API_TARGET=https://staging.functory.dev/api"
    -e "API_BASE_URL=https://staging.functory.dev/api"
    -e "SSR_API_BASE_URL=https://staging.functory.dev/api"
    -e "PUBLIC_API_BASE_URL=https://staging.functory.dev/api"
  )

  # Volume dist partagé pour le SSR (même dist que le backend)
  ssr_vol_args=()
  if [[ -d "${DIST_HOST_DIR}" ]]; then
    ssr_vol_args=(-v "${DIST_HOST_DIR}:/app/frontend/dist:ro")
  fi

  info "[SSR] Démarrage conteneur ${SSR_CONTAINER_NAME} sur le réseau ${APP_NETWORK}…"
  docker run -d \
    --name "${SSR_CONTAINER_NAME}" \
    --network "${APP_NETWORK}" \
    "${ssr_vol_args[@]}" \
    ${SSR_EXTRA_RUN_ARGS} \
    "${ssr_run_env[@]}" \
    "${SSR_IMAGE_TO_RUN}" >/dev/null

  # Healthcheck SSR côté réseau Docker
  info "[SSR] Health check sur http://${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}${SSR_HEALTH_URL_PATH}…"
  ssr_ok=0
  for i in {1..40}; do
    if docker run --rm --network "${APP_NETWORK}" curlimages/curl:8.7.1 \
         -fsS "http://${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}${SSR_HEALTH_URL_PATH}" >/dev/null 2>&1; then
      ssr_ok=1
      break
    fi
    sleep 1
  done
  if [[ "${ssr_ok}" != "1" ]]; then
    err "[SSR] Healthcheck KO, Caddy NON modifié. Logs du conteneur:"
    docker logs --tail 200 "${SSR_CONTAINER_NAME}" || true
    exit 1
  fi
  ok "[SSR] Healthcheck OK."

  # Mise à jour ciblée du bloc SSR dans le Caddyfile (robuste)
  info "[SSR] Mise à jour ${CADDYFILE} (bloc SSR_UPSTREAM) → reverse_proxy ${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}"
  cp "${CADDYFILE}" "${CADDYFILE}.ssr.bak.$(date +%Y%m%d%H%M%S)"

  if grep -qE '# *SSR_UPSTREAM' "${CADDYFILE}"; then
    # On ne modifie que le bloc entre # SSR_UPSTREAM et # END_SSR_UPSTREAM
    sed -i.bak -E '/# *SSR_UPSTREAM/,/# *END_SSR_UPSTREAM/ {
      0,/reverse_proxy/s#(reverse_proxy[[:space:]]+)[^[:space:];]+#\1'"${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}"'#
    }' "${CADDYFILE}"
  else
    # Fallback: première reverse_proxy qui pointait sur functory-frontend-ssr*
    sed -i.bak -E "0,/reverse_proxy[[:space:]]+functory-frontend-ssr/s#(reverse_proxy[[:space:]]+)[^[:space:];]+#\1${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}#" "${CADDYFILE}"
  fi
  rm -f "${CADDYFILE}.bak"

  # --- Reload Caddy robuste (checksum + fallback /tmp si RO)
  docker network connect "${APP_NETWORK}" "${CADDY_CONTAINER}" >/dev/null 2>&1 || true

  host_sum="$(sha256sum "${CADDYFILE}" | cut -d' ' -f1)"
  cont_sum="$(docker exec "${CADDY_CONTAINER}" sh -lc 'sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d" " -f1' || true)"

  if [[ -z "${cont_sum}" || "${cont_sum}" != "${host_sum}" ]] || \
     ! docker exec "${CADDY_CONTAINER}" test -w /etc/caddy/Caddyfile 2>/dev/null ; then
    # Copie et reload depuis /tmp si mismatch ou montage RO
    docker cp "${CADDYFILE}" "${CADDY_CONTAINER}:/tmp/Caddyfile"
    docker exec "${CADDY_CONTAINER}" sh -lc '
      caddy fmt --overwrite /tmp/Caddyfile >/dev/null 2>&1 || true
      rm -f /config/caddy/autosave.json 2>/dev/null || true
      caddy reload --config /tmp/Caddyfile
    '
  else
    # Montage RW et checksum OK → reload direct
    docker exec "${CADDY_CONTAINER}" sh -lc '
      caddy fmt --overwrite /etc/caddy/Caddyfile >/dev/null 2>&1 || true
      rm -f /config/caddy/autosave.json 2>/dev/null || true
      caddy reload --config /etc/caddy/Caddyfile
    '
  fi
  ok "[SSR] Caddy rechargé → trafic SSR sur ${SSR_CONTAINER_NAME}"

  # Smoke test côté Caddy vers le NOUVEL upstream (évite les faux positifs)
  docker exec "${CADDY_CONTAINER}" sh -lc "apk add --no-cache curl >/dev/null 2>&1 || true; \
    curl -fsS http://${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}${SSR_HEALTH_URL_PATH}" >/dev/null \
    || { err "[SSR] Caddy ne joint pas le nouveau SSR ${SSR_CONTAINER_NAME}:${SSR_CONTAINER_PORT}"; exit 1; }

  # Suppression différée de l'ancien SSR (rollback possible 2h)
  if [[ -n "${SSR_CURR_SVC:-}" && "${SSR_CURR_SVC}" != "${SSR_CONTAINER_NAME}" && -n "$(docker ps -aq -f name="^${SSR_CURR_SVC}$")" ]]; then
    info "[SSR] Ancien conteneur ${SSR_CURR_SVC} sera supprimé dans ~2h (rollback possible d'ici là)."
    nohup bash -c "sleep 7200; docker rm -f ${SSR_CURR_SVC} >/dev/null 2>&1 || true" >/dev/null 2>&1 &
  fi
fi


# =========================
#  Health check (mode non blue/green)
# =========================
if [[ "${BLUE_GREEN}" != "1" ]]; then
  if [[ "${USE_TRAEFIK:-1}" == "1" ]]; then
    ok "App démarrée derrière Traefik → https://${DOMAIN}"
    echo "Test rapide via Traefik:"
    echo "  curl -sS -I -H 'Host: ${DOMAIN}' http://127.0.0.1 | head -n1"
    echo "  # ou HTTPS si cert déjà émis :"
    echo "  curl -sS -I --resolve '${DOMAIN}:443:127.0.0.1' https://${DOMAIN} | head -n1"
    exit 0
  fi

  HEALTH_URL="http://127.0.0.1:${HOST_PORT}${HEALTH_URL_PATH:-/healthz}"
  ALT_URL="http://127.0.0.1:${HOST_PORT}/docs"
  info "Health check sur ${HEALTH_URL} (fallback ${ALT_URL})…"
  for i in {1..40}; do
    if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1 || curl -fsS "${ALT_URL}" >/dev/null 2>&1; then
      ok "Service prêt."
      break
    fi
    sleep 1
  done
  if [[ "${i:-40}" -eq 40 ]]; then
    warn "Le health check n'a pas validé le démarrage. Derniers logs:"
    docker logs --tail 200 "${CONTAINER_NAME}" || true
  fi
fi



sudo chmod -R 777 /home/ubuntu/content || true
info "✅ Permissions 777 appliquées sur /home/ubuntu/content"


# =========================
#  Nettoyage post-déploiement (Zero-Downtime Safe)
# =========================
info "Nettoyage Docker post-déploiement (sécurisé pour zero-downtime)…"

# Collecter les conteneurs actifs avant le nettoyage pour les protéger
ACTIVE_CONTAINERS=$(docker ps --format '{{.Names}}' | tr '\n' '|' | sed 's/|$//')
ACTIVE_IMAGES=$(docker ps --format '{{.Image}}' | sort -u | tr '\n' '|' | sed 's/|$//')

info "Conteneurs actifs protégés: ${ACTIVE_CONTAINERS:-aucun}"
info "Images actives protégées: ${ACTIVE_IMAGES:-aucune}"

{
  # Nettoyer seulement les conteneurs stoppés qui ne sont pas les anciens blue/green (rollback)
  # On garde les conteneurs des 2 dernières heures pour permettre le rollback
  docker container prune -f --filter "until=2h" >/dev/null 2>&1 || true

  # Nettoyer les images danglingonly (sans tag) pour ne pas supprimer les images en cours d'utilisation
  docker image prune -f >/dev/null 2>&1 || true

  # Nettoyer les volumes orphelins
  docker volume prune -f >/dev/null 2>&1 || true

  # Nettoyer le cache de build avec un filtre de temps (garder le cache récent)
  docker builder prune -f --filter "until=24h" >/dev/null 2>&1 || true
} && ok "Nettoyage terminé." || warn "Nettoyage partiel (certaines commandes ont échoué)."


exit 0