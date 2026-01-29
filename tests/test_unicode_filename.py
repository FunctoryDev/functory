#!/usr/bin/env python3
"""
Test pour vérifier que les fichiers avec caractères Unicode (accents, apostrophes)
fonctionnent correctement sur Modal.

Ce test vérifie le fix pour NFC vs NFD (macOS) et apostrophe variants.
"""
import os
import sys
import httpx

# Configuration
API_KEY = os.environ.get("SK_API_KEY", "986e4372.DVlQ--ClM7L9nhspfAsqFxQGqvkRq7Ujkx24xSERUb0")
BASE_URL = os.environ.get("SK_BASE_URL", "https://staging.functory.dev")

# Le fichier problématique avec caractères spéciaux (NFC encoding)
PROBLEM_FILE = "tmp/bb41c3d2-3bd5-4a3b-b018-a97c6177218c/user_upload/2025/12/6a7ea474-fe33-450d-a4fc-365e07a533c3/a16391e6b8444d46a87c362bd8ae0eb0/Capture d'écran 2025-12-03 à 21.01.08.png"


def test_resolve():
    """Test que /gateway/resolve fonctionne."""
    print(f"\n=== Test 1: /gateway/resolve ===")
    print(f"Path: {PROBLEM_FILE}")

    headers = {"X-API-Key": API_KEY}
    params = {"path": PROBLEM_FILE}

    resp = httpx.get(f"{BASE_URL}/api/gateway/resolve", headers=headers, params=params, timeout=30)
    print(f"Status: {resp.status_code}")

    if resp.status_code == 200:
        data = resp.json()
        print(f"Response: {data}")
        return data.get("url")
    else:
        print(f"Error: {resp.text}")
        return None


def test_download(dl_url: str):
    """Test que le téléchargement fonctionne."""
    print(f"\n=== Test 2: Download ===")
    print(f"URL: {dl_url}")

    # dl_url is relative like /api/dl/{token}/content
    full_url = f"{BASE_URL}{dl_url}"

    resp = httpx.get(full_url, timeout=60, follow_redirects=True)
    print(f"Status: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('content-type')}")
    print(f"Content length: {len(resp.content)} bytes")

    if resp.status_code == 200:
        # Check if it's a PNG
        if resp.content[:4] == b'\x89PNG':
            print("✅ Valid PNG file!")
            return True
        else:
            print(f"❌ Not a PNG, first bytes: {resp.content[:20]}")
            return False
    else:
        print(f"Error: {resp.text[:500]}")
        return False


def test_modal_execution():
    """Test l'exécution Modal avec le fichier."""
    print(f"\n=== Test 3: Modal Execution ===")

    headers = {"X-API-Key": API_KEY, "Content-Type": "application/json"}

    # Simple function that checks if file exists
    payload = {
        "code": '''
from pathlib import Path

def main(image: FilePath) -> dict:
    p = Path(str(image))
    exists = p.exists()
    size = p.stat().st_size if exists else 0
    is_png = False
    if exists:
        with open(p, "rb") as f:
            header = f.read(4)
            is_png = header == bytes([0x89, 0x50, 0x4e, 0x47])
    return {"exists": exists, "size": size, "is_png": is_png, "path": str(p)}
''',
        "main_kwargs": {"image": PROBLEM_FILE},
        "executor": "modal",
    }

    print(f"Submitting to Modal...")
    resp = httpx.post(f"{BASE_URL}/api/gateway/submit?stream=true",
                      headers=headers, json=payload, timeout=120)

    print(f"Status: {resp.status_code}")

    if resp.status_code == 200:
        # Parse SSE
        result = None
        for line in resp.text.split("\n"):
            if line.startswith("data: "):
                import json
                try:
                    event = json.loads(line[6:])
                    if event.get("type") == "log":
                        print(f"  [LOG] {event.get('line', '')}")
                    elif event.get("type") == "stage":
                        print(f"  [STAGE] {event.get('stage', '')}")
                    elif event.get("type") == "result":
                        result = event.get("value")
                        print(f"  [RESULT] {result}")
                except json.JSONDecodeError:
                    pass

        if result:
            if isinstance(result, dict) and result.get("exists") and result.get("is_png"):
                print(f"\n✅ SUCCESS! File materialized and is valid PNG ({result.get('size')} bytes)")
                return True
            else:
                print(f"\n❌ FAILED: File issue - {result}")
                return False
        else:
            print(f"\n❌ No result returned")
            return False
    else:
        print(f"Error: {resp.text[:500]}")
        return False


def main():
    print(f"Testing Unicode filename handling on {BASE_URL}")
    print(f"=" * 60)

    # Test 1: Resolve
    dl_url = test_resolve()
    if not dl_url:
        print("\n❌ OVERALL: Resolve failed")
        sys.exit(1)

    # Test 2: Download
    download_ok = test_download(dl_url)
    if not download_ok:
        print("\n❌ OVERALL: Download failed")
        sys.exit(1)

    # Test 3: Modal execution
    modal_ok = test_modal_execution()
    if not modal_ok:
        print("\n❌ OVERALL: Modal execution failed")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED!")
    print("Unicode filename handling works correctly!")


if __name__ == "__main__":
    main()
