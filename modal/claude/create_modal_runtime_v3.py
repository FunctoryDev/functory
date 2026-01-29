#!/usr/bin/env python3
"""
Script de création d'environnements runtime Modal dynamiques - VERSION 3
Support multi-langages avec optimisation de compilation pour performances maximales

Langages supportés:
- Niveau 1 (priorité haute): Python, Go, Rust, Node.js, Julia
- Niveau 2 (niche/legacy): R, PHP, C/C++, Swift, Kotlin, Java, TypeScript
"""

import os
import sys
import json
import hashlib
from typing import Any, Optional, Dict, List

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
# CONFIGURATION DES LANGAGES
# ============================================================================

LANGUAGE_CONFIG = {
    # Niveau 1: Langages prioritaires avec compilation/optimisation
    "python": {
        "level": 1,
        "image_base": "python:{version}-slim",
        "execution_mode": "native",
        "file_extension": ".py",
        "runner_command": "python",
    },
    "go": {
        "level": 1,
        "image_base": "golang:{version}-alpine",
        "execution_mode": "compiled",
        "file_extension": ".go",
        "compile_command": "go build -o /tmp/main {file}",
        "runner_command": "/tmp/main",
    },
    "rust": {
        "level": 1,
        "image_base": "rust:{version}-slim",
        "execution_mode": "compiled",
        "file_extension": ".rs",
        "compile_command": "rustc -O -o /tmp/main {file}",
        "runner_command": "/tmp/main",
    },
    "node": {
        "level": 1,
        "image_base": "node:{version}-slim",
        "execution_mode": "native",
        "file_extension": ".js",
        "runner_command": "node",
    },
    "julia": {
        "level": 1,
        "image_base": "julia:{version}-slim",
        "execution_mode": "precompiled",  # Peut être précompilé avec PackageCompiler
        "file_extension": ".jl",
        "runner_command": "julia",
        "precompile_setup": """
# Setup Julia precompilation dans l'image
RUN julia -e 'using Pkg; Pkg.add("PackageCompiler")'
""",
    },
    
    # Niveau 2: Langages de niche avec support basique ou optimisé
    "r": {
        "level": 2,
        "image_base": "r-base:{version}",
        "execution_mode": "native",
        "file_extension": ".R",
        "runner_command": "Rscript",
    },
    "php": {
        "level": 2,
        "image_base": "php:{version}-cli",
        "execution_mode": "native",
        "file_extension": ".php",
        "runner_command": "php",
    },
    "c": {
        "level": 2,
        "image_base": "gcc:latest",  # Pas de versioning direct
        "execution_mode": "compiled",
        "file_extension": ".c",
        "compile_command": "gcc -O3 -static -o /tmp/main {file} -lm",
        "runner_command": "/tmp/main",
    },
    "cpp": {
        "level": 2,
        "image_base": "gcc:latest",
        "execution_mode": "compiled",
        "file_extension": ".cpp",
        "compile_command": "g++ -O3 -static -o /tmp/main {file}",
        "runner_command": "/tmp/main",
    },
    "swift": {
        "level": 2,
        "image_base": "swift:{version}-slim",
        "execution_mode": "compiled",
        "file_extension": ".swift",
        "compile_command": "swiftc -O -o /tmp/main {file}",
        "runner_command": "/tmp/main",
    },
    "kotlin": {
        "level": 2,
        "image_base": "openjdk:17-slim",  # Kotlin sur JVM
        "execution_mode": "jvm",
        "file_extension": ".kt",
        "setup_commands": [
            "apt-get update && apt-get install -y wget unzip",
            "wget https://github.com/JetBrains/kotlin/releases/download/v1.9.22/kotlin-compiler-1.9.22.zip",
            "unzip kotlin-compiler-1.9.22.zip -d /opt",
            "ln -s /opt/kotlinc/bin/kotlinc /usr/local/bin/kotlinc",
            "ln -s /opt/kotlinc/bin/kotlin /usr/local/bin/kotlin",
        ],
        "compile_command": "kotlinc {file} -include-runtime -d /tmp/main.jar",
        "runner_command": "java -jar /tmp/main.jar",
    },
    "java": {
        "level": 2,
        "image_base": "openjdk:{version}-slim",
        "execution_mode": "jvm",
        "file_extension": ".java",
        "compile_command": "javac -d /tmp {file} && cd /tmp && jar cfe main.jar Main *.class",
        "runner_command": "java -jar /tmp/main.jar",
    },
    "typescript": {
        "level": 2,
        "image_base": "node:{version}-slim",
        "execution_mode": "transpiled",
        "file_extension": ".ts",
        "setup_commands": [
            "npm install -g typescript @types/node",
        ],
        "compile_command": "tsc --outDir /tmp {file}",
        "runner_command": "node /tmp/*.js",
    },
}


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
# CONSTRUCTION DES DÉPENDANCES PAR LANGAGE
# ============================================================================

def _build_lang_deps(lang: str, deps_lang: List[Dict]) -> List[str]:
    """Construit les commandes d'installation des dépendances selon le langage."""
    commands = []
    
    if not deps_lang:
        return commands
    
    if lang == "python":
        packages = []
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                packages.append(f"{name}=={version}" if version else name)
        if packages:
            commands.append(f"pip install {' '.join(packages)}")
    
    elif lang == "node" or lang == "typescript":
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}@{version}" if version else name
                commands.append(f"npm install -g {pkg}")
    
    elif lang == "go":
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}@v{version}" if version else f"{name}@latest"
                commands.append(f"go get {pkg}")
    
    elif lang == "rust":
        # Pour Rust, on utilise cargo (si un Cargo.toml est fourni)
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            if name:
                commands.append(f"cargo install {name}")
    
    elif lang == "julia":
        pkgs = []
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            if name:
                pkgs.append(f'"{name}"')
        if pkgs:
            pkg_list = ", ".join(pkgs)
            commands.append(f'julia -e "using Pkg; Pkg.add([{pkg_list}])"')
    
    elif lang == "r":
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            if name:
                commands.append(f'R -e "install.packages(\'{name}\', repos=\'https://cloud.r-project.org/\')"')
    
    elif lang == "php":
        # Utilise composer si disponible
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}:{version}" if version else name
                commands.append(f"composer require {pkg}")
    
    return commands


def _build_apt_packages(deps_cli: list[dict]) -> list[str]:
    """Extrait la liste des packages apt à installer."""
    packages = []
    for dep in deps_cli:
        name = dep.get("name", "").strip()
        if name:
            packages.append(name)
    return packages


# ============================================================================
# CONSTRUCTION D'IMAGE MODAL MULTI-LANGAGES
# ============================================================================

def create_modal_image(
    *,
    lang: str,
    lang_version: str,
    deps_lang: list | None = None,
    deps_cli: list | None = None,
) -> tuple[modal.Image, Dict]:
    """
    Crée une image Modal optimisée pour le langage spécifié.
    
    Returns:
        Tuple (image, config) avec l'image Modal et la config du langage
    """
    lang = lang.strip().lower()
    deps_lang = _norm_dep_list(deps_lang or [])
    deps_cli = _norm_dep_list(deps_cli or [])
    
    # Récupère la configuration du langage
    if lang not in LANGUAGE_CONFIG:
        raise ValueError(f"Langage non supporté: {lang}. Langages supportés: {', '.join(LANGUAGE_CONFIG.keys())}")
    
    config = LANGUAGE_CONFIG[lang]
    
    # Construit l'image de base
    if "{version}" in config["image_base"]:
        image_name = config["image_base"].format(version=lang_version)
    else:
        image_name = config["image_base"]
    
    image = modal.Image.from_registry(image_name)
    
    # Installe les dépendances système de base
    if lang in ["python", "node", "typescript", "go", "rust", "julia", "php"]:
        # Paquets de base utiles pour la plupart des langages
        image = image.apt_install("curl", "wget", "git", "build-essential")
    
    # Setup spécifique au langage
    if lang == "python":
        image = image.pip_install("pip==24.2", "setuptools", "wheel")
        # Installe les dépendances Python
        for dep in deps_lang:
            name = dep.get("name", "").strip()
            version = dep.get("version")
            if name:
                pkg = f"{name}=={version}" if version else name
                image = image.pip_install(pkg)
    
    elif lang == "julia" and config.get("precompile_setup"):
        # Setup pour précompilation Julia
        image = image.run_commands(config["precompile_setup"])
    
    elif lang in ["kotlin", "typescript"] and config.get("setup_commands"):
        # Commandes de setup spéciales
        for cmd in config["setup_commands"]:
            image = image.run_commands(cmd)
    
    elif lang == "php":
        # Installe Composer pour PHP
        image = image.run_commands(
            "curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer"
        )
    
    # Installe les dépendances du langage
    dep_commands = _build_lang_deps(lang, deps_lang)
    for cmd in dep_commands:
        image = image.run_commands(cmd)
    
    # Installe les dépendances CLI/système
    apt_packages = _build_apt_packages(deps_cli)
    if apt_packages:
        image = image.apt_install(*apt_packages)
    
    return image, config


# ============================================================================
# GÉNÉRATION DU CODE D'EXÉCUTION PAR LANGAGE
# ============================================================================

def generate_execution_code(lang: str, config: Dict) -> str:
    """Génère le code d'exécution adapté au langage."""
    
    execution_mode = config.get("execution_mode", "native")
    file_ext = config.get("file_extension", ".txt")
    
    if execution_mode == "compiled":
        # Pour les langages compilés (Go, Rust, C, C++, Swift)
        return f'''
def execute_code(code: str, requirements_line: str = "") -> dict:
    """Exécute du code {lang}."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix="{file_ext}", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Compile le code
        compile_cmd = "{config.get('compile_command', '')}".format(file=source_file)
        result = subprocess.run(
            compile_cmd.split(),
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {{"ok": False, "error": f"Compilation failed: {{result.stderr or result.stdout}}"}}
        
        # Exécute le binaire compilé
        result = subprocess.run(
            ["{config.get('runner_command', '/tmp/main')}"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        if os.path.exists("/tmp/main"):
            os.unlink("/tmp/main")
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    
    elif execution_mode == "jvm":
        # Pour les langages JVM (Java, Kotlin)
        return f'''
def execute_code(code: str, requirements_line: str = "") -> dict:
    """Exécute du code {lang}."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix="{file_ext}", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Compile le code
        compile_cmd = "{config.get('compile_command', '')}".format(file=source_file)
        result = subprocess.run(
            compile_cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {{"ok": False, "error": f"Compilation failed: {{result.stderr or result.stdout}}"}}
        
        # Exécute le JAR
        result = subprocess.run(
            "{config.get('runner_command', 'java -jar /tmp/main.jar')}".split(),
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    
    elif execution_mode == "transpiled":
        # Pour TypeScript
        return f'''
def execute_code(code: str, requirements_line: str = "") -> dict:
    """Exécute du code TypeScript."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix=".ts", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Transpile TypeScript vers JavaScript
        result = subprocess.run(
            ["tsc", source_file, "--outDir", "/tmp"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {{"ok": False, "error": f"TypeScript compilation failed: {{result.stderr}}"}}
        
        # Trouve le fichier JS généré
        js_file = source_file.replace(".ts", ".js").replace(os.path.dirname(source_file), "/tmp")
        
        # Exécute le JavaScript
        result = subprocess.run(
            ["node", js_file],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        if os.path.exists(js_file):
            os.unlink(js_file)
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''
    
    elif lang == "python":
        # Python garde son exécution spéciale
        return '''
def execute_code(code: str, requirements_line: str = "") -> dict:
    """Exécute du code Python."""
    import sys
    import tempfile
    import shutil
    import subprocess
    import runpy
    from pathlib import Path
    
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
                return {"ok": False, "error": f"pip failed: {r.stderr or r.stdout}"}
            sys.path.insert(0, str(site))
        
        sys.path.insert(0, tmp)
        ns = runpy.run_path(str(script), run_name="__main__")
        return {"ok": True, "function_return": ns.get("result", ns)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''
    
    else:
        # Pour les langages interprétés natifs (Node, Julia, R, PHP)
        runner = config.get("runner_command", "echo")
        return f'''
def execute_code(code: str, requirements_line: str = "") -> dict:
    """Exécute du code {lang}."""
    import tempfile
    import subprocess
    import os
    
    try:
        # Crée le fichier source
        with tempfile.NamedTemporaryFile(suffix="{file_ext}", mode="w", delete=False) as f:
            f.write(code)
            source_file = f.name
        
        # Exécute directement le code
        result = subprocess.run(
            ["{runner}", source_file],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        os.unlink(source_file)
        
        if result.returncode != 0:
            return {{"ok": False, "error": result.stderr or result.stdout}}
        
        return {{"ok": True, "function_return": {{"output": result.stdout, "stderr": result.stderr}}}}
    
    except Exception as e:
        return {{"ok": False, "error": str(e)}}
'''


# ============================================================================
# CRÉATION ET DÉPLOIEMENT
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
    Construit et déploie un environnement runtime multi-langages sur Modal.
    """
    try:
        deps_lang = _norm_dep_list(deps_lang or [])
        deps_cli = _norm_dep_list(deps_cli or [])
        
        # Vérifie que le langage est supporté
        lang_lower = lang.strip().lower()
        if lang_lower not in LANGUAGE_CONFIG:
            supported = ", ".join(sorted(LANGUAGE_CONFIG.keys()))
            return {
                "ok": False,
                "error": f"Langage '{lang}' non supporté. Langages disponibles: {supported}"
            }
        
        # Calcule le hash
        build_hash = compute_runtime_env_hash(
            lang=lang_lower,
            lang_version=lang_version,
            deps_lang=deps_lang,
            deps_cli=deps_cli,
        )
        
        # Génère les noms
        if not app_name:
            app_name = f"functory-runtime-{lang_lower}-{lang_version.replace('.', '').replace('-', '')}"
        
        image_name = f"img_{build_hash[:12]}"
        func_name = "run_script"
        
        print(f"🔧 Configuration:")
        print(f"  - Langage: {lang_lower} v{lang_version}")
        print(f"  - Niveau: {LANGUAGE_CONFIG[lang_lower]['level']}")
        print(f"  - Mode: {LANGUAGE_CONFIG[lang_lower].get('execution_mode', 'native')}")
        print(f"  - App: {app_name}")
        print(f"  - Fonction: {func_name}")
        print(f"  - Hash: {build_hash[:16]}...")
        
        # Crée l'image et récupère la config
        image, config = create_modal_image(
            lang=lang_lower,
            lang_version=lang_version,
            deps_lang=deps_lang,
            deps_cli=deps_cli,
        )
        
        # Génère le code d'exécution adapté au langage
        execution_code = generate_execution_code(lang_lower, config)
        
        # Génère le code de construction de l'image pour le script Modal
        image_steps = []
        
        # Image de base
        if "{version}" in config["image_base"]:
            base_image = config["image_base"].format(version=lang_version)
        else:
            base_image = config["image_base"]
        image_steps.append(f'image = modal.Image.from_registry("{base_image}")')
        
        # Paquets de base
        if lang_lower in ["python", "node", "typescript", "go", "rust", "julia", "php"]:
            image_steps.append('image = image.apt_install("curl", "wget", "git", "build-essential")')
        
        # Setup spécifique
        if lang_lower == "python":
            image_steps.append('image = image.pip_install("pip==24.2", "setuptools", "wheel")')
            for dep in deps_lang:
                name = dep.get("name", "").strip()
                version = dep.get("version")
                if name:
                    pkg = f"{name}=={version}" if version else name
                    image_steps.append(f'image = image.pip_install("{pkg}")')
        
        elif lang_lower in ["kotlin", "typescript"] and config.get("setup_commands"):
            for cmd in config["setup_commands"]:
                image_steps.append(f'image = image.run_commands("{cmd}")')
        
        elif lang_lower == "php":
            image_steps.append('image = image.run_commands("curl -sS https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer")')
        
        # Dépendances du langage
        dep_commands = _build_lang_deps(lang_lower, deps_lang)
        for cmd in dep_commands:
            image_steps.append(f'image = image.run_commands("{cmd}")')
        
        # Dépendances système
        apt_packages = _build_apt_packages(deps_cli)
        if apt_packages:
            packages_str = ', '.join([f'"{p}"' for p in apt_packages])
            image_steps.append(f'image = image.apt_install({packages_str})')
        
        image_code = '\n'.join(image_steps)
        
        # Créer le script Modal
        modal_script = f"""#!/usr/bin/env python3
# Script Modal généré automatiquement
# App: {app_name}
# Langage: {lang_lower} v{lang_version}
# Hash: {build_hash}

import os
os.environ["MODAL_ENVIRONMENT"] = "{modal_env}"

import modal

# Créer l'app
app = modal.App("{app_name}")

# Construire l'image
{image_code}

# Fonction d'exécution adaptée au langage {lang_lower}
{execution_code}

@app.function(image=image, timeout=60*15)
def run_script(code: str, requirements_line: str = "") -> dict:
    return execute_code(code, requirements_line)

if __name__ == "__main__":
    app.deploy()
"""
        
        # Écrire et déployer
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
        
        print(f"📝 Script Modal créé: {script_path}")
        
        # Déployer via subprocess
        print("🚀 Déploiement sur Modal...")
        import subprocess
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            env={**os.environ, "MODAL_ENVIRONMENT": modal_env}
        )
        
        # Nettoyer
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
            "lang": lang_lower,
            "lang_version": lang_version,
            "level": LANGUAGE_CONFIG[lang_lower]["level"],
            "execution_mode": LANGUAGE_CONFIG[lang_lower].get("execution_mode", "native"),
        }
    
    except Exception as e:
        import traceback
        return {
            "ok": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


def run_in_runtime(
    *,
    app_name: str,
    func_name: str,
    code: str,
    requirements: list[str] | None = None,
    app_object: Any = None,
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
# INFORMATIONS ET AIDE
# ============================================================================

def list_supported_languages() -> Dict[str, List[str]]:
    """Retourne la liste des langages supportés par niveau."""
    level1 = []
    level2 = []
    
    for lang, config in LANGUAGE_CONFIG.items():
        if config["level"] == 1:
            level1.append(lang)
        else:
            level2.append(lang)
    
    return {
        "level1": sorted(level1),
        "level2": sorted(level2),
    }


def get_language_info(lang: str) -> Dict:
    """Retourne les informations détaillées sur un langage."""
    lang = lang.strip().lower()
    if lang not in LANGUAGE_CONFIG:
        return {"error": f"Langage '{lang}' non supporté"}
    
    config = LANGUAGE_CONFIG[lang]
    return {
        "language": lang,
        "level": config["level"],
        "execution_mode": config.get("execution_mode", "native"),
        "image_base": config["image_base"],
        "file_extension": config.get("file_extension", ""),
        "compiled": config.get("execution_mode") in ["compiled", "jvm", "transpiled"],
    }


# ============================================================================
# TEST RAPIDE
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("MODAL RUNTIME v3 - Support Multi-Langages")
    print("=" * 70)
    
    langs = list_supported_languages()
    print("\n📚 Langages supportés:")
    print(f"  Niveau 1 (priorité haute): {', '.join(langs['level1'])}")
    print(f"  Niveau 2 (niche/legacy): {', '.join(langs['level2'])}")
    
    # Test avec Python
    print("\n" + "=" * 70)
    print("TEST: Python 3.12.3")
    print("=" * 70)
    
    result = build_and_deploy_runtime(
        lang="python",
        lang_version="3.12.3",
        deps_lang=[{"name": "requests", "version": "2.32.3"}],
        modal_env="main",
    )
    
    if result.get("ok"):
        print(f"✅ Succès! App: {result['app_name']}")
        
        test_code = """
import sys
import platform
result = {
    "python": platform.python_version(),
    "message": "Hello from Python on Modal!"
}
"""
        exec_result = run_in_runtime(
            app_name=result["app_name"],
            func_name="run_script",
            code=test_code,
        )
        print(f"📊 Résultat: {json.dumps(exec_result, indent=2)}")
    else:
        print(f"❌ Erreur: {result.get('error')}")