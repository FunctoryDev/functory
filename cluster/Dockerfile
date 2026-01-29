# cluster_gateway/Dockerfile
FROM python:3.11.11-slim

# ---- OS deps utiles : ssh client pour tunnel, netcat pour debug, tini pour signaux ----
RUN apt-get update && apt-get install -y --no-install-recommends \
      openssh-client \
      netcat-openbsd \
      ca-certificates \
      tini \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ---- Python deps ----
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Code ----
COPY cluster_gateway.py ./cluster_gateway.py
# 👉 pour l'import client_ray/...
COPY client_ray /app/client_ray

# ---- PATH Python ----
ENV PYTHONPATH=/app

# ---- Config runtime par défaut ----
ENV SK_GATEWAY_PORT=8787 \
    UVICORN_WORKERS=1 \
    SK_MINIO_PROXY_ENABLE=1 \
    SK_MINIO_PROXY_TARGET=http://localhost:9000 \
    SK_MINIO_PROXY_HOST=0.0.0.0 \
    SK_MINIO_PROXY_PORT=9010

# (option tunnel SSH) variables avec valeurs par défaut raisonnables
# Met SK_SSH_TUNNEL_ENABLE=1 pour activer
ENV SK_SSH_TUNNEL_ENABLE=0 \
    SK_SSH_HOST= \
    SK_SSH_USER= \
    SK_SSH_KEY_PATH=/root/.ssh/id_rsa \
    SK_SSH_LOCAL_PORT=31001 \
    SK_SSH_REMOTE_HOST=127.0.0.1 \
    SK_SSH_REMOTE_PORT=31001

# Si tunnel activé et SK_RAY_ADDR non fourni, on pointera par défaut sur 127.0.0.1:LOCAL_PORT
# ENV SK_RAY_ADDR peut être override au run

# ---- Réseau (informatif) ----
EXPOSE 8787
EXPOSE 9010

# ---- Entrypoint (gère tunnel + lance Uvicorn) ----
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENTRYPOINT ["tini","--","/usr/local/bin/docker-entrypoint.sh"]
# Pas de CMD ici : l’entrypoint construit la commande Uvicorn à partir des ENV
