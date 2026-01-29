# simple_bundle_stream_gateway.py
from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile
import zipfile
from pathlib import Path

import httpx


# === CONFIG ==================================================================

API_KEY = os.getenv(
    "FUNCTORY_API_KEY",
    "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ",  # adapte si besoin
)

GATEWAY_URL = os.getenv(
    "FUNCTORY_GATEWAY_URL",
    "http://localhost:8000/gateway/submit",
)


# === BUNDLE main.py SIMPLE ===================================================

def create_simple_test_bundle() -> tuple[str, str]:
    """
    Crée un main.py très simple qui:
      - affiche la version Python
      - fait une boucle de 5s avec des "tick i"
      - renvoie un petit dict en fin d'exécution

    Retourne (bundle_zip_b64, temp_dir).
    """
    tmp_dir = tempfile.mkdtemp(prefix="functory_simple_test_")
    main_py_path = os.path.join(tmp_dir, "main.py")
    zip_path = os.path.join(tmp_dir, "bundle.zip")

    main_py_code = r"""import sys
import time

print("=== Début main.py (simple bundle test) ===", flush=True)
print("Version Python:", sys.version, flush=True)

def main():
    start = time.time()
    i = 0
    print("[loop] start ticking for ~5s", flush=True)
    while time.time() - start < 5.0:
        print(f"tick {i}", flush=True)
        i += 1
        time.sleep(0.1)
    print("[loop] done", flush=True)
    return {"ticks": i, "status": "done"}

if __name__ == "__main__":
    # Si ton runner wrappe main() et renvoie le dict,
    # il récupèrera ce retour via stdout/logs/result selon ta logique.
    main()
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

async def call_gateway_simple_bundle(bundle_b64: str) -> None:
    """
    Envoie le bundle à la Functory Gateway, en demandant l'executor Modal,
    et lit le stream SSE de logs / résultat.

    ⚠️ Important : on utilise le même "chemin" que ffmpeg_cli_stream_gateway :
      - provider = "modal"
      - executor = "modal"
      - bundle_zip_b64 + entrypoint + pyver
      → même pipeline de Run / billing.
    """
    payload = {
        "provider": "modal",
        "executor": "modal",
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": [],   # pas de deps Python supplémentaires
        # Pas de cli_apt ici, c'est un simple script CPU
        "pyver": "3.12",      # route vers stream_bundle_py312 côté Modal
    }

    headers = {
        "x-api-key": API_KEY,
        "accept": "text/event-stream",
        "content-type": "application/json",
    }

    async with httpx.AsyncClient(timeout=None) as client:
        print(f"📡 POST {GATEWAY_URL}?stream=1")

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
                body = await resp.aread()
                try:
                    print("❌ Erreur HTTP, body:", body.decode("utf-8", errors="replace"))
                except Exception:
                    print("❌ Erreur HTTP, body (brut):", body)
                return

            ctype = resp.headers.get("content-type", "")
            print("Detected content-type:", ctype)

            if not ctype.startswith("text/event-stream"):
                body = await resp.aread()
                print("\n--- Réponse NON-stream (JSON) ---")
                print(body.decode("utf-8", errors="replace"))
                return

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
                print("⚠️ Erreur de protocole pendant le stream:", repr(e))
            except httpx.ReadError as e:
                print("⚠️ Erreur de lecture du stream:", repr(e))

            print("\n--- Fin du stream (connexion fermée) ---")


# === MAIN ====================================================================

def main() -> None:
    print("📦 Création du bundle de test (simple)…")
    bundle_b64, temp_dir = create_simple_test_bundle()

    try:
        print("🚀 Envoi du bundle vers Functory Gateway (Modal)…\n")
        asyncio.run(call_gateway_simple_bundle(bundle_b64))
    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


if __name__ == "__main__":
    main()
