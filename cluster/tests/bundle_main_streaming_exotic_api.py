#!/usr/bin/env python3
# run_main_bundle_archives_api.py — bundle + archives .zip + main mode + args + streaming (API Gateway)
#
# Exemples:
#   SK_API_BASE=http://localhost:8787 SK_API_KEY=demo-key python3 run_main_bundle_archives_api.py
#   python3 run_main_bundle_archives_api.py --api-base http://localhost:8787 --api-key demo-key

import os
import sys
import io
import json
import base64
import zipfile
import argparse
import requests
from textwrap import dedent
from typing import Dict, Any, Optional

# ============================ Sources à embarquer =============================

MAIN_PY = """\
# main.py — point d'entrée du bundle
import sys
from pathlib import Path

def _add_archives_to_syspath():
    here = Path(__file__).parent
    arch = here / "archives"
    # Ajoute les 2 libs zip avant import
    sys.path.insert(0, str(arch / "lib_a.zip"))
    sys.path.insert(0, str(arch / "lib_b.zip"))

def main(n_points: int = 60, seed: int = 0):
    _add_archives_to_syspath()
    print(f"[MAIN] args: n_points={n_points}, seed={seed}")
    # Import après ajout des archives zip
    from lib_a.a import run_pipeline
    res = run_pipeline(n_points=int(n_points), seed=int(seed))
    print("PIPELINE_OK=TRUE")
    # Cette valeur remonte en meta.function_return côté client
    return res
"""

LIB_A_INIT = """\
# lib_a/__init__.py
"""

LIB_A_UTIL = """\
# lib_a/util.py
from datetime import datetime

def now_tag():
    return datetime.utcnow().isoformat() + "Z"
"""

LIB_A_A = """\
# lib_a/a.py
import numpy as np, pandas as pd
import tsflex as _tsfx
import scipy.stats as ss
from tsflex.features import FeatureDescriptor, FeatureCollection, FuncWrapper
from lib_b.b import tsfresh_block
from .util import now_tag

def run_pipeline(n_points: int = 60, seed: int = 0):
    print("[lib_a] run_pipeline start")
    # 1) Bloc TSFresh délégué à lib_b
    tb = tsfresh_block(n_points=n_points, seed=seed)
    print(f"[lib_a] tsfresh shape={tb['shape']} nonnull={tb['nonnull']} ver={tb['tsfresh_version']}")

    # 2) Petit bloc TSFlex local
    idx = pd.date_range("2025-01-01", periods=n_points, freq="S")
    rng = np.random.RandomState(seed)
    sig = pd.Series(np.sin(np.linspace(0, 2*np.pi, n_points)) + 0.01 * rng.randn(n_points), index=idx, name="TMP")
    df_ts = pd.DataFrame({"TMP": sig})

    fc = FeatureCollection(feature_descriptors=[
        FeatureDescriptor(np.min, "TMP", "10s", "5s"),
        FeatureDescriptor(FuncWrapper(func=ss.skew, output_names="skew"), "TMP", "10s", "5s"),
    ])
    out_df = fc.calculate(data=df_ts, return_df=True)
    print(f"[lib_a] tsflex shape={tuple(out_df.shape)} ver={getattr(_tsfx,'__version__','unknown')} cols_head={list(out_df.columns)[:2]}")
    print("[lib_a] run_pipeline done")

    return {
        "tag": now_tag(),
        "tsfresh": tb,
        "tsflex": {
            "tsflex_version": getattr(_tsfx, "__version__", "unknown"),
            "shape": tuple(out_df.shape),
            "cols_head": list(out_df.columns)[:2],
        },
        "n_points": int(n_points),
        "seed": int(seed),
    }
"""

LIB_B_INIT = """\
# lib_b/__init__.py
"""

LIB_B_B = """\
# lib_b/b.py
import numpy as np, pandas as pd
from tsfresh import extract_features
from tsfresh.feature_extraction import EfficientFCParameters
from tsfresh.utilities.dataframe_functions import make_forecasting_frame
import tsfresh as _tsf

def tsfresh_block(n_points: int = 60, seed: int = 0):
    print("[lib_b] tsfresh_block start")
    rng = np.random.RandomState(seed)
    x = pd.Series(np.sin(np.linspace(0, 4*np.pi, n_points)) + 0.05 * rng.randn(n_points))
    df, y = make_forecasting_frame(x, kind="value", max_timeshift=3, rolling_direction=1)
    X = extract_features(
        df,
        column_id="id",
        column_sort="time",
        column_kind="kind",
        column_value="value",
        default_fc_parameters=EfficientFCParameters(),
        disable_progressbar=True,
    )
    print("TSFRESH_VERSION=", getattr(_tsf, "__version__", "unknown"))
    print(f"[lib_b] tsfresh_out_shape={tuple(X.shape)} nonnull={int(X.notna().sum().sum())}")
    print("[lib_b] tsfresh_block done")
    return {
        "tsfresh_version": getattr(_tsf, "__version__", "unknown"),
        "shape": tuple(X.shape),
        "nonnull": int(X.notna().sum().sum()),
    }
"""

# ============================= Helpers ZIP/SSE ================================

def _headers(api_key: str, accept: str = "application/json") -> Dict[str, str]:
    h = {"Accept": accept, "Content-Type": "application/json"}
    if api_key:
        h["X-API-Key"] = api_key
    return h

def _health_or_die(api_base: str, api_key: str) -> None:
    url = f"{api_base}/gateway/health"
    r = requests.get(url, headers=_headers(api_key), timeout=10)
    if r.status_code in (401, 403):
        print(f"[health] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(2)
    r.raise_for_status()
    print("[health]", r.json())

def _zip_bytes_from_texts(files: Dict[str, str]) -> bytes:
    """Crée un zip (bytes) à partir d'un mapping chemin -> contenu texte."""
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, content in files.items():
            zf.writestr(arcname, dedent(content))
    return bio.getvalue()

def _build_bundle_zip_b64() -> str:
    """
    Construit le zip OUTER (bundle) en mémoire:
      - main.py (texte)
      - archives/lib_a.zip (binaire)
      - archives/lib_b.zip (binaire)
    Et renvoie base64(bundle.zip).
    """
    # inner zips
    lib_a_zip = _zip_bytes_from_texts({
        "lib_a/__init__.py": LIB_A_INIT,
        "lib_a/a.py": LIB_A_A,
        "lib_a/util.py": LIB_A_UTIL,
    })
    lib_b_zip = _zip_bytes_from_texts({
        "lib_b/__init__.py": LIB_B_INIT,
        "lib_b/b.py": LIB_B_B,
    })

    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", dedent(MAIN_PY))
        # IMPORTANT: écrire les inner zips en binaire dans archives/
        zf.writestr("archives/lib_a.zip", lib_a_zip)
        zf.writestr("archives/lib_b.zip", lib_b_zip)
    return base64.b64encode(outer.getvalue()).decode("ascii")

def _pretty_event(evt: dict):
    """Affiche les événements SSE (logs live + étapes)."""
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")

def _sse_post(api_base: str, api_key: str, body: Dict[str, Any], timeout_connect: int = 10, timeout_read: int = 3600) -> Dict[str, Any]:
    """
    POST SSE vers /gateway/submit?stream=true.
    Attend une frame finale {"type":"final","data":{...}} qu'on renvoie au caller.
    """
    url = f"{api_base}/gateway/submit?stream=true"
    with requests.post(
        url,
        headers=_headers(api_key, accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=(timeout_connect, timeout_read),
    ) as r:
        if r.status_code in (401, 403):
            print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
            sys.exit(3)
        r.raise_for_status()

        final_obj: Optional[Dict[str, Any]] = None
        for raw_line in r.iter_lines(decode_unicode=True):
            if raw_line is None:
                continue
            line = raw_line.strip()
            if not line or line.startswith(":"):
                # préambule / heartbeat
                continue
            if not line.startswith("data: "):
                continue
            payload = line[6:]
            try:
                obj = json.loads(payload)
            except Exception:
                continue

            typ = obj.get("type")
            data = obj.get("data")
            if typ == "event" and isinstance(data, dict):
                _pretty_event(data)
            elif typ == "final":
                final_obj = data if isinstance(data, dict) else {"ok": False, "error": "invalid final payload"}
                break

        return final_obj or {"ok": False, "error": "SSE stream ended without final payload"}

def _post_json(api_base: str, api_key: str, body: Dict[str, Any], timeout: int = 1800) -> Dict[str, Any]:
    """Fallback non-streaming (bloquant)."""
    url = f"{api_base}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(api_key), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    return r.json()

# ================================= Main ======================================

def main():
    ap = argparse.ArgumentParser(description="Demo API: bundle + archives .zip + main() + SSE live")
    ap.add_argument("--api-base", default=os.getenv("SK_API_BASE", "http://localhost:8787"))
    ap.add_argument("--api-key",  default=os.getenv("SK_API_KEY",  "demo-key"))
    ap.add_argument("--pyver",    default=os.getenv("SK_PYVER",    "3.12.6"))
    ap.add_argument("--reqs",     default=os.getenv("SK_REQS",     "tsfresh tsflex"))
    ap.add_argument("--no-stream", action="store_true", help="Désactive le SSE (debug)")

    # Args passés à main()
    ap.add_argument("--n-points", type=int, default=int(os.getenv("SK_DEMO_N_POINTS", "60")))
    ap.add_argument("--seed",     type=int, default=int(os.getenv("SK_DEMO_SEED", "7")))
    args = ap.parse_args()

    api_base = args.api_base.rstrip("/")
    api_key  = args.api_key

    print(f"[config] API_BASE={api_base}  API_KEY={'<set>' if api_key else '<empty>'}")
    _health_or_die(api_base, api_key)

    # 1) Construire le bundle zip en mémoire (avec inner zips) → base64
    b64_bundle = _build_bundle_zip_b64()
    print("✓ Bundle prêt (mémoire): main.py + archives/lib_a.zip + archives/lib_b.zip")

    # 2) Corps de soumission (generic /submit pour profiter du SSE)
    body = {
        "bundle_zip_b64": b64_bundle,
        "entrypoint": "main.py",
        "pyver": args.pyver,
        "reqs": args.reqs,              # TSFresh/TSFlex installés dans l'env
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
        "only_main": True,              # on appelle main() avec kwargs
        "main_args": [],
        "main_kwargs": {
            "n_points": args.n_points,
            "seed": args.seed,
        },
    }

    print("\n===== DEMO: MAIN MODE avec archives .zip — API/SSE =====")
    if not args.no_stream:
        out = _sse_post(api_base, api_key, body)
    else:
        print("[info] streaming désactivé (--no-stream), appel JSON bloquant…")
        out = _post_json(api_base, api_key, body)

    # 3) Affichage résultats
    print("\n--- RESULT (stdout du worker) ---")
    print(out.get("result", ""))

    print("--- FUNCTION RETURN (meta.function_return) ---")
    print((out.get("meta") or {}).get("function_return"))

    print("--- LOGS (buffer complet) ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        print(out.get("error") or "Unknown error")
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)
    else:
        print("\n>>> TEST PASSED ✅\n")

if __name__ == "__main__":
    try:
        main()
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible: {e}")
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}")
        sys.exit(11)
