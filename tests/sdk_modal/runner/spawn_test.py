import os
import json
import base64
import zipfile
import tempfile
import time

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
        print("📡 Lookup Modal (run_bundle)…")

        # ⚠️ Ici on utilise la fonction NON-streaming:
        # functory-bundle-executor.run_bundle
        fn = modal.Function.from_name("functory-bundle-executor", "run_bundle")

        print("🚀 Spawn du job (fn.spawn)…")

        call = fn.spawn(
            body={
                "bundle_zip_b64": bundle_b64,
                "entrypoint": "main.py",
                "requirements": [],  # tu peux en ajouter pour tester la pip install
            },
            api_key="",
            server_base="",
            xsk_headers={},
        )

        print(f"🆔 FunctionCall object_id = {call.object_id}")
        print("⏳ Poll du résultat avec .get(timeout=0)…\n")

        # Pattern proche de la doc Modal (job queue)
        from modal.exception import OutputExpiredError

        while True:
            try:
                # timeout=0 → poll non bloquant ; si rien encore, TimeoutError
                result = call.get(timeout=0)
                break
            except OutputExpiredError:
                print("⚠️ Output expiré sur Modal.")
                return
            except TimeoutError:
                print("… toujours en cours, on attend un peu")
                time.sleep(0.5)

        print("\n✅ [result] Reçu résultat final :")
        print(json.dumps(result, indent=2, ensure_ascii=False))

        # Si ton runner renvoie logs_tail, tu peux les afficher ici :
        logs_tail = result.get("logs_tail") or []
        if logs_tail:
            print("\n📜 Dernières lignes de logs (logs_tail) :")
            for line in logs_tail:
                print("   ", line)

        print("\n✔️ Job terminé.")

    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


if __name__ == "__main__":
    main()
