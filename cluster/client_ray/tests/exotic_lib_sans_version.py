#!/usr/bin/env python3
# run_tsfresh_tsflex.py — test tsfresh + tsflex avec streaming temps réel
# ⚠️ Ray 2.44.1 ; workers Linux ; micromamba présent

import os
import sys
import time

HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)

from functory_ray_client import FunctoryRayClient


def _build_client() -> FunctoryRayClient:
    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.12.11",
        default_reqs="",
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )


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


def _pretty_event(evt: dict):
    """
    Affiche les événements de streaming en temps réel.
    - kind == "log": ligne brute (stdout/stderr du worker)
    - sinon: petits marqueurs de phases
    """
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        # Ligne déjà newline côté worker → on évite de doubler
        print(msg, end="")
    else:
        # Petits marqueurs: bootstrap/install/run_code/etc.
        # On garde concis pour la lisibilité.
        print(f"[{stage}] {msg}")


def main() -> None:
    client = _build_client()
    # On active le streaming et on branche notre callback
    out = client.submit(
        code=_payload_code(),
        reqs="tsfresh tsflex",     # tsfresh tire scipy/sklearn ; tsflex via pip (fallback auto)
        stream=True,
        on_event=_pretty_event,
    )

    print("\n--- RESULT ---")
    print(out.get("result", ""))

    print("--- LOGS (full buffer) ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        err = out.get("error") or "Unknown error"
        print(err)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)


def run_test() -> bool:
    """
    Mode import (pour CI): pas de prints, pas de streaming pour rester silencieux.
    """
    client = _build_client()
    out = client.submit(
        code=_payload_code(),
        reqs="tsfresh tsflex",
        stream=False,              # CI silencieuse
    )

    if not out.get("ok", False):
        err = out.get("error") or "Unknown error"
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            raise AssertionError(f"tsfresh+tsflex test failed (rc={rc}): {err}")
        raise AssertionError(f"tsfresh+tsflex test failed: {err}")

    res = out.get("result", "")
    for must in ["TSFRESH_VERSION=", "TSFLEX_VERSION=", "OK_TSFRESH_TSFX=TRUE"]:
        if must not in res:
            raise AssertionError(f"Missing marker in result: {must}")
    return True


if __name__ == "__main__":
    main()
