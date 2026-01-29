# bundle.py
"""
Test /gateway/submit en 'main mode' (bundle_zip_b64 + entrypoint) avec backend=modal.
- Construit un ZIP en mémoire contenant main.py
- L'entrypoint exécute main() et écrit sur stdout
"""

import argparse
import base64
import io
import json
import sys
import zipfile
from typing import Any

import requests

API_KEY = "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ"


def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def make_bundle_hello() -> str:
    """
    Crée un zip en mémoire avec un main.py qui appelle main() et print quelques infos.
    Retourne le zip encodé en base64 (string).
    """
    main_py = """\
def main():
    import json, platform
    print("hello from main()")
    print(json.dumps({"python": platform.python_version(), "msg": "ok from bundle"}))

if __name__ == "__main__":
    main()
"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", main_py)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description="Test /gateway/submit (bundle mode) → backend=modal")
    parser.add_argument("--server", default="http://localhost:8000", help="Base URL de la gateway")
    parser.add_argument("--timeout", type=int, default=300, help="Timeout HTTP en secondes")
    parser.add_argument("--pyver", default="3.11", help="Version Python de l'image Modal (ex: 3.11, 3.12)")
    args = parser.parse_args()

    url = f"{args.server.rstrip('/')}/gateway/submit"
    params = {"stream": "false", "backend": "modal"}
    headers = {
        "X-API-Key": API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    bundle_b64 = make_bundle_hello()

    payload = {
        # IMPORTANT: on envoie un bundle (pas "code")
        "lang": "python",
        "pyver": args.pyver,                 # ex: "3.11"
        "entrypoint": "main.py",             # ton script d'entrée
        "bundle_zip_b64": bundle_b64,        # le zip base64
        # Facultatif: dépendances à PERSISTER dans l'image (ex: numpy)
        # "requirements": ["numpy==1.26.4"],
        # Si tu passes des fichiers via FilePath dans ton code container, ces envs sont déjà
        # propagées par modal_bridge (pas besoin de les envoyer ici).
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

    if "application/json" in ctype.lower():
        try:
            data = resp.json()
            print(pretty(data))
        except ValueError:
            print(resp.text)
    else:
        print(resp.text)

    if resp.status_code != 200:
        sys.exit(1)


if __name__ == "__main__":
    main()
