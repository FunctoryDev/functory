#!/usr/bin/env python3
# run_main_bundle_archives_api_central.py — bundle + archives .zip + main() + SSE via l'API *centrale*
#
# Exemples:
#   SK_API_BASE=http://localhost:8000 \
#   SK_API_KEY=your-api-key-here \
#   python3 run_main_bundle_archives_api_central.py
#
#   python3 run_main_bundle_archives_api_central.py \
#     --api-base http://localhost:8000 \
#     --api-key your-api-key-here
#
# Notes:
# - Healthcheck central: GET /local/gateway/health
# - Exécution SSE: POST /gateway/submit?stream=true (le sidecar forwarde vers la Gateway distante)
# - On envoie bundle_zip_b64 (contenant main.py + archives/lib_a.zip + archives/lib_b.zip)
# - Auth: X-API-Key et/ou Authorization: Bearer ...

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

# Line-buffering pour un vrai live
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

def _add_archives_to_syspath():
    here = Path(__file__).parent
    arch = here / "archives"
    # Ajoute les 2 libs zip avant import
    sys.path.insert(0, str(arch / "lib_a.zip"))
    sys.path.insert(0, str(arch / "lib_b.zip"))

def main(n_points: int = 60, seed: int = 0):
    _add_archives_to_syspath()
    print(f"[MAIN] args: n_points={n_points}, seed={seed}", flush=True)
    # Import après ajout des archives zip
    from lib_a.a import run_pipeline
    res = run_pipeline(n_points=int(n_points), seed=int(seed))
    print("PIPELINE_OK=TRUE", flush=True)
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
import time
import numpy as np, pandas as pd
import tsflex as _tsfx
import scipy.stats as ss
from tsflex.features import FeatureDescriptor, FeatureCollection, FuncWrapper
from lib_b.b import tsfresh_block
from .util import now_tag

def run_pipeline(n_points: int = 60, seed: int = 0):
    print("[lib_a] run_pipeline start", flush=True)

    for i in range(51):  # de 0 à 50 inclus
        print(f"i = {i}", flush=True)
        time.sleep(0.1)

    # 1) Bloc TSFresh délégué à lib_b
    tb = tsfresh_block(n_points=n_points, seed=seed)
    print(f"[lib_a] tsfresh shape={tb['shape']} nonnull={tb['nonnull']} ver={tb['tsfresh_version']}", flush=True)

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
    print(f"[lib_a] tsflex shape={tuple(out_df.shape)} ver={getattr(_tsfx,'__version__','unknown')} cols_head={list(out_df.columns)[:2]}", flush=True)
    print("[lib_a] run_pipeline done", flush=True)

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
    print("[lib_b] tsfresh_block start", flush=True)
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
    print("TSFRESH_VERSION=", getattr(_tsf, "__version__", "unknown"), flush=True)
    print(f"[lib_b] tsfresh_out_shape={tuple(X.shape)} nonnull={int(X.notna().sum().sum())}", flush=True)
    print("[lib_b] tsfresh_block done", flush=True)
    return {
        "tsfresh_version": getattr(_tsf, "__version__", "unknown"),
        "shape": tuple(X.shape),
        "nonnull": int(X.notna().sum().sum()),
    }
"""

# ============================= Helpers ZIP/SSE (centrale) ====================

def ensure_http_prefix(url: str) -> str:
    return url if url.startswith(("http://", "https://")) else "http://" + url

def _headers(api_key: str, bearer: str = "", accept: str = "application/json") -> Dict[str, str]:
    # Anti-buffering / vraie latence temps réel
    h = {
        "Accept": accept,
        "Content-Type": "application/json",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }
    if api_key:
        h["X-API-Key"] = api_key
    if bearer:
        h["Authorization"] = f"Bearer {bearer}"
    return h

def _health_or_die(api_base: str, api_key: str, bearer: str) -> None:
    # côté centrale: /local/gateway/health (le sidecar ping la Gateway)
    url = f"{api_base}/local/gateway/health"
    r = requests.get(url, headers=_headers(api_key, bearer), timeout=10)
    if r.status_code in (401, 403):
        print(f"[health] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(2)
    r.raise_for_status()
    print("[health]", r.json())

def _zip_bytes_from_texts(files: Dict[str, str]) -> bytes:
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
    Renvoie base64(bundle.zip).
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
        zf.writestr("archives/lib_a.zip", lib_a_zip)  # binaire
        zf.writestr("archives/lib_b.zip", lib_b_zip)  # binaire
    return base64.b64encode(outer.getvalue()).decode("ascii")

def _pretty_event(evt: dict):
    k = evt.get("kind"); stage = evt.get("stage", ""); msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")

# ----------------------------- Parseur SSE -----------------------------------

def _parse_sse_frame(frame_bytes: bytes) -> Optional[Dict[str, Any]]:
    """
    Parse une frame SSE potentiellement multi-lignes 'data:'.
    Retourne un objet JSON (dict) ou None si non décodable.
    """
    text = frame_bytes.decode("utf-8", "replace")
    data_lines = []
    for line in text.splitlines():
        if not line or line.startswith(":"):  # heartbeats/commentaires
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if not data_lines:
        return None
    payload = "\n".join(data_lines)
    try:
        return json.loads(payload)
    except Exception:
        return None

# ------------------------------ POST SSE -------------------------------------

def _sse_post(api_base: str, api_key: str, bearer: str, body: Dict[str, Any],
              timeout_connect: int = 10, timeout_read: int = 3600) -> Dict[str, Any]:
    """
    POST SSE → /gateway/submit?stream=true (API centrale).
    Attend une frame finale {"type":"final","data":{...}}.
    """
    url = f"{api_base}/gateway/submit?stream=true"
    with requests.post(
        url,
        headers=_headers(api_key, bearer, accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=(timeout_connect, timeout_read),
    ) as r:
        if r.status_code in (401, 403):
            print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
            sys.exit(3)
        r.raise_for_status()

        # IMPORTANT: pas de décompression → pas de buffering caché.
        r.raw.decode_content = False

        buf = b""
        final_obj: Optional[Dict[str, Any]] = None

        # Lecture octet-par-octet: latence minimale.
        for chunk in r.raw.stream(1, decode_content=False):
            if not chunk:
                continue
            buf += chunk
            # Frames SSE séparées par une ligne vide (\n\n)
            while b"\n\n" in buf:
                frame, buf = buf.split(b"\n\n", 1)
                obj = _parse_sse_frame(frame)
                if not obj:
                    continue
                typ = obj.get("type")
                data = obj.get("data")
                if typ == "event" and isinstance(data, dict):
                    _pretty_event(data)
                elif typ == "final":
                    final_obj = data if isinstance(data, dict) else {"ok": False, "error": "invalid final payload"}
                    break
            if final_obj is not None:
                break

        if final_obj is None:
            final_obj = {"ok": False, "error": "SSE stream ended without final payload"}

        return final_obj

def _post_json(api_base: str, api_key: str, bearer: str, body: Dict[str, Any], timeout: int = 1800) -> Dict[str, Any]:
    url = f"{api_base}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(api_key, bearer), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    return r.json()

# ================================= Main ======================================

def main():
    ap = argparse.ArgumentParser(description="API centrale: bundle + archives .zip + main() + SSE live")
    ap.add_argument("--api-base", default=os.getenv("SK_API_BASE", "http://localhost:8000"))
    ap.add_argument("--api-key",  default=os.getenv("SK_API_KEY",  "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ"))
    ap.add_argument("--bearer",   default=os.getenv("SK_AUTH_BEARER", "").strip())
    ap.add_argument("--pyver",    default=os.getenv("SK_PYVER",    "3.12.6"))
    ap.add_argument("--reqs",     default=os.getenv("SK_REQS",     "tsfresh tsflex"))
    ap.add_argument("--no-stream", action="store_true", help="Désactive le SSE (debug)")

    # Args passés à main()
    ap.add_argument("--n-points", type=int, default=int(os.getenv("SK_DEMO_N_POINTS", "60")))
    ap.add_argument("--seed",     type=int, default=int(os.getenv("SK_DEMO_SEED", "7")))
    args = ap.parse_args()

    api_base = ensure_http_prefix(args.api_base.rstrip("/"))
    api_key  = args.api_key
    bearer   = args.bearer.strip()

    print(f"[config] API_BASE={api_base}  X-API-Key={'<set>' if api_key else '<empty>'}  Bearer={'<set>' if bearer else '<empty>'}")
    _health_or_die(api_base, api_key, bearer)

    # 1) Construire le bundle zip en mémoire (avec inner zips) → base64
    b64_bundle = _build_bundle_zip_b64()
    print("✓ Bundle prêt (mémoire): main.py + archives/lib_a.zip + archives/lib_b.zip", flush=True)

    # 2) Soumission (generic /submit pour profiter du SSE)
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

    print("\n===== DEMO: MAIN MODE avec archives .zip — API CENTRALE / SSE =====", flush=True)
    if not args.no_stream:
        out = _sse_post(api_base, api_key, bearer, body)
    else:
        print("[info] streaming désactivé (--no-stream), appel JSON bloquant…", flush=True)
        out = _post_json(api_base, api_key, bearer, body)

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
