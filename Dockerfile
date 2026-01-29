# ====== Stage 1: Python deps build (tolérant pip/Poetry) ======
FROM python:3.11-slim AS builder
ENV PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl git libpq-dev libffi-dev \
 && rm -rf /var/lib/apt/lists/*

# On copie tout le projet (le .dockerignore doit exclure ce qui est inutile)
COPY . /app

# Crée un venv et installe les dépendances si fichiers présents
RUN python -m venv /opt/venv \
 && . /opt/venv/bin/activate \
 && pip install --upgrade pip wheel \
 && if [ -f "requirements.txt" ]; then \
      echo "[deps] Installing from requirements.txt"; \
      pip install -r requirements.txt; \
    fi \
 && if [ -f "pyproject.toml" ]; then \
      echo "[deps] Installing with Poetry (no-root)"; \
      pip install "poetry>=1.8.0"; \
      poetry config virtualenvs.create false; \
      poetry install --no-interaction --no-ansi --no-root; \
    fi \
 # Déps runtime garanties (même si pas listées dans ton projet)
 && pip install --upgrade gunicorn "uvicorn[standard]" alembic "psycopg[binary]" asyncpg httpx \
 && pip cache purge || true

# Editable install si pyproject présent
RUN . /opt/venv/bin/activate \
 && if [ -f "pyproject.toml" ]; then \
      echo "[deps] Editable install (pip install -e .)"; \
      pip install -e .; \
    fi

# ====== Stage 2: web build (Vite/React) ======
FROM node:20-alpine AS webbuild
WORKDIR /web

# Cache deps front
COPY frontend/package*.json ./
RUN npm ci

# Build front
COPY frontend/ ./
RUN npm run build

# ====== Stage 3: final runtime ======
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PATH="/opt/venv/bin:${PATH}"
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates \
    && update-ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Venv + code Python depuis le builder
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /app /app

# Assets frontend (Vite)
COPY --from=webbuild /web/dist /app/frontend/dist

# Non-root
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1

# Pas d'entrypoint : on lance directement Gunicorn (chemin absolu)
# Adapte "main:app" si ton module diffère (ex: src/main.py -> "src.main:app")
CMD ["/opt/venv/bin/gunicorn", "main:app", \
     "--bind", "0.0.0.0:8080", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--timeout", "60"]
