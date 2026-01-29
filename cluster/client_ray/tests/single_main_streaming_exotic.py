#!/usr/bin/env python3
# run_main_tsfresh_tsflex.py — démo "main mode" avec arguments + streaming live
# ⚠️ Ray 2.44.1 ; workers Linux ; micromamba présent

import os
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLIENT_DIR = (HERE / ".." / "client").resolve()
sys.path.insert(0, str(CLIENT_DIR))

from functory_ray_client import FunctoryRayClient


# ============================ Payload (bundle) ================================
MAIN_PY = """\
# main.py — payload exécuté côté worker en "main mode"
import numpy as np, pandas as pd
import time

def main(n_points: int = 60, window: str = "10s", step: str = "5s", seed: int = 0):
    print(f"[ARGS] n_points={n_points} window={window} step={step} seed={seed}")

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
    print("TSFRESH_VERSION=", getattr(_tsf, "__version__", "unknown"))
    print("tsfresh_out_shape=", tuple(X.shape))
    print("tsfresh_nonnull=", int(X.notna().sum().sum()))
    print("[PROGRESS] tsfresh done")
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

    print("TSFLEX_VERSION=", getattr(_tsfx, "__version__", "unknown"))
    print("tsflex_out_shape=", tuple(out_df.shape))
    print("tsflex_cols_head=", list(out_df.columns)[:2])
    print("OK_TSFRESH_TSFX=TRUE")

    # Valeur de retour (facultatif) — sera dispo dans meta.function_return
    return {
        "n_points": int(n_points),
        "window": window,
        "step": step,
        "tsfresh_shape": tuple(X.shape),
        "tsflex_shape": tuple(out_df.shape),
    }
"""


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
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")


def _make_temp_bundle() -> str:
    """Crée un dossier bundle temporaire contenant main.py."""
    d = Path(tempfile.mkdtemp(prefix="sk_demo_main_"))
    (d / "main.py").write_text(textwrap.dedent(MAIN_PY), encoding="utf-8")
    return str(d)


def main():
    # Args de démo (modifie-les si besoin)
    n_points = int(os.environ.get("SK_DEMO_N_POINTS", "60"))
    window   = os.environ.get("SK_DEMO_WINDOW", "10s")
    step     = os.environ.get("SK_DEMO_STEP", "5s")
    seed     = int(os.environ.get("SK_DEMO_SEED", "0"))

    client = _build_client()
    bundle_dir = _make_temp_bundle()

    print(f"✓ Bundle prêt: {bundle_dir}")
    print("\n===== DEMO: MAIN MODE (function 'main') =====")

    out = client.submit_main_bundle(
        bundle_path=bundle_dir,
        entrypoint="main.py",
        # Dépendances clés (pip/conda; TSFresh tirera scipy/sklearn)
        reqs="tsfresh tsflex",
        # Streaming live:
        stream=True,
        on_event=_pretty_event,
        # Arguments passés à main()
        main_args=[],  # on met tout en kwargs pour la lisibilité
        main_kwargs={
            "n_points": n_points,
            "window": window,
            "step": step,
            "seed": seed,
        },
    )

    print("\n--- RESULT ---")
    print(out.get("result", ""))

    # La valeur de retour Python de main() est disponible ici :
    fn_ret = (out.get("meta") or {}).get("function_return")
    if fn_ret is not None:
        print("--- FUNCTION RETURN (parsed) ---")
        print(fn_ret)

    print("--- LOGS (full buffer) ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        print(out.get("error") or "Unknown error")
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
