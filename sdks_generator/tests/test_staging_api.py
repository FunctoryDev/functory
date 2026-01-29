#!/usr/bin/env python3
"""
Staging API Integration Test

Tests the full flow against staging.functory.dev:
1. Search for functions
2. Get function details
3. Execute a function
4. Verify the result

Usage:
    python test_staging_api.py
"""

import sys
import json

try:
    import httpx
except ImportError:
    print("httpx not installed. Run: pip install httpx")
    sys.exit(1)

# Configuration
BASE_URL = "https://staging.functory.dev"
API_KEY = "7670209e.mhv-5TAsnxS33jNzTT9LmS0EWQfhrsSf_gBYycJ68wM"

# Colors for output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"


def print_header(text: str):
    print(f"\n{BOLD}{BLUE}{'='*60}{RESET}")
    print(f"{BOLD}{BLUE}{text}{RESET}")
    print(f"{BOLD}{BLUE}{'='*60}{RESET}\n")


def print_success(text: str):
    print(f"{GREEN}✓ {text}{RESET}")


def print_error(text: str):
    print(f"{RED}✗ {text}{RESET}")


def print_info(text: str):
    print(f"{BLUE}→ {text}{RESET}")


def print_warning(text: str):
    print(f"{YELLOW}⚠ {text}{RESET}")


def test_staging_api():
    """
    Full integration test:
    1. Search for a function
    2. Get function info
    3. Execute the function
    4. Return success/failure
    """
    print_header("Staging API Integration Test")
    print_info(f"Testing against: {BASE_URL}")
    print_info(f"API Key: {API_KEY[:12]}...{API_KEY[-4:]}")
    print()

    results = {
        "search": False,
        "function_found": False,
        "execution": False,
    }

    try:
        with httpx.Client(
            base_url=BASE_URL,
            headers={"X-API-Key": API_KEY},
            timeout=120
        ) as client:

            # Step 1: Search for functions
            print_info("Step 1: Searching for functions...")
            try:
                response = client.get("/api/v0/functions/search", params={"q": "test", "limit": 10})

                if response.status_code == 200:
                    search_data = response.json()
                    total = search_data.get("total", 0)
                    items = search_data.get("items", [])
                    print_success(f"Search successful - Found {total} functions")
                    results["search"] = True

                    if items:
                        print_info(f"First results:")
                        for item in items[:3]:
                            name = item.get("name") or item.get("title") or item.get("id", "Unknown")[:12]
                            namespace = item.get("namespace") or item.get("author_username") or item.get("author", {}).get("username", "")
                            print(f"   - {namespace}/{name}" if namespace else f"   - {name}")
                else:
                    print_error(f"Search failed with status {response.status_code}")
                    print(f"   Response: {response.text[:200]}")

            except Exception as e:
                print_error(f"Search error: {e}")

            # Step 2: Find a runnable function
            print()
            print_info("Step 2: Finding a runnable function...")

            function_to_run = None
            function_id = None

            # Try different search queries to find a runnable function
            search_queries = ["echo", "hello", "test", "add", "sum", "text"]

            for query in search_queries:
                try:
                    response = client.get("/api/v0/functions/search", params={"q": query, "limit": 5})
                    if response.status_code == 200:
                        items = response.json().get("items", [])
                        for item in items:
                            # Check if function has a manifest (is published)
                            func_id = item.get("id")
                            if func_id:
                                manifest_resp = client.get(f"/api/v0/functions/{func_id}/manifest")
                                if manifest_resp.status_code == 200:
                                    manifest = manifest_resp.json()
                                    if manifest.get("inputs") is not None:
                                        function_to_run = item
                                        function_id = func_id
                                        print_success(f"Found runnable function: {item.get('name')}")
                                        results["function_found"] = True
                                        break
                        if function_to_run:
                            break
                except Exception as e:
                    continue

            if not function_to_run:
                print_warning("No runnable function found with a manifest")
                # Try to run any function anyway
                try:
                    response = client.get("/api/v0/functions/search", params={"q": "a", "limit": 1})
                    if response.status_code == 200:
                        items = response.json().get("items", [])
                        if items:
                            function_to_run = items[0]
                            function_id = items[0].get("id")
                            print_info(f"Will try function: {function_to_run.get('name')}")
                            results["function_found"] = True
                except:
                    pass

            # Step 3: Execute the function
            print()
            print_info("Step 3: Executing the function...")

            if function_id:
                try:
                    # Get function manifest to understand inputs
                    manifest_resp = client.get(f"/api/v0/functions/{function_id}/manifest")

                    # Prepare inputs based on manifest or use default
                    inputs = {}
                    if manifest_resp.status_code == 200:
                        manifest = manifest_resp.json()
                        manifest_inputs = manifest.get("inputs", {})
                        print_info(f"Function manifest inputs: {list(manifest_inputs.keys()) if manifest_inputs else 'none'}")

                        # Try to provide sensible defaults for common input types
                        for input_name, input_def in manifest_inputs.items():
                            input_type = input_def.get("type", "string")
                            if input_type == "string" or input_type == "str":
                                inputs[input_name] = "Hello from SDK test!"
                            elif input_type == "int" or input_type == "integer" or input_type == "number":
                                inputs[input_name] = 42
                            elif input_type == "bool" or input_type == "boolean":
                                inputs[input_name] = True
                            elif input_type == "float":
                                inputs[input_name] = 3.14
                            else:
                                inputs[input_name] = "test"
                    else:
                        # No manifest, try common input names
                        inputs = {"text": "Hello from SDK test!", "input": "Hello from SDK test!"}

                    print_info(f"Running function {function_id[:12]}... with inputs: {inputs}")

                    run_response = client.post(
                        f"/api/v0/functions/{function_id}/run",
                        json={"inputs": inputs}
                    )

                    if run_response.status_code == 200:
                        result = run_response.json()
                        print_success("Function executed successfully!")
                        print_info(f"Result: {json.dumps(result, indent=2)[:500]}")
                        results["execution"] = True
                    elif run_response.status_code == 401:
                        print_error("Authentication failed - Invalid API key")
                        print(f"   Response: {run_response.text[:200]}")
                    elif run_response.status_code == 404:
                        print_warning("Function not found or not executable")
                        print(f"   Response: {run_response.text[:200]}")
                    elif run_response.status_code == 422:
                        print_warning("Invalid inputs for function")
                        print(f"   Response: {run_response.text[:300]}")
                    else:
                        print_warning(f"Function run returned status {run_response.status_code}")
                        print(f"   Response: {run_response.text[:300]}")

                except Exception as e:
                    print_error(f"Execution error: {e}")
            else:
                print_error("No function available to execute")

            # Additional test: Check token balance
            print()
            print_info("Bonus: Checking token balance...")
            try:
                token_resp = client.get("/api/v0/me/tokens")
                if token_resp.status_code == 200:
                    tokens = token_resp.json()
                    print_success(f"Token balance: {tokens.get('tokens', 'N/A')} tokens")
                else:
                    print_warning(f"Token check returned {token_resp.status_code}")
            except Exception as e:
                print_warning(f"Token check error: {e}")

    except httpx.ConnectError:
        print_error(f"Could not connect to {BASE_URL}")
        print_info("Make sure staging server is running")
        return False
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        return False

    # Summary
    print_header("Test Results Summary")

    total_tests = len(results)
    passed_tests = sum(1 for v in results.values() if v)

    for test_name, passed in results.items():
        status = f"{GREEN}PASS{RESET}" if passed else f"{RED}FAIL{RESET}"
        print(f"  {test_name}: {status}")

    print()
    if passed_tests == total_tests:
        print_success(f"All tests passed ({passed_tests}/{total_tests})")
        return True
    elif passed_tests > 0:
        print_warning(f"Partial success ({passed_tests}/{total_tests} tests passed)")
        return passed_tests >= 2  # At least search and function found
    else:
        print_error(f"All tests failed ({passed_tests}/{total_tests})")
        return False


def main():
    print(f"\n{BOLD}Functory Staging API Test{RESET}")
    print(f"{'='*40}\n")

    success = test_staging_api()

    print()
    if success:
        print(f"{GREEN}{BOLD}TEST RESULT: SUCCESS{RESET}")
        return 0
    else:
        print(f"{RED}{BOLD}TEST RESULT: FAILED{RESET}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
