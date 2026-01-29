# ffmpeg_cli_stream_gateway.py
from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile
import zipfile

import httpx


# === CONFIG ==================================================================

API_KEY = os.getenv(
    "FUNCTORY_API_KEY",
    "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ",  # même dev key que tes autres scripts
)

GATEWAY_URL = os.getenv(
    "FUNCTORY_GATEWAY_URL",
    "http://localhost:8000/gateway/submit",
)


# === BUNDLE ffmpeg main.py ===================================================

def create_ffmpeg_test_bundle() -> tuple[str, str]:
    """
    Crée un main.py qui teste la dispo de ffmpeg :
    - affiche la version Python
    - exécute `ffmpeg -version`
    - génère une mini vidéo 1s en 16x16 rouge

    Retourne (bundle_zip_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_ffmpeg_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    main_py_code = """import sys
import subprocess
from pathlib import Path

print("=== Début main.py (ffmpeg test) ===", flush=True)
print("Version Python:", sys.version, flush=True)


def run_cmd(cmd):
    print(f"[$] {cmd}", flush=True)
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        print("--- sortie commande ---", flush=True)
        print(result.stdout, flush=True)
        print(f"[exit_code] {result.returncode}", flush=True)
        print("------------------------", flush=True)
        return result.returncode
    except Exception as e:
        print("❌ Exception lors de la commande:", repr(e), flush=True)
        return -1


# 1) Vérifier que ffmpeg est présent
print("\\n[1] Test ffmpeg -version", flush=True)
rc = run_cmd("ffmpeg -version")
if rc != 0:
    print("❌ ffmpeg -version a échoué, rc=", rc, flush=True)
else:
    print("✅ ffmpeg -version OK", flush=True)

# 2) Générer une mini vidéo 1s 16x16 rouge
out_path = Path("test_ffmpeg_output.mp4")
print("\\n[2] Génération d'une vidéo rouge 1s 16x16…", flush=True)
cmd_video = (
    "ffmpeg -y -f lavfi -i "
    "\\"color=c=red:s=16x16:d=1\\" "
    "-c:v libx264 -pix_fmt yuv420p "
    f"{out_path}"
)

rc2 = run_cmd(cmd_video)
if rc2 != 0:
    print("❌ ffmpeg génération vidéo a échoué, rc=", rc2, flush=True)
else:
    print("✅ ffmpeg a généré la vidéo", flush=True)
    if out_path.exists():
        print("📄 Fichier généré :", out_path.resolve(), flush=True)
    else:
        print("⚠️ Fichier annoncé mais introuvable sur disque.", flush=True)

print("\\n=== Fin main.py (ffmpeg test) ===", flush=True)
"""

    # --- écriture du main.py ---
    with open(main_py_path, "w", encoding="utf-8") as f:
        f.write(main_py_code)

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
    import shutil

    try:
        shutil.rmtree(temp_dir)
    except Exception as e:
        print("⚠️ Erreur cleanup:", e)


# === CALL GATEWAY + STREAM SSE ===============================================

async def call_gateway_ffmpeg(bundle_b64: str) -> None:
    """
    Envoie le bundle à la Functory Gateway, en demandant ffmpeg via `cli_apt`,
    et lit le stream SSE de logs/résultat.
    """
    payload = {
        "provider": "modal",
        "executor": "modal",
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": [],       # pas de deps Python supplémentaires
        "cli_apt": ["ffmpeg"],    # ⬅️ on teste bien la gestion des deps CLI
        "pyver": "3.12",
    }

    headers = {
        "x-api-key": API_KEY,
        "accept": "text/event-stream",
        "content-type": "application/json",
    }

    async with httpx.AsyncClient(timeout=None) as client:
        print(f"📡 POST {GATEWAY_URL}?stream=1")

        # 🔁 ICI la différence : on utilise client.stream() et pas client.post()
        async with client.stream(
            "POST",
            GATEWAY_URL,
            params={"stream": "1"},
            json=payload,
            headers=headers,
        ) as resp:
            print("HTTP status:", resp.status_code)
            print("Response headers:", dict(resp.headers))

            if resp.status_code != 200:
                # On lit juste le body d'erreur puis on sort
                body = await resp.aread()
                try:
                    print("❌ Erreur HTTP, body:", body.decode("utf-8", errors="replace"))
                except Exception:
                    print("❌ Erreur HTTP, body (brut):", body)
                return

            ctype = resp.headers.get("content-type", "")
            print("Detected content-type:", ctype)

            print("\n--- Début du stream SSE ---\n")

            try:
                async for raw_line in resp.aiter_lines():
                    if not raw_line:
                        continue

                    # Ignore les commentaires SSE
                    if raw_line.startswith(":"):
                        continue

                    if raw_line.startswith("data:"):
                        data_str = raw_line[len("data:") :].strip()
                        try:
                            evt = json.loads(data_str)
                        except json.JSONDecodeError:
                            print("🟨 [raw data]", data_str)
                            continue

                        etype = evt.get("type")
                        if etype == "log":
                            msg = evt.get("message") or evt.get("line") or ""
                            if msg.endswith("\n"):
                                print(f"🟩 [log] {msg}", end="")
                            else:
                                print(f"🟩 [log] {msg}")
                        elif etype == "stage":
                            stage = evt.get("stage")
                            print(f"🟦 [stage] {stage} | meta={evt.get('meta')}")
                        elif etype == "result":
                            print("\n✅ [result] Résultat final reçu :")
                            print(json.dumps(evt.get("result"), indent=2, ensure_ascii=False))
                        elif etype == "error":
                            print("🟥 [error]", evt)
                        else:
                            print("❓ [event]", evt)
                    else:
                        # Lignes brutes non préfixées par "data:"
                        print("🔹 [raw]", raw_line)

            except httpx.RemoteProtocolError as e:
                # La gateway peut fermer la connexion "un peu sale" → on log juste
                print("⚠️ Erreur de protocole pendant le stream:", repr(e))
            except httpx.ReadError as e:
                print("⚠️ Erreur de lecture du stream:", repr(e))

            print("\n--- Fin du stream (connexion fermée) ---")


# === MAIN ====================================================================

def main() -> None:
    print("📦 Création du bundle de test (ffmpeg)…")
    bundle_b64, temp_dir = create_ffmpeg_test_bundle()

    try:
        print("🚀 Envoi du bundle vers Functory Gateway (Modal + ffmpeg)…\n")
        asyncio.run(call_gateway_ffmpeg(bundle_b64))
    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


if __name__ == "__main__":
    main()
