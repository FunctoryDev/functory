#!/bin/bash
# Function Ideas Scanner - Service Runner
# Starts the API on port 8768

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create data directory
mkdir -p data

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

# Set environment variables
export PORT=8768
export PYTHONPATH="$SCRIPT_DIR"
export GITHUB_TOKEN="${GITHUB_TOKEN:-}"

# Run the API
echo "Starting Function Ideas Scanner API on port $PORT..."
exec python -m uvicorn api:app --host 0.0.0.0 --port $PORT --workers 2
