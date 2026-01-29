#!/usr/bin/env python3
"""
Test v4 bundle — vérifie l'exécution d'un projet zippé (main.py + util.py)
et la propagation correcte des args et variables d'environnement.
"""

import os
import sys
import time
import json
import tempfile
from pathlib import Path

# Charge .env si présent
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("✅ Fichier .env chargé")
except Exception:
    print("⚠️  python-dotenv non installé")

# --- Import résilient du module "create_modal_runtime_v4.1_arg_bundle.py"
def _import_bundle_module():
    # 1) tentative classique (si vous l'avez renommé en module importable)
    candidates = [
        "create_modal_runtime_v4_1_arg_bundle",
        "create_modal_runtime_v41_arg_bundle",
        "create_modal_runtime_v4_1_arg_bundle as cmr",
    ]
    for name in candidates:
        try:
            mod = __import__(name.split(" as ")[0], fromlist=["*"])
            return mod
        except Exception:
            pass

    # 2) chargement direct depuis le fichier avec un point dans le nom
    import importlib.util
    here = Path(__file__).resolve().parent
    file_name = "create_modal_runtime_v4.1_arg_bundle.py"
    file_path = here / file_name
    if not file_path.exists():
        # fallback: même dossier parent, au cas où
        file_path = Path.cwd() / file_name
    if not file_path.exists():
        raise FileNotFoundError(
            f"Impossible de trouver {file_name} à côté de ce test ou dans le CWD."
        )

    spec = importlib.util.spec_from_file_location("cmr_bundle", str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore
    return mod

cmr = _import_bundle_module()
build_and_deploy_runtime = cmr.build_and_deploy_runtime
run_in_runtime = cmr.run_in_runtime
estimate_cold_start_time = getattr(cmr, "estimate_cold_start_time", lambda *_: "~1.0s")

print("\n" + "=" * 80)
print("📦 TEST BUNDLE — Python (main.py + util.py)")
print("=" * 80)

# 1) Build du runtime Python minimal (pas de deps nécessaires pour ce test)
res = build_and_deploy_runtime(
    lang="python",
    lang_version="3.12.3",
    deps_lang=[],               # pas besoin de packages
    deps_cli=[],                # pas de deps système
    modal_env=os.getenv("MODAL_ENVIRONMENT", "main"),
    app_name="test-bundle-python-v4"
)

if not res.get("ok"):
    print(f"❌ Erreur de build runtime: {res.get('error')}")
    sys.exit(1)

print(f"✅ Runtime prêt — app: {res['app_name']}  | cold start estimé: {estimate_cold_start_time('python', 0)}")

# 2) Crée un bundle temporaire avec main.py + util.py
tmpdir = Path(tempfile.mkdtemp(prefix="bundle-test-"))
(main_py := tmpdir / "main.py").write_text(
    """#!/usr/bin/env python3
import os, sys, json
from util import add
if __name__ == "__main__":
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    b = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    out = {
        "lang": "python",
        "entry": "main.py",
        "args": sys.argv[1:],
        "sum": add(a, b),
        "FOO": os.environ.get("FOO"),
    }
    print(json.dumps(out, ensure_ascii=False))
""",
    encoding="utf-8",
)
(util_py := tmpdir / "util.py").write_text(
    """def add(a, b): return a + b
""",
    encoding="utf-8",
)

print(f"🧰 Bundle local créé dans: {tmpdir}")

# 3) Exécute le bundle (entrypoint implicite = main.py, args et env fournis)
print("\n▶️  Soumission du bundle et exécution...")
start = time.time()
exec_res = run_in_runtime(
    app_name=res["app_name"],
    func_name="run_script",     # ignoré si bundle_dir est renseigné
    code="",                    # ignoré
    bundle_dir=str(tmpdir),
    entrypoint=None,            # None → utilise le défaut "main.py" pour Python
    args=["19", "23"],          # 19 + 23 = 42
    env_vars={"FOO": "BAR"},
)
elapsed = time.time() - start

if not exec_res.get("ok"):
    print(f"❌ Erreur d'exécution: {exec_res.get('error')}")
    sys.exit(2)

output = exec_res.get("function_return", {}).get("output", "")
print(f"⏱️  Exécution terminée en {elapsed:.2f}s")
print("🖨️  Sortie brute:")
print(output)

# 4) Vérifications: parse le JSON imprimé par main.py
try:
    last_line = output.strip().splitlines()[-1]
    payload = json.loads(last_line)
except Exception as e:
    print(f"❌ Impossible de parser la sortie JSON: {e}")
    sys.exit(3)

ok = True
checks = [
    ("entry == 'main.py'", payload.get("entry") == "main.py"),
    ("sum == 42", payload.get("sum") == 42),
    ("args == ['19','23']", payload.get("args") == ["19", "23"]),
    ("FOO == 'BAR'", payload.get("FOO") == "BAR"),
]
for label, passed in checks:
    status = "✅" if passed else "❌"
    print(f"  {status} {label}")
    ok = ok and passed

print("\n" + ("🎉 TEST BUNDLE RÉUSSI !" if ok else "❌ TEST BUNDLE ÉCHOUÉ"))
sys.exit(0 if ok else 4)
