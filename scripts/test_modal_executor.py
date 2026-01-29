#!/usr/bin/env python3
"""
Test direct de l'exécuteur Modal sans passer par gateway API /submit.

Ce script teste :
1. Exécution streaming basique (remote_gen)
2. Dépendances Python (requirements)
3. Outils CLI (apt packages)
4. Différentes versions Python
5. Différentes configs hardware (CPU/mémoire)

Usage:
    python scripts/test_modal_executor.py [--test TEST_NAME]

    Tests disponibles:
        basic       - Test basique hello world
        deps        - Test avec dépendances Python
        cli         - Test avec outils CLI (apt)
        pyver       - Test différentes versions Python
        all         - Tous les tests (défaut)
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
import zipfile
from typing import Any, Dict, Generator, List, Optional

import modal


# === Helpers ===

def create_bundle_zip(files: Dict[str, str]) -> str:
    """
    Crée un bundle ZIP en base64 à partir d'un dict {filename: content}.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


def print_event(event: Dict[str, Any], verbose: bool = True) -> None:
    """Affiche un événement SSE de manière lisible."""
    etype = event.get("type", "unknown")

    if etype == "stage":
        stage = event.get("stage", "")
        print(f"  [STAGE] {stage}")
    elif etype == "log":
        line = event.get("line", "")
        if verbose:
            print(f"  [LOG] {line}")
    elif etype == "result":
        result = event.get("result", {})
        ok = result.get("ok", False)
        exit_code = result.get("exit_code", -1)
        error = result.get("error", "")
        meta = result.get("meta", {})
        print(f"  [RESULT] ok={ok} exit_code={exit_code}")
        if error:
            print(f"           error={error}")
        if meta:
            print(f"           meta={json.dumps(meta, indent=2)}")
    else:
        print(f"  [{etype.upper()}] {json.dumps(event)}")


def run_streaming_test(
    app_name: str,
    func_name: str,
    body: Dict[str, Any],
    test_name: str,
    verbose: bool = True,
) -> bool:
    """
    Exécute un test en mode streaming via remote_gen().
    Retourne True si le test a réussi.
    """
    print(f"\n{'='*60}")
    print(f"TEST: {test_name}")
    print(f"App: {app_name} / Func: {func_name}")
    print(f"{'='*60}")

    start_time = time.time()
    success = False
    last_result = None

    try:
        fn = modal.Function.from_name(app_name, func_name)
        print(f"[+] Function loaded: {app_name}.{func_name}")

        event_count = 0
        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            event_count += 1
            print_event(event, verbose=verbose)

            if event.get("type") == "result":
                last_result = event.get("result", {})
                success = last_result.get("ok", False)

        elapsed = time.time() - start_time
        print(f"\n[+] Test completed in {elapsed:.2f}s ({event_count} events)")

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n[!] Test FAILED with exception: {e}")
        print(f"    Elapsed: {elapsed:.2f}s")
        return False

    if success:
        print(f"[+] TEST PASSED: {test_name}")
    else:
        print(f"[!] TEST FAILED: {test_name}")
        if last_result:
            print(f"    Error: {last_result.get('error', 'unknown')}")

    return success


# === Tests ===

def test_basic_hello_world(verbose: bool = True) -> bool:
    """Test basique: hello world en Python."""
    files = {
        "main.py": '''
print("Hello from Modal!")
print("Test basique OK")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="Basic Hello World",
        verbose=verbose,
    )


def test_python_dependencies(verbose: bool = True) -> bool:
    """Test avec dépendances Python (pip install)."""
    files = {
        "main.py": '''
import sys
print(f"Python version: {sys.version}")

# Test import de requests
try:
    import requests
    print(f"requests version: {requests.__version__}")
    print("requests imported OK")
except ImportError as e:
    print(f"ERROR: Failed to import requests: {e}")
    sys.exit(1)

# Test import de httpx
try:
    import httpx
    print(f"httpx version: {httpx.__version__}")
    print("httpx imported OK")
except ImportError as e:
    print(f"ERROR: Failed to import httpx: {e}")
    sys.exit(1)

# Test simple avec requests
resp = requests.get("https://httpbin.org/get", timeout=10)
print(f"HTTP GET status: {resp.status_code}")

if resp.status_code == 200:
    print("Dependencies test PASSED")
else:
    print("Dependencies test FAILED")
    sys.exit(1)
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
        "requirements": ["requests>=2.28.0", "httpx>=0.24.0"],
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="Python Dependencies (requests + httpx)",
        verbose=verbose,
    )


def test_cli_apt_packages(verbose: bool = True) -> bool:
    """Test avec outils CLI installés via apt."""
    files = {
        "main.py": '''
import subprocess
import sys

# Test ffmpeg
print("Testing ffmpeg...")
try:
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    if result.returncode == 0:
        version_line = result.stdout.split("\\n")[0] if result.stdout else "unknown"
        print(f"ffmpeg OK: {version_line}")
    else:
        print(f"ffmpeg FAILED: {result.stderr}")
        sys.exit(1)
except FileNotFoundError:
    print("ERROR: ffmpeg not found")
    sys.exit(1)

# Test curl
print("Testing curl...")
try:
    result = subprocess.run(["curl", "--version"], capture_output=True, text=True)
    if result.returncode == 0:
        version_line = result.stdout.split("\\n")[0] if result.stdout else "unknown"
        print(f"curl OK: {version_line}")
    else:
        print(f"curl FAILED: {result.stderr}")
        sys.exit(1)
except FileNotFoundError:
    print("ERROR: curl not found")
    sys.exit(1)

# Test jq (installé via apt)
print("Testing jq...")
try:
    result = subprocess.run(["jq", "--version"], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"jq OK: {result.stdout.strip()}")
    else:
        print(f"jq FAILED: {result.stderr}")
        sys.exit(1)
except FileNotFoundError:
    print("ERROR: jq not found")
    sys.exit(1)

print("CLI tools test PASSED")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
        "cli_apt": ["jq"],  # ffmpeg et curl sont déjà installés dans l'image de base
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="CLI Tools (apt packages: jq)",
        verbose=verbose,
    )


def test_python_versions(verbose: bool = True) -> bool:
    """Test différentes versions de Python."""
    files = {
        "main.py": '''
import sys
import platform

major = sys.version_info.major
minor = sys.version_info.minor
micro = sys.version_info.micro

print(f"Python {major}.{minor}.{micro}")
print(f"Platform: {platform.platform()}")
print(f"Implementation: {platform.python_implementation()}")
print("Python version test OK")
'''
    }

    versions = [
        ("3.9", "stream_bundle_py39"),
        ("3.10", "stream_bundle_py310"),
        ("3.11", "stream_bundle_py311"),
        ("3.12", "stream_bundle_py312"),
    ]

    results = []
    for pyver, func_name in versions:
        body = {
            "bundle_zip_b64": create_bundle_zip(files),
            "entrypoint": "main.py",
            "pyver": pyver,
        }

        success = run_streaming_test(
            app_name="functory-bundle-executor",
            func_name=func_name,
            body=body,
            test_name=f"Python {pyver}",
            verbose=verbose,
        )
        results.append((pyver, success))

    print("\n" + "="*60)
    print("PYTHON VERSIONS SUMMARY")
    print("="*60)
    all_passed = True
    for pyver, success in results:
        status = "PASSED" if success else "FAILED"
        print(f"  Python {pyver}: {status}")
        if not success:
            all_passed = False

    return all_passed


def test_combined_deps_and_cli(verbose: bool = True) -> bool:
    """Test combiné: dépendances Python + outils CLI + script complexe."""
    files = {
        "main.py": '''
import subprocess
import sys
import json
import os

print("=== Combined Test: Python deps + CLI tools ===")

# 1) Test Python dependency
print("\\n[1] Testing Python dependency (pyyaml)...")
try:
    import yaml
    print(f"pyyaml version: {yaml.__version__}")

    # Test YAML parsing
    data = yaml.safe_load("""
    name: test
    version: 1.0
    features:
      - streaming
      - dependencies
    """)
    print(f"Parsed YAML: {json.dumps(data)}")
except ImportError as e:
    print(f"ERROR: {e}")
    sys.exit(1)

# 2) Test CLI tool (jq)
print("\\n[2] Testing CLI tool (jq)...")
test_json = '{"hello": "world", "number": 42}'
try:
    result = subprocess.run(
        ["jq", ".hello"],
        input=test_json,
        capture_output=True,
        text=True
    )
    if result.returncode == 0:
        print(f"jq output: {result.stdout.strip()}")
    else:
        print(f"jq error: {result.stderr}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)

# 3) Test environment variables
print("\\n[3] Testing environment variables...")
test_var = os.environ.get("TEST_VAR", "NOT_SET")
print(f"TEST_VAR = {test_var}")
if test_var != "hello_modal":
    print("WARNING: TEST_VAR not set correctly")

# 4) Test file operations
print("\\n[4] Testing file operations...")
with open("output.txt", "w") as f:
    f.write("Test output file\\n")
    f.write(f"YAML data: {json.dumps(data)}\\n")

with open("output.txt", "r") as f:
    content = f.read()
    print(f"File content: {content.strip()}")

print("\\n=== Combined Test PASSED ===")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
        "requirements": ["pyyaml>=6.0"],
        "cli_apt": ["jq"],
        "env": {
            "TEST_VAR": "hello_modal",
        },
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="Combined (deps + CLI + env)",
        verbose=verbose,
    )


def test_error_handling(verbose: bool = True) -> bool:
    """Test de gestion des erreurs (script qui échoue)."""
    files = {
        "main.py": '''
import sys
print("This script will fail intentionally")
print("Testing error handling...")
sys.exit(42)
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    print(f"\n{'='*60}")
    print(f"TEST: Error Handling (expected to fail)")
    print(f"{'='*60}")

    try:
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py311")

        last_result = None
        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            print_event(event, verbose=verbose)
            if event.get("type") == "result":
                last_result = event.get("result", {})

        if last_result:
            ok = last_result.get("ok", True)
            exit_code = last_result.get("exit_code", 0)

            # Le test réussit si le script a bien échoué avec le code attendu
            if not ok and exit_code == 42:
                print("[+] TEST PASSED: Error handling works correctly")
                return True
            else:
                print(f"[!] TEST FAILED: Expected ok=False, exit_code=42, got ok={ok}, exit_code={exit_code}")
                return False

    except Exception as e:
        print(f"[!] TEST FAILED with exception: {e}")
        return False

    return False


def test_long_running(verbose: bool = True) -> bool:
    """Test d'un script qui prend du temps (streaming continu)."""
    files = {
        "main.py": '''
import time
import sys

print("Starting long-running test...")

for i in range(5):
    print(f"Progress: {i+1}/5")
    time.sleep(0.5)
    sys.stdout.flush()

print("Long-running test completed!")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="Long Running Script (streaming)",
        verbose=verbose,
    )


def test_numpy_heavy_deps(verbose: bool = True) -> bool:
    """Test avec dépendances lourdes (numpy, pandas)."""
    files = {
        "main.py": '''
import sys
print("Testing heavy dependencies...")

try:
    import numpy as np
    print(f"numpy version: {np.__version__}")

    # Test numpy operations
    arr = np.array([1, 2, 3, 4, 5])
    print(f"Array: {arr}")
    print(f"Mean: {np.mean(arr)}")
    print(f"Sum: {np.sum(arr)}")

except ImportError as e:
    print(f"ERROR importing numpy: {e}")
    sys.exit(1)

try:
    import pandas as pd
    print(f"pandas version: {pd.__version__}")

    # Test pandas operations
    df = pd.DataFrame({
        "name": ["Alice", "Bob", "Charlie"],
        "age": [25, 30, 35],
    })
    print(f"DataFrame:\\n{df}")

except ImportError as e:
    print(f"ERROR importing pandas: {e}")
    sys.exit(1)

print("Heavy dependencies test PASSED")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
        "requirements": ["numpy>=1.24.0", "pandas>=2.0.0"],
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="Heavy Dependencies (numpy + pandas)",
        verbose=verbose,
    )


def test_output_files(verbose: bool = True) -> bool:
    """Test de création de fichiers de sortie."""
    files = {
        "main.py": '''
import os
import json

print("Testing output file creation...")

# Le dossier de sortie est dans SK_OUTPUT_ROOT
output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")
os.makedirs(output_root, exist_ok=True)

# Créer un fichier texte
txt_path = os.path.join(output_root, "result.txt")
with open(txt_path, "w") as f:
    f.write("Hello from Modal!\\n")
    f.write("This is an output file.\\n")
print(f"Created: {txt_path}")

# Créer un fichier JSON
json_path = os.path.join(output_root, "data.json")
data = {
    "status": "success",
    "values": [1, 2, 3, 4, 5],
    "message": "Test output file",
}
with open(json_path, "w") as f:
    json.dump(data, f, indent=2)
print(f"Created: {json_path}")

# Créer un fichier binaire (petit)
bin_path = os.path.join(output_root, "binary.bin")
with open(bin_path, "wb") as f:
    f.write(b"\\x00\\x01\\x02\\x03\\x04\\x05\\x06\\x07\\x08\\x09")
print(f"Created: {bin_path}")

# Lister les fichiers créés
print("\\nOutput files created:")
for fname in os.listdir(output_root):
    fpath = os.path.join(output_root, fname)
    size = os.path.getsize(fpath)
    print(f"  - {fname} ({size} bytes)")

print("\\nOutput files test PASSED")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    print(f"\\n{'='*60}")
    print(f"TEST: Output Files")
    print(f"{'='*60}")

    start_time = time.time()
    success = False
    last_result = None
    uploaded_files = []

    try:
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py311")
        print(f"[+] Function loaded")

        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            print_event(event, verbose=verbose)

            if event.get("type") == "result":
                last_result = event.get("result", {})
                success = last_result.get("ok", False)
                uploaded_files = last_result.get("uploaded", []) or last_result.get("files", [])

        elapsed = time.time() - start_time
        print(f"\\n[+] Test completed in {elapsed:.2f}s")

        # Vérifier les fichiers uploadés
        if uploaded_files:
            print(f"\\n[+] Output files ({len(uploaded_files)}):")
            for f in uploaded_files:
                if isinstance(f, dict):
                    # Format S3
                    if f.get("_type") == "s3file":
                        name = f.get("name") or f.get("filename") or "unknown"
                        size = f.get("size") or f.get("size_bytes") or 0
                        url = f.get("url") or f.get("presigned_url") or "no-url"
                        print(f"    - [S3] {name} ({size} bytes)")
                        print(f"      URL: {url[:80]}..." if len(str(url)) > 80 else f"      URL: {url}")
                    # Format inline (_sk_file)
                    elif "_sk_file" in f:
                        sk = f["_sk_file"]
                        name = sk.get("name") or "unknown"
                        size = sk.get("size") or 0
                        sha = sk.get("sha256", "")[:16]
                        ctype = sk.get("content_type") or "?"
                        has_content = bool(sk.get("content_b64"))
                        print(f"    - [INLINE] {name} ({size} bytes, {ctype})")
                        print(f"      SHA256: {sha}... Content: {'Yes' if has_content else 'No'}")
                    else:
                        print(f"    - [?] {f}")
        else:
            print("\\n[!] No output files in result")
            # Ce n'est pas forcément un échec si S3 n'est pas configuré

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\\n[!] Test FAILED with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

    if success:
        print(f"[+] TEST PASSED: Output Files")
    else:
        print(f"[!] TEST FAILED: Output Files")
        if last_result:
            print(f"    Error: {last_result.get('error', 'unknown')}")

    return success


def test_materialized_files_env(verbose: bool = True) -> bool:
    """Test des variables d'environnement pour les fichiers matérialisés."""
    files = {
        "main.py": '''
import os
import json

print("Testing file environment variables...")

# Vérifier SK_MATERIAL_ROOT
material_root = os.environ.get("SK_MATERIAL_ROOT", "NOT_SET")
print(f"SK_MATERIAL_ROOT = {material_root}")

# Vérifier SK_OUTPUT_ROOT
output_root = os.environ.get("SK_OUTPUT_ROOT", "NOT_SET")
print(f"SK_OUTPUT_ROOT = {output_root}")

# Vérifier SK_MATERIALIZED_FILES
mat_files = os.environ.get("SK_MATERIALIZED_FILES", "")
if mat_files:
    print(f"SK_MATERIALIZED_FILES = {mat_files}")
    try:
        parsed = json.loads(mat_files)
        print(f"  Parsed: {len(parsed)} file(s)")
    except json.JSONDecodeError:
        print("  (invalid JSON)")
else:
    print("SK_MATERIALIZED_FILES = (not set - expected if no input files)")

# Le test passe si les variables d'environnement sont correctement définies
if material_root != "NOT_SET" and output_root != "NOT_SET":
    print("\\nEnvironment variables test PASSED")
else:
    print("\\nEnvironment variables test FAILED")
    import sys
    sys.exit(1)
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    return run_streaming_test(
        app_name="functory-bundle-executor",
        func_name="stream_bundle_py311",
        body=body,
        test_name="File Environment Variables",
        verbose=verbose,
    )


def test_filepath_roundtrip(verbose: bool = True) -> bool:
    """
    Test complet du flux FilePath : lecture d'un fichier d'entrée et création d'un fichier de sortie.
    Simule le cas où un fichier est passé via FilePath et transformé.
    """
    files = {
        "main.py": '''
import os
import json
from pathlib import Path

print("=== FilePath Roundtrip Test ===")

# Simuler un fichier d'entrée (dans le bundle lui-même pour ce test)
input_data = "Hello, this is input data!\\nLine 2\\nLine 3"

# Récupérer les chemins
material_root = os.environ.get("SK_MATERIAL_ROOT", "/tmp/materialized")
output_root = os.environ.get("SK_OUTPUT_ROOT", "/tmp/output")

print(f"Material root: {material_root}")
print(f"Output root: {output_root}")

# Créer les dossiers
os.makedirs(material_root, exist_ok=True)
os.makedirs(output_root, exist_ok=True)

# Simuler un fichier matérialisé (comme si SK_SHIM_RESOLVER l'avait téléchargé)
simulated_input = os.path.join(material_root, "tmp", "test_input.txt")
os.makedirs(os.path.dirname(simulated_input), exist_ok=True)
with open(simulated_input, "w") as f:
    f.write(input_data)
print(f"Simulated input file: {simulated_input}")

# Test FilePath-like usage
class FilePath:
    def __init__(self, path):
        self._path = Path(path)
    def __str__(self):
        return str(self._path)
    def read_text(self):
        return self._path.read_text()
    def exists(self):
        return self._path.exists()

# Utiliser FilePath pour lire le fichier d'entrée
input_fp = FilePath(simulated_input)
print(f"Input FilePath exists: {input_fp.exists()}")

content = input_fp.read_text()
print(f"Read {len(content)} chars from input")

# Transformer le contenu
transformed = content.upper() + "\\n--- PROCESSED BY MODAL ---\\n"

# Écrire le fichier de sortie
output_file = os.path.join(output_root, "processed_output.txt")
with open(output_file, "w") as f:
    f.write(transformed)
print(f"Wrote output: {output_file}")

# Créer aussi un fichier JSON de métadonnées
meta_file = os.path.join(output_root, "metadata.json")
with open(meta_file, "w") as f:
    json.dump({
        "input_size": len(content),
        "output_size": len(transformed),
        "input_lines": content.count("\\n") + 1,
        "status": "success"
    }, f, indent=2)
print(f"Wrote metadata: {meta_file}")

# Vérification
print("\\n=== Verification ===")
print(f"Output exists: {os.path.exists(output_file)}")
print(f"Metadata exists: {os.path.exists(meta_file)}")

# Lister les fichiers de sortie
print("\\nOutput files:")
for f in os.listdir(output_root):
    size = os.path.getsize(os.path.join(output_root, f))
    print(f"  - {f} ({size} bytes)")

print("\\n=== FilePath Roundtrip Test PASSED ===")
'''
    }

    body = {
        "bundle_zip_b64": create_bundle_zip(files),
        "entrypoint": "main.py",
        "pyver": "3.11",
    }

    print(f"\\n{'='*60}")
    print(f"TEST: FilePath Roundtrip")
    print(f"{'='*60}")

    start_time = time.time()
    success = False
    last_result = None
    uploaded_files = []

    try:
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py311")
        print(f"[+] Function loaded")

        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            print_event(event, verbose=verbose)

            if event.get("type") == "result":
                last_result = event.get("result", {})
                success = last_result.get("ok", False)
                uploaded_files = last_result.get("uploaded", []) or last_result.get("files", [])

        elapsed = time.time() - start_time
        print(f"\\n[+] Test completed in {elapsed:.2f}s")

        # Vérifier les fichiers de sortie
        if uploaded_files:
            print(f"\\n[+] Output files ({len(uploaded_files)}):")
            has_processed = False
            has_metadata = False
            for f in uploaded_files:
                if isinstance(f, dict):
                    if "_sk_file" in f:
                        sk = f["_sk_file"]
                        name = sk.get("name") or "unknown"
                        size = sk.get("size") or 0
                        print(f"    - [INLINE] {name} ({size} bytes)")
                        if "processed" in name:
                            has_processed = True
                        if "metadata" in name:
                            has_metadata = True
                    elif f.get("_type") == "s3file":
                        name = f.get("name") or "unknown"
                        size = f.get("size") or 0
                        print(f"    - [S3] {name} ({size} bytes)")
                        if "processed" in name:
                            has_processed = True
                        if "metadata" in name:
                            has_metadata = True

            if has_processed and has_metadata:
                print("\\n[+] Both processed_output.txt and metadata.json found!")
            else:
                print(f"\\n[!] Missing files: processed={has_processed}, metadata={has_metadata}")

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\\n[!] Test FAILED with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

    if success:
        print(f"[+] TEST PASSED: FilePath Roundtrip")
    else:
        print(f"[!] TEST FAILED: FilePath Roundtrip")
        if last_result:
            print(f"    Error: {last_result.get('error', 'unknown')}")

    return success


# === Main ===

def main():
    parser = argparse.ArgumentParser(
        description="Test direct de l'exécuteur Modal"
    )
    parser.add_argument(
        "--test", "-t",
        choices=["basic", "deps", "cli", "pyver", "combined", "error", "long", "heavy", "output", "fileenv", "roundtrip", "all"],
        default="all",
        help="Test à exécuter (défaut: all)"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Mode silencieux (moins de logs)"
    )

    args = parser.parse_args()
    verbose = not args.quiet

    tests = {
        "basic": test_basic_hello_world,
        "deps": test_python_dependencies,
        "cli": test_cli_apt_packages,
        "pyver": test_python_versions,
        "combined": test_combined_deps_and_cli,
        "error": test_error_handling,
        "long": test_long_running,
        "heavy": test_numpy_heavy_deps,
        "output": test_output_files,
        "fileenv": test_materialized_files_env,
        "roundtrip": test_filepath_roundtrip,
    }

    results = []

    if args.test == "all":
        # Exécuter tous les tests
        for name, test_fn in tests.items():
            success = test_fn(verbose=verbose)
            results.append((name, success))
    else:
        # Exécuter un seul test
        test_fn = tests[args.test]
        success = test_fn(verbose=verbose)
        results.append((args.test, success))

    # Résumé final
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

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
