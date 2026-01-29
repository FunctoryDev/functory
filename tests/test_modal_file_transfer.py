#!/usr/bin/env python3
"""
Test script for Modal file transfer functionality.
Tests that FilePath parameters are correctly uploaded, transferred to Modal,
and made accessible to user code.

Usage:
    python tests/test_modal_file_transfer.py --api-key <API_KEY> --base-url https://staging.functory.dev

This script:
1. Uploads a test file to the server
2. Submits a function execution that uses FilePath
3. Verifies the file was correctly transferred and read
"""

import argparse
import base64
import json
import os
import sys
import time
import requests
from pathlib import Path


def log(msg: str):
    """Print with timestamp."""
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def upload_file(base_url: str, api_key: str, file_content: bytes, filename: str) -> str:
    """
    Upload a file and return its logical path (tmp/...).
    """
    log(f"Uploading file: {filename} ({len(file_content)} bytes)")

    # Step 1: Initiate upload session
    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}

    # Create upload session
    resp = requests.post(
        f"{base_url}/api/upload/initiate",
        headers=headers,
        json={
            "filename": filename,
            "size": len(file_content),
            "content_type": "image/png",
            "visibility": "private",
            "bucket": "tmp",
        }
    )

    if resp.status_code != 200:
        log(f"ERROR: Initiate upload failed: {resp.status_code} - {resp.text}")
        raise Exception(f"Upload initiation failed: {resp.text}")

    data = resp.json()
    upload_url = data.get("upload_url") or data.get("presigned_url")
    session_id = data.get("session_id") or data.get("upload_session_id")
    object_key = data.get("object_key")
    bucket = data.get("bucket", "tmp")

    log(f"Upload session created: session_id={session_id}, object_key={object_key}")

    # Step 2: Upload the file content
    if upload_url:
        log(f"Uploading to presigned URL...")
        upload_resp = requests.put(upload_url, data=file_content, headers={"Content-Type": "image/png"})
        if upload_resp.status_code not in (200, 204):
            log(f"ERROR: File upload failed: {upload_resp.status_code} - {upload_resp.text}")
            raise Exception(f"File upload failed: {upload_resp.text}")
    else:
        # Alternative: upload via API
        log(f"Uploading via API...")
        upload_resp = requests.post(
            f"{base_url}/api/upload/chunk",
            headers=headers,
            json={
                "session_id": session_id,
                "chunk_b64": base64.b64encode(file_content).decode("ascii"),
                "chunk_index": 0,
            }
        )
        if upload_resp.status_code != 200:
            raise Exception(f"Chunk upload failed: {upload_resp.text}")

    # Step 3: Complete the upload
    log(f"Completing upload...")
    complete_resp = requests.post(
        f"{base_url}/api/upload/complete",
        headers=headers,
        json={"session_id": session_id}
    )

    if complete_resp.status_code != 200:
        log(f"WARNING: Complete upload returned {complete_resp.status_code}: {complete_resp.text}")

    # Construct the logical path
    logical_path = f"{bucket}/{object_key}" if object_key else f"tmp/{session_id}"
    log(f"File uploaded successfully. Logical path: {logical_path}")

    return logical_path


def submit_function_with_filepath(
    base_url: str,
    api_key: str,
    file_path: str,
    executor: str = "modal"
) -> dict:
    """
    Submit a function that reads a FilePath and returns its content info.
    """
    log(f"Submitting function execution with FilePath: {file_path}")

    # Python code that reads the file
    code = '''from pathlib import Path

def main(image: FilePath) -> str:
    """
    Test function that reads a FilePath and returns info about it.
    """
    print(f"🔍 Received FilePath: {image}")
    print(f"📂 Type: {type(image)}")

    # Check if it's a Path object or string
    if hasattr(image, 'exists'):
        path = image
    else:
        path = Path(image)

    print(f"📁 Path object: {path}")
    print(f"❓ Exists: {path.exists()}")

    if path.exists():
        size = path.stat().st_size
        print(f"📊 Size: {size} bytes")

        # Read first 100 bytes to verify content
        with open(path, 'rb') as f:
            head = f.read(100)
        print(f"📝 First 100 bytes (hex): {head[:50].hex()}...")

        return f"SUCCESS: File exists at {path}, size={size} bytes"
    else:
        return f"ERROR: File does not exist at {path}"
'''

    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}

    payload = {
        "code": code,
        "entrypoint": "main.py",
        "only_main": True,
        "main_args": [],
        "main_kwargs": {"image": file_path},
        "pyver": "3.11",
        "reqs": "",  # No extra requirements
        "executor": executor,
    }

    log(f"Submitting to {base_url}/api/gateway/submit with executor={executor}")
    log(f"main_kwargs: {json.dumps(payload['main_kwargs'], indent=2)}")

    resp = requests.post(
        f"{base_url}/api/gateway/submit",
        headers=headers,
        json=payload,
        params={"stream": "true"},  # Use streaming to see logs
        stream=True,
    )

    if resp.status_code != 200:
        log(f"ERROR: Submit failed: {resp.status_code}")
        try:
            log(f"Response: {resp.text[:1000]}")
        except:
            pass
        raise Exception(f"Submit failed: {resp.status_code}")

    # Parse SSE events
    logs = []
    result = None
    run_id = None

    log("Streaming response...")
    for line in resp.iter_lines():
        if not line:
            continue
        line = line.decode("utf-8")

        if line.startswith("data: "):
            data_str = line[6:]
            try:
                event = json.loads(data_str)
                event_type = event.get("type")

                if event_type == "init":
                    run_id = event.get("run_id")
                    log(f"Run started: {run_id}")
                elif event_type == "log":
                    log_line = event.get("line", event.get("msg", ""))
                    logs.append(log_line)
                    print(f"  [LOG] {log_line}")
                elif event_type == "stage":
                    stage = event.get("stage")
                    log(f"Stage: {stage}")
                elif event_type == "result" or event_type == "final":
                    result = event.get("result", event)
                    log(f"Result received")
                elif event_type == "error":
                    error = event.get("error", event.get("message", str(event)))
                    log(f"ERROR: {error}")
                    result = {"ok": False, "error": error}
            except json.JSONDecodeError:
                log(f"Non-JSON line: {line[:100]}")

    return {
        "run_id": run_id,
        "logs": logs,
        "result": result,
    }


def create_test_image() -> bytes:
    """
    Create a minimal valid PNG image for testing.
    """
    # Minimal 1x1 red PNG
    png_data = bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # PNG signature
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,  # IHDR chunk
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,  # 1x1 dimensions
        0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
        0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,  # IDAT chunk
        0x54, 0x08, 0xD7, 0x63, 0xF8, 0xFF, 0xFF, 0x3F,
        0x00, 0x05, 0xFE, 0x02, 0xFE, 0xDC, 0xCC, 0x59,
        0xE7, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E,  # IEND chunk
        0x44, 0xAE, 0x42, 0x60, 0x82,
    ])
    return png_data


def test_file_transfer_simple(base_url: str, api_key: str, executor: str = "modal"):
    """
    Simple test: upload a file, then execute a function that reads it.
    """
    log("=" * 60)
    log("TEST: Simple FilePath transfer to Modal")
    log("=" * 60)

    # Create test image
    test_content = create_test_image()
    filename = "test_image_" + str(int(time.time())) + ".png"

    # Upload file
    try:
        logical_path = upload_file(base_url, api_key, test_content, filename)
    except Exception as e:
        log(f"ERROR uploading file: {e}")
        return False

    # Submit function
    try:
        result = submit_function_with_filepath(base_url, api_key, logical_path, executor=executor)
    except Exception as e:
        log(f"ERROR submitting function: {e}")
        return False

    # Analyze result
    log("=" * 60)
    log("RESULTS:")
    log(f"Run ID: {result.get('run_id')}")
    log(f"Logs ({len(result.get('logs', []))} lines):")
    for line in result.get('logs', []):
        log(f"  {line}")

    final_result = result.get('result')
    if final_result:
        log(f"Result: {json.dumps(final_result, indent=2, default=str)[:500]}")

        # Check if successful
        if isinstance(final_result, dict):
            ok = final_result.get('ok', False)
            func_return = final_result.get('meta', {}).get('function_return', '')
            if ok and 'SUCCESS' in str(func_return):
                log("✅ TEST PASSED: File was successfully transferred and read!")
                return True
            else:
                log(f"❌ TEST FAILED: {final_result.get('error', func_return)}")
                return False
        elif isinstance(final_result, str) and 'SUCCESS' in final_result:
            log("✅ TEST PASSED: File was successfully transferred and read!")
            return True

    log("❌ TEST FAILED: Unexpected result format")
    return False


def test_file_resolve_endpoint(base_url: str, api_key: str, file_path: str):
    """
    Test the /files/resolve endpoint directly.
    """
    log("=" * 60)
    log("TEST: /files/resolve endpoint")
    log("=" * 60)

    headers = {"X-API-Key": api_key}

    # Test mode=dl
    log(f"Testing resolve with mode=dl for path: {file_path}")
    resp = requests.get(
        f"{base_url}/api/files/resolve",
        headers=headers,
        params={"path": file_path, "mode": "dl"}
    )

    log(f"Response status: {resp.status_code}")
    log(f"Response: {resp.text[:500]}")

    if resp.status_code == 200:
        data = resp.json()
        url = data.get("url", "")
        log(f"Resolved URL: {url}")

        if url:
            # Try to fetch the URL
            if url.startswith("/"):
                full_url = f"{base_url}{url}"
            else:
                full_url = url
            log(f"Fetching: {full_url}")

            fetch_resp = requests.get(full_url, timeout=30)
            log(f"Fetch status: {fetch_resp.status_code}")
            log(f"Content length: {len(fetch_resp.content)} bytes")

            if fetch_resp.status_code == 200:
                log("✅ File resolve and fetch successful!")
                return True

    log("❌ File resolve failed")
    return False


def main():
    parser = argparse.ArgumentParser(description="Test Modal file transfer")
    parser.add_argument("--api-key", required=True, help="API key for authentication")
    parser.add_argument("--base-url", default="https://staging.functory.dev", help="Base URL of the API")
    parser.add_argument("--executor", default="modal", choices=["modal", "cluster"], help="Executor to use")
    parser.add_argument("--test-resolve", help="Test resolve endpoint with this file path")
    parser.add_argument("--file-path", help="Use existing file path instead of uploading")

    args = parser.parse_args()

    log(f"Using base URL: {args.base_url}")
    log(f"Using executor: {args.executor}")

    # Test resolve endpoint if requested
    if args.test_resolve:
        success = test_file_resolve_endpoint(args.base_url, args.api_key, args.test_resolve)
        sys.exit(0 if success else 1)

    # If a file path is provided, use it directly
    if args.file_path:
        log(f"Using provided file path: {args.file_path}")
        try:
            result = submit_function_with_filepath(args.base_url, args.api_key, args.file_path, executor=args.executor)
            log(f"Result: {json.dumps(result, indent=2, default=str)[:1000]}")
        except Exception as e:
            log(f"ERROR: {e}")
            sys.exit(1)
        sys.exit(0)

    # Run the simple test
    success = test_file_transfer_simple(args.base_url, args.api_key, executor=args.executor)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
