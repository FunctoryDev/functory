#!/usr/bin/env bash
set -e

PORT=8000

echo "🔎 Checking for processes running on port $PORT..."

PIDS=$(lsof -ti tcp:$PORT || true)

if [ -n "$PIDS" ]; then
  echo "🛑 Killing process(es) on port $PORT: $PIDS"
  kill -9 $PIDS
  sleep 1
else
  echo "✅ No process running on port $PORT"
fi

echo "🚀 Starting Uvicorn on port $PORT..."
exec uvicorn main:app --host 0.0.0.0 --port $PORT --reload
