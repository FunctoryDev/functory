#!/usr/bin/env python3
"""
Script de test MCP live.

Usage:
    python scripts/test_mcp_live.py [--base-url URL] [--api-key KEY]

Par défaut teste sur localhost:8000
"""
import argparse
import json
import sys
import requests
from typing import Optional


class MCPTester:
    def __init__(self, base_url: str, api_key: Optional[str] = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["X-API-Key"] = api_key
        self.passed = 0
        self.failed = 0

    def test(self, name: str, func):
        """Run a test and print result."""
        try:
            result = func()
            if result:
                print(f"  ✓ {name}")
                self.passed += 1
            else:
                print(f"  ✗ {name} - returned False")
                self.failed += 1
        except Exception as e:
            print(f"  ✗ {name} - {e}")
            self.failed += 1

    def get(self, path: str) -> requests.Response:
        return requests.get(f"{self.base_url}{path}", headers=self.headers, timeout=10)

    def post(self, path: str, data: dict) -> requests.Response:
        return requests.post(f"{self.base_url}{path}", json=data, headers=self.headers, timeout=10)

    def run_all_tests(self):
        print(f"\n{'='*60}")
        print(f"MCP Live Test - {self.base_url}")
        print(f"{'='*60}\n")

        # === Health & Info (no auth required) ===
        print("[1/6] Health & Info Endpoints")

        self.test("GET /mcp/health", lambda: (
            self.get("/mcp/health").status_code == 200
        ))

        self.test("GET /mcp/info", lambda: (
            r := self.get("/mcp/info"),
            r.status_code == 200 and "tools_count" in r.json()
        )[-1])

        if not self.api_key:
            print("\n⚠️  No API key provided - skipping authenticated tests")
            print("   Use --api-key YOUR_KEY to test all endpoints\n")
            self._print_summary()
            return

        # === JSON-RPC ===
        print("\n[2/6] JSON-RPC Protocol")

        self.test("POST /mcp/jsonrpc - initialize", lambda: (
            r := self.post("/mcp/jsonrpc", {
                "jsonrpc": "2.0",
                "id": "1",
                "method": "initialize",
                "params": {"protocolVersion": "2025-11-25"}
            }),
            r.status_code == 200 and "result" in r.json()
        )[-1])

        self.test("POST /mcp/jsonrpc - ping", lambda: (
            r := self.post("/mcp/jsonrpc", {
                "jsonrpc": "2.0",
                "id": "2",
                "method": "ping"
            }),
            r.status_code == 200
        )[-1])

        self.test("POST /mcp/jsonrpc - tools/list", lambda: (
            r := self.post("/mcp/jsonrpc", {
                "jsonrpc": "2.0",
                "id": "3",
                "method": "tools/list"
            }),
            r.status_code == 200 and "tools" in r.json().get("result", {})
        )[-1])

        # === Tools REST ===
        print("\n[3/6] Tools REST API")

        self.test("GET /mcp/tools", lambda: (
            r := self.get("/mcp/tools"),
            r.status_code == 200 and r.json().get("count", 0) > 0
        )[-1])

        self.test("GET /mcp/tools/list_functions", lambda: (
            r := self.get("/mcp/tools/list_functions"),
            r.status_code == 200 and r.json().get("name") == "list_functions"
        )[-1])

        self.test("GET /mcp/tools/nonexistent - 404", lambda: (
            self.get("/mcp/tools/nonexistent").status_code == 404
        ))

        # === Resources REST ===
        print("\n[4/6] Resources REST API")

        self.test("GET /mcp/resources", lambda: (
            r := self.get("/mcp/resources"),
            r.status_code == 200 and "resources" in r.json()
        )[-1])

        # === Datastore ===
        print("\n[5/6] Datastore API")

        # Test namespace that should work for authenticated user
        test_ns = f"user:test:temp"
        test_key = "mcp_test_key"

        self.test("POST /mcp/datastore - write", lambda: (
            r := self.post(f"/mcp/datastore/{test_ns}/{test_key}", {
                "value": {"test": "data", "timestamp": "now"},
                "ttl_seconds": 60
            }),
            r.status_code in (200, 403)  # 403 if namespace not allowed
        )[-1])

        self.test("GET /mcp/datastore - list namespace", lambda: (
            r := self.get(f"/mcp/datastore/{test_ns}"),
            r.status_code in (200, 403)
        )[-1])

        # === Tool Call ===
        print("\n[6/6] Tool Execution")

        self.test("POST /mcp/tools/list_functions/call", lambda: (
            r := self.post("/mcp/tools/list_functions/call", {
                "arguments": {"limit": 5, "visibility": "public"}
            }),
            r.status_code in (200, 400)  # 400 if no functions exist
        )[-1])

        self._print_summary()

    def _print_summary(self):
        print(f"\n{'='*60}")
        total = self.passed + self.failed
        print(f"Results: {self.passed}/{total} tests passed")
        if self.failed > 0:
            print(f"         {self.failed} tests failed")
        print(f"{'='*60}\n")

        if self.failed == 0:
            print("✅ MCP is working correctly!\n")
        else:
            print("❌ Some tests failed - check the output above\n")


def main():
    parser = argparse.ArgumentParser(description="Test MCP endpoints")
    parser.add_argument("--base-url", default="http://localhost:8000",
                        help="Base URL of the server")
    parser.add_argument("--api-key", help="API key for authentication")
    args = parser.parse_args()

    tester = MCPTester(args.base_url, args.api_key)

    try:
        tester.run_all_tests()
    except requests.exceptions.ConnectionError:
        print(f"\n❌ Could not connect to {args.base_url}")
        print("   Make sure the server is running:\n")
        print("   uvicorn main:app --reload\n")
        sys.exit(1)

    sys.exit(0 if tester.failed == 0 else 1)


if __name__ == "__main__":
    main()
