#!/usr/bin/env python3
"""
Test d'intégration Modal via /gateway/submit.

Ce test appelle directement l'API gateway pour exécuter un script sur Modal
avec un fichier en entrée.

Usage:
    python scripts/test_modal_gateway_integration.py
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import sys
import time
import zipfile
from typing import Any, Dict, List, Optional

import httpx


# Configuration
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8000")
API_KEY = os.environ.get("TEST_API_KEY", "")


def create_bundle_zip(files: Dict[str, str]) -> str:
    """Crée un bundle ZIP en base64."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


async def get_api_key_from_db() -> Optional[str]:
    """Récupère une clé API valide depuis la base de données."""
    try:
        from sqlalchemy import select
        from core import SessionLocal, ApiKey

        async with SessionLocal() as session:
            result = await session.execute(
                select(ApiKey).where(ApiKey.revoked_at.is_(None)).limit(1)
            )
            key = result.scalars().first()
            if key and key.key_encrypted:
                from core import decrypt_full_api_key
                return decrypt_full_api_key(key.key_encrypted)
    except Exception as e:
        print(f"[!] Could not get API key from DB: {e}")
    return None


async def get_file_asset_from_db() -> Optional[Dict[str, Any]]:
    """Récupère un fichier uploadé depuis la base de données."""
    try:
        from sqlalchemy import select
        from core import SessionLocal, FileAsset

        async with SessionLocal() as session:
            result = await session.execute(
                select(FileAsset)
                .where(FileAsset.status == "completed")
                .where(FileAsset.asset_kind == "user_upload")
                .limit(1)
            )
            f = result.scalars().first()
            if f:
                return {
                    "id": f.id,
                    "bucket": f.bucket,
                    "object_key": f.object_key,
                    "content_type": f.content_type,
                    "size": f.size_bytes,
                }
    except Exception as e:
        print(f"[!] Could not get file from DB: {e}")
    return None


async def test_submit_with_inline_code():
    """Test 1: Submit avec code inline."""
    print("\n" + "="*60)
    print("TEST 1: Submit with inline code")
    print("="*60)

    api_key = API_KEY or await get_api_key_from_db()
    if not api_key:
        print("[!] No API key available, skipping test")
        return False

    # Script simple qui crée un fichier de sortie
    code = '''
import os
import json

print("Hello from Modal via gateway/submit!")

# Vérifier les variables d'environnement
material_root = os.environ.get("SK_MATERIAL_ROOT", "NOT_SET")
output_root = os.environ.get("SK_OUTPUT_ROOT", "NOT_SET")
print(f"SK_MATERIAL_ROOT = {material_root}")
print(f"SK_OUTPUT_ROOT = {output_root}")

# Créer un fichier de sortie
if output_root != "NOT_SET":
    os.makedirs(output_root, exist_ok=True)
    with open(os.path.join(output_root, "result.json"), "w") as f:
        json.dump({"status": "success", "message": "Hello from Modal!"}, f)
    print(f"Created output file in {output_root}")

print("Test completed!")
'''

    files = {"main.py": code}

    payload = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
        "stream": False,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            print(f"[+] Sending request to {GATEWAY_URL}/gateway/submit")
            response = await client.post(
                f"{GATEWAY_URL}/gateway/submit",
                json=payload,
                headers=headers,
            )

            print(f"[+] Response status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print(f"[+] Result: {json.dumps(result, indent=2)[:500]}...")

                ok = result.get("ok", False)
                if ok:
                    print("[+] TEST PASSED: Inline code execution")

                    # Vérifier les fichiers de sortie
                    uploaded = result.get("uploaded") or result.get("files") or []
                    if uploaded:
                        print(f"[+] Uploaded files: {len(uploaded)}")

                    return True
                else:
                    print(f"[!] TEST FAILED: {result.get('error', 'unknown')}")
                    return False
            else:
                print(f"[!] HTTP Error: {response.text[:500]}")
                return False

    except Exception as e:
        print(f"[!] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_submit_with_input_file():
    """Test 2: Submit avec fichier d'entrée."""
    print("\n" + "="*60)
    print("TEST 2: Submit with input file")
    print("="*60)

    api_key = API_KEY or await get_api_key_from_db()
    if not api_key:
        print("[!] No API key available, skipping test")
        return False

    # Récupérer un fichier existant
    file_info = await get_file_asset_from_db()
    if not file_info:
        print("[!] No file asset found in DB, skipping test")
        return False

    print(f"[+] Using file: {file_info['bucket']}/{file_info['object_key'][:50]}...")

    # Construire le chemin logique du fichier
    logical_path = f"{file_info['bucket']}/{file_info['object_key']}"

    # Script qui lit le fichier d'entrée
    code = f'''
import os
import json

print("Testing input file materialization...")

# Vérifier les variables d'environnement
material_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
mat_files_json = os.environ.get("SK_MATERIALIZED_FILES", "")

print(f"SK_MATERIAL_ROOT = {{material_root}}")
print(f"SK_OUTPUT_ROOT = {{output_root}}")

if mat_files_json:
    mat_files = json.loads(mat_files_json)
    print(f"Materialized files: {{len(mat_files)}}")
    for logical, local in mat_files.items():
        print(f"  {{logical}} -> {{local}}")
        if os.path.exists(local):
            size = os.path.getsize(local)
            print(f"    File exists! Size: {{size}} bytes")
        else:
            print(f"    File NOT found!")
else:
    print("No materialized files")

# Créer un fichier de sortie avec les résultats
os.makedirs(output_root, exist_ok=True)
result = {{
    "status": "success",
    "material_root": material_root,
    "output_root": output_root,
    "materialized_files_count": len(json.loads(mat_files_json)) if mat_files_json else 0,
}}
with open(os.path.join(output_root, "test_result.json"), "w") as f:
    json.dump(result, f, indent=2)

print("Input file test completed!")
'''

    files = {"main.py": code}

    payload = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
        "stream": False,
        # Passer le fichier d'entrée
        "input_files": [logical_path],
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            print(f"[+] Sending request to {GATEWAY_URL}/gateway/submit")
            response = await client.post(
                f"{GATEWAY_URL}/gateway/submit",
                json=payload,
                headers=headers,
            )

            print(f"[+] Response status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print(f"[+] Result: {json.dumps(result, indent=2)[:800]}...")

                ok = result.get("ok", False)
                if ok:
                    print("[+] TEST PASSED: Input file execution")
                    return True
                else:
                    print(f"[!] TEST FAILED: {result.get('error', 'unknown')}")
                    return False
            else:
                print(f"[!] HTTP Error: {response.text[:500]}")
                return False

    except Exception as e:
        print(f"[!] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_submit_streaming():
    """Test 3: Submit en mode streaming."""
    print("\n" + "="*60)
    print("TEST 3: Submit with streaming")
    print("="*60)

    api_key = API_KEY or await get_api_key_from_db()
    if not api_key:
        print("[!] No API key available, skipping test")
        return False

    code = '''
import os
import time

print("Streaming test started...")

for i in range(5):
    print(f"Progress: {i+1}/5")
    time.sleep(0.3)

# Créer un fichier de sortie
output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
os.makedirs(output_root, exist_ok=True)
with open(os.path.join(output_root, "streaming_result.txt"), "w") as f:
    f.write("Streaming test completed!\\n")

print("Streaming test completed!")
'''

    files = {"main.py": code}

    payload = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
        "stream": True,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            print(f"[+] Sending streaming request to {GATEWAY_URL}/gateway/submit")

            async with client.stream(
                "POST",
                f"{GATEWAY_URL}/gateway/submit",
                json=payload,
                headers=headers,
            ) as response:
                print(f"[+] Response status: {response.status_code}")

                if response.status_code != 200:
                    print(f"[!] HTTP Error")
                    return False

                event_count = 0
                last_result = None

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    if line.startswith("data:"):
                        data = line[5:].strip()
                        if data:
                            try:
                                event = json.loads(data)
                                event_count += 1
                                etype = event.get("type", "?")

                                if etype == "log":
                                    print(f"  [LOG] {event.get('line', '')[:80]}")
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"  [RESULT] ok={last_result.get('ok')}")

                            except json.JSONDecodeError:
                                pass

                print(f"\n[+] Received {event_count} events")

                if last_result and last_result.get("ok"):
                    print("[+] TEST PASSED: Streaming execution")

                    # Vérifier les fichiers de sortie
                    uploaded = last_result.get("uploaded") or last_result.get("files") or []
                    if uploaded:
                        print(f"[+] Uploaded files: {len(uploaded)}")
                        for f in uploaded:
                            if isinstance(f, dict):
                                if "_sk_file" in f:
                                    sk = f["_sk_file"]
                                    print(f"    - [INLINE] {sk.get('name')} ({sk.get('size')} bytes)")
                                elif f.get("_type") == "s3file":
                                    print(f"    - [S3] {f.get('name')} ({f.get('size')} bytes)")

                    return True
                else:
                    print(f"[!] TEST FAILED: {last_result.get('error', 'no result') if last_result else 'no result'}")
                    return False

    except Exception as e:
        print(f"[!] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    print("="*60)
    print("Modal Gateway Integration Tests")
    print("="*60)
    print(f"Gateway URL: {GATEWAY_URL}")

    results = []

    # Test 1: Code inline
    results.append(("inline", await test_submit_with_inline_code()))

    # Test 2: Fichier d'entrée
    results.append(("input_file", await test_submit_with_input_file()))

    # Test 3: Streaming
    results.append(("streaming", await test_submit_streaming()))

    # Résumé
    print("\n" + "="*60)
    print("FINAL SUMMARY")
    print("="*60)

    passed = 0
    failed = 0
    for name, success in results:
        status = "PASSED" if success else "FAILED"
        print(f"  {name}: {status}")
        if success:
            passed += 1
        else:
            failed += 1

    print(f"\nTotal: {passed} passed, {failed} failed")

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
