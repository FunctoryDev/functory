# deps.py
"""
Test /gateway/submit en 'main mode' (bundle_zip_b64 + entrypoint) avec backend=modal.
- Construit un ZIP en mémoire contenant main.py
- Spécifie une VERSION EXACTE de Python et des DEPS EXACTES à persister
- Vérifie l'import et de petites opérations (numpy/pandas/opencv/lxml/orjson/pydantic/scipy)

Exécution :
    python3 test_modal_bundle_deps.py \
        --server http://localhost:8000 \
        --pyver 3.11.9
"""

import argparse
import base64
import io
import json
import sys
import zipfile
from typing import Any

import requests

API_KEY = "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"


# === dépendances EXACTES (modifie ici si besoin) ============================
EXACT_REQUIREMENTS = [
    "numpy==1.26.4",
    "pandas==2.2.2",
    "scipy==1.11.4",
    "opencv-python-headless==4.9.0.80",
    "lxml==4.9.4",
    "orjson==3.9.15",
    "pydantic==2.8.2",
]
# ============================================================================
MAIN_PY = """\
import sys, json
import numpy as np
import pandas as pd
import lxml
import orjson
import pydantic
import cv2
import scipy

def main():
    # petites opérations pour s'assurer que tout marche vraiment
    arr = np.arange(9).reshape(3, 3)
    s = int(arr.sum())
    df = pd.DataFrame({"a": [1, 2, 3]})
    # lxml : parse simple
    from lxml import etree as ET
    xml = ET.tostring(ET.fromstring("<root><x>1</x></root>"))
    # opencv : petite image noire + moyenne
    img = np.zeros((8, 8, 3), dtype=np.uint8)
    mean_val = float(img.mean())

    info = {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "opencv": cv2.__version__,
        "lxml": lxml.__version__,
        "orjson": orjson.__version__,
        "pydantic": pydantic.__version__,
        "sum": s,
        "df_shape": list(df.shape),
        "xml_len": len(xml),
        "img_mean": mean_val,
    }

    print("OK from bundle main()")
    # on renvoie un JSON lisible par la passerelle
    print(orjson.dumps(info).decode("utf-8"))

if __name__ == "__main__":
    main()
"""


def pretty(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def make_bundle() -> str:
    """Crée un ZIP en mémoire avec main.py et retourne le base64 (str)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", MAIN_PY)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Test /gateway/submit (bundle mode) → backend=modal (deps exactes persistées)"
    )
    parser.add_argument("--server", default="http://functory.dev/api", help="Base URL de la gateway")
    # IMPORTANT : on force une version Python exacte (tag docker python:{version}-slim)
    parser.add_argument("--pyver", default="3.11.9", help="Version Python exacte pour l'image Modal (ex: 3.11.9)")
    parser.add_argument("--timeout", type=int, default=1800, help="Timeout HTTP en secondes (build + run)")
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
        "pyver": args.pyver,                # -> python:{pyver}-slim
        "entrypoint": "main.py",
        "bundle_zip_b64": make_bundle(),
        # DEPS EXACTES à persister dans l'image
        "requirements": EXACT_REQUIREMENTS,
        "output": {"target": "public"},
    }

    print(f"→ POST {url}?stream=false&backend=modal")
    print(f"  X-API-Key: {API_KEY.split('.', 1)[0]}.*****")
    print(f"  Python: {args.pyver}")
    print("  Requirements:")
    for r in EXACT_REQUIREMENTS:
        print(f"    - {r}")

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
        except ValueError:
            print(resp.text)
            sys.exit(1)
        print(pretty(data))

        # petit résumé lisible
        if data.get("ok") and isinstance(data.get("result"), dict):
            out = data["result"]
            # si la gateway renvoie stdout dans result.output, on affiche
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
