#!/usr/bin/env python3
"""
Test pour vérifier que les versions EXACTES de Python sont utilisées.
"""

import os
import json
import sys

# Charge le fichier .env
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("✅ Fichier .env chargé")
except:
    print("⚠️  python-dotenv non installé")

# Import du module
from create_modal_runtime_v2 import build_and_deploy_runtime, run_in_runtime

print("\n" + "=" * 70)
print("TEST DES VERSIONS EXACTES DE PYTHON")
print("=" * 70)

# Test 1: Python 3.12.3 (version exacte)
print("\n📦 Test 1: Python 3.12.3 (version exacte)")
print("-" * 50)

result1 = build_and_deploy_runtime(
    lang="python",
    lang_version="3.12.3",  # Version EXACTE
    deps_lang=[{"name": "requests", "version": "2.32.3"}],
    modal_env="main",
    app_name="test-python-3123"
)

if result1.get("ok"):
    print("✅ Runtime Python 3.12.3 créé avec succès")
    
    # Vérifier la version exacte
    test_code = """
import sys
import platform

result = {
    "python_version_full": sys.version,
    "python_version_info": list(sys.version_info),
    "platform_python": platform.python_version(),
}
"""
    
    exec_result = run_in_runtime(
        app_name=result1["app_name"],
        func_name=result1["func_name"],
        code=test_code,
    )
    
    if exec_result.get("ok"):
        data = exec_result.get("function_return", {})
        platform_version = data.get("platform_python", "")
        version_info = data.get("python_version_info", [])
        
        print(f"\n📊 Version détectée:")
        print(f"  - Platform version: {platform_version}")
        print(f"  - Version info: {version_info[:3]}")
        print(f"  - Version complète: {data.get('python_version_full', '').split()[0]}")
        
        # Vérifier que c'est bien 3.12.3
        expected = "3.12.3"
        if platform_version == expected:
            print(f"✅ Version exacte confirmée: {expected}")
        else:
            print(f"⚠️  Version attendue: {expected}, obtenue: {platform_version}")
    else:
        print(f"❌ Erreur d'exécution: {exec_result.get('error')}")
else:
    print(f"❌ Erreur de création: {result1.get('error')}")

# Test 2: Python 3.11.9 (une autre version exacte)
print("\n📦 Test 2: Python 3.11.9 (version exacte)")
print("-" * 50)

result2 = build_and_deploy_runtime(
    lang="python",
    lang_version="3.11.9",  # Version EXACTE
    deps_lang=[{"name": "numpy", "version": "1.26.4"}],
    modal_env="main",
    app_name="test-python-3119"
)

if result2.get("ok"):
    print("✅ Runtime Python 3.11.9 créé avec succès")
    
    # Vérifier la version exacte
    exec_result = run_in_runtime(
        app_name=result2["app_name"],
        func_name=result2["func_name"],
        code=test_code,
    )
    
    if exec_result.get("ok"):
        data = exec_result.get("function_return", {})
        platform_version = data.get("platform_python", "")
        
        print(f"\n📊 Version détectée:")
        print(f"  - Platform version: {platform_version}")
        
        # Vérifier que c'est bien 3.11.9
        expected = "3.11.9"
        if platform_version == expected:
            print(f"✅ Version exacte confirmée: {expected}")
        else:
            print(f"⚠️  Version attendue: {expected}, obtenue: {platform_version}")
    else:
        print(f"❌ Erreur d'exécution: {exec_result.get('error')}")
else:
    print(f"❌ Erreur de création: {result2.get('error')}")

print("\n" + "=" * 70)
print("FIN DES TESTS DE VERSIONS EXACTES")
print("=" * 70)