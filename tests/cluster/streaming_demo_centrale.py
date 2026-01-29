#!/usr/bin/env python3
# run_streaming_demo_centrale.py — Test du streaming SSE via l'API CENTRALE (proxy/sidecar)
#
# Exemples:
#   SK_API_KEY=xxxxx python3 run_streaming_demo_centrale.py
#   python3 run_streaming_demo_centrale.py --api-base http://localhost:8000 --api-key xxxxx
#
# Notes:
# - Cible: POST {API_BASE}/gateway/submit?stream=true
# - Health: GET  {API_BASE}/local/gateway/health
# - Forçage "identity" pour éviter la compression (qui bufferise dans certains proxies)
# - Lecture socket byte-par-byte pour une latence minimale sur les logs SSE

import os
import sys
import json
from typing import Any, Dict, Optional, Callable

import requests

# ======================== CONFIG =========================
API_BASE = (
    os.getenv("SK_CENTRAL_BASE")
    or os.getenv("SK_API_BASE")
    or os.getenv("SK_DEMO_BASE_URL")
    or "https://staging.functory.dev/api"
).rstrip("/")

API_KEY = (
    os.getenv("SK_API_KEY")
    or os.getenv("SK_DEMO_API_KEY")
    or "fca4e6ab.nTY03HTmM7z8YppAxvDrjSnKwEeE_ZnFQC70oeAlrB4"
)

PYVER_DEFAULT = "3.11.11"
REQS_DEFAULT  = "numpy==2.1.1 pandas==2.2.3"

# ======================== HTTP HELPERS ===================

def _headers(accept: str = "application/json") -> Dict[str, str]:
    # IMPORTANT : empêcher toute compression → vraie diffusion temps réel
    return {
        "X-API-Key": API_KEY,
        "Accept": accept,
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Accept-Encoding": "identity",
    }

def _check_health() -> None:
    url = f"{API_BASE}/local/gateway/health"
    try:
        r = requests.get(url, headers=_headers(), timeout=5)
        r.raise_for_status()
        print("[health]", r.json(), flush=True)
    except requests.HTTPError:
        print(f"[health] HTTP {r.status_code}: {r.text}", flush=True)
        sys.exit(2)
    except Exception as e:
        print(f"[health] erreur: {e}", flush=True)
        sys.exit(2)

# ======================== PAYLOAD DEMO ===================

def _demo_code() -> str:
    return r"""
import sys, time
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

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

# ======================== CALLBACKS ======================

def pretty(evt: Dict[str, Any]) -> None:
    k = evt.get("kind")
    if k == "log":
        # lignes stdout/err du worker
        print(evt.get("msg", ""), end="", flush=True)
    else:
        stage = evt.get("stage")
        msg = evt.get("msg", "")
        print(f"▶ {stage}: {msg}", flush=True)

# ======================== SSE PARSER =====================

def _parse_sse_frame(frame_bytes: bytes) -> Optional[Dict[str, Any]]:
    # Un event SSE peut avoir plusieurs "data: ..." (une par ligne)
    text = frame_bytes.decode("utf-8", "replace")
    data_lines = []
    for line in text.splitlines():
        if not line or line.startswith(":"):  # commentaires/keepalive
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if not data_lines:
        return None
    payload = "\n".join(data_lines)
    try:
        return json.loads(payload)
    except Exception:
        return None

# ======================== CORE RUNNER ====================

def run_demo_centrale(
    *,
    pyver: str = PYVER_DEFAULT,
    reqs: str = REQS_DEFAULT,
    stream: bool = True,
    on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
    timeout: int = 600,
) -> Dict[str, Any]:
    if not API_KEY or API_KEY == "REPLACE_ME_API_KEY":
        raise RuntimeError("API_KEY manquant. Exporte SK_API_KEY (ou SK_DEMO_API_KEY).")

    _check_health()

    body = {
        "code": _demo_code(),
        "pyver": pyver,
        "reqs": reqs,
        # publication contrôlée, comme sur la gateway distante
        "publish_mode": "explicit+sqsh",
        "force_publish": False,
    }

    if stream:
        url = f"{API_BASE}/gateway/submit?stream=true"
        with requests.post(
            url,
            headers=_headers(accept="text/event-stream"),
            data=json.dumps(body),
            stream=True,
            timeout=timeout,
        ) as r:
            if r.status_code in (401, 403):
                raise RuntimeError(f"Auth error {r.status_code}: {r.text.strip()}")
            r.raise_for_status()

            # Lecture “au fil de l’eau” sur le socket (latence min, pas de décompression)
            r.raw.decode_content = False
            buf = b""
            final: Optional[Dict[str, Any]] = None

            print("--- STREAM (centrale, live) ---", flush=True)

            for chunk in r.raw.stream(1, decode_content=False):  # 1 octet — latence min
                if not chunk:
                    continue
                buf += chunk
                # Frames SSE séparées par ligne vide (\n\n)
                while b"\n\n" in buf:
                    frame, buf = buf.split(b"\n\n", 1)
                    payload = _parse_sse_frame(frame)
                    if not payload:
                        continue
                    typ = payload.get("type")
                    data = payload.get("data", {})
                    if typ == "event":
                        if on_event is not None:
                            on_event(data or {})
                    elif typ == "final":
                        final = data
                        break
                if final is not None:
                    break

            if final is None:
                raise RuntimeError("Flux SSE interrompu: aucun 'final' reçu (centrale).")
            return final

    # Mode non-stream (debug)
    url = f"{API_BASE}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        raise RuntimeError(f"Auth error {r.status_code}: {r.text.strip()}")
    r.raise_for_status()
    return r.json()

# ======================== CLI ===========================

def main() -> None:
    import argparse
    global API_BASE, API_KEY
    ap = argparse.ArgumentParser(description="Test streaming SSE via API centrale (/gateway/submit)")
    ap.add_argument("--api-base", default=API_BASE, help="Base URL centrale (ex: http://localhost:8000)")
    ap.add_argument("--api-key", default=API_KEY, help="Clé API (X-API-Key)")
    ap.add_argument("--pyver", default=PYVER_DEFAULT, help="Version Python côté worker")
    ap.add_argument("--reqs", default=REQS_DEFAULT, help="Ligne de dépendances")
    ap.add_argument("--no-stream", action="store_true", help="Désactive SSE (mode non-stream)")
    ap.add_argument("--timeout", type=int, default=600, help="Timeout requête (s)")
    args = ap.parse_args()

    # Applique les overrides CLI si fournis
    API_BASE = args.api_base.rstrip("/")
    API_KEY = args.api_key

    print(f"[config] API_BASE={API_BASE}  API_KEY={'<set>' if API_KEY else '<empty>'}", flush=True)

    try:
        out = run_demo_centrale(
            pyver=args.pyver,
            reqs=args.reqs,
            stream=not args.no_stream,
            on_event=pretty,
            timeout=args.timeout,
        )
    except requests.Timeout:
        print("[submit] timeout — augmente le timeout si nécessaire.", flush=True)
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible vers {API_BASE}: {e}", flush=True)
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}", flush=True)
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur: {e}", flush=True)
        sys.exit(11)

    print("\n--- RESULT (stdout du script) ---", flush=True)
    print(out.get("result", ""), flush=True)

    print("--- LOGS (pipeline complet + stdout script) ---", flush=True)
    print(out.get("logs", ""), flush=True)

    if not out.get("ok", False):
        print("--- ERROR ---", flush=True)
        err = out.get("error") or "Unknown error"
        print(err, flush=True)
        rc = (out.get("meta") or {}).get("returncode")
        if rc is not None:
            print(f"Return code: {rc}", flush=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
