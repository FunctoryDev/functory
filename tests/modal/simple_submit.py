# simple_submit.py
"""
Test simple de /gateway/submit avec backend=modal, stream=false.
- Serveur par défaut : http://localhost:8000 (surcharge possible via --server).
- Clé API hardcodée (comme demandé).
"""

import argparse
import json
import sys
from typing import Any

import requests

API_KEY = "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ"


def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def main():
    parser = argparse.ArgumentParser(description="Test /gateway/submit → backend=modal")
    parser.add_argument("--server", default="http://localhost:8000", help="Base URL de la gateway")
    parser.add_argument("--timeout", type=int, default=180, help="Timeout HTTP en secondes")
    args = parser.parse_args()

    url = f"{args.server.rstrip('/')}/gateway/submit"
    params = {"stream": "false", "backend": "modal"}
    headers = {
        "X-API-Key": API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {
        "code": 'print("hello from modal local bridge")',
        "output": {"target": "public"},
    }

    print(f"→ POST {url}?stream=false&backend=modal")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")
    try:
        resp = requests.post(url, params=params, headers=headers, json=payload, timeout=args.timeout)
    except requests.RequestException as e:
        print(f"[ERREUR] échec de la requête: {e}", file=sys.stderr)
        sys.exit(2)

    print(f"← Status: {resp.status_code}")
    ctype = resp.headers.get("content-type", "")
    print(f"← Content-Type: {ctype}")

    # Affiche JSON si possible, sinon texte brut
    if "application/json" in ctype.lower():
        try:
            data = resp.json()
            print(pretty(data))
        except ValueError:
            print(resp.text)
    else:
        print(resp.text)

    # Petit check utile (facultatif)
    if resp.status_code != 200:
        sys.exit(1)


if __name__ == "__main__":
    main()
