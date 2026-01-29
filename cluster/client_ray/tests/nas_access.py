#!/usr/bin/env python3
# backend/tests/demo_nas_access.py
# Démo NAS + lecture CSV (moyenne + première valeur de Open)

import os, sys, json

HERE = os.path.dirname(__file__)
CLIENT_DIR = os.path.abspath(os.path.join(HERE, "..", "client"))
sys.path.insert(0, CLIENT_DIR)

from functory_ray_client import FunctoryRayClient  # type: ignore

def _build_client() -> FunctoryRayClient:
    return FunctoryRayClient(
        ray_addr=os.environ.get("SK_RAY_ADDR", "ray://localhost:31001"),
        default_pyver=os.environ.get("SK_PYVER", "3.11.11"),
        default_reqs=os.environ.get("SK_REQS", "numpy==2.1.1 pandas==2.2.2"),
        publish_after_run=False,
        cleanup=True,
        auto_init_ray=True,
    )

def _pretty(evt: dict):
    st = evt.get("stage")
    msg = evt.get("msg", "")
    if st in {"start", "bootstrap", "run_code", "done", "error"}:
        print(f"[{st}] {msg}")

def run_csv_probe(client: FunctoryRayClient, csv_path="/mnt/NAS/duffing_backtest_output.csv") -> dict:
    """
    Vérifie la présence du dossier /mnt/NAS et /mnt/nas,
    puis tente d’ouvrir le CSV demandé et calcule les stats sur la colonne Open.
    """
    code = f"""
import os, pandas as pd, json
res = {{}}

# Vérifie présence des montages NAS
for chk in ["/mnt/NAS", "/mnt/nas"]:
    res[f"exists_{{chk}}"] = os.path.exists(chk)

path = {csv_path!r}
if not os.path.exists(path):
    res["error"] = f"fichier introuvable: {{path}}"
else:
    try:
        df = pd.read_csv(path)
        if "Open" in df.columns and not df["Open"].empty:
            res["mean_open"] = float(df["Open"].mean())
            res["first_open"] = float(df["Open"].iloc[0])
            res["rows"] = len(df)
        else:
            res["error"] = "colonne 'Open' absente ou vide"
    except Exception as e:
        res["error"] = str(e)

print(json.dumps(res, ensure_ascii=False))
"""
    return client.submit(
        code=code,
        pyver=client.default_pyver,
        reqs=client.default_reqs,
        stream=True,
        on_event=_pretty,
    )

def main():
    client = _build_client()
    print(">>> Probe CSV sur /mnt/NAS/duffing_backtest_output.csv")
    res = run_csv_probe(client)
    ok = bool(res.get("ok"))

    try:
        payload = json.loads(res.get("result") or "{}")
    except Exception:
        payload = {}

    print("\n=== Résultats CSV ===")
    for k, v in payload.items():
        print(f"{k:<20}: {v}")

    if not ok:
        print("❌ Erreur:", res.get("error") or "(aucun message)")

    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
