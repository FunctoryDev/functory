#!/usr/bin/env python3
# run_tsfresh_tsflex_api.py — test tsfresh + tsflex via l'API Functory Cluster Gateway
# - /gateway/health pour sanity-check
# - /gateway/submit (stream=true en SSE ou stream=false en JSON)
# Dép: pip install requests

import argparse
import json
import sys
from typing import Dict, Any, Optional

import requests

API_BASE = "http://localhost:8787"
API_KEY  = "demo-key"  # mets ici ta vraie clé si SK_REQUIRE_API_KEY=1 côté serveur

def _headers(accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": API_KEY,           # accepté même si API_KEY statique non configurée
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _payload_code() -> str:
    return r'''
import numpy as np, pandas as pd
from tsfresh import extract_features
from tsfresh.feature_extraction import EfficientFCParameters
from tsfresh.utilities.dataframe_functions import make_forecasting_frame

# ---- TSFRESH: mini démonstration
rng = np.random.RandomState(0)
x = pd.Series(np.sin(np.linspace(0, 4*np.pi, 60)) + 0.05 * rng.randn(60))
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
import tsfresh as _tsf
print("TSFRESH_VERSION=", getattr(_tsf, "__version__", "unknown"))
print("tsfresh_out_shape=", tuple(X.shape))
print("tsfresh_nonnull=", int(X.notna().sum().sum()))

# ---- TSFLEX: 2 features simples (min & skew) sur une série time-indexed
import scipy.stats as ss
from tsflex.features import FeatureDescriptor, FeatureCollection, FuncWrapper

idx = pd.date_range("2025-01-01", periods=60, freq="S")
sig = pd.Series(np.sin(np.linspace(0, 2*np.pi, 60)) + 0.01 * rng.randn(60), index=idx, name="TMP")
df_ts = pd.DataFrame({"TMP": sig})

fc = FeatureCollection(feature_descriptors=[
    FeatureDescriptor(np.min, "TMP", "10s", "5s"),
    FeatureDescriptor(FuncWrapper(func=ss.skew, output_names="skew"), "TMP", "10s", "5s"),
])
out_df = fc.calculate(data=df_ts, return_df=True)

import tsflex as _tsfx
print("TSFLEX_VERSION=", getattr(_tsfx, "__version__", "unknown"))
print("tsflex_out_shape=", tuple(out_df.shape))
print("tsflex_cols_head=", list(out_df.columns)[:2])
print("OK_TSFRESH_TSFX=TRUE")
'''

def check_health() -> None:
    url = f"{API_BASE}/gateway/health"
    try:
        r = requests.get(url, headers=_headers(), timeout=5)
        r.raise_for_status()
        print("[health]", r.json())
    except requests.HTTPError:
        print(f"[health] HTTP {r.status_code}: {r.text}")
        sys.exit(2)
    except Exception as e:
        print(f"[health] erreur: {e}")
        sys.exit(2)

def _pretty_event(evt: dict):
    """
    Affiche les événements de streaming en temps réel.
    - kind == "log": ligne brute (stdout du worker)
    - sinon: petits marqueurs de phases (bootstrap/install/run_code/publish/etc.)
    """
    kind = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if kind == "log":
        print(msg, end="")  # déjà newline dans msg
    else:
        print(f"[{stage}] {msg}")

def submit_stream(pyver: str, reqs: str) -> Dict[str, Any]:
    """
    Envoie le job avec stream=true et lit le flux SSE jusqu'au 'final'.
    """
    url = f"{API_BASE}/gateway/submit?stream=true"
    body = {
        "code": _payload_code(),
        "pyver": pyver,
        "reqs": reqs,                  # ex: "tsfresh tsflex"
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    with requests.post(
        url,
        headers=_headers(accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=600,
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
            try:
                payload = json.loads(raw[len("data:"):].strip())
            except Exception:
                continue

            typ = payload.get("type")
            data = payload.get("data", {})
            if typ == "event":
                _pretty_event(data or {})
            elif typ == "final":
                final = data
                print("[stream] terminé.")
                break

        if final is None:
            print("[stream] aucun 'final' reçu — flux interrompu")
            sys.exit(5)
        return final

def submit_non_stream(pyver: str, reqs: str) -> Dict[str, Any]:
    """
    Envoie le job avec stream=false et récupère le JSON final.
    """
    url = f"{API_BASE}/gateway/submit?stream=false"
    body = {
        "code": _payload_code(),
        "pyver": pyver,
        "reqs": reqs,
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }
    r = requests.post(url, headers=_headers(), data=json.dumps(body), timeout=600)
    if r.status_code in (401, 403):
        print(f"[submit] Auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        print("[submit] réponse non-JSON:", r.text[:500])
        sys.exit(4)

def pretty_print_result(res: Dict[str, Any]) -> int:
    ok = bool(res.get("ok"))
    result = res.get("result", "")
    logs = res.get("logs", "")
    err = res.get("error") or ""
    meta = res.get("meta") or {}

    print("\n--- RESULT ---")
    print(result)

    print("\n--- LOGS (full buffer) ---")
    print(logs)

    if not ok:
        print("\n--- ERROR ---")
        print(err or "Unknown error")

    rc = meta.get("returncode")
    if rc is not None:
        print(f"\n[returncode] {rc}")

    # petit check de garde sur les marqueurs
    needed = ["TSFRESH_VERSION=", "TSFLEX_VERSION=", "OK_TSFRESH_TSFX=TRUE"]
    missing = [m for m in needed if m not in result]
    if ok and missing:
        print(f"[warn] marqueurs manquants dans RESULT: {missing}")

    return 0 if ok else (rc if isinstance(rc, int) else 1)

def run_test() -> bool:
    """
    Mode import (CI): pas de streaming, vérifie les marqueurs.
    """
    res = submit_non_stream(pyver="3.12.11", reqs="tsfresh tsflex")
    if not res.get("ok", False):
        rc = (res.get("meta") or {}).get("returncode")
        raise AssertionError(f"tsfresh+tsflex failed (rc={rc}): {res.get('error') or 'unknown error'}")
    out = res.get("result", "")
    for must in ["TSFRESH_VERSION=", "TSFLEX_VERSION=", "OK_TSFRESH_TSFX=TRUE"]:
        if must not in out:
            raise AssertionError(f"Missing marker in result: {must}")
    return True

def main() -> None:
    ap = argparse.ArgumentParser(description="Test TSFresh + TSFlex via API Functory Gateway")
    ap.add_argument("--pyver", default="3.12.11", help="Version Python sur le worker")
    ap.add_argument("--reqs",  default="tsfresh tsflex", help="Dépendances à installer (conda/pip)")
    ap.add_argument("--stream", action="store_true", help="Activer le streaming temps réel (SSE)")
    args = ap.parse_args()

    print(f"[config] API_BASE={API_BASE}  API_KEY={'<set>' if API_KEY else '<empty>'}")
    check_health()

    try:
        if args.stream:
            res = submit_stream(args.pyver, args.reqs)
        else:
            res = submit_non_stream(args.pyver, args.reqs)
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {API_BASE}: {e}")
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
