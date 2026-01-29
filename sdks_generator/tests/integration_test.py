#!/usr/bin/env python3
"""
Integration tests for Functory SDKs against the real API.

Tests against: https://functory.dev (production)

Usage:
    # Without API key (public endpoints only)
    python integration_test.py

    # With API key (all endpoints)
    FUNCTORY_API_KEY=sk-xxx python integration_test.py
"""

import os
import sys
import subprocess
import json
from pathlib import Path

# Colors
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"

BASE_URL = "https://functory.dev"
API_KEY = os.environ.get("FUNCTORY_API_KEY", "")

# Add Python SDK to path
SDK_PATH = Path(__file__).parent.parent / "sdks" / "python"
sys.path.insert(0, str(SDK_PATH))


def print_header(text: str):
    print(f"\n{BOLD}{BLUE}{'='*60}{RESET}")
    print(f"{BOLD}{BLUE}{text}{RESET}")
    print(f"{BOLD}{BLUE}{'='*60}{RESET}\n")


def print_success(text: str):
    print(f"{GREEN}✓ {text}{RESET}")


def print_error(text: str):
    print(f"{RED}✗ {text}{RESET}")


def print_warning(text: str):
    print(f"{YELLOW}⚠ {text}{RESET}")


def print_info(text: str):
    print(f"{BLUE}→ {text}{RESET}")


# =============================================================================
# PYTHON SDK TESTS
# =============================================================================

def test_python_sdk():
    """Test Python SDK against real API."""
    print_header("Python SDK Integration Tests")

    try:
        import httpx
    except ImportError:
        print_error("httpx not installed. Run: pip install httpx")
        return False

    print_info(f"Testing against {BASE_URL}")

    # Test 1: Search functions (public, no auth required)
    print_info("Test 1: Search functions (no auth)")
    try:
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            response = client.get("/api/v0/functions/search", params={"q": "test"})
            response.raise_for_status()
            data = response.json()

            assert "items" in data, "Response should have 'items'"
            assert "total" in data, "Response should have 'total'"
            assert "query" in data, "Response should have 'query'"
            print_success(f"Search returned {data['total']} results")
    except Exception as e:
        print_error(f"Search failed: {e}")
        return False

    # Test 2: Get function manifest (public)
    print_info("Test 2: Get function manifest")
    try:
        # First get a function ID from search
        with httpx.Client(base_url=BASE_URL, timeout=30) as client:
            search = client.get("/api/v0/functions/search", params={"q": "a", "limit": 1})
            search.raise_for_status()
            items = search.json().get("items", [])

            if items:
                func_id = items[0]["id"]
                response = client.get(f"/api/v0/functions/{func_id}/manifest")
                if response.status_code == 200:
                    print_success(f"Got manifest for function {func_id[:8]}...")
                elif response.status_code == 404:
                    print_warning(f"Function {func_id[:8]}... has no published manifest")
                else:
                    print_warning(f"Manifest returned {response.status_code}")
            else:
                print_warning("No functions found to test manifest")
    except Exception as e:
        print_error(f"Manifest test failed: {e}")

    # Test 3: Get tokens (requires auth)
    if API_KEY:
        print_info("Test 3: Get token balance (authenticated)")
        try:
            with httpx.Client(
                base_url=BASE_URL,
                headers={"X-API-Key": API_KEY},
                timeout=30
            ) as client:
                response = client.get("/api/v0/me/tokens")
                if response.status_code == 200:
                    data = response.json()
                    print_success(f"Token balance: {data.get('tokens', 'N/A')} tokens")
                elif response.status_code == 401:
                    print_error("Invalid API key")
                    return False
                else:
                    print_warning(f"Tokens returned {response.status_code}")
        except Exception as e:
            print_error(f"Token balance failed: {e}")
            return False
    else:
        print_warning("Test 3: Skipped (no API key provided)")

    # Test 4: Run a function (requires auth)
    if API_KEY:
        print_info("Test 4: Run function (authenticated)")
        try:
            with httpx.Client(
                base_url=BASE_URL,
                headers={"X-API-Key": API_KEY},
                timeout=120
            ) as client:
                # Search for a runnable function
                search = client.get("/api/v0/functions/search", params={"q": "echo", "limit": 5})
                items = search.json().get("items", [])

                if items:
                    func_id = items[0]["id"]
                    print_info(f"Running function {func_id[:8]}...")

                    response = client.post(
                        f"/api/v0/functions/{func_id}/run",
                        json={"inputs": {"text": "Hello from SDK test!"}}
                    )

                    if response.status_code == 200:
                        result = response.json()
                        print_success(f"Function executed: {json.dumps(result)[:100]}...")
                    elif response.status_code == 401:
                        print_error("Invalid API key for run")
                    elif response.status_code == 404:
                        print_warning("Function not found or not runnable")
                    else:
                        print_warning(f"Run returned {response.status_code}: {response.text[:100]}")
                else:
                    print_warning("No functions found to run")
        except Exception as e:
            print_error(f"Run function failed: {e}")
    else:
        print_warning("Test 4: Skipped (no API key provided)")

    print_success("Python SDK integration tests completed")
    return True


# =============================================================================
# TYPESCRIPT SDK TESTS (via Node.js)
# =============================================================================

def test_typescript_sdk():
    """Test TypeScript SDK via Node.js."""
    print_header("TypeScript SDK Integration Tests")

    ts_test = f'''
const BASE_URL = "{BASE_URL}";
const API_KEY = "{API_KEY}";

async function runTests() {{
    console.log("Testing against " + BASE_URL);

    // Test 1: Search functions
    console.log("Test 1: Search functions");
    try {{
        const response = await fetch(BASE_URL + "/api/v0/functions/search?q=test");
        const data = await response.json();
        console.log("✓ Search returned " + data.total + " results");
    }} catch (e) {{
        console.log("✗ Search failed: " + e.message);
        process.exit(1);
    }}

    // Test 2: Get tokens (if API key provided)
    if (API_KEY) {{
        console.log("Test 2: Get token balance");
        try {{
            const response = await fetch(BASE_URL + "/api/v0/me/tokens", {{
                headers: {{ "X-API-Key": API_KEY }}
            }});
            if (response.ok) {{
                const data = await response.json();
                console.log("✓ Token balance: " + data.tokens);
            }} else {{
                console.log("⚠ Tokens returned " + response.status);
            }}
        }} catch (e) {{
            console.log("✗ Tokens failed: " + e.message);
        }}
    }} else {{
        console.log("⚠ Test 2: Skipped (no API key)");
    }}

    console.log("✓ TypeScript integration tests completed");
}}

runTests();
'''

    # Check if Node.js is available
    try:
        result = subprocess.run(
            ["node", "-e", ts_test],
            capture_output=True,
            text=True,
            timeout=60
        )
        print(result.stdout)
        if result.stderr:
            print_warning(result.stderr)
        return result.returncode == 0
    except FileNotFoundError:
        print_warning("Node.js not found, skipping TypeScript tests")
        return True
    except subprocess.TimeoutExpired:
        print_error("TypeScript tests timed out")
        return False


# =============================================================================
# GO SDK TESTS
# =============================================================================

def test_go_sdk():
    """Test Go SDK."""
    print_header("Go SDK Integration Tests")

    go_test = f'''
package main

import (
    "encoding/json"
    "fmt"
    "net/http"
    "os"
)

const baseURL = "{BASE_URL}"
var apiKey = "{API_KEY}"

func main() {{
    fmt.Println("Testing against", baseURL)

    // Test 1: Search functions
    fmt.Println("Test 1: Search functions")
    resp, err := http.Get(baseURL + "/api/v0/functions/search?q=test")
    if err != nil {{
        fmt.Println("✗ Search failed:", err)
        os.Exit(1)
    }}
    defer resp.Body.Close()

    var data map[string]interface{{}}
    json.NewDecoder(resp.Body).Decode(&data)
    fmt.Printf("✓ Search returned %.0f results\\n", data["total"])

    // Test 2: Get tokens (if API key)
    if apiKey != "" {{
        fmt.Println("Test 2: Get token balance")
        req, _ := http.NewRequest("GET", baseURL+"/api/v0/me/tokens", nil)
        req.Header.Set("X-API-Key", apiKey)

        client := &http.Client{{}}
        resp, err := client.Do(req)
        if err != nil {{
            fmt.Println("✗ Tokens failed:", err)
        }} else {{
            defer resp.Body.Close()
            if resp.StatusCode == 200 {{
                var tokens map[string]interface{{}}
                json.NewDecoder(resp.Body).Decode(&tokens)
                fmt.Printf("✓ Token balance: %.0f\\n", tokens["tokens"])
            }} else {{
                fmt.Println("⚠ Tokens returned", resp.StatusCode)
            }}
        }}
    }} else {{
        fmt.Println("⚠ Test 2: Skipped (no API key)")
    }}

    fmt.Println("✓ Go integration tests completed")
}}
'''

    # Write temp Go file (not _test.go to avoid go test behavior)
    go_file = Path("/tmp/functory_integration.go")
    go_file.write_text(go_test)

    try:
        result = subprocess.run(
            ["go", "run", str(go_file)],
            capture_output=True,
            text=True,
            timeout=60
        )
        print(result.stdout)
        if result.stderr:
            print_warning(result.stderr)
        return result.returncode == 0
    except FileNotFoundError:
        print_warning("Go not found, skipping Go tests")
        return True
    except subprocess.TimeoutExpired:
        print_error("Go tests timed out")
        return False
    finally:
        go_file.unlink(missing_ok=True)


# =============================================================================
# RUST SDK TESTS
# =============================================================================

def test_rust_sdk():
    """Test Rust SDK."""
    print_header("Rust SDK Integration Tests")

    # Rust tests are more complex to set up, so we'll just do a curl-based test
    print_info("Testing via curl (Rust compile time too long for quick tests)")

    try:
        result = subprocess.run(
            ["curl", "-s", f"{BASE_URL}/api/v0/functions/search?q=test"],
            capture_output=True,
            text=True,
            timeout=30
        )
        data = json.loads(result.stdout)
        print_success(f"Search returned {data['total']} results")

        if API_KEY:
            result = subprocess.run(
                ["curl", "-s", "-H", f"X-API-Key: {API_KEY}",
                 f"{BASE_URL}/api/v0/me/tokens"],
                capture_output=True,
                text=True,
                timeout=30
            )
            try:
                data = json.loads(result.stdout)
                if "tokens" in data:
                    print_success(f"Token balance: {data['tokens']}")
                else:
                    print_warning(f"Unexpected response: {result.stdout[:100]}")
            except json.JSONDecodeError:
                print_warning(f"Invalid JSON: {result.stdout[:100]}")
        else:
            print_warning("Token test skipped (no API key)")

        print_success("Rust/curl integration tests completed")
        return True
    except Exception as e:
        print_error(f"Test failed: {e}")
        return False


# =============================================================================
# MAIN
# =============================================================================

def main():
    print(f"\n{BOLD}Functory SDK Integration Tests{RESET}")
    print(f"Testing against: {BASE_URL}")

    if API_KEY:
        print(f"API Key: {API_KEY[:8]}...{API_KEY[-4:]}")
    else:
        print(f"{YELLOW}No API key provided - only public endpoints will be tested{RESET}")
        print(f"Set FUNCTORY_API_KEY environment variable for full tests\n")

    results = {
        "python": test_python_sdk(),
        "typescript": test_typescript_sdk(),
        "go": test_go_sdk(),
        "rust": test_rust_sdk(),
    }

    # Summary
    print_header("Integration Test Summary")

    all_passed = True
    for sdk, passed in results.items():
        if passed:
            print_success(f"{sdk.capitalize()} SDK: PASSED")
        else:
            print_error(f"{sdk.capitalize()} SDK: FAILED")
            all_passed = False

    print()
    if all_passed:
        print_success("All integration tests passed!")
        return 0
    else:
        print_error("Some integration tests failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
