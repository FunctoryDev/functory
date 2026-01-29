import os
import json
import base64
import zipfile
import tempfile
import modal


def create_torch_test_bundle():
    """
    Crée un main.py qui importe torch, affiche sa version
    et fait un petit calcul, puis retourne (bundle_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_torch_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    # --- main.py : test d'import torch + petit calcul ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "print('=== Début main.py (torch test) ===', flush=True)\n"
            "import sys\n"
            "print('Version Python:', sys.version, flush=True)\n"
            "\n"
            "try:\n"
            "    import torch\n"
            "    print('torch importé OK ✅', flush=True)\n"
            "    print('torch.__version__ =', torch.__version__, flush=True)\n"
            "    x = torch.tensor([1.0, 2.0, 3.0])\n"
            "    print('x =', x, flush=True)\n"
            "    print('x + 1 =', x + 1, flush=True)\n"
            "except Exception as e:\n"
            "    print('❌ Erreur lors de import torch:', repr(e), flush=True)\n"
            "\n"
            "print('=== Fin main.py (torch test) ===', flush=True)\n"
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
    print("📦 Création du bundle de test (torch)…")
    bundle_b64, temp_dir = create_torch_test_bundle()

    try:
        print("📡 Lookup Modal (stream_bundle_py312)…")

        # 🔥 Fonction streaming déployée : functory-bundle-executor.stream_bundle_py312
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py312")

        print("📡 Démarrage du streaming (remote_gen)…\n")

        # On demande explicitement Python 3.12 côté meta (même si c'est l'image qui fait foi)
        body = {
            "bundle_zip_b64": bundle_b64,
            "entrypoint": "main.py",
            "requirements": [
                # On ne fixe pas de version pour éviter les soucis de compatibilité wheel/py312
                "torch"
            ],
            "pyver": "3.12",
        }

        # ⚠️ remote_gen ici renvoie un générateur synchrone → on utilise `for`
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
