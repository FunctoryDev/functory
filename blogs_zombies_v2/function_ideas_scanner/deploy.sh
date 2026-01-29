#!/bin/bash
# Function Ideas Scanner - Deployment Script
# Deploys the scanner API and updates nginx/frontend

set -e

SERVER="ubuntu@51.77.141.159"
REMOTE_PATH="/opt/Functory/blogs_zombies_v2"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "========================================="
echo "Function Ideas Scanner - Deployment"
echo "========================================="

# 1. Sync function_ideas_scanner module
echo ""
echo "[1/6] Syncing function_ideas_scanner module..."
rsync -avz --progress \
    --exclude 'venv' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'data/*.db' \
    "$SCRIPT_DIR/" \
    "$SERVER:$REMOTE_PATH/function_ideas_scanner/"

# 2. Sync nginx config
echo ""
echo "[2/6] Syncing nginx configuration..."
rsync -avz "$PROJECT_DIR/nginx-blogs-zombies.conf" \
    "$SERVER:/etc/nginx/sites-available/blogs-zombies"

# 3. Build frontend
echo ""
echo "[3/6] Building frontend..."
cd "$PROJECT_DIR/frontend"
npm run build

# 4. Sync frontend dist
echo ""
echo "[4/6] Syncing frontend build..."
rsync -avz --delete \
    "$PROJECT_DIR/frontend/dist/" \
    "$SERVER:$REMOTE_PATH/frontend/dist/"

# 5. Setup and restart services on server
echo ""
echo "[5/6] Setting up services on server..."
ssh "$SERVER" << 'ENDSSH'
set -e

cd /opt/Functory/blogs_zombies_v2/function_ideas_scanner

# Create data directory
mkdir -p data

# Setup venv if needed
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Install dependencies
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Install systemd service
sudo cp function-ideas-scanner.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable function-ideas-scanner
sudo systemctl restart function-ideas-scanner

# Reload nginx
sudo nginx -t && sudo systemctl reload nginx

echo "Services restarted successfully!"
ENDSSH

# 6. Health check
echo ""
echo "[6/6] Running health check..."
sleep 3
HEALTH=$(curl -s "http://51.77.141.159/function-ideas-api/health" || echo "FAILED")
echo "Health check response: $HEALTH"

echo ""
echo "========================================="
echo "Deployment complete!"
echo "========================================="
echo ""
echo "API: http://51.77.141.159/function-ideas-api/"
echo "Docs: http://51.77.141.159/function-ideas-api/docs"
echo "Frontend: http://51.77.141.159/function-ideas"
echo ""
