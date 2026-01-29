#!/bin/sh
set -eu


# --- (optionnel) Nettoyage d'une instance existante --------------------------
# Si SK_DOCKER_CLEAN=1, on cherche un conteneur identique (même nom OU même image),
# on l'arrête, on le supprime, puis on supprime les données si demandé.
if [ "${SK_DOCKER_CLEAN:-0}" = "1" ]; then
  DOCKER_BIN="${DOCKER_BIN:-docker}"   # ou podman si tu veux: DOCKER_BIN=podman
  if ! command -v "$DOCKER_BIN" >/dev/null 2>&1; then
    echo "[!] $DOCKER_BIN introuvable → skip nettoyage." >&2
  else
    # Sélection de ce qui définit “le même conteneur” :
    # 1) Priorité au nom exact via SK_CONTAINER_NAME
    # 2) Sinon, par image via SK_IMAGE (ex: ghcr.io/functory/cluster-gateway:latest)
    OLD_IDS=""
    if [ -n "${SK_CONTAINER_NAME:-}" ]; then
      # name= utilise une regex; ^/NAME$ cible exactement NAME
      OLD_IDS="$($DOCKER_BIN ps -aq --filter "name=^/${SK_CONTAINER_NAME}$")"
    elif [ -n "${SK_IMAGE:-}" ]; then
      OLD_IDS="$($DOCKER_BIN ps -aq --filter "ancestor=${SK_IMAGE}")"
    else
      echo "[!] SK_DOCKER_CLEAN=1 mais ni SK_CONTAINER_NAME ni SK_IMAGE n'est défini — rien à faire."
    fi

    if [ -n "${OLD_IDS:-}" ]; then
      echo "[*] Arrêt & suppression des anciens conteneurs: ${OLD_IDS}"
      # -f pour stop+rm en force; -v pour supprimer les volumes anonymes attachés
      # (si tu préfères garder les volumes anonymes, enlève -v)
      $DOCKER_BIN rm -fv ${OLD_IDS} || true
    else
      echo "[*] Aucun ancien conteneur correspondant."
    fi

    # Suppression des données si demandé
    # Choisis l’une (ou plusieurs) des méthodes ci-dessous :
    if [ "${SK_PURGE_DATA:-0}" = "1" ]; then
      # 1) Volume nommé (ex: SK_VOLUME=sk_gateway_data)
      if [ -n "${SK_VOLUME:-}" ]; then
        echo "[*] Suppression du volume nommé: ${SK_VOLUME}"
        $DOCKER_BIN volume rm -f "${SK_VOLUME}" || true
      fi
      # 2) Répertoire bind-mount sur l’hôte (ex: SK_DATA_DIR=/var/lib/sk-gateway)
      if [ -n "${SK_DATA_DIR:-}" ] && [ -d "${SK_DATA_DIR}" ]; then
        echo "[*] Purge du répertoire de données: ${SK_DATA_DIR}"
        # Le :? évite rm -rf sur / ou vide accidentel
        rm -rf -- "${SK_DATA_DIR:?}/"* || true
      fi
    fi
  fi
fi

# --- Tunnel SSH optionnel ----------------------------------------------------
# Active si SK_SSH_TUNNEL_ENABLE=1
if [ "${SK_SSH_TUNNEL_ENABLE:-0}" = "1" ]; then
  if [ -z "${SK_SSH_HOST:-}" ] || [ -z "${SK_SSH_USER:-}" ]; then
    echo "[-] SK_SSH_TUNNEL_ENABLE=1 mais SK_SSH_HOST/SK_SSH_USER non définis" >&2
    exit 1
  fi

  SK_SSH_KEY_PATH="${SK_SSH_KEY_PATH:-/root/.ssh/id_rsa}"
  SK_SSH_LOCAL_PORT="${SK_SSH_LOCAL_PORT:-31001}"
  SK_SSH_REMOTE_HOST="${SK_SSH_REMOTE_HOST:-127.0.0.1}"
  SK_SSH_REMOTE_PORT="${SK_SSH_REMOTE_PORT:-31001}"

  # Prépare la clé si fournie (montée en volume de préférence)
  KEY_OPTS=""
  if [ -f "$SK_SSH_KEY_PATH" ]; then
    chmod 600 "$SK_SSH_KEY_PATH" || true
    KEY_OPTS="-i $SK_SSH_KEY_PATH"
  fi

  echo "[*] Démarrage du tunnel SSH: 127.0.0.1:${SK_SSH_LOCAL_PORT} -> ${SK_SSH_REMOTE_HOST}:${SK_SSH_REMOTE_PORT} via ${SK_SSH_USER}@${SK_SSH_HOST}"
  # StrictHostKeyChecking=no pour éviter l’interactif en premier run (à adapter prod)
  # ExitOnForwardFailure=yes => échoue immédiatement si le bind -L ne marche pas
  # ServerAlive* pour garder la session en vie
  # shellcheck disable=SC2086
  ssh -o StrictHostKeyChecking=no \
      -o UserKnownHostsFile=/dev/null \
      -o ServerAliveInterval=30 \
      -o ServerAliveCountMax=3 \
      -o ExitOnForwardFailure=yes \
      -N \
      -L "127.0.0.1:${SK_SSH_LOCAL_PORT}:${SK_SSH_REMOTE_HOST}:${SK_SSH_REMOTE_PORT}" \
      $KEY_OPTS \
      "${SK_SSH_USER}@${SK_SSH_HOST}" &
  SSH_PID=$!

  # Nettoyage à l’arrêt
  cleanup() {
    if kill -0 "$SSH_PID" 2>/dev/null; then
      kill -TERM "$SSH_PID" 2>/dev/null || true
    fi
  }
  trap cleanup EXIT INT TERM

  # Attendre que le port local du tunnel soit ouvert
  echo "[*] Attente ouverture du port local ${SK_SSH_LOCAL_PORT}…"
  python - <<PY
import socket, time, sys
host="127.0.0.1"; port=int("${SK_SSH_LOCAL_PORT}")
for _ in range(50):
    s=socket.socket(); s.settimeout(0.3)
    if s.connect_ex((host,port))==0:
        print("OK: tunnel prêt"); sys.exit(0)
    time.sleep(0.1)
print("KO: tunnel non prêt", file=sys.stderr); sys.exit(1)
PY

  # Si SK_RAY_ADDR non fourni, pointer sur le tunnel local
  if [ "${SK_RAY_ADDR:-}" = "" ]; then
    export SK_RAY_ADDR="ray://127.0.0.1:${SK_SSH_LOCAL_PORT}"
    echo "[*] SK_RAY_ADDR (auto): ${SK_RAY_ADDR}"
  fi
fi

# --- Lancer Uvicorn ----------------------------------------------------------
SK_GATEWAY_PORT="${SK_GATEWAY_PORT:-8787}"
UVICORN_WORKERS="${UVICORN_WORKERS:-2}"

# Si le proxy MinIO est activé, éviter plusieurs workers (sinon bind du port en double)
if [ "${SK_MINIO_PROXY_ENABLE:-1}" != "0" ] && [ "${UVICORN_WORKERS}" -gt 1 ]; then
  echo "[!] SK_MINIO_PROXY_ENABLE=1 → forçage UVICORN_WORKERS=1 pour éviter le conflit de port proxy."
  UVICORN_WORKERS=1
fi

# Avertir si le port du proxy est 0 (Docker ne peut pas le publier proprement)
if [ "${SK_MINIO_PROXY_ENABLE:-1}" != "0" ] && [ "${SK_MINIO_PROXY_PORT:-0}" = "0" ]; then
  echo "[!] SK_MINIO_PROXY_PORT=0 : OK en interne, mais impubliable. Choisis un port fixe (ex: 9010) et mappe-le."
fi

echo "[*] Lancement Uvicorn sur 0.0.0.0:${SK_GATEWAY_PORT} (workers=${UVICORN_WORKERS})"
exec uvicorn cluster_gateway:app \
  --host 0.0.0.0 \
  --port "${SK_GATEWAY_PORT}" \
  --workers "${UVICORN_WORKERS}"
