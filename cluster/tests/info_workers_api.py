#!/usr/bin/env python3
# run_workers_api.py — snapshot Ray workers (total / busy / idle) + détail par nœud via l'API
# Dép: pip install requests

import os
import sys
import time
import argparse
import json
from datetime import datetime
from typing import Dict, Any, Optional

import requests

# -- Config par défaut (surchargeable par CLI ou env) -------------------------
API_BASE = os.environ.get("SK_API_BASE", "http://localhost:8787")
API_KEY  = os.environ.get("SK_API_KEY", "your-api-key-here")  # mets ta vraie clé si SK_REQUIRE_API_KEY=1

# -- HTTP helpers --------------------------------------------------------------
def _headers(accept: str = "application/json") -> Dict[str, str]:
    return {
        "X-API-Key": API_KEY,
        "Accept": accept,
        "Content-Type": "application/json",
    }

def _get_json(url: str, timeout: float = 10.0) -> Dict[str, Any]:
    r = requests.get(url, headers=_headers(), timeout=timeout)
    if r.status_code in (401, 403):
        raise SystemExit(f"[auth] HTTP {r.status_code}: {r.text.strip()}")
    r.raise_for_status()
    return r.json()

# -- Endpoints ----------------------------------------------------------------
def check_health(base: str) -> None:
    data = _get_json(f"{base}/gateway/health", timeout=5)
    print("[health]", data)

def get_counts(base: str) -> Dict[str, Any]:
    # → { ok, workers_total, workers_busy, workers_available }
    return _get_json(f"{base}/gateway/ray/workers/counts", timeout=10)

def get_summary(base: str) -> Dict[str, Any]:
    # → { ok, timestamp, workers_total, workers_busy, workers_idle, cpu, gpu, by_node: [...] }
    return _get_json(f"{base}/gateway/ray/workers/summary", timeout=15)

def get_nodes(base: str) -> Dict[str, Any]:
    # optionnel, pour debug fin
    return _get_json(f"{base}/gateway/ray/nodes", timeout=10)

# -- Rendering ----------------------------------------------------------------
def _fmt_float(x) -> str:
    try:
        return f"{float(x):.1f}"
    except Exception:
        return "-"

def _print_counts(counts: Dict[str, Any]) -> None:
    total = counts.get("workers_total", 0)
    busy = counts.get("workers_busy", 0)
    avail = counts.get("workers_available", 0)
    print(f"Workers -> total: {total} | busy: {busy} | available: {avail}")

def _print_snapshot_table(summary: Dict[str, Any]) -> None:
    by_node = summary.get("by_node", [])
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

    cpu = summary.get("cpu", {})
    gpu = summary.get("gpu", {})
    print(f"CPU -> total: {_fmt_float(cpu.get('total'))} | used: {_fmt_float(cpu.get('used'))} | free: {_fmt_float(cpu.get('free'))}")
    print(f"GPU -> total: {_fmt_float(gpu.get('total'))} | used: {_fmt_float(gpu.get('used'))} | free: {_fmt_float(gpu.get('free'))}")

# -- Main ---------------------------------------------------------------------
def main() -> None:
    global API_BASE, API_KEY
    ap = argparse.ArgumentParser(description="Affiche l'état des workers Ray via l'API Functory Gateway")
    ap.add_argument("--base", default=API_BASE, help="Base URL de l'API (ex: http://host:8787)")
    ap.add_argument("--key", default=API_KEY, help="API key (défaut: $SK_API_KEY ou 'demo-key')")
    ap.add_argument("--watch", type=float, default=0.0, help="Rafraîchir toutes les N secondes (0 = une seule fois).")
    ap.add_argument("--json", action="store_true", help="Affiche le snapshot brut (summary) en JSON et quitte.")
    ap.add_argument("--nodes", action="store_true", help="Affiche aussi /gateway/ray/nodes en JSON (debug).")
    args = ap.parse_args()

    # apply CLI overrides
    API_BASE = args.base
    API_KEY = args.key

    print(f"[config] API_BASE={API_BASE}  API_KEY={'<set>' if API_KEY else '<empty>'}")
    try:
        check_health(API_BASE)
    except Exception as e:
        print("❌ Échec health check:", e, file=sys.stderr)
        sys.exit(2)

    try:
        if args.json:
            summary = get_summary(API_BASE)
            print(json.dumps(summary, indent=2, sort_keys=True))
            if args.nodes:
                nodes = get_nodes(API_BASE)
                print("\n# /gateway/ray/nodes")
                print(json.dumps(nodes, indent=2, sort_keys=True))
            return

        if args.watch and args.watch > 0:
            print(f"🔁 Watch mode: refresh toutes les {args.watch}s — API: {API_BASE}")
            while True:
                print("\n" + "=" * 80)
                print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
                counts = get_counts(API_BASE)
                _print_counts(counts)
                summary = get_summary(API_BASE)
                _print_snapshot_table(summary)
                if args.nodes:
                    nodes = get_nodes(API_BASE)
                    print("\n(nodes) ", json.dumps(nodes, indent=2)[:800], "..." if len(json.dumps(nodes)) > 800 else "", sep="")
                time.sleep(args.watch)
        else:
            print(f"API: {API_BASE}")
            counts = get_counts(API_BASE)
            _print_counts(counts)
            summary = get_summary(API_BASE)
            _print_snapshot_table(summary)
            if args.nodes:
                nodes = get_nodes(API_BASE)
                print("\n(nodes) ", json.dumps(nodes, indent=2)[:800], "..." if len(json.dumps(nodes)) > 800 else "", sep="")

    except KeyboardInterrupt:
        pass
    except requests.Timeout:
        print("❌ Timeout sur appel API — augmente le timeout ou vérifie le réseau/Tailscale.", file=sys.stderr)
        sys.exit(3)
    except requests.ConnectionError as e:
        print(f"❌ Connexion impossible vers {API_BASE}: {e}", file=sys.stderr)
        sys.exit(4)
    except requests.HTTPError as e:
        print(f"❌ HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr)
        sys.exit(5)
    except Exception as e:
        print("❌ Erreur durant la collecte de l'état via API:", e, file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
