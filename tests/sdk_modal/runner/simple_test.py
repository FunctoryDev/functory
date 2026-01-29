import os
import json
import base64
import zipfile
import tempfile
import modal


def create_test_bundle():
    tmp_dir = tempfile.mkdtemp(prefix="functory_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "print('Hello depuis Modal !')\n"
            "import sys\n"
            "print('Version Python:', sys.version)\n"
        )

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(main_py_path, arcname="main.py")

    with open(zip_path, "rb") as f:
        b64_data = base64.b64encode(f.read()).decode("ascii")

    return b64_data, tmp_dir


def cleanup(temp_dir):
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

    print("📡 Lookup Modal…")

    # 👉 API correcte : Function.from_name(app_name, function_name)
    fn = modal.Function.from_name("functory-bundle-executor", "run_bundle")

    print("📡 Appel Modal en cours…")

    result = fn.remote(
        body={
            "bundle_zip_b64": bundle_b64,
            "entrypoint": "main.py",
            "requirements": [],
        },
        api_key="",
        server_base="",
        xsk_headers={},
    )

    print("\n=== RESULTAT MODAL ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    print("\n🧹 Nettoyage…")
    cleanup(temp_dir)
    print("✔️ Terminé.")


if __name__ == "__main__":
    main()
