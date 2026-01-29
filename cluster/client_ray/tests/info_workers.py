#!/usr/bin/env python3
# run_workers.py — snapshot Ray workers (total / busy / idle) + détail par nœud
# ⚠️ Prérequis : cluster Ray joignable (ex: ray://localhost:31001)

import os
import sys
import time
import argparse
from datetime import datetime

HERE = os.path.dirname(__file__)

# Essaie d'abord ../client, puis ../backend (suivant ton arbo)
CANDIDATE_CLIENT_DIRS = [
    os.path.abspath(os.path.join(HERE, "..", "client")),
    os.path.abspath(os.path.join(HERE, "..", "backend")),
    os.path.abspath(os.path.join(HERE)),  # au cas où le client est déjà dans PYTHONPATH
]
for _p in CANDIDATE_CLIENT_DIRS:
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from functory_ray_client import FunctoryRayClient
except Exception as e:
    print("❌ Impossible d'importer FunctoryRayClient. "
          "Vérifie le chemin (../client ou ../backend) et le nom du fichier.", file=sys.stderr)
    print(f"Raison: {e}", file=sys.stderr)
    sys.exit(2)


def _build_client(ray_addr: str) -> FunctoryRayClient:
    # Les valeurs default_pyver / default_reqs n'impactent pas la collecte des métriques,
    # mais on met quelque chose de raisonnable par cohérence.
    return FunctoryRayClient(
        ray_addr=ray_addr,
        default_pyver="3.11.11",
        default_reqs="",
        publish_after_run=False,
        publish_mode="none",
        cleanup=True,
        auto_init_ray=True,
    )


def _fmt_float(x):
    try:
        return f"{float(x):.1f}"
    except Exception:
        return "-"


def _print_counts(client: FunctoryRayClient):
    counts = client.get_worker_counts()
    total = counts.get("workers_total", 0)
    busy = counts.get("workers_busy", 0)
    avail = counts.get("workers_available", 0)
    print(f"Workers -> total: {total} | busy: {busy} | available: {avail}")


def _print_snapshot_table(snap: dict):
    by_node = snap.get("by_node", [])
    if not by_node:
        print("(Aucun worker détecté ou Ray non joignable)")
        return

    headers = ["hostname", "ip", "CPU total", "CPU free", "GPU total", "GPU free", "busy"]
    rows = []
    for nd in by_node:
        rows.append([
            str(nd.get("hostname") or "-"),
            str(nd.get("ip") or "-"),
            _fmt_float(nd.get("cpu_total")),
            _fmt_float(nd.get("cpu_free")) if nd.get("cpu_free") is not None else "-",
            _fmt_float(nd.get("gpu_total")),
            _fmt_float(nd.get("gpu_free")) if nd.get("gpu_free") is not None else "-",
            ("yes" if nd.get("busy") is True else ("no" if nd.get("busy") is False else "?")),
        ])

    # Largeurs de colonnes
    widths = [len(h) for h in headers]
    for r in rows:
        for i, cell in enumerate(r):
            widths[i] = max(widths[i], len(str(cell)))

    def _line(left="+", mid="+", right="+", fill="-"):
        return left + mid.join(fill * (w + 2) for w in widths) + right

    def _row(cells):
        parts = []
        for i, cell in enumerate(cells):
            s = str(cell)
            parts.append(" " + s + " " * (widths[i] - len(s) + 1))
        return "|" + "|".join(parts) + "|"

    print(_line())
    print(_row(headers))
    print(_line())
    for r in rows:
        print(_row(r))
    print(_line())

    cpu = snap.get("cpu", {})
    gpu = snap.get("gpu", {})
    print(f"CPU -> total: {_fmt_float(cpu.get('total'))} | used: {_fmt_float(cpu.get('used'))} | free: {_fmt_float(cpu.get('free'))}")
    print(f"GPU -> total: {_fmt_float(gpu.get('total'))} | used: {_fmt_float(gpu.get('used'))} | free: {_fmt_float(gpu.get('free'))}")


def main():
    parser = argparse.ArgumentParser(description="Affiche l'état des workers Ray (total/busy/available) + détail par nœud.")
    parser.add_argument("--addr", default=os.environ.get("RAY_ADDR", "ray://localhost:31001"),
                        help="Adresse Ray (ex: ray://host:port). Défaut: ray://localhost:31001 ou $RAY_ADDR")
    parser.add_argument("--watch", type=float, default=0.0,
                        help="Rafraîchir toutes les N secondes (0 = une seule fois).")
    parser.add_argument("--json", action="store_true",
                        help="Affiche le snapshot brut en JSON et quitte (ignore --watch).")
    args = parser.parse_args()

    try:
        client = _build_client(args.addr)
        if args.json:
            import json
            snap = client.current_worker_snapshot()
            print(json.dumps(snap, indent=2, sort_keys=True))
            return

        if args.watch and args.watch > 0:
            print(f"🔁 Watch mode: refresh toutes les {args.watch}s — Ray: {args.addr}")
            while True:
                print("\n" + "=" * 80)
                print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
                _print_counts(client)
                snap = client.current_worker_snapshot()
                _print_snapshot_table(snap)
                time.sleep(args.watch)
        else:
            print(f"Ray: {args.addr}")
            _print_counts(client)
            snap = client.current_worker_snapshot()
            _print_snapshot_table(snap)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print("❌ Erreur durant la collecte de l'état Ray:", e, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
