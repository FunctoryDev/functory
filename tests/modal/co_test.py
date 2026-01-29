#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_modal_connect_google.py — Test /gateway/submit en 'main mode' (bundle_zip_b64 + entrypoint)
avec backend=modal, pour vérifier la connectivité HTTP(S) vers une URL (par défaut https://www.google.com).

Exemples :
  python3 test_modal_connect_google.py --server https://functory.dev
  python3 test_modal_connect_google.py --server http://localhost:8000 --pyver 3.11.9 --url https://www.google.com
"""

import argparse
import base64
import io
import json
import sys
import zipfile
from typing import Any

import requests

# ⚠️ clé de démonstration — remplace si besoin
API_KEY = "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"

# ==============
# Dépendances
# ==============
# On reste minimal : juste requests (embarque certifi) → évite des soucis TLS dans {pyver}-slim
EXACT_REQUIREMENTS = [
    "requests==2.32.3",
]

# ==============
# main.py (bundle)
# ==============
MAIN_PY = r"""\
import json, sys, time
from typing import Dict, Any
import requests

DEFAULT_URL = "{DEFAULT_URL}"

def sniff_headers(h: Dict[str, str]) -> Dict[str, str]:
    keys = ["server", "content-type", "content-length", "date", "via", "cf-ray", "x-cache"]
    out = {}
    for k in keys:
        for real_k, v in h.items():
            if real_k.lower() == k:
                out[real_k] = v
                break
    return out

def main() -> None:
    url = DEFAULT_URL
    try:
        t0 = time.time()
        r = requests.get(url, timeout=12, allow_redirects=True, headers={"User-Agent": "Functory-Modal-NetCheck/1.0"})
        dt = int((time.time() - t0) * 1000)

        # échantillon du body pour vérifier que "ça parle"
        sample = r.text[:300] if isinstance(r.text, str) else ""
        info = {
            "ok": True,
            "requested_url": url,
            "final_url": r.url,
            "status": r.status_code,
            "elapsed_ms": dt,
            "redirects": [resp.headers.get("Location", "") for resp in r.history] if r.history else [],
            "headers": sniff_headers(r.headers),
            "body_sample": sample,
        }
        print("OK from Modal: HTTP fetch completed")
        print(json.dumps(info, ensure_ascii=False))
    except Exception as e:
        err = {"ok": False, "requested_url": url, "error": str(e)}
        print("FAILED from Modal: HTTP fetch error")
        print(json.dumps(err, ensure_ascii=False))

if __name__ == "__main__":
    main()
"""

def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)

def make_bundle(target_url: str) -> str:
    """Crée un ZIP en mémoire avec main.py paramétré et retourne le base64 (str)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", MAIN_PY.replace("{DEFAULT_URL}", target_url))
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def main():
    parser = argparse.ArgumentParser(description="Test /gateway/submit (bundle mode) → backend=modal (HTTP GET vers une URL)")
    parser.add_argument("--server", default="https://functory.dev/", help="Base URL de la gateway")
    parser.add_argument("--pyver", default="3.11.9", help="Version Python exacte pour l'image Modal (ex: 3.11.9)")
    parser.add_argument("--url", default="https://functory.dev/api", help="URL à tester depuis Modal")
    parser.add_argument("--timeout", type=int, default=900, help="Timeout HTTP en secondes (build + run)")
    args = parser.parse_args()

    url = f"{args.server.rstrip('/')}/gateway/submit"
    params = {"stream": "false", "backend": "modal"}
    headers = {
        "X-API-Key": API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "lang": "python",
        "pyver": args.pyver,             # -> python:{pyver}-slim
        "entrypoint": "main.py",
        "bundle_zip_b64": make_bundle(args.url),
        "requirements": EXACT_REQUIREMENTS,
        "output": {"target": "public"},
    }

    print(f"→ POST {url}?stream=false&backend=modal")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")
    print(f"  Python: {args.pyver}")
    print(f"  Target URL: {args.url}")
    print("  Requirements:")
    for r in EXACT_REQUIREMENTS:
        print(f"    - {r}")

    try:
        resp = requests.post(url, params=params, headers=headers, json=payload, timeout=args.timeout)
    except requests.RequestException as e:
        print(f"[ERREUR] échec de la requête: {e}", file=sys.stderr)
        sys.exit(2)

    print(f"← Status: {resp.status_code}")
    ctype = (resp.headers.get("content-type") or "")
    print(f"← Content-Type: {ctype}")

    if "application/json" in ctype.lower():
        try:
            data = resp.json()
        except ValueError:
            print(resp.text)
            sys.exit(1)
        print(pretty(data))

        if data.get("ok") and isinstance(data.get("result"), dict):
            out = data["result"]
            if isinstance(out.get("output"), str) and out["output"]:
                print("\n=== STDOUT (récapitulatif) ===")
                print(out["output"])
        else:
            print("\n❌ Échec (voir 'error' / 'stderr' ci-dessus si présents)")
    else:
        print(resp.text)

    if resp.status_code != 200:
        sys.exit(1)

if __name__ == "__main__":
    main()
