#!/usr/bin/env python3
"""
Test d'intégration /gateway/submit sur staging.functory.dev

Ce script:
1. Se connecte à la DB de prod pour trouver un script publié
2. Trouve un fichier compatible
3. Appelle /gateway/submit sur staging avec ces données

Usage:
    python scripts/test_staging_gateway_submit.py
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import sys
import zipfile
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Config staging
STAGING_URL = "https://staging.functory.dev/api"
API_KEY = "64de6160.xccZKux4ozJSHwH5DeR2dwdE7vFjsuQMk20M8Xdc8-I"

# DB de prod
DB_DSN = "postgresql+asyncpg://user:password@localhost:32768/sk"


def create_bundle_zip(files: Dict[str, str]) -> str:
    """Crée un bundle ZIP en base64."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


async def find_published_function(session: AsyncSession) -> Optional[Dict[str, Any]]:
    """Trouve une fonction publiée avec sa version."""

    # Import des modèles
    from core.models.functions import Function, FunctionVersion

    # D'abord, cherchons les fonctions avec visibility monetized ou public
    result = await session.execute(
        select(Function, FunctionVersion)
        .join(FunctionVersion, Function.id == FunctionVersion.function_id)
        .where(
            or_(
                Function.visibility == "monetized",
                Function.visibility == "public"
            )
        )
        .order_by(Function.created_at.desc())
        .limit(10)
    )

    rows = result.fetchall()

    print(f"\n[+] Fonctions publiées trouvées: {len(rows)}")

    for fn, fv in rows:
        print(f"  - {fn.namespace}/{fn.name} (id={fn.id[:8]}...) visibility={fn.visibility}")
        print(f"    version={fv.version}, entrypoint={fv.entrypoint}")
        manifest = fv.manifest or {}
        print(f"    manifest keys: {list(manifest.keys())}")

        if manifest.get("inputs"):
            print(f"    inputs: {manifest['inputs']}")

        return {
            "function_id": fn.id,
            "function_version_id": fv.id,
            "namespace": fn.namespace,
            "name": fn.name,
            "entrypoint": fv.entrypoint,
            "manifest": manifest,
        }

    return None


async def find_file_assets(session: AsyncSession, content_type_prefix: str = None) -> List[Dict[str, Any]]:
    """Trouve des fichiers uploadés."""

    from core.models.assets import FileAsset

    query = select(FileAsset).where(
        FileAsset.status == "completed",
        FileAsset.deleted_at.is_(None),
    )

    if content_type_prefix:
        query = query.where(FileAsset.content_type.startswith(content_type_prefix))

    query = query.order_by(FileAsset.created_at.desc()).limit(20)

    result = await session.execute(query)
    files = result.scalars().all()

    print(f"\n[+] Fichiers trouvés: {len(files)}")

    file_list = []
    for f in files:
        print(f"  - {f.bucket}/{f.object_key[:50]}... ({f.content_type}, {f.size_bytes} bytes)")
        file_list.append({
            "id": f.id,
            "bucket": f.bucket,
            "object_key": f.object_key,
            "content_type": f.content_type,
            "size_bytes": f.size_bytes,
        })

    return file_list


async def test_simple_code_execution():
    """Test 1: Exécution de code simple sur staging (mode streaming)."""
    print("\n" + "="*70)
    print("TEST 1: Exécution de code simple sur staging (streaming)")
    print("="*70)

    code = '''
import os
import json
import sys

print("Hello from Modal via staging.functory.dev!")
print(f"Python version: {sys.version}")

# Variables d'environnement
material_root = os.environ.get("SK_MATERIAL_ROOT", "NOT_SET")
output_root = os.environ.get("SK_OUTPUT_ROOT", "NOT_SET")
print(f"SK_MATERIAL_ROOT = {material_root}")
print(f"SK_OUTPUT_ROOT = {output_root}")

# Créer un fichier de sortie
if output_root != "NOT_SET":
    os.makedirs(output_root, exist_ok=True)
    result = {"status": "success", "message": "Test from staging OK!", "python_version": sys.version}
    with open(os.path.join(output_root, "result.json"), "w") as f:
        json.dump(result, f, indent=2)
    print(f"Created output file")

print("Test completed successfully!")
'''

    payload = {
        "bundle_zip_b64": create_bundle_zip({"main.py": code}),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=180.0, verify=True) as client:
            print(f"\n[+] Sending streaming request to {STAGING_URL}/gateway/submit?stream=true")
            print(f"[+] Payload size: {len(json.dumps(payload))} bytes")

            async with client.stream(
                "POST",
                f"{STAGING_URL}/gateway/submit",
                json=payload,
                headers=headers,
                params={"stream": "true"},
            ) as response:
                print(f"[+] Response status: {response.status_code}")

                if response.status_code != 200:
                    text = await response.aread()
                    print(f"[✗] HTTP Error: {text.decode()[:1000]}")
                    return False

                event_count = 0
                last_result = None
                logs = []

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
                                    logs.append(event.get("line", ""))
                                    print(f"  [LOG] {event.get('line', '')[:80]}")
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"  [RESULT] ok={last_result.get('ok')}")
                            except json.JSONDecodeError:
                                pass

                print(f"\n[+] Received {event_count} events, {len(logs)} log lines")

                if last_result and last_result.get("ok"):
                    print("\n[✓] TEST 1 PASSED: Code execution OK")
                    return True
                else:
                    error = last_result.get("error", "no result") if last_result else "no result"
                    print(f"\n[✗] TEST 1 FAILED: {error}")
                    return False

    except Exception as e:
        print(f"[✗] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_function_id_execution():
    """Test 2: Exécution via function_id sur staging."""
    print("\n" + "="*70)
    print("TEST 2: Exécution via function_id (script publié)")
    print("="*70)

    # Connexion à la DB
    engine = create_async_engine(DB_DSN, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        fn_info = await find_published_function(session)

        if not fn_info:
            print("[!] Aucune fonction publiée trouvée")
            return False, None

        print(f"\n[+] Utilisation de la fonction: {fn_info['namespace']}/{fn_info['name']}")
        print(f"    function_id: {fn_info['function_id']}")
        print(f"    function_version_id: {fn_info['function_version_id']}")

        # Chercher des fichiers compatibles
        files = await find_file_assets(session)

    await engine.dispose()

    # Préparer le payload
    payload = {
        "function_id": fn_info["function_id"],
        "executor": "modal",
    }

    # Si on a des inputs dans le manifest, essayer de les remplir
    manifest = fn_info.get("manifest", {})
    inputs = manifest.get("inputs", {})

    if inputs:
        print(f"\n[+] Inputs attendus: {list(inputs.keys())}")
        # Pour le test, on va envoyer des valeurs par défaut ou les fichiers trouvés
        args = {}
        for input_name, input_spec in inputs.items():
            input_type = input_spec.get("type", "string") if isinstance(input_spec, dict) else "string"
            print(f"    - {input_name}: {input_type}")

            if "file" in input_type.lower() and files:
                # Utiliser le premier fichier compatible
                file_info = files[0]
                args[input_name] = f"{file_info['bucket']}/{file_info['object_key']}"
                print(f"      → Using file: {args[input_name][:60]}...")
            elif input_type == "string":
                args[input_name] = "test_value"
            elif input_type in ("int", "integer", "number"):
                args[input_name] = 42

        if args:
            payload["args"] = args

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=180.0, verify=True) as client:
            print(f"\n[+] Sending streaming request to {STAGING_URL}/gateway/submit?stream=true")
            print(f"[+] Payload: {json.dumps(payload, indent=2)[:500]}")

            async with client.stream(
                "POST",
                f"{STAGING_URL}/gateway/submit",
                json=payload,
                headers=headers,
                params={"stream": "true"},
            ) as response:
                print(f"[+] Response status: {response.status_code}")

                if response.status_code != 200:
                    text = await response.aread()
                    print(f"[✗] HTTP Error: {text.decode()[:1000]}")
                    return False, fn_info

                event_count = 0
                last_result = None
                logs = []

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
                                    logs.append(event.get("line", ""))
                                    print(f"  [LOG] {event.get('line', '')[:80]}")
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"  [RESULT] ok={last_result.get('ok')}")
                                elif etype == "error":
                                    print(f"  [ERROR] {event.get('message', event.get('error', ''))}")
                            except json.JSONDecodeError:
                                pass

                print(f"\n[+] Received {event_count} events, {len(logs)} log lines")

                if last_result and last_result.get("ok"):
                    print("\n[✓] TEST 2 PASSED: Function execution OK")
                    return True, fn_info
                else:
                    error = last_result.get("error", "no result") if last_result else "no result"
                    print(f"\n[✗] TEST 2 FAILED: {error}")
                    return False, fn_info

    except Exception as e:
        print(f"[✗] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False, fn_info


async def test_streaming_execution():
    """Test 3: Exécution en mode streaming."""
    print("\n" + "="*70)
    print("TEST 3: Exécution en mode streaming")
    print("="*70)

    code = '''
import os
import time
import json

print("Streaming test started...")

for i in range(5):
    print(f"Progress: {i+1}/5")
    time.sleep(0.5)

output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
os.makedirs(output_root, exist_ok=True)
with open(os.path.join(output_root, "streaming_result.json"), "w") as f:
    json.dump({"status": "success", "iterations": 5}, f)

print("Streaming test completed!")
'''

    payload = {
        "bundle_zip_b64": create_bundle_zip({"main.py": code}),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=180.0, verify=True) as client:
            print(f"\n[+] Sending streaming request to {STAGING_URL}/gateway/submit?stream=true")

            async with client.stream(
                "POST",
                f"{STAGING_URL}/gateway/submit",
                json=payload,
                headers=headers,
                params={"stream": "true"},
            ) as response:
                print(f"[+] Response status: {response.status_code}")

                if response.status_code != 200:
                    text = await response.aread()
                    print(f"[✗] HTTP Error: {text.decode()[:1000]}")
                    return False

                event_count = 0
                last_result = None
                logs = []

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
                                    log_line = event.get("line", "")
                                    logs.append(log_line)
                                    print(f"  [LOG] {log_line[:80]}")
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"  [RESULT] ok={last_result.get('ok')}")
                                elif etype == "error":
                                    print(f"  [ERROR] {event.get('message', event.get('error', ''))}")
                                else:
                                    print(f"  [{etype.upper()}] {str(event)[:100]}")

                            except json.JSONDecodeError as e:
                                print(f"  [RAW] {data[:100]}")

                print(f"\n[+] Received {event_count} events, {len(logs)} log lines")

                if last_result and last_result.get("ok"):
                    print("\n[✓] TEST 3 PASSED: Streaming execution OK")
                    return True
                else:
                    error = last_result.get("error", "no result") if last_result else "no result received"
                    print(f"\n[✗] TEST 3 FAILED: {error}")
                    return False

    except Exception as e:
        print(f"[✗] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    print("="*70)
    print("Tests d'intégration /gateway/submit sur STAGING")
    print("="*70)
    print(f"URL: {STAGING_URL}")
    print(f"API Key: {API_KEY[:20]}...")

    # Ajouter le path pour les imports
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    results = []

    # Test 1: Code simple
    results.append(("simple_code", await test_simple_code_execution()))

    # Test 2: Function ID
    test2_result, fn_info = await test_function_id_execution()
    results.append(("function_id", test2_result))

    # Test 3: Streaming
    results.append(("streaming", await test_streaming_execution()))

    # Résumé
    print("\n" + "="*70)
    print("RÉSUMÉ FINAL")
    print("="*70)

    passed = 0
    failed = 0
    for name, success in results:
        status = "✓ PASSED" if success else "✗ FAILED"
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
