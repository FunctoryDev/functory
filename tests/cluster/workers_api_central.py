#!/usr/bin/env python3
# run_workers_api_central.py — snapshot Ray workers via l'API *centrale* (proxy sidecar_api)
# Dép: pip install requests

import os
import sys
import time
import argparse
import json
from datetime import datetime
from typing import Dict, Any, Optional

import requests

# ======================= Config par défaut (overridable) =====================

# Base URL de l'API centrale (FastAPI principale qui monte sidecar_api.py)
# Ex: http://localhost:8000  ou  http://<ton-host>:8000
API_BASE   = os.environ.get("SK_API_BASE", "http://localhost:8000").rstrip("/")
API_KEY    = os.environ.get("SK_API_KEY",  "e69b6f50.NrnUtcV4_GiXs_JCYNh0nUYNHkVFW6yWZS-UCL2i7Xw")
AUTH_BEARER = os.environ.get("SK_AUTH_BEARER", "").strip()  # optionnel

# =============================== HTTP helpers ================================

def ensure_http_prefix(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "http://" + url
    return url

def _headers(accept: str = "application/json") -> Dict[str, str]:
    h = {
        "Accept": accept,
        "Content-Type": "application/json",
    }
    if API_KEY:
        h["X-API-Key"] = API_KEY
    if AUTH_BEARER:
        h["Authorization"] = f"Bearer {AUTH_BEARER}"
    return h

def _get_json(url: str, timeout: float = 10.0) -> Dict[str, Any]:
    r = requests.get(url, headers=_headers(), timeout=timeout)
    if r.status_code in (401, 403):
        raise SystemExit(f"[auth] HTTP {r.status_code}: {r.text.strip()}")
    r.raise_for_status()
    return r.json()

# ================================ Endpoints ==================================

def check_health(base: str) -> None:
    # Sur l'API centrale, la route santé du gateway est exposée en /local/gateway/health
    data = _get_json(f"{base}/local/gateway/health", timeout=5)
    print("[health]", data)

def get_counts(base: str) -> Dict[str, Any]:
    # proxifié par l'API centrale → sidecar_api: /gateway/ray/workers/counts
    return _get_json(f"{base}/gateway/ray/workers/counts", timeout=10)

def get_summary(base: str) -> Dict[str, Any]:
    # proxifié par l'API centrale → sidecar_api: /gateway/ray/workers/summary
    return _get_json(f"{base}/gateway/ray/workers/summary", timeout=15)

def get_nodes(base: str) -> Dict[str, Any]:
    # proxifié par l'API centrale → sidecar_api: /gateway/ray/nodes
    return _get_json(f"{base}/gateway/ray/nodes", timeout=10)

# ================================ Rendering ==================================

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

# ================================== Main =====================================

def main() -> None:
    global API_BASE, API_KEY, AUTH_BEARER
    ap = argparse.ArgumentParser(description="Affiche l'état des workers Ray via l'API centrale (proxy Gateway)")
    ap.add_argument("--base", default=API_BASE, help="Base URL API centrale (ex: http://host:8000)")
    ap.add_argument("--key", default=API_KEY, help="API key (X-API-Key) — défaut: $SK_API_KEY")
    ap.add_argument("--bearer", default=AUTH_BEARER, help="Token Bearer optionnel (Authorization: Bearer ...)")
    ap.add_argument("--watch", type=float, default=0.0, help="Rafraîchir toutes les N secondes (0 = une seule fois).")
    ap.add_argument("--json", action="store_true", help="Affiche le snapshot brut (summary) en JSON et quitte.")
    ap.add_argument("--nodes", action="store_true", help="Affiche aussi /gateway/ray/nodes en JSON (debug).")
    args = ap.parse_args()

    # apply CLI overrides + sécurité protocole
    API_BASE = ensure_http_prefix(args.base.rstrip("/"))
    API_KEY = args.key
    AUTH_BEARER = args.bearer.strip()

    print(f"[config] API_BASE={API_BASE}  X-API-Key={'<set>' if API_KEY else '<empty>'}  Bearer={'<set>' if AUTH_BEARER else '<empty>'}")
    try:
        check_health(API_BASE)
    except Exception as e:
        print("❌ Échec health check (via /local/gateway/health):", e, file=sys.stderr)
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
            print(f"🔁 Watch mode: refresh toutes les {args.watch}s — API centrale: {API_BASE}")
            while True:
                print("\n" + "=" * 80)
                print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
                counts = get_counts(API_BASE)
                _print_counts(counts)
                summary = get_summary(API_BASE)
                _print_snapshot_table(summary)
                if args.nodes:
                    nodes = get_nodes(API_BASE)
                    body = json.dumps(nodes, indent=2)
                    print("\n(nodes) ", body[:800], "..." if len(body) > 800 else "", sep="")
                time.sleep(args.watch)
        else:
            print(f"API centrale: {API_BASE}")
            counts = get_counts(API_BASE)
            _print_counts(counts)
            summary = get_summary(API_BASE)
            _print_snapshot_table(summary)
            if args.nodes:
                nodes = get_nodes(API_BASE)
                body = json.dumps(nodes, indent=2)
                print("\n(nodes) ", body[:800], "..." if len(body) > 800 else "", sep="")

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
