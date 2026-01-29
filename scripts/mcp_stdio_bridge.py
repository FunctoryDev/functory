#!/usr/bin/env python3
"""
MCP stdio bridge for Claude Desktop.

This script bridges stdio (used by Claude Desktop) to HTTP (used by Functory MCP server).

Usage in claude_desktop_config.json:
{
  "mcpServers": {
    "functory": {
      "command": "python3",
      "args": ["/path/to/mcp_stdio_bridge.py"],
      "env": {
        "FUNCTORY_API_KEY": "your_api_key",
        "FUNCTORY_BASE_URL": "https://staging.functory.dev"
      }
    }
  }
}
"""
import json
import os
import sys
import requests
from typing import Optional

# Configuration
BASE_URL = os.environ.get("FUNCTORY_BASE_URL", "http://localhost:8000")
API_KEY = os.environ.get("FUNCTORY_API_KEY", "")

def send_response(response: dict):
    """Send a JSON-RPC response to stdout."""
    print(json.dumps(response), flush=True)

def send_error(id: Optional[str], code: int, message: str):
    """Send a JSON-RPC error response."""
    send_response({
        "jsonrpc": "2.0",
        "id": id,
        "error": {"code": code, "message": message}
    })

def handle_request(request: dict) -> dict:
    """Forward request to Functory MCP server."""
    headers = {
        "Content-Type": "application/json",
    }
    if API_KEY:
        headers["X-API-Key"] = API_KEY

    try:
        response = requests.post(
            f"{BASE_URL}/mcp/jsonrpc",
            json=request,
            headers=headers,
            timeout=30
        )
        return response.json()
    except requests.exceptions.ConnectionError:
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32000, "message": f"Cannot connect to {BASE_URL}"}
        }
    except Exception as e:
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32000, "message": str(e)}
        }

def main():
    """Main loop - read from stdin, forward to HTTP, write to stdout."""
    # Log startup to stderr (not visible to MCP client)
    print(f"Functory MCP Bridge started", file=sys.stderr)
    print(f"  Base URL: {BASE_URL}", file=sys.stderr)
    print(f"  API Key: {'*' * 8}...{API_KEY[-4:] if len(API_KEY) > 4 else '(not set)'}", file=sys.stderr)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError as e:
            send_error(None, -32700, f"Parse error: {e}")
            continue

        # Forward to server
        response = handle_request(request)
        send_response(response)

if __name__ == "__main__":
    main()
