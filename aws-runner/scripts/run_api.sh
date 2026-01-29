#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f "config.env" ]; then
  set -a
  source config.env
  set +a
fi

export PYTHONPATH="$PWD"
python3 -m pip install -r api/requirements.txt >/dev/null 2>&1 || true
echo "[api] starting uvicorn on ${API_HOST:-0.0.0.0}:${API_PORT:-8080}"
exec uvicorn api.main:app --host "${API_HOST:-0.0.0.0}" --port "${API_PORT:-8080}" --reload