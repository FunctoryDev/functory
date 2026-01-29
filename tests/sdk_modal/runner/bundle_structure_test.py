import os
import json
import base64
import zipfile
import tempfile
import modal


def create_nested_bundle():
    """
    Crée une structure de bundle comme ceci :

        tmp_dir/
          main.py
          mypkg/
            __init__.py
            utils.py

    - main.py importe et utilise mypkg.utils.
    - Le tout est zippé et renvoyé sous forme (bundle_b64, tmp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_nested_test_")

    # Paths
    main_py_path = os.path.join(tmp_dir, "main.py")
    mypkg_dir = os.path.join(tmp_dir, "mypkg")
    os.makedirs(mypkg_dir, exist_ok=True)
    init_py_path = os.path.join(mypkg_dir, "__init__.py")
    utils_py_path = os.path.join(mypkg_dir, "utils.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    # --- mypkg/__init__.py ---
    with open(init_py_path, "w", encoding="utf-8") as f:
        f.write(
            "# Package mypkg pour test Functory / Modal\n"
            "from .utils import greet, add\n"
        )

    # --- mypkg/utils.py ---
    with open(utils_py_path, "w", encoding="utf-8") as f:
        f.write(
            "def greet(name: str) -> str:\n"
            "    return f'Hello {name} from mypkg.utils 👋'\n"
            "\n"
            "def add(a: int, b: int) -> int:\n"
            "    return a + b\n"
        )

    # --- main.py ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "import sys\n"
            "import os\n"
            "from mypkg import greet, add\n"
            "\n"
            "print('=== Début main.py (nested bundle test) ===', flush=True)\n"
            "print('Version Python:', sys.version, flush=True)\n"
            "print('CWD:', os.getcwd(), flush=True)\n"
            "print('Contenu CWD:', os.listdir('.'), flush=True)\n"
            "print('Contenu mypkg:', os.listdir('mypkg'), flush=True)\n"
            "\n"
            "msg = greet('Functory')\n"
            "print('greet(\"Functory\") ->', msg, flush=True)\n"
            "\n"
            "s = add(2, 40)\n"
            "print('add(2, 40) ->', s, flush=True)\n"
            "\n"
            "if s == 42:\n"
            "    print('✅ Test OK : add(2, 40) == 42', flush=True)\n"
            "else:\n"
            "    print('❌ Test FAIL : add(2, 40) != 42', flush=True)\n"
            "\n"
            "print('=== Fin main.py (nested bundle test) ===', flush=True)\n"
        )

    # --- zip du main.py + mypkg/ ---
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        # main.py
        zipf.write(main_py_path, arcname="main.py")
        # package mypkg
        zipf.write(init_py_path, arcname="mypkg/__init__.py")
        zipf.write(utils_py_path, arcname="mypkg/utils.py")

    # --- encodage base64 ---
    with open(zip_path, "rb") as f:
        b64_data = base64.b64encode(f.read()).decode("ascii")

    return b64_data, tmp_dir


def cleanup(temp_dir: str) -> None:
    """
    Supprime récursivement le dossier temporaire.
    """
    try:
        for root, dirs, files in os.walk(temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(temp_dir)
    except Exception as e:
        print("⚠️ Erreur cleanup:", e)


def main():
    print("📦 Création du bundle de test (nested package)…")
    bundle_b64, temp_dir = create_nested_bundle()

    try:
        print("📡 Lookup Modal (stream_bundle)…")

        # 🔥 Fonction streaming déployée : functory-bundle-executor.stream_bundle
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle")

        print("📡 Démarrage du streaming (remote_gen)…\n")

        body = {
            "bundle_zip_b64": bundle_b64,
            "entrypoint": "main.py",
            "requirements": [],   # pas de deps pip, on teste juste la structure de bundle
            "pyver": "3.11",      # optionnel, juste pour la meta
        }

        # remote_gen renvoie un générateur synchrone → `for`, pas `async for`
        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            etype = event.get("type")

            if etype == "stage":
                stage = event.get("stage")
                print(f"🟦 [stage] {stage} | meta={event.get('meta')}")
            elif etype == "log":
                line = event.get("line", "")
                print(f"🟩 [log] {line}")
            elif etype == "result":
                print("\n✅ [result] Reçu résultat final :")
                print(json.dumps(event["result"], indent=2, ensure_ascii=False))
            else:
                print("❓ [event]", event)

        print("\n✔️ Streaming terminé.")

    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


if __name__ == "__main__":
    main()
