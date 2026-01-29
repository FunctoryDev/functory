#!/usr/bin/env python3
# run_main_bundle_archives_demo.py — bundle + archives .zip qui s'appellent + main mode + args + streaming
# ⚠️ Ray 2.44.1 ; workers Linux ; micromamba présent

import os
import sys
import tempfile
import textwrap
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
CLIENT_DIR = (HERE / ".." / "client").resolve()
sys.path.insert(0, str(CLIENT_DIR))

from functory_ray_client import FunctoryRayClient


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


# ============================ Helpers bundle/archives =========================

def _write_zip(zip_path: Path, files: dict[str, str]) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, content in files.items():
            zf.writestr(arcname, textwrap.dedent(content))


def _make_bundle_dir() -> str:
    """
    Crée un dossier bundle temporaire avec:
      - main.py
      - archives/lib_a.zip  (contient lib_a/{__init__.py, a.py, util.py})
      - archives/lib_b.zip  (contient lib_b/{__init__.py, b.py})
    """
    bundle = Path(tempfile.mkdtemp(prefix="sk_demo_bundle_archives_"))
    (bundle / "main.py").write_text(textwrap.dedent(MAIN_PY), encoding="utf-8")

    arch_dir = bundle / "archives"
    _write_zip(arch_dir / "lib_a.zip", {
        "lib_a/__init__.py": LIB_A_INIT,
        "lib_a/a.py": LIB_A_A,
        "lib_a/util.py": LIB_A_UTIL,
    })
    _write_zip(arch_dir / "lib_b.zip", {
        "lib_b/__init__.py": LIB_B_INIT,
        "lib_b/b.py": LIB_B_B,
    })
    return str(bundle)


# ============================ Client + streaming ==============================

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
    k = evt.get("kind")
    stage = evt.get("stage", "")
    msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")


def main():
    # Args démo (peuvent être changés via env sans modifier le script)
    n_points = int(os.environ.get("SK_DEMO_N_POINTS", "60"))
    seed     = int(os.environ.get("SK_DEMO_SEED", "7"))

    client = _build_client()
    bundle_dir = _make_bundle_dir()
    print(f"✓ Bundle prêt: {bundle_dir}")

    print("\n===== DEMO: MAIN MODE avec archives .zip =====")
    out = client.submit_main_bundle(
        bundle_path=bundle_dir,
        entrypoint="main.py",
        # Dépendances (TSFresh/TSFlex) — conda/pip auto via micromamba
        reqs="tsfresh tsflex",
        # Streaming live:
        stream=True,
        on_event=_pretty_event,
        # Args passés à main(n_points=..., seed=...)
        main_kwargs={"n_points": n_points, "seed": seed},
    )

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


if __name__ == "__main__":
    main()
