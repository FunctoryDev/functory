#!/usr/bin/env bash
set -euo pipefail

CONTAINER="${1:-functory-gw}"

section() { printf "\n===== %s =====\n" "$*"; }

# 0) Existence & statut du conteneur
section "docker ps | état du conteneur"
docker ps -a --filter "name=^/${CONTAINER}$"

# 1) Logs de démarrage (entrypoint)
section "logs du conteneur (100 dernières lignes)"
docker logs --tail 100 "$CONTAINER" || true

# 2) Variables d'env côté conteneur (SK_*)
section "env SK_* à l'intérieur du conteneur"
docker exec -it "$CONTAINER" sh -lc 'env | sort | grep -E "^SK_" || true'

# 3) Binaire ssh, netcat, python dispo ?
section "versions outils (ssh, nc, python)"
docker exec -it "$CONTAINER" sh -lc '
  command -v ssh && ssh -V || echo "ssh: NOT FOUND"
  command -v nc  && nc -h 2>/dev/null | head -n1 || echo "nc: NOT FOUND"
  python -c "import sys; print(sys.version)"
'

# 4) Clé SSH montée et permissions
section "clé SSH montée & permissions"
docker exec -it "$CONTAINER" sh -lc '
  : "${SK_SSH_KEY_PATH:=/root/.ssh/id_rsa}";
  if [ -f "$SK_SSH_KEY_PATH" ]; then
    ls -l "$SK_SSH_KEY_PATH" || true
  else
    echo "clé absente à $SK_SSH_KEY_PATH"
  fi
'

# 5) Processus ssh (tunnel) présent ?
section "process ssh en cours (tunnel)"
docker exec -it "$CONTAINER" sh -lc 'ps -ef | grep "[s]sh -o" || true'

# 6) Port local du tunnel à l'écoute ?
section "port local du tunnel (listen)"
docker exec -it "$CONTAINER" sh -lc '
  PORT="${SK_SSH_LOCAL_PORT:-31001}";
  if command -v ss >/dev/null 2>&1; then
    ss -ltnp | grep -E ":${PORT}\b" || echo "rien sur ${PORT}"
  elif command -v netstat >/dev/null 2>&1; then
    netstat -lntp | grep -E ":${PORT}\b" || echo "rien sur ${PORT}"
  else
    echo "ni ss ni netstat; tentative nc listen check (best-effort)"
  fi
'

# 7) Connexion locale au port du tunnel (doit répondre = connect_ex 0)
section "test python: connexion locale au tunnel"
docker exec -it "$CONTAINER" sh -lc '
  PYPORT="${SK_SSH_LOCAL_PORT:-31001}";
  python - <<PY
import socket, sys
port=int("${PYPORT}")
s=socket.socket(); s.settimeout(2)
rc=s.connect_ex(("127.0.0.1", port))
print("connect_ex(127.0.0.1:%s) -> %s" % (port, rc))
PY
'

# 8) Accessibilité SSH du host distant (port 22) depuis le conteneur
section "reachabilité SSH du host distant (port 22)"
docker exec -it "$CONTAINER" sh -lc '
  : "${SK_SSH_HOST:?non défini}";
  (nc -vz -w3 "$SK_SSH_HOST" 22 && echo "OK $SK_SSH_HOST:22") || echo "KO $SK_SSH_HOST:22"
'

# 9) Si le tunnel écoute : test Ray via SK_RAY_ADDR
section "test Ray direct via SK_RAY_ADDR"
docker exec -it "$CONTAINER" sh -lc '
python - <<PY
import os, sys
addr = os.environ.get("SK_RAY_ADDR")
print("SK_RAY_ADDR =", addr)
if not addr:
    sys.exit(0)
try:
    import ray
    ray.init(addr)
    print("ray.init OK")
except Exception as e:
    print("ray.init FAILED:", e)
PY
'
