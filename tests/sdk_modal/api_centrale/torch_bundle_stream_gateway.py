#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile
import time
import zipfile
from typing import Tuple

import httpx


# =====================================================================
#  CONFIG
# =====================================================================

API_KEY = os.getenv(
    "FUNCTORY_API_KEY",
    "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ",  # dev key
)

GATEWAY_URL = os.getenv(
    "FUNCTORY_GATEWAY_URL",
    "http://localhost:8000/gateway/submit",
)


# =====================================================================
#  BUNDLE torch: création d’un main.py + ZIP → base64
# =====================================================================

def create_torch_test_bundle() -> Tuple[str, str]:
    """
    Crée un main.py qui importe torch, affiche sa version
    et fait un petit calcul, puis retourne (bundle_b64, temp_dir).

    Le contenu est identique à ton script de test direct Modal.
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
                try:
                    os.remove(os.path.join(root, name))
                except Exception:
                    pass
            for name in dirs:
                try:
                    os.rmdir(os.path.join(root, name))
                except Exception:
                    pass
        os.rmdir(temp_dir)
    except Exception as e:
        print("⚠️ Erreur cleanup:", e)


# =====================================================================
#  APPEL DE L’API CENTRALE EN SSE (comme v3_stream.py)
# =====================================================================

async def run_torch_bundle_via_gateway():
    print("📦 Création du bundle de test (torch)…")
    bundle_b64, temp_dir = create_torch_test_bundle()

    # Payload pour /gateway/submit
    # 👉 On envoie directement le bundle_zip_b64 plutôt que "code".
    # 👉 executor="modal" force _resolve_executor() à passer par modal_executor.
    payload = {
        "provider": "modal",
        "executor": "modal",
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": [
            "torch",  # pas de version pour éviter les soucis wheel/py312
        ],
        "pyver": "3.12",  # pour router vers stream_bundle_py312 côté Modal
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "X-API-Key": API_KEY,
    }

    buffer = ""
    log_count = 0
    start = time.time()

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                GATEWAY_URL,
                params={"stream": "1"},  # 👈 active le mode stream côté gateway
                headers=headers,
                json=payload,
            ) as resp:
                print(f"HTTP {resp.status_code}")
                print("Response headers:", dict(resp.headers))

                if resp.status_code != 200:
                    body = await resp.aread()
                    print("Body (error):", body.decode("utf-8", errors="ignore"))
                    return

                content_type = resp.headers.get("content-type", "")
                print(f"Detected content-type: {content_type}")

                # Si jamais ça renvoie encore du JSON, on le dump et on sort.
                if not content_type.startswith("text/event-stream"):
                    body = await resp.aread()
                    print("\n--- Réponse NON-stream (JSON) ---")
                    print(body.decode("utf-8", errors="ignore"))
                    return

                print("\n--- Début du stream SSE (torch bundle via gateway) ---\n")

                async for chunk in resp.aiter_text():
                    if not chunk:
                        continue

                    buffer += chunk

                    # Les events SSE sont séparés par \n\n
                    while "\n\n" in buffer:
                        raw_event, buffer = buffer.split("\n\n", 1)
                        if not raw_event.strip():
                            continue

                        data_lines = [
                            line[len("data: "):]
                            for line in raw_event.splitlines()
                            if line.startswith("data:")
                        ]

                        for data in data_lines:
                            try:
                                payload = json.loads(data)
                            except json.JSONDecodeError:
                                print(f"[raw data] {data}")
                                continue

                            etype = payload.get("type")

                            # 💚 On se rapproche du 1er script: logs/stages/result
                            if etype == "stage":
                                stage = payload.get("stage")
                                print(f"🟦 [stage] {stage} | meta={payload.get('meta')}")
                            elif etype == "log":
                                line = payload.get("line", "")
                                log_count += 1
                                print(f"🟩 [log] {line}")
                            elif etype == "result":
                                print("\n✅ [result] Reçu résultat final :")
                                print(json.dumps(payload.get("result"), indent=2, ensure_ascii=False))
                            else:
                                # fallback générique comme v3_stream.py
                                print("[event]", payload)

                            # Conditions de fin
                            if (
                                etype in {"result", "done"}
                                or payload.get("status") == "done"
                                or payload.get("done") is True
                            ):
                                print("\n--- Fin reçue depuis le worker ---")
                                elapsed = time.time() - start
                                print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")
                                return

        elapsed = time.time() - start
        print("\n--- Fin du stream (connexion fermée) ---")
        print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")

    finally:
        print("\n🧹 Nettoyage…")
        cleanup(temp_dir)
        print("✔️ Terminé.")


def main():
    asyncio.run(run_torch_bundle_via_gateway())


if __name__ == "__main__":
    main()
