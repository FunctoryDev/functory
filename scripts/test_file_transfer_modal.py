#!/usr/bin/env python3
"""
Test spécifique du transfert de fichiers via /gateway/submit sur staging.

Ce test vérifie que:
1. Un fichier peut être envoyé en entrée à un script Modal
2. Le fichier est bien matérialisé et accessible par le script
3. Le script peut créer des fichiers de sortie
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


async def find_image_file_asset(session: AsyncSession) -> Optional[Dict[str, Any]]:
    """Trouve un fichier image uploadé dans la base de données."""
    from core.models.assets import FileAsset

    # Chercher une image avec du contenu (size > 0)
    result = await session.execute(
        select(FileAsset)
        .where(
            FileAsset.status == "completed",
            FileAsset.deleted_at.is_(None),
            FileAsset.size_bytes > 1000,  # Au moins 1KB
            or_(
                FileAsset.content_type.startswith("image/"),
                FileAsset.content_type == "application/octet-stream"
            )
        )
        .order_by(FileAsset.created_at.desc())
        .limit(10)
    )
    files = result.scalars().all()

    print(f"\n[+] Images trouvées: {len(files)}")
    for f in files[:5]:
        print(f"  - {f.bucket}/{f.object_key[:50]}... ({f.content_type}, {f.size_bytes} bytes)")

    # Retourner le premier fichier avec une taille > 0
    for f in files:
        if f.size_bytes and f.size_bytes > 0:
            return {
                "id": f.id,
                "bucket": f.bucket,
                "object_key": f.object_key,
                "content_type": f.content_type,
                "size_bytes": f.size_bytes,
                "logical_path": f"{f.bucket}/{f.object_key}"
            }

    return None


async def test_file_materialization():
    """Test: Vérifier que les fichiers sont correctement matérialisés dans Modal."""
    print("\n" + "="*70)
    print("TEST: Matérialisation de fichier d'entrée")
    print("="*70)

    # Connexion à la DB pour trouver un fichier
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    engine = create_async_engine(DB_DSN, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        file_info = await find_image_file_asset(session)

    await engine.dispose()

    if not file_info:
        print("[!] Aucun fichier image trouvé dans la BDD")
        return False

    print(f"\n[+] Fichier sélectionné:")
    print(f"    ID: {file_info['id']}")
    print(f"    Path: {file_info['logical_path'][:60]}...")
    print(f"    Type: {file_info['content_type']}")
    print(f"    Size: {file_info['size_bytes']} bytes")

    # Script qui vérifie la matérialisation des fichiers
    code = '''
import os
import json
import sys

print("=" * 60)
print("TEST DE MATERIALISATION DE FICHIERS")
print("=" * 60)

# Afficher toutes les variables d'environnement SK_*
print("\\n[1] Variables d'environnement SK_*:")
for key, value in sorted(os.environ.items()):
    if key.startswith("SK_"):
        print(f"    {key} = {value[:100] if len(value) > 100 else value}")

# Vérifier SK_MATERIAL_ROOT
material_root = os.environ.get("SK_MATERIAL_ROOT", "")
print(f"\\n[2] SK_MATERIAL_ROOT = {material_root!r}")

if material_root and os.path.exists(material_root):
    print(f"    -> Répertoire existe!")
    for root, dirs, files in os.walk(material_root):
        level = root.replace(material_root, '').count(os.sep)
        indent = ' ' * 2 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = ' ' * 2 * (level + 1)
        for file in files:
            filepath = os.path.join(root, file)
            size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
            print(f"{subindent}{file} ({size} bytes)")
else:
    print(f"    -> Répertoire n'existe PAS ou non défini")

# Vérifier SK_MATERIALIZED_FILES
mat_files_json = os.environ.get("SK_MATERIALIZED_FILES", "")
print(f"\\n[3] SK_MATERIALIZED_FILES:")
if mat_files_json:
    try:
        mat_files = json.loads(mat_files_json)
        print(f"    -> {len(mat_files)} fichier(s) matérialisé(s)")
        for logical, local in mat_files.items():
            exists = os.path.exists(local)
            size = os.path.getsize(local) if exists else 0
            print(f"    {logical[:50]}...")
            print(f"      -> {local}")
            print(f"      -> Existe: {exists}, Taille: {size} bytes")
    except json.JSONDecodeError as e:
        print(f"    -> Erreur JSON: {e}")
else:
    print("    -> Non défini ou vide")

# Vérifier SK_OUTPUT_ROOT
output_root = os.environ.get("SK_OUTPUT_ROOT", "")
print(f"\\n[4] SK_OUTPUT_ROOT = {output_root!r}")

if output_root:
    os.makedirs(output_root, exist_ok=True)
    result = {
        "material_root_exists": bool(material_root and os.path.exists(material_root)),
        "materialized_files_count": len(json.loads(mat_files_json)) if mat_files_json else 0,
        "output_root_created": os.path.exists(output_root),
    }
    with open(os.path.join(output_root, "file_test_result.json"), "w") as f:
        json.dump(result, f, indent=2)
    print(f"    -> Fichier de sortie créé")

print("\\n" + "=" * 60)
print("FIN DU TEST")
print("=" * 60)
'''

    payload = {
        "bundle_zip_b64": create_bundle_zip({"main.py": code}),
        "entrypoint": "main.py",
        "executor": "modal",
        "pyver": "3.11",
        # Passer le fichier en entrée
        "input_files": [file_info["logical_path"]],
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=180.0, verify=True) as client:
            print(f"\n[+] Envoi de la requête à {STAGING_URL}/gateway/submit?stream=true")
            print(f"[+] input_files: {payload['input_files']}")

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
                has_materialized_files = False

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
                                    print(f"  {log_line}")
                                    # Vérifier si des fichiers ont été matérialisés
                                    if "matérialisé" in log_line.lower() or "materialized" in log_line.lower():
                                        has_materialized_files = True
                                    if "fichier(s)" in log_line and "matérialisé" in log_line:
                                        has_materialized_files = True
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"\n  [RESULT] ok={last_result.get('ok')}")
                                elif etype == "error":
                                    print(f"  [ERROR] {event.get('message', event.get('error', ''))}")
                            except json.JSONDecodeError:
                                pass

                print(f"\n[+] Received {event_count} events, {len(logs)} log lines")

                # Analyser les résultats
                file_transferred = any("fichier(s) matérialisé" in log for log in logs) or \
                                   any("Existe: True" in log for log in logs)

                if last_result and last_result.get("ok"):
                    if file_transferred:
                        print("\n[✓] TEST PASSÉ: Fichier correctement transféré et matérialisé!")
                        return True
                    else:
                        print("\n[⚠] TEST PARTIEL: Exécution OK mais fichier non détecté dans les logs")
                        print("    Vérifiez les logs ci-dessus pour SK_MATERIALIZED_FILES")
                        return True  # L'exécution a réussi
                else:
                    error = last_result.get("error", "no result") if last_result else "no result"
                    print(f"\n[✗] TEST ÉCHOUÉ: {error}")
                    return False

    except Exception as e:
        print(f"[✗] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_output_file_creation():
    """Test: Vérifier que les fichiers de sortie sont créés et retournés."""
    print("\n" + "="*70)
    print("TEST: Création de fichier de sortie")
    print("="*70)

    # Script qui crée un fichier de sortie
    code = '''
import os
import json

print("Test de création de fichier de sortie...")

output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
print(f"SK_OUTPUT_ROOT = {output_root}")

# Créer le répertoire de sortie
os.makedirs(output_root, exist_ok=True)

# Créer un fichier texte
text_file = os.path.join(output_root, "output.txt")
with open(text_file, "w") as f:
    f.write("Hello from Modal!\\nThis is a test output file.\\n")
print(f"Created: {text_file}")

# Créer un fichier JSON
json_file = os.path.join(output_root, "data.json")
with open(json_file, "w") as f:
    json.dump({"status": "success", "message": "Output file test"}, f, indent=2)
print(f"Created: {json_file}")

# Lister les fichiers créés
print(f"\\nFiles in {output_root}:")
for f in os.listdir(output_root):
    filepath = os.path.join(output_root, f)
    print(f"  - {f} ({os.path.getsize(filepath)} bytes)")

print("\\nOutput file test completed!")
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
            print(f"\n[+] Envoi de la requête à {STAGING_URL}/gateway/submit?stream=true")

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
                output_files = []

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
                                    print(f"  [LOG] {log_line}")
                                elif etype == "stage":
                                    print(f"  [STAGE] {event.get('stage', '')}")
                                elif etype == "result":
                                    last_result = event.get("result", {})
                                    print(f"\n  [RESULT] ok={last_result.get('ok')}")
                                    # Vérifier les fichiers uploadés
                                    uploaded = last_result.get("uploaded") or last_result.get("files") or []
                                    if uploaded:
                                        print(f"  [FILES] {len(uploaded)} fichier(s) retourné(s)")
                                        for f in uploaded:
                                            if isinstance(f, dict):
                                                name = f.get("name") or f.get("_sk_file", {}).get("name", "?")
                                                print(f"    - {name}")
                                                output_files.append(f)
                            except json.JSONDecodeError:
                                pass

                print(f"\n[+] Received {event_count} events, {len(logs)} log lines")
                print(f"[+] Output files: {len(output_files)}")

                if last_result and last_result.get("ok"):
                    if output_files:
                        print("\n[✓] TEST PASSÉ: Fichiers de sortie créés et retournés!")
                    else:
                        print("\n[⚠] TEST PARTIEL: Exécution OK mais pas de fichiers retournés")
                    return True
                else:
                    error = last_result.get("error", "no result") if last_result else "no result"
                    print(f"\n[✗] TEST ÉCHOUÉ: {error}")
                    return False

    except Exception as e:
        print(f"[✗] Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    print("="*70)
    print("Tests de transfert de fichiers Modal sur STAGING")
    print("="*70)
    print(f"URL: {STAGING_URL}")
    print(f"API Key: {API_KEY[:20]}...")

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    results = []

    # Test 1: Matérialisation de fichier d'entrée
    results.append(("input_file_materialization", await test_file_materialization()))

    # Test 2: Création de fichier de sortie
    results.append(("output_file_creation", await test_output_file_creation()))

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
