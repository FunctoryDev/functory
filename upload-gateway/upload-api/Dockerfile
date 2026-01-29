FROM python:3.11-slim

# Dépendances système minimales
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code
COPY app ./app

# Sécurité: user non-root
RUN useradd -m -u 10001 appuser
USER appuser

ENV PYTHONUNBUFFERED=1

EXPOSE 8787

# Lancement
CMD ["bash", "-lc", "python -m uvicorn app.main:app --host 0.0.0.0 --port 8787 --workers ${UVICORN_WORKERS:-1} --http ${UVICORN_HTTP:-h11} --timeout-keep-alive 120 --proxy-headers"]
