import os
import json
import base64
import zipfile
import tempfile
import modal


# =====================================================
# 1) Créer un bundle contenant une fonction main(texto)
# =====================================================
def create_test_bundle():
    """
    Crée un bundle avec une fonction main(texto: str)
    qui imprime la valeur de l’argument.
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_test_args_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    # --- main.py ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "import os\n"
            "import sys\n"
            "import json\n"
            "\n"
            "raw = os.environ.get('FUNCTORY_ARGS', '{}')\n"
            "args = json.loads(raw)\n"
            "\n"
            "texto = args.get('texto', None)\n"
            "print('texto value:', texto, flush=True)\n"
        )

    # --- zip du main.py ---
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(main_py_path, arcname="main.py")

    # --- encodage base64 ---
    with open(zip_path, "rb") as f:
        b64_data = base64.b64encode(f.read()).decode("ascii")

    return b64_data, tmp_dir


# =====================================================
# 2) Cleanup
# =====================================================
def cleanup(temp_dir: str) -> None:
    try:
        for root, dirs, files in os.walk(temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(temp_dir)
    except Exception as e:
        print("⚠️ Erreur cleanup:", e)


# =====================================================
# 3) Test réel : appeler stream_bundle
# =====================================================
def main():
    print("📦 Création du bundle de test (args)…")
    bundle_b64, temp_dir = create_test_bundle()

    try:
        print("📡 Lookup Modal (stream_bundle)…")

        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle")

        print("📡 Démarrage du streaming…\n")

        # Test du passage d’arguments
        body = {
            "bundle_zip_b64": bundle_b64,
            "entrypoint": "main.py",
            "requirements": [],
            "pyver": "3.11",
            "env": {
                "FUNCTORY_ARGS": json.dumps({"texto": "oui c'est bon"})
            },
        }

        for event in fn.remote_gen(
            body=body,
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            etype = event.get("type")

            if etype == "stage":
                print(f"🟦 [stage] {event.get('stage')}")

            elif etype == "log":
                print(f"🟩 [log] {event.get('line', '')}")

            elif etype == "result":
                print("\n✅ [result] FIN D’EXÉCUTION :")
                print(json.dumps(event["result"], indent=2, ensure_ascii=False))

            else:
                print("❓ [event]", event)

        print("\n✔️ Test terminé.")

    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


if __name__ == "__main__":
    main()
