#!/usr/bin/env python3
# run_api_demo.py — démo minimaliste contre l'API Functory Cluster Gateway
# - Appelle /gateway/health pour vérifier la connexion
# - Envoie du code inline à /gateway/submit
# - Affiche RESULT / LOGS ; gère les erreurs
# - Option --stream pour suivre les événements SSE (Server-Sent Events)

import argparse
import json
import sys
import time
from typing import Dict, Any, Optional

import requests

API_BASE = "http://localhost:8787"
API_KEY  = "your-api-key-here"  # remplace par ta vraie clé si SK_API_KEY est configurée côté serveur

def _headers(accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": API_KEY,                 # accepté même si SK_API_KEY vide (clé arbitraire mais non vide)
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _payload_code() -> str:
    return r"""
import sys, numpy as np, pandas as pd
print("Python version:", sys.version)
a = np.arange(5)
print("sum=", a.sum())
print("pandas version:", pd.__version__)
"""

def check_health() -> None:
    url = f"{API_BASE}/gateway/health"
    try:
        r = requests.get(url, headers=_headers(), timeout=5)
        r.raise_for_status()
        print("[health]", r.json())
    except requests.HTTPError as e:
        print(f"[health] HTTP {r.status_code}: {r.text}")
        sys.exit(2)
    except Exception as e:
        print(f"[health] erreur: {e}")
        sys.exit(2)

def submit_code_non_stream(pyver: str, reqs: str) -> Dict[str, Any]:
    url = f"{API_BASE}/gateway/submit?stream=false"
    body = {
        "code": _payload_code(),
        "pyver": pyver,
        "reqs": reqs,
        # facultatif :
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    r = requests.post(url, headers=_headers(), data=json.dumps(body), timeout=120)
    # gestion 401/403 explicite
    if r.status_code in (401, 403):
        print(f"[submit] Auth error {r.status_code}: {r.text.strip()}")
        print("Astuce: vérifie API_KEY côté script et SK_API_KEY côté serveur.")
        sys.exit(3)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        print("[submit] réponse non-JSON:", r.text[:500])
        sys.exit(4)

def submit_code_stream(pyver: str, reqs: str) -> Dict[str, Any]:
    """
    Version SSE : envoie stream=true et lit les événements 'data: {...}\\n\\n'
    Retourne le 'final' (résultat complet).
    """
    url = f"{API_BASE}/gateway/submit?stream=true"
    body = {
        "code": _payload_code(),
        "pyver": pyver,
        "reqs": reqs,
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    with requests.post(
        url,
        headers=_headers(accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=300,
    ) as r:
        if r.status_code in (401, 403):
            print(f"[submit-stream] Auth error {r.status_code}: {r.text.strip()}")
            sys.exit(3)
        r.raise_for_status()

        final: Optional[Dict[str, Any]] = None
        print("[stream] démarré…")
        for raw in r.iter_lines(decode_unicode=True):
            if not raw:
                continue
            if not raw.startswith("data:"):
                continue
            # chaque event est 'data: {json}\n\n'
            try:
                payload = json.loads(raw[len("data:"):].strip())
            except Exception:
                continue

            typ = payload.get("type")
            data = payload.get("data", {})
            if typ == "event":
                evt = data or {}
                stage = evt.get("stage")
                msg   = evt.get("msg", "")
                # affichage concis des phases et logs streamés
                if stage in ("start", "bootstrap", "install_deps", "run_code", "publish", "done", "error"):
                    print(f"[{stage}] {msg}".rstrip())
                elif stage == "run_code" and evt.get("kind") == "log":
                    # ligne de log temps réel (déjà print ci-dessus)
                    pass
            elif typ == "final":
                final = data
                print("[stream] terminé.")
                break

        if final is None:
            print("[stream] aucun 'final' reçu — flux interrompu")
            sys.exit(5)
        return final

def pretty_print_result(res: Dict[str, Any]) -> int:
    ok = bool(res.get("ok"))
    result = res.get("result", "")
    logs = res.get("logs", "")
    err = res.get("error") or ""
    meta = res.get("meta") or {}

    print("\n--- RESULT ---")
    print(result)

    print("\n--- LOGS ---")
    print(logs)

    if not ok:
        print("\n--- ERROR ---")
        print(err or "Unknown error")

    rc = meta.get("returncode")
    if rc is not None:
        print(f"\n[returncode] {rc}")

    return 0 if ok else (rc if isinstance(rc, int) else 1)

def main() -> None:
    ap = argparse.ArgumentParser(description="Démo API Functory Gateway (/gateway/submit)")
    ap.add_argument("--pyver", default="3.11.6", help="Version Python côté worker")
    ap.add_argument("--reqs",  default="numpy==2.1.1 pandas==2.2.3", help="Ligne de dépendances")
    ap.add_argument("--stream", action="store_true", help="Mode SSE (affiche les événements en temps réel)")
    args = ap.parse_args()

    print(f"[config] API_BASE={API_BASE}  API_KEY={'<set>' if API_KEY else '<empty>'}")
    check_health()

    try:
        if args.stream:
            res = submit_code_stream(args.pyver, args.reqs)
        else:
            res = submit_code_non_stream(args.pyver, args.reqs)
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {API_BASE}: {e}")
        print("Vérifie: IP/port, réseau (Tailscale), CORS (si navigateur), et protocole 'http://'.")
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}")
        sys.exit(11)

    code = pretty_print_result(res)
    sys.exit(code)

if __name__ == "__main__":
    main()
