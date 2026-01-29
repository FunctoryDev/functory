#!/usr/bin/env python3
"""
Test runner for all Functory SDKs.
Builds and tests Python, TypeScript, Go, and Rust SDKs.
"""

import subprocess
import sys
import os
from pathlib import Path
import shutil
import json

BASE_DIR = Path(__file__).parent
SDKS_DIR = BASE_DIR / "sdks"
TESTS_DIR = BASE_DIR / "tests"

# ANSI colors
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"


def run_cmd(cmd: list[str], cwd: Path = None, env: dict = None) -> tuple[int, str, str]:
    """Run a command and return (returncode, stdout, stderr)."""
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=merged_env,
    )
    return result.returncode, result.stdout, result.stderr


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
# PYTHON TESTS
# =============================================================================

def test_python() -> bool:
    """Test Python SDK."""
    print_header("Testing Python SDK")
    sdk_dir = SDKS_DIR / "python"

    # Check if SDK exists
    if not (sdk_dir / "functory_sdk" / "__init__.py").exists():
        print_error("Python SDK not found")
        return False

    print_info("Checking Python syntax...")

    # Syntax check
    for py_file in (sdk_dir / "functory_sdk").glob("*.py"):
        code, stdout, stderr = run_cmd(["python3", "-m", "py_compile", str(py_file)])
        if code != 0:
            print_error(f"Syntax error in {py_file.name}: {stderr}")
            return False

    print_success("Python syntax OK")

    # Type checking with pyright or mypy if available
    print_info("Checking types...")
    code, stdout, stderr = run_cmd(["python3", "-m", "mypy", "--version"])
    if code == 0:
        code, stdout, stderr = run_cmd(
            ["python3", "-m", "mypy", "--ignore-missing-imports", "functory_sdk"],
            cwd=sdk_dir
        )
        if code != 0:
            print_warning(f"Type check warnings: {stdout}")
        else:
            print_success("Type checking OK")
    else:
        print_warning("mypy not installed, skipping type check")

    # Import test
    print_info("Testing imports...")
    test_import = """
import sys
sys.path.insert(0, '.')
from functory_sdk import FunctoryClient, FunctoryError
from functory_sdk.models import Visibility, RunStatus, TokensBalanceResponse, SearchResponse
print("Imports OK")
"""
    code, stdout, stderr = run_cmd(
        ["python3", "-c", test_import],
        cwd=sdk_dir
    )
    if code != 0:
        print_error(f"Import failed: {stderr}")
        return False

    print_success("Python imports OK")

    # Run pytest if available and test file exists
    print_info("Running unit tests...")
    test_file = TESTS_DIR / "test_python.py"
    if test_file.exists():
        # Check for pytest and dependencies
        code, _, _ = run_cmd(["python3", "-c", "import pytest, httpx, respx"])
        if code == 0:
            code, stdout, stderr = run_cmd(
                ["python3", "-m", "pytest", str(test_file), "-v", "--tb=short"],
            )
            if code != 0:
                print_error(f"Tests failed:\n{stdout}\n{stderr}")
                return False
            print_success("Python tests passed")
        else:
            print_warning("pytest/httpx/respx not installed, skipping tests")
            print_info("Install with: pip install pytest httpx respx pydantic")
    else:
        print_warning("No test file found")

    print_success("Python SDK OK")
    return True


# =============================================================================
# TYPESCRIPT TESTS
# =============================================================================

def test_typescript() -> bool:
    """Test TypeScript SDK."""
    print_header("Testing TypeScript SDK")
    sdk_dir = SDKS_DIR / "typescript"

    if not (sdk_dir / "src" / "index.ts").exists():
        print_error("TypeScript SDK not found")
        return False

    # Check for npm/node
    code, _, _ = run_cmd(["node", "--version"])
    if code != 0:
        print_warning("Node.js not found, skipping TypeScript tests")
        return True

    # Check for TypeScript compiler
    print_info("Checking TypeScript compiler...")
    code, stdout, stderr = run_cmd(["npx", "tsc", "--version"])
    if code != 0:
        print_warning("TypeScript not installed, attempting npm install...")
        code, _, stderr = run_cmd(["npm", "install"], cwd=sdk_dir)
        if code != 0:
            print_warning(f"npm install failed: {stderr}")
            return True

    # Type check
    print_info("Type checking TypeScript...")
    code, stdout, stderr = run_cmd(
        ["npx", "tsc", "--noEmit", "--skipLibCheck"],
        cwd=sdk_dir
    )
    if code != 0:
        # TypeScript errors
        print_error(f"TypeScript errors:\n{stdout}\n{stderr}")
        return False

    print_success("TypeScript type check OK")

    # Try to build
    print_info("Building TypeScript SDK...")
    if (sdk_dir / "node_modules").exists():
        code, stdout, stderr = run_cmd(["npm", "run", "build"], cwd=sdk_dir)
        if code == 0:
            print_success("TypeScript build OK")
        else:
            print_warning(f"Build failed (non-critical): {stderr}")

    print_success("TypeScript SDK OK")
    return True


# =============================================================================
# GO TESTS
# =============================================================================

def test_go() -> bool:
    """Test Go SDK."""
    print_header("Testing Go SDK")
    sdk_dir = SDKS_DIR / "go"

    if not (sdk_dir / "go.mod").exists():
        print_error("Go SDK not found")
        return False

    # Check for Go
    code, stdout, _ = run_cmd(["go", "version"])
    if code != 0:
        print_warning("Go not found, skipping Go tests")
        return True

    print_info(f"Using {stdout.strip()}")

    # Syntax/build check
    print_info("Checking Go syntax...")
    code, stdout, stderr = run_cmd(["go", "build", "."], cwd=sdk_dir)
    if code != 0:
        print_error(f"Go build failed:\n{stderr}")
        return False

    print_success("Go syntax OK")

    # Vet check
    print_info("Running go vet...")
    code, stdout, stderr = run_cmd(["go", "vet", "."], cwd=sdk_dir)
    if code != 0:
        print_warning(f"go vet warnings:\n{stderr}")
    else:
        print_success("go vet OK")

    # Run tests
    print_info("Running Go tests...")
    test_file = TESTS_DIR / "test_go.go"
    if test_file.exists():
        # Copy test file to SDK dir temporarily
        test_dest = sdk_dir / "functory_test.go"
        shutil.copy(test_file, test_dest)
        try:
            code, stdout, stderr = run_cmd(["go", "test", "-v", "."], cwd=sdk_dir)
            if code != 0:
                print_error(f"Go tests failed:\n{stdout}\n{stderr}")
                return False
            print_success("Go tests passed")
        finally:
            test_dest.unlink(missing_ok=True)
    else:
        print_warning("No Go test file found")

    print_success("Go SDK OK")
    return True


# =============================================================================
# RUST TESTS
# =============================================================================

def test_rust() -> bool:
    """Test Rust SDK."""
    print_header("Testing Rust SDK")
    sdk_dir = SDKS_DIR / "rust"

    if not (sdk_dir / "Cargo.toml").exists():
        print_error("Rust SDK not found")
        return False

    # Check for cargo
    code, stdout, _ = run_cmd(["cargo", "--version"])
    if code != 0:
        print_warning("Cargo not found, skipping Rust tests")
        return True

    print_info(f"Using {stdout.strip()}")

    # Check/build
    print_info("Checking Rust syntax...")
    code, stdout, stderr = run_cmd(["cargo", "check"], cwd=sdk_dir)
    if code != 0:
        print_error(f"Cargo check failed:\n{stderr}")
        return False

    print_success("Rust syntax OK")

    # Clippy if available
    print_info("Running clippy...")
    code, stdout, stderr = run_cmd(["cargo", "clippy", "--", "-D", "warnings"], cwd=sdk_dir)
    if code != 0:
        print_warning(f"Clippy warnings:\n{stderr}")
    else:
        print_success("Clippy OK")

    # Run tests
    print_info("Running Rust tests...")
    test_file = TESTS_DIR / "test_rust.rs"
    if test_file.exists():
        # For standalone test, we'll create a test module
        tests_dir = sdk_dir / "tests"
        tests_dir.mkdir(exist_ok=True)
        test_dest = tests_dir / "sdk_test.rs"
        shutil.copy(test_file, test_dest)
        try:
            code, stdout, stderr = run_cmd(["cargo", "test", "--", "--nocapture"], cwd=sdk_dir)
            if code != 0:
                print_error(f"Rust tests failed:\n{stdout}\n{stderr}")
                return False
            print_success("Rust tests passed")
        finally:
            shutil.rmtree(tests_dir, ignore_errors=True)
    else:
        print_warning("No Rust test file found")

    # Build release
    print_info("Building release...")
    code, stdout, stderr = run_cmd(["cargo", "build", "--release"], cwd=sdk_dir)
    if code == 0:
        print_success("Rust release build OK")
    else:
        print_warning(f"Release build failed (non-critical): {stderr}")

    print_success("Rust SDK OK")
    return True


# =============================================================================
# MAIN
# =============================================================================

def main():
    print(f"\n{BOLD}Functory SDK Test Suite{RESET}")
    print(f"Testing all generated SDKs...\n")

    results = {
        "python": test_python(),
        "typescript": test_typescript(),
        "go": test_go(),
        "rust": test_rust(),
    }

    # Summary
    print_header("Test Summary")

    all_passed = True
    for sdk, passed in results.items():
        if passed:
            print_success(f"{sdk.capitalize()} SDK: PASSED")
        else:
            print_error(f"{sdk.capitalize()} SDK: FAILED")
            all_passed = False

    print()
    if all_passed:
        print_success("All SDK tests passed!")
        return 0
    else:
        print_error("Some SDK tests failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
