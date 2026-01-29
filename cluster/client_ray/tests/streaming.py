#!/usr/bin/env python3
# run_streaming_demo.py — démo streaming FunctoryRayClient
# ⚠️ Ray 2.44.1 sur le cluster, Python 3.11.11 disponible côté workers.

import os
import sys
from typing import Any, Dict, Optional, Callable

HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)

from functory_ray_client import FunctoryRayClient  # type: ignore


# ------------------ Callback d'événements (pour le mode script) ------------------
def pretty(evt: Dict[str, Any]) -> None:
    """
    Callback d'événements de streaming.
    - kind == "log": ligne brute du stdout/stderr du worker (déjà newline)
    - sinon: petits marqueurs de phases
    """
    k = evt.get("kind")
    if k == "log":
        # ligne de log en direct (ne pas rajouter de \n)
        print(evt.get("msg", ""), end="")
    else:
        stage = evt.get("stage")
        msg = evt.get("msg", "")
        print(f"▶ {stage}: {msg}")


# ------------------ API neutre (sans prints imposés) ------------------
def run_demo(
    *,
    ray_addr: str = "ray://localhost:31001",
    pyver: str = "3.11.11",
    reqs: str = "numpy==2.1.1 pandas==2.2.2",
    stream: bool = False,
    on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Lance la démo (streaming optionnel) et retourne le dict brut:
    { ok, result, logs, meta, error? }
    Aucun print ici (sauf si vous passez un on_event custom en stream=True).
    """
    client = FunctoryRayClient(
        ray_addr=ray_addr,
        default_pyver=pyver,
        default_reqs=reqs,
        publish_after_run=True,
        publish_mode="explicit+sqsh",
        cleanup=True,
        auto_init_ray=True,
    )

    # Script distant: petit calcul + boucle de 50 * 0.1s pour tester le streaming
    code = r"""
import time, sys
import numpy as np, pandas as pd

print("[DEMO] Python:", sys.version.split()[0], flush=True)
print("[DEMO] NumPy:", np.__version__, " | Pandas:", pd.__version__, flush=True)
print("[DEMO] sum(np.arange(5)) =", np.arange(5).sum(), flush=True)

def boucle_test(n=50, dt=0.1):
    for i in range(n):
        print(f"[tick] {i+1}/{n}", flush=True)
        time.sleep(dt)

print("[DEMO] boucle_test start", flush=True)
boucle_test(50, 0.1)
print("[DEMO] done", flush=True)
"""
    out = client.submit(
        code=code,
        pyver=pyver,
        reqs=reqs,
        stream=stream,
        on_event=on_event if stream else None,
    )
    return out


# ------------------ Mode script (prints + exit code) ------------------
def main() -> None:
    out = run_demo(
        ray_addr="ray://localhost:31001",
        pyver="3.11.11",
        reqs="numpy==2.1.1 pandas==2.2.2",
        stream=True,            # <-- ACTIVE le streaming temps réel
        on_event=pretty,        # <-- callback ci-dessus
    )

    print("\n--- RESULT (stdout du script) ---")
    print(out.get("result", ""))

    print("--- LOGS (pipeline complet + stdout script) ---")
    print(out.get("logs", ""))

    if not out.get("ok", False):
        print("--- ERROR ---")
        err = out.get("error") or "Unknown error"
        print(err)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}")
        sys.exit(1)


# ------------------ Mode import (réutilisable ailleurs) ------------------
def run_test() -> bool:
    """
    Version réutilisable pour appel externe (silencieuse).
    - Retourne True si succès
    - Lève AssertionError si échec
    """
    out = run_demo(
        ray_addr="ray://localhost:31001",
        pyver="3.11.11",
        reqs="numpy==2.1.1 pandas==2.2.2",
        stream=False,           # pas de streaming en mode test réutilisable
        on_event=None,
    )

    if not out.get("ok", False):
        err = out.get("error") or "Unknown error"
        raise AssertionError(f"Streaming demo failed: {err}")
    return True


if __name__ == "__main__":
    main()
