#!/usr/bin/env python3
"""
Test simple du transfert de fichiers Modal via staging.
- Upload un fichier de test
- Exécute un script qui matérialise et lit ce fichier
- Vérifie que le contenu est correct
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import zipfile
from typing import Any, Dict

import httpx

# Config staging
STAGING_URL = "https://staging.functory.dev/api"
API_KEY = "64de6160.xccZKux4ozJSHwH5DeR2dwdE7vFjsuQMk20M8Xdc8-I"


def create_bundle_zip(files: Dict[str, str]) -> str:
    """Crée un bundle ZIP en base64."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


async def upload_test_file() -> str | None:
    """Upload un fichier de test via l'API staging et retourne son chemin logique."""
    print("\n[1] Upload d'un fichier de test...")

    test_content = "Hello from test file! Content: ABCDEF123456"

    # Créer le fichier en mémoire
    files = {
        "file": ("test_input.txt", test_content.encode(), "text/plain")
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Upload via l'endpoint files/upload
        response = await client.post(
            f"{STAGING_URL}/files/upload",
            headers=headers,
            files=files,
        )

        if response.status_code != 200:
            print(f"[✗] Upload failed: {response.status_code} - {response.text[:200]}")
            return None

        result = response.json()
        print(f"[+] Upload response: {json.dumps(result, indent=2)[:500]}")

        # Extraire le chemin logique
        logical_path = result.get("logical_path") or result.get("path") or result.get("key")
        if not logical_path:
            # Essayer de construire à partir de bucket/key
            bucket = result.get("bucket", "tmp")
            key = result.get("object_key") or result.get("key")
            if key:
                logical_path = f"{bucket}/{key}"

        print(f"[+] Logical path: {logical_path}")
        return logical_path


async def test_file_materialization(file_path: str) -> bool:
    """Test que le fichier peut être matérialisé et lu dans Modal."""
    print(f"\n[2] Test de matérialisation du fichier: {file_path[:60]}...")

    # Script qui vérifie la matérialisation
    code = '''
import os
import json

print("=== TEST DE MATERIALISATION ===")

# Afficher les variables SK_*
print("\\nVariables SK_*:")
for key, value in sorted(os.environ.items()):
    if key.startswith("SK_"):
        v = value[:100] if len(value) > 100 else value
        print(f"  {key} = {v}")

# Vérifier SK_MATERIALIZED_FILES
mat_files_json = os.environ.get("SK_MATERIALIZED_FILES", "")
print(f"\\nSK_MATERIALIZED_FILES: {mat_files_json[:200] if mat_files_json else '(vide)'}")

if mat_files_json:
    try:
        mat_files = json.loads(mat_files_json)
        print(f"Nombre de fichiers matérialisés: {len(mat_files)}")

        for logical, local in mat_files.items():
            print(f"\\nFichier: {logical}")
            print(f"  Chemin local: {local}")
            exists = os.path.exists(local)
            print(f"  Existe: {exists}")
            if exists:
                size = os.path.getsize(local)
                print(f"  Taille: {size} bytes")
                # Lire le contenu
                with open(local, "r") as f:
                    content = f.read()
                print(f"  Contenu: {content[:200]!r}")
                if "ABCDEF123456" in content:
                    print("  => CONTENU VÉRIFIÉ OK ✓")
    except Exception as e:
        print(f"Erreur: {e}")
else:
    print("=> AUCUN FICHIER MATÉRIALISÉ")

# Créer un fichier de sortie pour confirmer le fonctionnement
output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
os.makedirs(output_root, exist_ok=True)

result = {"materialized": bool(mat_files_json), "count": len(json.loads(mat_files_json)) if mat_files_json else 0}
with open(os.path.join(output_root, "result.json"), "w") as f:
    json.dump(result, f)

print("\\n=== FIN DU TEST ===")
'''

    payload = {
        "bundle_zip_b64": create_bundle_zip({"main.py": code}),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
        "input_files": [file_path],
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=180.0) as client:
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
                print(f"[✗] HTTP Error: {text.decode()[:500]}")
                return False

            logs = []
            has_content_verified = False
            uploaded_files = []

            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if data:
                        try:
                            event = json.loads(data)
                            etype = event.get("type", "?")
                            if etype == "log":
                                log_line = event.get("line", "")
                                logs.append(log_line)
                                print(f"  {log_line}")
                                if "CONTENU VÉRIFIÉ OK" in log_line:
                                    has_content_verified = True
                            elif etype == "stage":
                                print(f"  [STAGE] {event.get('stage', '')}")
                            elif etype == "result":
                                result = event.get("result", {})
                                print(f"\n  [RESULT] ok={result.get('ok')}")
                                uploaded = result.get("uploaded") or result.get("files") or []
                                if uploaded:
                                    print(f"  [FILES] {len(uploaded)} fichier(s) retourné(s)")
                                    uploaded_files = uploaded
                        except json.JSONDecodeError:
                            pass

            print(f"\n[+] Total logs: {len(logs)}")
            print(f"[+] Contenu vérifié: {has_content_verified}")
            print(f"[+] Fichiers uploadés: {len(uploaded_files)}")

            return has_content_verified


async def test_output_files() -> bool:
    """Test que les fichiers de sortie sont correctement retournés."""
    print("\n[3] Test des fichiers de sortie...")

    code = '''
import os
import json

output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
os.makedirs(output_root, exist_ok=True)

# Créer plusieurs fichiers de sortie
with open(os.path.join(output_root, "output1.txt"), "w") as f:
    f.write("Hello from output file 1!")

with open(os.path.join(output_root, "data.json"), "w") as f:
    json.dump({"key": "value", "number": 42}, f)

print("Fichiers créés dans", output_root)
for f in os.listdir(output_root):
    print(f"  - {f}")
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

    async with httpx.AsyncClient(timeout=180.0) as client:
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
                print(f"[✗] HTTP Error: {text.decode()[:500]}")
                return False

            uploaded_files = []

            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if data:
                        try:
                            event = json.loads(data)
                            etype = event.get("type", "?")
                            if etype == "log":
                                print(f"  {event.get('line', '')}")
                            elif etype == "stage":
                                print(f"  [STAGE] {event.get('stage', '')}")
                            elif etype == "result":
                                result = event.get("result", {})
                                print(f"\n  [RESULT] ok={result.get('ok')}")
                                uploaded = result.get("uploaded") or result.get("files") or []
                                uploaded_files = uploaded
                                if uploaded:
                                    print(f"  [FILES] {len(uploaded)} fichier(s):")
                                    for f in uploaded:
                                        name = f.get("name") or f.get("filename") or f.get("_sk_file", {}).get("name", "?")
                                        print(f"    - {name}")
                        except json.JSONDecodeError:
                            pass

            print(f"\n[+] Fichiers de sortie retournés: {len(uploaded_files)}")
            return len(uploaded_files) > 0


async def main():
    print("=" * 60)
    print("Test simplifié du transfert de fichiers Modal")
    print("=" * 60)
    print(f"URL: {STAGING_URL}")

    results = []

    # Test 1: Upload d'un fichier
    file_path = await upload_test_file()
    if not file_path:
        print("\n[✗] Impossible d'uploader le fichier de test")
        print("    (L'endpoint /files/upload n'est peut-être pas disponible)")
        print("    On passe aux tests de sortie uniquement")
        results.append(("upload", False))
    else:
        results.append(("upload", True))

        # Test 2: Matérialisation du fichier
        mat_ok = await test_file_materialization(file_path)
        results.append(("materialization", mat_ok))

    # Test 3: Fichiers de sortie
    output_ok = await test_output_files()
    results.append(("output_files", output_ok))

    # Résumé
    print("\n" + "=" * 60)
    print("RÉSUMÉ")
    print("=" * 60)

    for name, ok in results:
        status = "✓ PASS" if ok else "✗ FAIL"
        print(f"  {name}: {status}")

    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(f"\nTotal: {passed}/{total} tests réussis")

    return all(ok for _, ok in results)


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)
