#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# test/modal/stream_simple.py

"""
Test streaming Modal via gateway/submit:
- Envoie un bundle minimal main.py à Modal (Python 3.11.9, sans deps)
- main.py fait une boucle qui:
    * print "tick {i}" toutes les 0.1s
    * pendant ~5 secondes (50 itérations)
- On appelle /gateway/submit?stream=true&backend=modal
- Le client lit la réponse en streaming (requests.stream=True + iter_lines)
"""

import argparse
import base64
import io
import json
import os
import time
from pprint import pprint
import sys
import zipfile
from typing import Any, Dict

import requests

# ⚠️ Clé d'API Functory (dev / test)
API_KEY = "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"

PYVER = "3.11.9"
REQS: list[str] = []  # aucune dépendance pour accélérer Modal

# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)

def b64_zip(files: Dict[str, str]) -> str:
    """
    Crée un zip en mémoire contenant les fichiers fournis,
    puis le renvoie en base64 (ascii).
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return base64.b64encode(buf.getvalue()).decode("ascii")

# ----------------------------------------------------------------------
# Script embarqué : boucle avec prints toutes les 0.1s
# ----------------------------------------------------------------------
STREAM_MAIN_PY = '''# auto-generated streaming demo for Modal
import time
import sys

def main():
    # Boucle ~5 secondes : 50 * 0.1s
    for i in range(50):
        print(f"tick {i}", flush=True)
        time.sleep(0.1)

if __name__ == "__main__":
    main()
'''

# ----------------------------------------------------------------------
# Main client
# ----------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--server",
        default="https://staging.functory.fr/api",
        help="Base URL de l'API / de la gateway (ex: https://functory.fr/api)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Timeout global de la requête HTTP (secondes)",
    )
    parser.add_argument(
        "--backend",
        default="modal",
        choices=["cluster", "modal"],
        help="Backend d'exécution (cluster|modal). Défaut: modal.",
    )
    args = parser.parse_args()

    SERVER = args.server.rstrip("/")
    gw_submit = f"{SERVER}/gateway/submit"
    backend = args.backend

    # Headers de base
    headers = {
        "X-API-Key": API_KEY,
        # On attend un flux texte / SSE, pas un JSON final
        "Accept": "text/event-stream",
        # Pas besoin de forcer Content-Type : requests le mettra
        # automatiquement à "application/json" grâce à json=submit_payload.
    }

    print(f"→ POST {gw_submit}?stream=true&backend={backend}")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")

    # ------------------------------------------------------------------
    # 1) Prépare le bundle main.py à envoyer à Modal
    # ------------------------------------------------------------------
    bundle_b64 = b64_zip({"main.py": STREAM_MAIN_PY})

    submit_payload: Dict[str, Any] = {
        "lang": "python",
        "pyver": PYVER,
        "bundle_zip_b64": bundle_b64,
        "entrypoint": "main.py",
        "requirements": REQS,  # vide pour aller vite
        "output": {"target": "public"},
        "env": {},
        "executor": backend,
    }

    # ------------------------------------------------------------------
    # 2) (Optionnel) Credentials Modal si dispo dans l'env local
    # ------------------------------------------------------------------
    mid = (os.getenv("MODAL_TOKEN_ID") or os.getenv("MODAL_token_id") or "").strip().strip('"\'')

    msec = (os.getenv("MODAL_TOKEN_SECRET") or os.getenv("MODAL_token_secret") or "").strip().strip('"\'')

    if mid and msec:
        submit_payload["modal_token_id"] = mid
        submit_payload["modal_token_secret"] = msec
        submit_payload.setdefault("env", {})
        submit_payload["env"]["MODAL_TOKEN_ID"] = mid
        submit_payload["env"]["MODAL_TOKEN_SECRET"] = msec
        headers["X-Modal-Token-Id"] = mid
        headers["X-Modal-Token-Secret"] = msec
        print(f"  modal creds: id={mid[:4]}… secret={msec[:4]}…")
    else:
        print("  modal creds: ABSENTS (MODAL_TOKEN_ID / MODAL_TOKEN_SECRET non définis)")

    # ------------------------------------------------------------------
    # 3) Appel gateway → backend=modal, stream=true
    # ------------------------------------------------------------------
    params = {"stream": "true", "backend": backend}

    print("\n=== Envoi de la requête en streaming… ===")
    try:
        # stream=True pour ne pas bufferiser toute la réponse
        with requests.post(
            gw_submit,
            params=params,
            headers=headers,
            json=submit_payload,
            timeout=args.timeout,
            stream=True,
        ) as r:
            print(f"\n← Status: {r.status_code}")
            print(f"← Content-Type: {r.headers.get('content-type','')}")

            if r.status_code != 200:
                # On essaie quand même de lire le body pour debug
                try:
                    print("Body erreur:", pretty(r.json()))
                except Exception:
                    print("Body erreur (raw):", r.text)
                r.raise_for_status()

            print("\n=== STREAM (ligne par ligne) ===")
            # Selon l'implémentation gateway, ça peut être:
            # - du SSE: "data: {...}"
            # - des chunks JSON
            # - du texte brut
            for raw_line in r.iter_lines(decode_unicode=True):
                ts = time.time()
                print(f"[DEBUG][client][raw] t={ts:.3f} raw_line={raw_line!r}")

                if raw_line is None:
                    continue

                line = raw_line.strip()
                if not line:
                    # ligne vide → keep-alive SSE, on l'ignore
                    continue

                # Event SSE explicite ?
                if line.startswith("event:"):
                    evt = line[len("event:"):].strip()
                    print(f"[SSE:event] {evt}")
                    continue

                # Charge utile (SSE "data:" ou texte brut)
                if line.startswith("data:"):
                    payload = line[len("data:"):].strip()
                else:
                    payload = line

                # Si c'est du JSON, on essaye de le décoder finement
                try:
                    obj = json.loads(payload)
                except json.JSONDecodeError:
                    # Pas du JSON → on affiche brut (cas "tick 0", "tick 1", ...)
                    print(f"[STREAM] {payload}")
                    continue

                stage = obj.get("stage")
                if stage:
                    print(f"[STREAM][stage={stage}]")
                    pprint(obj)
                else:
                    print(f"[STREAM][json]")
                    pprint(obj)

    except requests.exceptions.RequestException as e:
        print(f"\n[ERROR] Requête streaming échouée: {e}")
        sys.exit(1)

    print("\n✅ Fin du streaming (la boucle Modal a dû tourner ~5s).")

if __name__ == "__main__":
    main()
