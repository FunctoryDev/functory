#!/usr/bin/env python3
"""Direct test of Modal execution with FilePath on staging."""

import requests
import json
import sys

# Config
BASE_URL = "https://functory.dev"  # Test on prod where the file exists
API_KEY = "5b330ce0.4y3jGbR_JDrrQArTABPMCglVThU2NpoU7OFTi8GQkVo"

# File path with correct Unicode character (U+2019 instead of U+0027)
FILE_PATH = "tmp/bb41c3d2-3bd5-4a3b-b018-a97c6177218c/user_upload/2025/12/6a7ea474-fe33-450d-a4fc-365e07a533c3/a16391e6b8444d46a87c362bd8ae0eb0/Capture d\u2019écran 2025-12-03 à 21.01.08.png"

CODE = '''from pathlib import Path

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
            head = f.read(100)
        print(f"📝 First bytes (hex): {head[:20].hex()}...")
        return f"SUCCESS: File exists at {path}, size={size} bytes"
    else:
        return f"ERROR: File does not exist at {path}"
'''


def main():
    print(f"Testing execution on staging with FilePath:")
    print(f"File path: {FILE_PATH}")
    print(f"File path repr: {repr(FILE_PATH)}")

    headers = {"X-API-Key": API_KEY, "Content-Type": "application/json"}

    payload = {
        "code": CODE,
        "entrypoint": "main.py",
        "only_main": True,
        "main_args": [],
        "main_kwargs": {"image": FILE_PATH},
        "pyver": "3.11",
        "reqs": "",
        "executor": "modal",
    }

    print(f"\nSubmitting to {BASE_URL}/api/gateway/submit with executor=modal")

    resp = requests.post(
        f"{BASE_URL}/api/gateway/submit",
        headers=headers,
        json=payload,
        params={"stream": "true"},
        stream=True,
        timeout=300,
    )

    print(f"Response status: {resp.status_code}")

    if resp.status_code != 200:
        print(f"Error: {resp.text[:500]}")
        return 1

    # Parse SSE
    success = False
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
                    print(f"[LOG] {msg}")
                elif event_type == "stage":
                    print(f"[STAGE] {event.get('stage')}")
                elif event_type == "result" or event_type == "final":
                    print(f"[RESULT] {json.dumps(event, default=str)[:800]}")
                    result = event.get("result", {})
                    if isinstance(result, dict):
                        func_return = result.get("meta", {}).get("function_return", "")
                        if "SUCCESS" in str(func_return):
                            success = True
                        print(f"Function return: {func_return}")
                elif event_type == "error":
                    print(f"[ERROR] {event.get('error', event.get('message', str(event)))}")
                elif event_type == "init":
                    print(f"[INIT] run_id={event.get('run_id')}")
            except json.JSONDecodeError:
                print(f"[RAW] {line[:100]}")

    if success:
        print("\n✅ TEST PASSED: File was successfully transferred and read!")
        return 0
    else:
        print("\n❌ TEST FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
