#!/usr/bin/env python3
"""
Complete test: upload a file to staging, then run a function that reads it.
"""

import requests
import json
import sys
import time
import os

# Config
BASE_URL = os.environ.get("TEST_BASE_URL", "https://staging.functory.dev")
API_KEY = os.environ.get("TEST_API_KEY", "5b330ce0.4y3jGbR_JDrrQArTABPMCglVThU2NpoU7OFTi8GQkVo")
EXECUTOR = os.environ.get("TEST_EXECUTOR", "modal")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def create_test_image():
    """Create a minimal valid PNG image for testing."""
    # Minimal 1x1 red PNG
    png_data = bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # PNG signature
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,  # IHDR chunk
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,  # 1x1
        0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
        0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,  # IDAT
        0x54, 0x08, 0xD7, 0x63, 0xF8, 0xFF, 0xFF, 0x3F,
        0x00, 0x05, 0xFE, 0x02, 0xFE, 0xDC, 0xCC, 0x59,
        0xE7, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E,  # IEND
        0x44, 0xAE, 0x42, 0x60, 0x82,
    ])
    return png_data


def upload_file_multipart(base_url, api_key, file_content, filename):
    """
    Upload a file using the multipart upload API.
    Returns the logical path (bucket/object_key).
    """
    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json"
    }

    # Step 1: Create upload session
    log(f"Creating upload session for {filename}...")
    session_resp = requests.post(
        f"{base_url}/api/files/sessions",
        headers=headers,
        json={
            "filename": filename,
            "content_type": "image/png",
            "asset_kind": "user_upload",
            "size_hint": len(file_content),
        }
    )

    if session_resp.status_code != 200:
        log(f"ERROR creating session: {session_resp.status_code} - {session_resp.text}")
        raise Exception(f"Failed to create session: {session_resp.text}")

    session_data = session_resp.json()
    session_id = session_data["session_id"]
    bucket = session_data["bucket"]
    object_key = session_data["object_key"]
    log(f"Session created: {session_id}")
    log(f"Object key: {object_key}")

    # Step 2: Get presigned URL for part upload
    log("Getting presigned URL for part 1...")
    sign_resp = requests.post(
        f"{base_url}/api/files/sessions/{session_id}/sign-part",
        headers=headers,
        params={"part_number": 1}
    )

    if sign_resp.status_code != 200:
        log(f"ERROR signing part: {sign_resp.status_code} - {sign_resp.text}")
        raise Exception(f"Failed to sign part: {sign_resp.text}")

    sign_data = sign_resp.json()
    upload_url = sign_data["url"]
    log(f"Got upload URL: {upload_url[:80]}...")

    # Step 3: Upload the file content
    log(f"Uploading {len(file_content)} bytes...")

    # The URL may be relative or absolute
    if upload_url.startswith("/"):
        full_upload_url = f"{base_url}{upload_url}"
    else:
        full_upload_url = upload_url

    upload_resp = requests.put(
        full_upload_url,
        data=file_content,
        headers={"Content-Type": "image/png"}
    )

    if upload_resp.status_code not in (200, 204):
        log(f"ERROR uploading: {upload_resp.status_code} - {upload_resp.text}")
        raise Exception(f"Failed to upload: {upload_resp.text}")

    # Get ETag from response
    etag = upload_resp.headers.get("ETag", "").strip('"')
    log(f"Upload complete, ETag: {etag}")

    # Step 4: Complete the upload
    log("Completing upload...")
    complete_resp = requests.post(
        f"{base_url}/api/files/sessions/{session_id}/complete",
        headers=headers,
        json={
            "parts": [{"PartNumber": 1, "ETag": etag}]
        }
    )

    if complete_resp.status_code != 200:
        log(f"ERROR completing: {complete_resp.status_code} - {complete_resp.text}")
        raise Exception(f"Failed to complete: {complete_resp.text}")

    complete_data = complete_resp.json()
    log(f"Upload completed: {complete_data}")

    # Return logical path
    logical_path = f"{bucket}/{object_key}"
    log(f"Logical path: {logical_path}")
    return logical_path


def run_function_with_filepath(base_url, api_key, file_path, executor="modal"):
    """
    Run a function that reads a FilePath.
    """
    log(f"Running function with FilePath: {file_path}")

    code = '''from pathlib import Path

def main(image: FilePath) -> str:
    """Test function that reads a FilePath and returns info about it."""
    print(f"🔍 Received FilePath: {image}")
    print(f"📂 Type: {type(image)}")

    if hasattr(image, "exists"):
        path = image
    else:
        path = Path(image)

    print(f"📁 Path object: {path}")
    print(f"❓ Exists: {path.exists()}")

    if path.exists():
        size = path.stat().st_size
        print(f"📊 Size: {size} bytes")
        with open(path, "rb") as f:
            head = f.read(20)
        # PNG magic bytes: 89 50 4E 47
        is_png = head[:4] == b"\\x89PNG"
        print(f"📝 First bytes (hex): {head.hex()}")
        print(f"🖼️ Is PNG: {is_png}")
        return f"SUCCESS: File exists, size={size}, is_png={is_png}"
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
        "reqs": "",
        "executor": executor,
    }

    log(f"Submitting to {base_url}/api/gateway/submit with executor={executor}")

    resp = requests.post(
        f"{base_url}/api/gateway/submit",
        headers=headers,
        json=payload,
        params={"stream": "true"},
        stream=True,
        timeout=300,
    )

    if resp.status_code != 200:
        log(f"ERROR: Submit failed: {resp.status_code} - {resp.text[:500]}")
        raise Exception(f"Submit failed: {resp.status_code}")

    # Parse SSE
    success = False
    is_png = False
    for line in resp.iter_lines():
        if not line:
            continue
        line = line.decode("utf-8")
        if line.startswith("data: "):
            try:
                event = json.loads(line[6:])
                event_type = event.get("type")
                if event_type == "log":
                    msg = event.get("line", event.get("msg", ""))
                    print(f"  [LOG] {msg}")
                    if "Is PNG: True" in msg:
                        is_png = True
                elif event_type == "stage":
                    log(f"Stage: {event.get('stage')}")
                elif event_type == "result" or event_type == "final":
                    log(f"Result received")
                    result = event.get("result", {})
                    if isinstance(result, dict):
                        func_return = result.get("meta", {}).get("function_return", "")
                        log(f"Function return: {func_return}")
                        if "SUCCESS" in str(func_return) and "is_png=True" in str(func_return):
                            success = True
                elif event_type == "error":
                    log(f"ERROR: {event.get('error', event.get('message', str(event)))}")
                elif event_type == "init":
                    log(f"Run started: {event.get('run_id')}")
            except json.JSONDecodeError:
                pass

    return success


def main():
    log("=" * 60)
    log("TEST: Upload file and run function with FilePath")
    log(f"Base URL: {BASE_URL}")
    log(f"Executor: {EXECUTOR}")
    log("=" * 60)

    # Create test image
    test_content = create_test_image()
    filename = f"test_image_{int(time.time())}.png"
    log(f"Test file: {filename} ({len(test_content)} bytes)")

    # Upload
    try:
        logical_path = upload_file_multipart(BASE_URL, API_KEY, test_content, filename)
    except Exception as e:
        log(f"UPLOAD FAILED: {e}")
        return 1

    # Run function
    try:
        success = run_function_with_filepath(BASE_URL, API_KEY, logical_path, EXECUTOR)
    except Exception as e:
        log(f"RUN FAILED: {e}")
        return 1

    log("=" * 60)
    if success:
        log("✅ TEST PASSED: File was uploaded, transferred to Modal, and read correctly!")
        return 0
    else:
        log("❌ TEST FAILED: Function did not return success")
        return 1


if __name__ == "__main__":
    sys.exit(main())
