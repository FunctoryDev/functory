import os
import json
import base64
import zipfile
import tempfile
import modal


def create_test_bundle():
    """
    Crée un main.py qui imprime un incrément toutes les 0.1 s pendant 5 s,
    le zippe, et renvoie (bundle_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    # --- main.py : boucle avec incréments toutes les 0.1 s ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "import time\n"
            "import sys\n"
            "\n"
            "for i in range(50):\n"
            "    print(f'tick {i}', flush=True)\n"
            "    time.sleep(0.1)\n"
            "\n"
            "print('done', flush=True)\n"
            "print('Version Python:', sys.version, flush=True)\n"
        )

    # --- zip du main.py ---
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(main_py_path, arcname="main.py")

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
    print("📦 Création du bundle de test…")
    bundle_b64, temp_dir = create_test_bundle()

    try:
        print("📡 Lookup Modal (stream_bundle)…")

        # 🔥 Fonction streaming déployée : functory-bundle-executor.stream_bundle
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle")

        print("📡 Démarrage du streaming (remote_gen)…\n")

        # ⚠️ remote_gen ici renvoie un générateur synchrones → on utilise `for`, pas `async for`
        for event in fn.remote_gen(
            body={
                "bundle_zip_b64": bundle_b64,
                "entrypoint": "main.py",
                "requirements": [],  # tu peux en ajouter pour tester la pip install
            },
            api_key="",
            server_base="",
            xsk_headers={},
        ):
            etype = event.get("type")

            if etype == "stage":
                stage = event.get("stage")
                print(f"🟦 [stage] {stage}")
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
