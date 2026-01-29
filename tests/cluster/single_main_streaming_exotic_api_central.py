#!/usr/bin/env python3
# run_main_tsfresh_tsflex_api_central.py — démo "main mode" TSFresh/TSFlex via l'API *centrale* (SSE live)
#
# Exemples:
#   SK_API_BASE=http://localhost:8000 SK_API_KEY=your-api-key-here python3 run_main_tsfresh_tsflex_api_central.py
#   python3 run_main_tsfresh_tsflex_api_central.py --api-base http://localhost:8000 --api-key your-api-key-here
#
# Remarques:
# - Healthcheck central: GET /local/gateway/health
# - Exécution: POST /gateway/submit?stream=true (le sidecar forwarde en SSE)
# - On envoie un zip base64 (bundle_zip_b64) avec un main.py et only_main=true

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

# ============================ Payload (bundle) ================================
MAIN_PY = """\
# main.py — payload exécuté côté worker en "main mode"
import sys, time
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

import numpy as np, pandas as pd
import time

def main(n_points: int = 60, window: str = "10s", step: str = "5s", seed: int = 0):
    print(f"[ARGS] n_points={n_points} window={window} step={step} seed={seed}", flush=True)

    for i in range(51):  # de 0 à 50 inclus
        print(f"i = {i}", flush=True)
        time.sleep(0.1)

    # ---- TSFRESH
    from tsfresh import extract_features
    from tsfresh.feature_extraction import EfficientFCParameters
    from tsfresh.utilities.dataframe_functions import make_forecasting_frame
    import tsfresh as _tsf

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
    print("tsfresh_out_shape=", tuple(X.shape), flush=True)
    print("tsfresh_nonnull=", int(X.notna().sum().sum()), flush=True)
    print("[PROGRESS] tsfresh done", flush=True)
    time.sleep(0.05)

    # ---- TSFLEX
    import scipy.stats as ss
    from tsflex.features import FeatureDescriptor, FeatureCollection, FuncWrapper
    import tsflex as _tsfx

    idx = pd.date_range("2025-01-01", periods=n_points, freq="S")
    sig = pd.Series(np.sin(np.linspace(0, 2*np.pi, n_points)) + 0.01 * rng.randn(n_points), index=idx, name="TMP")
    df_ts = pd.DataFrame({"TMP": sig})

    fc = FeatureCollection(feature_descriptors=[
        FeatureDescriptor(np.min, "TMP", window, step),
        FeatureDescriptor(FuncWrapper(func=ss.skew, output_names="skew"), "TMP", window, step),
    ])
    out_df = fc.calculate(data=df_ts, return_df=True)

    print("TSFLEX_VERSION=", getattr(_tsfx, "__version__", "unknown"), flush=True)
    print("tsflex_out_shape=", tuple(out_df.shape), flush=True)
    print("tsflex_cols_head=", list(out_df.columns)[:2], flush=True)
    print("OK_TSFRESH_TSFX=TRUE", flush=True)

    # Valeur de retour — dispo dans meta.function_return
    return {
        "n_points": int(n_points),
        "window": window,
        "step": step,
        "tsfresh_shape": tuple(X.shape),
        "tsflex_shape": tuple(out_df.shape),
    }
"""

# ============================= Helpers HTTP ==================================

def ensure_http_prefix(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "http://" + url
    return url

def _headers(api_key: str, bearer: str = "", accept: str = "application/json") -> Dict[str, str]:
    h = {
        "Accept": accept,
        "Content-Type": "application/json",
        # Anti-buffering / vraie latence temps réel :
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
    # côté centrale: /local/gateway/health
    url = f"{api_base}/local/gateway/health"
    r = requests.get(url, headers=_headers(api_key, bearer), timeout=10)
    if r.status_code in (401, 403):
        print(f"[health] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(2)
    r.raise_for_status()
    print("[health]", r.json())

def _zip_b64_from_text(filename: str, text: str) -> str:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(filename, text)
    return base64.b64encode(bio.getvalue()).decode("ascii")

def _pretty_event(evt: dict):
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")

# ============================= SSE parsing ===================================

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

# ================================ POST SSE ===================================

def _sse_post(api_base: str, api_key: str, bearer: str, body: Dict[str, Any],
              timeout_connect: int = 10, timeout_read: int = 3600) -> Dict[str, Any]:
    """
    POST SSE → /gateway/submit?stream=true (API centrale).
    Frames attendues:
      : heartbeats
      data: {"type":"event","data":{...}}
      data: {"type":"final","data":{...}}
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

def _post_json(api_base: str, api_key: str, bearer: str, body: Dict[str, Any], timeout: int = 1200) -> Dict[str, Any]:
    """Fallback non-SSE (stream=false)."""
    url = f"{api_base}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(api_key, bearer, accept="application/json"), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    return r.json()

# ================================ Main =======================================

def main():
    ap = argparse.ArgumentParser(description="Démo Functory main() TSFresh/TSFlex via API centrale (SSE).")
    ap.add_argument("--api-base", default=os.getenv("SK_API_BASE", "http://localhost:8000"))
    ap.add_argument("--api-key",  default=os.getenv("SK_API_KEY",  "your-api-key-here"))
    ap.add_argument("--bearer",   default=os.getenv("SK_AUTH_BEARER", "").strip())
    ap.add_argument("--pyver",    default=os.getenv("SK_PYVER",    "3.12.6"))
    ap.add_argument("--reqs",     default=os.getenv("SK_REQS",     "tsfresh tsflex"))
    ap.add_argument("--no-stream", action="store_true", help="Désactive le streaming SSE (debug)")
    # Args passés à main()
    ap.add_argument("--n-points", type=int, default=int(os.getenv("SK_DEMO_N_POINTS", "60")))
    ap.add_argument("--window",   default=os.getenv("SK_DEMO_WINDOW", "10s"))
    ap.add_argument("--step",     default=os.getenv("SK_DEMO_STEP", "5s"))
    ap.add_argument("--seed",     type=int, default=int(os.getenv("SK_DEMO_SEED", "0")))
    args = ap.parse_args()

    api_base = ensure_http_prefix(args.api_base.rstrip("/"))
    api_key  = args.api_key
    bearer   = args.bearer.strip()

    print(f"[config] API_BASE={api_base}  X-API-Key={'<set>' if api_key else '<empty>'}  Bearer={'<set>' if bearer else '<empty>'}")
    _health_or_die(api_base, api_key, bearer)

    # 1) Prépare un zip base64 avec main.py
    b64_zip = _zip_b64_from_text("main.py", dedent(MAIN_PY))

    # 2) Corps submit (bundle + only_main)
    body = {
        "bundle_zip_b64": b64_zip,
        "entrypoint": "main.py",
        "pyver": args.pyver,
        "reqs": args.reqs,                 # TSFresh/TSFlex seront installés dans l'env
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
        "only_main": True,                 # <<< appelle main() avec kwargs ci-dessous
        "main_args": [],
        "main_kwargs": {
            "n_points": args.n_points,
            "window": args.window,
            "step": args.step,
            "seed": args.seed,
        },
    }

    print("\n===== DEMO: MAIN MODE (function 'main') — API CENTRALE / SSE =====")
    if not args.no_stream:
        out = _sse_post(api_base, api_key, bearer, body)
    else:
        print("[info] streaming désactivé (--no-stream), appel en mode JSON bloquant…")
        out = _post_json(api_base, api_key, bearer, body)

    # 3) Résultats
    print("\n--- RESULT ---")
    print(out.get("result", ""))

    fn_ret = (out.get("meta") or {}).get("function_return")
    if fn_ret is not None:
        print("--- FUNCTION RETURN (parsed) ---")
        print(fn_ret)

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
