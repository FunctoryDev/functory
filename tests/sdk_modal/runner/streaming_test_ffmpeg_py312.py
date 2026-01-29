import os
import json
import base64
import zipfile
import tempfile
import modal


def create_ffmpeg_test_bundle():
    """
    Crée un main.py qui teste la dispo de ffmpeg :
    - affiche la version Python
    - exécute `ffmpeg -version`
    - génère une mini vidéo 1s en 16x16 rouge
    Retourne (bundle_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_ffmpeg_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    # --- main.py : test de ffmpeg ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(
            "import sys\n"
            "import subprocess\n"
            "from pathlib import Path\n"
            "\n"
            "print('=== Début main.py (ffmpeg test) ===', flush=True)\n"
            "print('Version Python:', sys.version, flush=True)\n"
            "\n"
            "def run_cmd(cmd):\n"
            "    print(f'[$] {cmd}', flush=True)\n"
            "    try:\n"
            "        result = subprocess.run(\n"
            "            cmd,\n"
            "            shell=True,\n"
            "            check=False,\n"
            "            stdout=subprocess.PIPE,\n"
            "            stderr=subprocess.STDOUT,\n"
            "            text=True,\n"
            "        )\n"
            "        print('--- sortie commande ---', flush=True)\n"
            "        print(result.stdout, flush=True)\n"
            "        print(f'[exit_code] {result.returncode}', flush=True)\n"
            "        print('------------------------', flush=True)\n"
            "        return result.returncode\n"
            "    except Exception as e:\n"
            "        print('❌ Exception lors de la commande:', repr(e), flush=True)\n"
            "        return -1\n"
            "\n"
            "# 1) Vérifier que ffmpeg est présent\n"
            "print('\\n[1] Test ffmpeg -version', flush=True)\n"
            "rc = run_cmd('ffmpeg -version')\n"
            "if rc != 0:\n"
            "    print('❌ ffmpeg -version a échoué, rc=', rc, flush=True)\n"
            "else:\n"
            "    print('✅ ffmpeg -version OK', flush=True)\n"
            "\n"
            "# 2) Générer une mini vidéo 1s 16x16 rouge\n"
            "out_path = Path('test_ffmpeg_output.mp4')\n"
            "print('\\n[2] Génération d\\'une vidéo rouge 1s 16x16…', flush=True)\n"
            "cmd_video = (\n"
            "    'ffmpeg -y -f lavfi -i ' \n"
            "    '\"color=c=red:s=16x16:d=1\" '\n"
            "    '-c:v libx264 -pix_fmt yuv420p '\n"
            "    f\"{out_path}\"\n"
            ")\n"
            "rc2 = run_cmd(cmd_video)\n"
            "if rc2 != 0:\n"
            "    print('❌ ffmpeg génération vidéo a échoué, rc=', rc2, flush=True)\n"
            "else:\n"
            "    print('✅ ffmpeg a généré la vidéo', flush=True)\n"
            "    if out_path.exists():\n"
            "        print('📄 Fichier généré :', out_path.resolve(), flush=True)\n"
            "    else:\n"
            "        print('⚠️ Fichier annoncé mais introuvable sur disque.', flush=True)\n"
            "\n"
            "print('\\n=== Fin main.py (ffmpeg test) ===', flush=True)\n"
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
    print("📦 Création du bundle de test (ffmpeg)…")
    bundle_b64, temp_dir = create_ffmpeg_test_bundle()

    try:
        print("📡 Lookup Modal (stream_bundle_py312)…")

        # 🔥 Fonction streaming déployée : functory-bundle-executor.stream_bundle_py312
        fn = modal.Function.from_name("functory-bundle-executor", "stream_bundle_py312")

        print("📡 Démarrage du streaming (remote_gen)…\n")

        body = {
            "bundle_zip_b64": bundle_b64,
            "entrypoint": "main.py",
            "requirements": [],    # pas de lib Python à installer
            "cli_apt": ["ffmpeg"], # force le passage par _ensure_cli_tools_installed
            "pyver": "3.12",
        }

        # remote_gen renvoie un générateur synchrone → on utilise `for`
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
