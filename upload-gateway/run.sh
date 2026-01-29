#!/usr/bin/env sh
# run.sh — rebuild from scratch & (re)start upload-api container — macOS-friendly

set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
CONTAINER_NAME="upload-api"      # doit matcher container_name dans docker-compose.yml
SERVICE_NAME="upload_api"        # nom du service dans docker-compose.yml
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.yml"
ENV_FILE="$SCRIPT_DIR/.env"
ENV_EXAMPLE="$SCRIPT_DIR/.env.example"

echo "[i] Répertoire projet : $SCRIPT_DIR"

# 0) Vérif binaire docker
if ! command -v docker >/dev/null 2>&1; then
  echo "[!] 'docker' introuvable. Installe Docker Desktop (macOS) : 'brew install --cask docker'"
  exit 1
fi

# 1) S'assurer que le daemon Docker tourne (macOS: lancer Docker Desktop si besoin)
if ! docker info >/dev/null 2>&1; then
  case "$(uname -s)" in
    Darwin)
      echo "[i] Docker daemon non joignable. Démarrage de Docker Desktop…"
      open -ga Docker || true
      printf "[i] Attente de Docker (max 90s)"
      tries=0
      until docker info >/dev/null 2>&1; do
        tries=$((tries+1))
        if [ "$tries" -gt 90 ]; then
          echo "\n[!] Docker ne s'est pas lancé à temps. Ouvre l'application Docker puis relance ce script."
          exit 1
        fi
        printf "."
        sleep 1
      done
      echo " ok"
      ;;
    *)
      echo "[!] Docker daemon non joignable. Démarre-le puis relance ce script."
      exit 1
      ;;
  esac
fi

# 2) Wrapper 'compose' (gère plugin v2 et binaire legacy)
compose() {
  if docker compose version >/dev/null 2>&1; then
    docker compose "$@"
  elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose "$@"
  else
    return 127
  fi
}

# 3) Préparer .env (auto-copie depuis .env.example si manquant)
if [ ! -f "$ENV_FILE" ]; then
  if [ -f "$ENV_EXAMPLE" ]; then
    echo "[i] .env manquant → copie depuis .env.example"
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    echo "[i] Pense à ajuster $ENV_FILE selon ton environnement (MINIO_ENDPOINT, clés, etc.)."
  else
    echo "[!] .env manquant et pas de .env.example — poursuite sans env file."
  fi
fi

# 4) Stop & rm conteneur précédent (même nom)
if IDs="$(docker ps -aq -f "name=^${CONTAINER_NAME}$")" && [ -n "${IDs:-}" ]; then
  echo "[i] Container existant détecté (${CONTAINER_NAME}) → stop & rm…"
  docker rm -f $IDs >/dev/null
fi

# 5) Rebuild from scratch + (re)start
if [ -f "$COMPOSE_FILE" ] && compose version >/dev/null 2>&1; then
  echo "[i] Compose détecté → reset & rebuild no-cache…"
  # down propre (supprime conteneurs & orphelins; on ne touche pas aux volumes par défaut)
  compose -f "$COMPOSE_FILE" down --remove-orphans || true
  # rebuild sans cache
  compose -f "$COMPOSE_FILE" build --no-cache
  # recrée et démarre, en forçant la recréation
  compose -f "$COMPOSE_FILE" up -d --force-recreate
else
  echo "[!] docker-compose.yml introuvable ou compose indisponible → fallback build+run."
  IMAGE_TAG="upload-api:latest"
  API_PORT="${API_PORT:-8787}"

  echo "[i] docker build --no-cache…"
  docker build --no-cache -t "$IMAGE_TAG" "$SCRIPT_DIR/upload-api"

  ENV_ARG=""
  if [ -f "$ENV_FILE" ]; then
    ENV_ARG="--env-file $ENV_FILE"
  else
    echo "[!] $ENV_FILE non trouvé — passe des variables d'env manuellement si nécessaire."
  fi

  echo "[i] docker run (restart unless-stopped) sur port ${API_PORT}…"
  docker run -d \
    --name "$CONTAINER_NAME" \
    --restart unless-stopped \
    -p "${API_PORT}:8787" \
    $ENV_ARG \
    "$IMAGE_TAG"
fi

# 6) Statut
echo "[i] Statut :"
docker ps -f "name=^${CONTAINER_NAME}$" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo "[✓] Rebuild complet et (re)démarrage effectués. Le conteneur redémarrera automatiquement au reboot (unless-stopped)."
