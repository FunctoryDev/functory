#!/usr/bin/env python3
# run_hardcoded.py — test minimal avec FunctoryRayClient
# ⚠️ Prérequis stricts: Ray 2.44.1 (cluster), Python 3.11.11 (worker)

import os
import sys

HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)

from functory_ray_client import FunctoryRayClient


def _build_client() -> FunctoryRayClient:
    return FunctoryRayClient(
        ray_addr="ray://localhost:31001",
        default_pyver="3.11.11",
        default_reqs="numpy==2.1.1 pandas==2.2.2",
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )


def _payload_code() -> str:
    return """
import sys, numpy as np, pandas as pd
print("Python version:", sys.version)
a = np.arange(5)
print("sum=", a.sum())
print("pandas version:", pd.__version__)
"""


def main() -> None:
    """
    Mode CLI (exécution directe) — garde les prints comme avant.
    En cas d'échec, affiche l'erreur et sort avec sys.exit(1).
    """
    client = _build_client()
    out = client.submit(code=_payload_code(), pyver="3.11.6", reqs="numpy==2.1.1 pandas==2.2.3")

    print("--- RESULT ---")
    print(out.get("result", ""))

    print("--- LOGS ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        err = out.get("error") or "Unknown error"
        print(err)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)




if __name__ == "__main__":
    # IMPORTANT : on appelle main() (et pas run_test())
    # pour conserver l'affichage et le comportement historiques.
    main()
