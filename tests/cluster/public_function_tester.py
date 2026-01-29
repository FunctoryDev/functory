#!/usr/bin/env python3
# run_public_function_by_id.py — Exécuter une fonction *publique* par ID via l'API centrale
#
# Appelle:
#   - Health:  GET /local/gateway/health
#   - Run:     POST /gateway/submit?stream=true
# Body JSON:
#   { "function_id": "<UUID>", "only_main": true, "main_args": [], "main_kwargs": {} }
#
# Notes:
# - On utilise le SSE comme dans ton testeur d’origine pour afficher les logs live.
# - Tout est hardcodé: API_BASE, API_KEY, FUNCTION_ID.

import sys
import json
import requests
from typing import Dict, Any, Optional

# ============================ CONFIG HARD-CODÉE ===============================

API_BASE     = "http://localhost:8000"
API_KEY      = "d1fedb48.l6z24XEUsys7BEfLYukZF1YMzWH6zEaPMYJG5_0eoWQ"
FUNCTION_ID  = "df5a46d7-d2eb-429a-9876-e2b8ccd73b12"
USE_STREAM   = True  # True = SSE (recommandé), False = JSON bloquant

# ============================ HELPERS HTTP/SSE ================================

def _headers(accept: str = "application/json") -> Dict[str, str]:
    return {
        "Accept": accept,
        "Content-Type": "application/json",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-API-Key": API_KEY,
    }

def _health_or_die() -> None:
    url = f"{API_BASE}/local/gateway/health"
    r = requests.get(url, headers=_headers(), timeout=10)
    if r.status_code in (401, 403):
        print(f"[health] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(2)
    r.raise_for_status()
    print("[health]", r.json())

def _pretty_event(evt: dict):
    k = evt.get("kind"); stage = evt.get("stage", ""); msg = evt.get("msg", "")
    if k == "log":
        print(msg, end="")
    else:
        print(f"[{stage}] {msg}")

def _parse_sse_frame(frame_bytes: bytes) -> Optional[Dict[str, Any]]:
    text = frame_bytes.decode("utf-8", "replace")
    data_lines = []
    for line in text.splitlines():
        if not line or line.startswith(":"):  # heartbeats/commentaires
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

def _sse_post(body: Dict[str, Any], timeout_connect: int = 10, timeout_read: int = 3600) -> Dict[str, Any]:
    url = f"{API_BASE}/gateway/submit?stream=true"
    with requests.post(
        url,
        headers=_headers(accept="text/event-stream"),
        data=json.dumps(body),
        stream=True,
        timeout=(timeout_connect, timeout_read),
    ) as r:
        if r.status_code in (401, 403):
            print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
            sys.exit(3)
        r.raise_for_status()

        r.raw.decode_content = False  # éviter buffering

        buf = b""
        final_obj: Optional[Dict[str, Any]] = None

        for chunk in r.raw.stream(1, decode_content=False):
            if not chunk:
                continue
            buf += chunk
            while b"\n\n" in buf:
                frame, buf = buf.split(b"\n\n", 1)
                obj = _parse_sse_frame(frame)
                if not obj:
                    continue
                typ = obj.get("type")
                data = obj.get("data")
                if typ == "event" and isinstance(data, dict):
                    _pretty_event(data)
                elif typ == "final":
                    final_obj = data if isinstance(data, dict) else {"ok": False, "error": "invalid final payload"}
                    break
            if final_obj is not None:
                break

        if final_obj is None:
            final_obj = {"ok": False, "error": "SSE stream ended without final payload"}

        return final_obj

def _post_json(body: Dict[str, Any], timeout: int = 1800) -> Dict[str, Any]:
    url = f"{API_BASE}/gateway/submit?stream=false"
    r = requests.post(url, headers=_headers(), data=json.dumps(body), timeout=timeout)
    if r.status_code in (401, 403):
        print(f"[POST] auth error {r.status_code}: {r.text.strip()}")
        sys.exit(3)
    r.raise_for_status()
    return r.json()

# ================================= Main ======================================

def main():
    print(f"[config] API_BASE={API_BASE}  X-API-Key={'<set>' if API_KEY else '<empty>'}")
    _health_or_die()

    # Corps minimal: exécuter la version publiée par ID, pas d’args.
    body = {
        "function_id": FUNCTION_ID,
        "only_main": True,
        "main_args": [],
        "main_kwargs": {},
    }

    print("\n===== RUN PUBLIC FUNCTION BY ID — /gateway/submit (SSE) =====", flush=True)
    if USE_STREAM:
        out = _sse_post(body)
    else:
        print("[info] streaming désactivé (USE_STREAM=False), appel JSON bloquant…", flush=True)
        out = _post_json(body)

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
    else:
        print("\n>>> TEST PASSED ✅\n")

if __name__ == "__main__":
    try:
        main()
    except requests.Timeout:
        print("[submit] timeout")
        sys.exit(8)
    except requests.ConnectionError as e:
        print(f"[submit] connexion impossible: {e}")
        sys.exit(9)
    except requests.HTTPError as e:
        print(f"[submit] HTTP {e.response.status_code}: {e.response.text[:500]}")
        sys.exit(10)
    except Exception as e:
        print(f"[submit] erreur inattendue: {e}")
        sys.exit(11)
