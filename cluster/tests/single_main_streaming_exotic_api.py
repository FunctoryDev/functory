#!/usr/bin/env python3
# run_main_tsfresh_tsflex_api.py — démo "main mode" TSFresh/TSFlex via l'API Gateway (SSE live)
#
# ➜ Exemples:
#   SK_API_BASE=http://localhost:8787 SK_API_KEY=demo-key python3 run_main_tsfresh_tsflex_api.py
#   python3 run_main_tsfresh_tsflex_api.py --api-base http://localhost:8787 --api-key demo-key
#
# Remarque: on utilise /gateway/submit?stream=true (SSE). On envoie un zip base64 (bundle_zip_b64)
# qui contient un main.py, avec only_main=true + main_kwargs, et reqs="tsfresh tsflex".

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
import sys
try:
    # Forcer un flush ligne par ligne même sans TTY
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

    # Valeur de retour (facultatif) — sera dispo dans meta.function_return
    return {
        "n_points": int(n_points),
        "window": window,
        "step": step,
        "tsfresh_shape": tuple(X.shape),
        "tsflex_shape": tuple(out_df.shape),
    }
"""

# ============================= Helpers HTTP ==================================

def _headers(api_key: str, accept: str = "application/json") -> Dict[str, str]:
    # En-têtes "anti-buffering" pour SSE (éviter la compression côté serveur/proxy)
    h = {
        "Accept": accept,
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Accept-Encoding": "identity",
    }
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
    print("[health]", r.json(), flush=True)

def _zip_b64_from_text(filename: str, text: str) -> str:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(filename, text)
    return base64.b64encode(bio.getvalue()).decode("ascii")

def _pretty_event(evt: dict):
    """Affiche les événements de streaming en temps réel."""
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        # flux stdout/stderr du worker déjà en lignes
        print(msg, end="", flush=True)
    else:
        # phases de bootstrap/execution/etc.
        print(f"[{stage}] {msg}", flush=True)

def _sse_post(api_base: str, api_key: str, body: Dict[str, Any],
              timeout_connect: int = 10, timeout_read: int = 3600) -> Dict[str, Any]:
    """
    POST SSE vers /gateway/submit?stream=true et renvoie l'objet final.
    Frames SSE possibles :
      : preamble/heartbeats
      data: {"type":"event","data":{...}}
      data: {"type":"final","data":{...}}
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
            print(f"[POST] auth error {r.status_code}: {r.text.strip()}", flush=True)
            sys.exit(3)
        r.raise_for_status()

        # Ne JAMAIS décompresser côté client sinon certains proxies bufferisent
        r.raw.decode_content = False

        buf = b""
        final_obj: Optional[Dict[str, Any]] = None

        def _parse_sse_frame(frame_bytes: bytes) -> Optional[Dict[str, Any]]:
            # Un event SSE peut avoir plusieurs lignes "data:"
            text = frame_bytes.decode("utf-8", "replace")
            data_lines = []
            for line in text.splitlines():
                if not line or line.startswith(":"):
                    continue
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
            if not data_lines:
                return None
            payload = "\\n".join(data_lines)
            try:
                return json.loads(payload)
            except Exception:
                return None

        # Lecture au plus fin: 1 octet → latence minimale
        for chunk in r.raw.stream(1, decode_content=False):
            if not chunk:
                continue
            buf += chunk
            # Les frames SSE sont séparées par une ligne vide (\n\n)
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

def _post_json(api_base: str, api_key: str, body: Dict[str, Any], timeout: int = 1200) -> Dict[str, Any]:
    """Fallback non-SSE (stream=false) si besoin."""
    url = f"{api_base}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(api_key, accept="application/json"), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    return r.json()

# ================================ Main =======================================

def main():
    ap = argparse.ArgumentParser(description="Démo Functory main() TSFresh/TSFlex via API Gateway (SSE).")
    ap.add_argument("--api-base", default=os.getenv("SK_API_BASE", "http://localhost:8787"))
    ap.add_argument("--api-key",  default=os.getenv("SK_API_KEY",  "demo-key"))
    ap.add_argument("--pyver",    default=os.getenv("SK_PYVER",    "3.12.6"))
    ap.add_argument("--reqs",     default=os.getenv("SK_REQS",     "tsfresh tsflex"))
    ap.add_argument("--no-stream", action="store_true", help="Désactive le streaming SSE (debug)")
    # Args passés à main()
    ap.add_argument("--n-points", type=int, default=int(os.getenv("SK_DEMO_N_POINTS", "60")))
    ap.add_argument("--window",   default=os.getenv("SK_DEMO_WINDOW", "10s"))
    ap.add_argument("--step",     default=os.getenv("SK_DEMO_STEP", "5s"))
    ap.add_argument("--seed",     type=int, default=int(os.getenv("SK_DEMO_SEED", "0")))
    args = ap.parse_args()

    api_base = args.api_base.rstrip("/")
    api_key  = args.api_key

    print(f"[config] API_BASE={api_base}  API_KEY={'<set>' if api_key else '<empty>'}", flush=True)
    _health_or_die(api_base, api_key)

    # 1) Prépare un zip base64 avec main.py
    b64_zip = _zip_b64_from_text("main.py", dedent(MAIN_PY))

    # 2) Corps de la requête submit (mode bundle + only_main)
    body = {
        "bundle_zip_b64": b64_zip,
        "entrypoint": "main.py",
        "pyver": args.pyver,
        "reqs": args.reqs,                 # TSFresh/TSFlex seront installés dans l'env
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
        "only_main": True,                 # <<< on appelle main() avec kwargs ci-dessous
        "main_args": [],
        "main_kwargs": {
            "n_points": args.n_points,
            "window": args.window,
            "step": args.step,
            "seed": args.seed,
        },
    }

    print("\n===== DEMO: MAIN MODE (function 'main') — API/SSE =====", flush=True)
    if not args.no_stream:
        out = _sse_post(api_base, api_key, body)
    else:
        print("[info] streaming désactivé (--no-stream), appel en mode JSON bloquant…", flush=True)
        out = _post_json(api_base, api_key, body)

    # 3) Résultats
    print("\n--- RESULT ---", flush=True)
    print(out.get("result", ""), flush=True)

    fn_ret = (out.get("meta") or {}).get("function_return")
    if fn_ret is not None:
        print("--- FUNCTION RETURN (parsed) ---", flush=True)
        print(fn_ret, flush=True)

    print("--- LOGS (buffer complet) ---", flush=True)
    print(out.get("logs", ""), flush=True)

    if not out.get("ok", False):
        print("--- ERROR ---", flush=True)
        print(out.get("error") or "Unknown error", flush=True)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}", flush=True)
        sys.exit(1)
    else:
        print("\n>>> TEST PASSED ✅\n", flush=True)

if __name__ == "__main__":
    try:
        main()
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.", flush=True)
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible: {e}", flush=True)
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}", flush=True)
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}", flush=True)
        sys.exit(11)
