#!/usr/bin/env python3
# run_streaming_demo_api.py — streaming SSE en vrai temps réel côté client
import os
import sys
import json
from typing import Any, Dict, Optional, Callable

import requests

API_BASE = "http://localhost:8787"
API_KEY = os.getenv("SK_API_KEY") or os.getenv("SK_DEMO_API_KEY") or "demo-key"

# ------------------ Helpers HTTP ------------------

def _headers(accept: str = "application/json") -> Dict[str, str]:
    # IMPORTANT : empêcher toute compression (sinon certains proxies/composants bufferisent)
    return {
        "X-API-Key": API_KEY,
        "Accept": accept,
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Accept-Encoding": "identity",
    }

def _check_health() -> None:
    try:
        r = requests.get(f"{API_BASE}/gateway/health", headers=_headers(), timeout=5)
        r.raise_for_status()
        print("[health]", r.json(), flush=True)
    except requests.HTTPError:
        print(f"[health] HTTP {r.status_code}: {r.text}", flush=True)
        sys.exit(2)
    except Exception as e:
        print(f"[health] erreur: {e}", flush=True)
        sys.exit(2)

# ------------------ Payload code exécuté côté worker ------------------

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

# ------------------ Callback d'événements ------------------

def pretty(evt: Dict[str, Any]) -> None:
    k = evt.get("kind")
    if k == "log":
        print(evt.get("msg", ""), end="", flush=True)
    else:
        stage = evt.get("stage")
        msg = evt.get("msg", "")
        print(f"▶ {stage}: {msg}", flush=True)

# ------------------ Parseur SSE “raw” ------------------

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

# ------------------ API neutre ------------------

def run_demo_api(
    *,
    pyver: str = "3.11.11",
    reqs: str = "numpy==2.1.1 pandas==2.2.2",
    stream: bool = False,
    on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
    timeout: int = 600,
) -> Dict[str, Any]:
    _check_health()

    body = {
        "code": _demo_code(),
        "pyver": pyver,
        "reqs": reqs,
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

            # lecture “au fil de l’eau” au niveau socket
            r.raw.decode_content = False  # IMPORTANT: pas de décompression côté client
            buf = b""
            final: Optional[Dict[str, Any]] = None

            print("--- STREAM (live) ---", flush=True)

            for chunk in r.raw.stream(1, decode_content=False):  # 1 octet — latence min
                if not chunk:
                    continue
                buf += chunk
                # Les frames SSE sont séparées par une ligne vide (\n\n)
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
                raise RuntimeError("Flux SSE interrompu: aucun 'final' reçu")
            return final

    # Non-stream
    url = f"{API_BASE}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        raise RuntimeError(f"Auth error {r.status_code}: {r.text.strip()}")
    r.raise_for_status()
    return r.json()

# ------------------ Mode script ------------------

def main() -> None:
    try:
        out = run_demo_api(
            pyver="3.11.11",
            reqs="numpy==2.1.1 pandas==2.2.2",
            stream=True,
            on_event=pretty,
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

def run_test() -> bool:
    out = run_demo_api(pyver="3.11.11", reqs="numpy==2.1.1 pandas==2.2.2", stream=False)
    if not out.get("ok", False):
        err = out.get("error") or "Unknown error"
        raise AssertionError(f"Streaming demo via API failed: {err}")
    return True

if __name__ == "__main__":
    main()
