#!/usr/bin/env python3
"""
Script de création d'environnements runtime Modal dynamiques - VERSION SIMPLIFIÉE
Utilise une approche plus directe pour éviter les problèmes de bytecode
"""

import os
import sys
import json
import hashlib
from typing import Any, Optional

# Charge .env si présent
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Normalise les variables d'auth Modal
if not os.getenv("MODAL_TOKEN_ID") and os.getenv("MODAL_token_id"):
    os.environ["MODAL_TOKEN_ID"] = os.environ["MODAL_token_id"].strip('"\'')

if not os.getenv("MODAL_TOKEN_SECRET") and os.getenv("MODAL_token_secret"):
    os.environ["MODAL_TOKEN_SECRET"] = os.environ["MODAL_token_secret"].strip('"\'')

# Environnement Modal
env = os.getenv("FUNCTORY_MODAL_ENV") or os.getenv("MODAL_ENVIRONMENT") or "main"
os.environ["MODAL_ENVIRONMENT"] = env

import modal


# ============================================================================
# HELPERS DE NORMALISATION
# ============================================================================

def _norm_dep_item(x: Any) -> dict:
    """Normalise un item de dépendance."""
    if isinstance(x, dict):
        name = str(x.get("name", "")).strip()
        ver = (None if x.get("version") in (None, "", "null") else str(x.get("version")).strip())
        return {"name": name, "version": ver}
    if isinstance(x, str):
        s = x.strip()
        if "==" in s:
            n, v = s.split("==", 1)
            return {"name": n.strip(), "version": v.strip()}
        return {"name": s, "version": None}
    return {"name": str(x), "version": None}


def _norm_dep_list(xs: Any) -> list[dict]:
    """Normalise et trie une liste de dépendances."""
    arr = xs if isinstance(xs, list) else []
    norm = [_norm_dep_item(x) for x in arr]
    norm.sort(key=lambda d: (d.get("name", ""), d.get("version") is None, d.get("version") or ""))
    return norm


def compute_runtime_env_hash(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> str:
    """SHA-256 sur JSON trié du quadruplet."""
    payload = {
        "lang": str(lang).strip().lower(),
        "lang_version": str(lang_version).strip(),
        "deps_lang": _norm_dep_list(deps_lang or []),
        "deps_cli": _norm_dep_list(deps_cli or []),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


# ============================================================================
# CONSTRUCTION D'IMAGE MODAL
# ============================================================================

def _build_pip_packages(deps_lang: list[dict]) -> list[str]:
    """Convertit la liste de dépendances en format pip install."""
    packages = []
    for dep in deps_lang:
        name = dep.get("name", "").strip()
        version = dep.get("version")
        if not name:
            continue
        if version:
            packages.append(f"{name}=={version}")
        else:
            packages.append(name)
    return packages


def _build_apt_packages(deps_cli: list[dict]) -> list[str]:
    """Extrait la liste des packages apt à installer."""
    packages = []
    for dep in deps_cli:
        name = dep.get("name", "").strip()
        if name:
            packages.append(name)
    return packages


def create_modal_image(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> modal.Image:
    """Crée une image Modal basée sur les spécifications."""
    lang = lang.strip().lower()
    deps_lang = _norm_dep_list(deps_lang or [])
    deps_cli = _norm_dep_list(deps_cli or [])
    
    if lang == "python":
        # Utilise la version EXACTE de Python (format: 3.x.x)
        # Les images Docker Python officielles utilisent ce format exact
        image = modal.Image.from_registry(f"python:{lang_version}-slim")
        image = image.pip_install("pip==24.2", "setuptools", "wheel")
        
        pip_packages = _build_pip_packages(deps_lang)
        if pip_packages:
            image = image.pip_install(*pip_packages)
    
    elif lang == "node":
        # Pour Node, on peut aussi utiliser la version exacte si disponible
        image = modal.Image.from_registry(f"node:{lang_version}-slim")
    
    elif lang == "go":
        # Pour Go, utilise la version exacte
        image = modal.Image.from_registry(f"golang:{lang_version}")
    
    else:
        raise ValueError(f"Langage non supporté: {lang}")
    
    apt_packages = _build_apt_packages(deps_cli)
    if apt_packages:
        image = image.apt_install(*apt_packages)
    
    return image


# ============================================================================
# CRÉATION ET DÉPLOIEMENT SIMPLIFIÉ
# ============================================================================

def build_and_deploy_runtime(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
    modal_env: str = "main",
    app_name: str | None = None,
) -> dict:
    """
    Construit et déploie un environnement runtime sur Modal.
    Version simplifiée qui crée un script Python séparé pour Modal.
    """
    try:
        deps_lang = _norm_dep_list(deps_lang or [])
        deps_cli = _norm_dep_list(deps_cli or [])
        
        # Calcule le hash
        build_hash = compute_runtime_env_hash(
            lang=lang,
            lang_version=lang_version,
            deps_lang=deps_lang,
            deps_cli=deps_cli,
        )
        
        # Génère les noms
        if not app_name:
            app_name = f"functory-runtime-{lang}-{lang_version.replace('.', '')}"
        
        image_name = f"img_{build_hash[:12]}"
        func_name = "run_script"
        
        print(f"✓ Configuration:")
        print(f"  - App: {app_name}")
        print(f"  - Image: {image_name}")
        print(f"  - Fonction: {func_name}")
        print(f"  - Build hash: {build_hash[:16]}...")
        print(f"  - Environnement: {modal_env}")
        
        # Créer un script Python autonome pour Modal
        pip_packages = _build_pip_packages(deps_lang)
        apt_packages = _build_apt_packages(deps_cli)
        
        # Génère le code de construction de l'image
        image_steps = []
        if lang == "python":
            # Utilise la version EXACTE de Python (format: 3.x.x)
            image_steps.append(f'image = modal.Image.from_registry("python:{lang_version}-slim")')
            image_steps.append('image = image.pip_install("pip==24.2", "setuptools", "wheel")')
            if pip_packages:
                packages_str = ', '.join([f'"{p}"' for p in pip_packages])
                image_steps.append(f'image = image.pip_install({packages_str})')
        elif lang == "node":
            # Pour Node, utilise aussi la version exacte
            image_steps.append(f'image = modal.Image.from_registry("node:{lang_version}-slim")')
        elif lang == "go":
            # Pour Go, utilise la version exacte
            image_steps.append(f'image = modal.Image.from_registry("golang:{lang_version}")')
        
        if apt_packages:
            packages_str = ', '.join([f'"{p}"' for p in apt_packages])
            image_steps.append(f'image = image.apt_install({packages_str})')
        
        image_code = '\n'.join(image_steps)
        
        # Créer le script Modal
        modal_script = f"""#!/usr/bin/env python3
# Script Modal généré automatiquement
# App: {app_name}
# Hash: {build_hash}

import os
os.environ["MODAL_ENVIRONMENT"] = "{modal_env}"

import modal
import sys
import tempfile
import shutil
import subprocess
import runpy
from pathlib import Path

# Créer l'app
app = modal.App("{app_name}")

# Construire l'image
{image_code}

@app.function(image=image, timeout=60*15)
def run_script(code: str, requirements_line: str = "") -> dict:
    \"\"\"Exécute du code Python dans l'environnement.\"\"\"
    tmp = tempfile.mkdtemp(prefix="modal-run-")
    try:
        script = Path(tmp) / "script.py"
        script.write_text(code, encoding="utf-8")
        
        if requirements_line and requirements_line.strip():
            site = Path(tmp) / "site"
            site.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, "-m", "pip", "install",
                "--no-input", "--disable-pip-version-check",
                "--target", str(site),
                *requirements_line.split()
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if r.returncode != 0:
                return {{"ok": False, "error": f"pip failed: {{r.stderr or r.stdout}}"}}
            sys.path.insert(0, str(site))
        
        sys.path.insert(0, tmp)
        ns = runpy.run_path(str(script), run_name="__main__")
        return {{"ok": True, "function_return": ns.get("result", ns)}}
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    # Pour déploiement direct
    app.deploy()
"""
        
        # Écrire le script dans un fichier temporaire
        import tempfile
        script_file = tempfile.NamedTemporaryFile(
            mode='w', 
            suffix='.py', 
            prefix=f'modal_{app_name}_',
            delete=False
        )
        script_path = script_file.name
        script_file.write(modal_script)
        script_file.close()
        
        print(f"✓ Script Modal créé: {script_path}")
        
        # Déployer via subprocess
        print("⏳ Déploiement sur Modal...")
        import subprocess
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            env={**os.environ, "MODAL_ENVIRONMENT": modal_env}
        )
        
        # Nettoyer le fichier temporaire
        try:
            os.unlink(script_path)
        except:
            pass
        
        if result.returncode != 0:
            raise Exception(f"Déploiement échoué: {result.stderr or result.stdout}")
        
        print("✅ App déployée sur Modal!")
        
        return {
            "ok": True,
            "build_hash": build_hash,
            "app_name": app_name,
            "image_name": image_name,
            "func_name": func_name,
            "modal_env": modal_env,
        }
    
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
        }


def run_in_runtime(
    *,
    app_name: str,
    func_name: str,
    code: str,
    requirements: list[str] | None = None,
    app_object: Any = None,  # Non utilisé dans cette version
) -> dict:
    """
    Exécute du code dans un runtime déjà déployé.
    """
    try:
        reqs_line = " ".join(requirements or [])
        
        # Utilise l'API Modal pour récupérer la fonction
        fn = modal.Function.from_name(app_name, func_name)
        result = fn.remote(code, reqs_line)
        return result
        
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ============================================================================
# TEST RAPIDE
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("TEST DE DÉPLOIEMENT SIMPLIFIÉ")
    print("=" * 70)
    
    result = build_and_deploy_runtime(
        lang="python",
        lang_version="3.12",
        deps_lang=[
            {"name": "requests", "version": "2.32.3"},
        ],
        modal_env="main",
    )
    
    print("\nRésultat du déploiement:")
    print(json.dumps(result, indent=2))
    
    if result.get("ok"):
        print("\n" + "=" * 70)
        print("TEST D'EXÉCUTION")
        print("=" * 70)
        
        test_code = """
import sys
import requests

result = {
    "python_version": sys.version.split()[0],
    "requests_version": requests.__version__,
    "message": "Hello from Modal!",
}
"""
        
        exec_result = run_in_runtime(
            app_name=result["app_name"],
            func_name=result["func_name"],
            code=test_code,
        )
        
        print("Résultat de l'exécution:")
        print(json.dumps(exec_result, indent=2))