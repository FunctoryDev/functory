# modal_gateway_multi_smoke.py
from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any, Dict, List, Optional

import httpx


# =====================================================================
#  Config de base
# =====================================================================

API_KEY = os.getenv(
    "FUNCTORY_API_KEY",
    "8a59e29b.WJ2kCXswESjUQ2vIf4bI2xlM3wtLBjEJ1FVZdr3k_pk",  # dev key
)

GATEWAY_URL = os.getenv(
    "FUNCTORY_GATEWAY_URL",
    "http://localhost:8000/gateway/submit",
)

# Même idée que ton smoke test Modal (mais inline via "code")
SMOKE_CODE_SNIPPET = r"""
import sys
import math
import time

print("=== Début main.py (smoke test) ===", flush=True)
print("Version Python utilisée dans le container :", sys.version, flush=True)

print("[1] Petit calcul CPU…", flush=True)
s = 0.0
for i in range(1_000_0):
    s += math.sqrt(i)
print("Somme sqrt(0..99999) ≈", s, flush=True)

print("[2] Sleep 0.2s pour simuler un job court…", flush=True)
time.sleep(0.2)

print("✅ Smoke test terminé avec succès.", flush=True)
print("=== Fin main.py (smoke test) ===", flush=True)
"""


# =====================================================================
#  Scénarios à tester (hardware + pyver)
#  → ces champs pilotent le routing dans modal_executor._pick_modal_app_and_func
# =====================================================================

TEST_SCENARIOS: List[Dict[str, Any]] = [
    {
        "label": "cpu_small_py39",
        "pyver": "3.9",
        "cpu": 0.25,
        "memory_mb": 512,
        "gpu": None,
    },
    {
        "label": "cpu_medium_py310",
        "pyver": "3.10",
        "cpu": 1.0,
        "memory_mb": 2048,
        "gpu": None,
    },
    {
        "label": "cpu_large_py311",
        "pyver": "3.11",
        "cpu": 4.0,
        "memory_mb": 8192,
        "gpu": None,
    },
    # Tu peux commenter / décommenter celle-ci selon le déploiement réel
    {
        "label": "gpu_a10_py312",
        "pyver": "3.12",
        "cpu": 4.0,
        "memory_mb": 16384,
        "gpu": "a10",
    },
]


# =====================================================================
#  Lecture d'un stream SSE pour UN scénario
# =====================================================================

async def run_scenario_sse(
    client: httpx.AsyncClient,
    scenario: Dict[str, Any],
) -> Dict[str, Any]:
    label = scenario["label"]
    pyver = scenario["pyver"]
    cpu = scenario["cpu"]
    mem = scenario["memory_mb"]
    gpu = scenario.get("gpu")

    print(
        f"\n============================================\n"
        f"▶️  Scénario '{label}'\n"
        f"    pyver      : {pyver}\n"
        f"    cpu        : {cpu}\n"
        f"    memory_mb  : {mem}\n"
        f"    gpu        : {gpu or 'none'}\n"
        f"============================================",
        flush=True,
    )

    # Payload pour /gateway/submit → local_submit → run_modal_executor
    payload: Dict[str, Any] = {
        "provider": "modal",
        "executor": "modal",          # 👈 force le choix de l'executor Modal
        "code": SMOKE_CODE_SNIPPET,   # 👈 inline; sera zippé côté gateway
        "pyver": pyver,
        "cpu": cpu,
        "memory_mb": mem,
    }
    if gpu:
        payload["gpu"] = gpu

    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "X-API-Key": API_KEY,
    }

    buffer = ""
    log_count = 0
    start = time.time()
    last_result: Optional[Dict[str, Any]] = None

    try:
        async with client.stream(
            "POST",
            GATEWAY_URL,
            params={"stream": "1"},  # 👈 active le mode stream côté gateway
            headers=headers,
            json=payload,
        ) as resp:
            print(f"HTTP {resp.status_code}")
            print("Response headers:", dict(resp.headers))

            if resp.status_code != 200:
                body = await resp.aread()
                print("Body (error):", body.decode("utf-8", errors="ignore"))
                return {
                    "label": label,
                    "ok": False,
                    "http_status": resp.status_code,
                    "error": "HTTP error (non-200)",
                    "log_count": 0,
                    "duration": 0.0,
                    "result": None,
                }

            content_type = resp.headers.get("content-type", "")
            print(f"Detected content-type: {content_type}")

            if not content_type.startswith("text/event-stream"):
                body = await resp.aread()
                print("\n--- Réponse NON-stream (JSON ?) ---")
                print(body.decode("utf-8", errors="ignore"))
                return {
                    "label": label,
                    "ok": False,
                    "http_status": resp.status_code,
                    "error": "Non-SSE response",
                    "log_count": 0,
                    "duration": time.time() - start,
                    "result": None,
                }

            print("\n--- Début du stream SSE ---\n")

            async for chunk in resp.aiter_text():
                if not chunk:
                    continue

                buffer += chunk

                # Les events SSE sont séparés par \n\n
                while "\n\n" in buffer:
                    raw_event, buffer = buffer.split("\n\n", 1)
                    if not raw_event.strip():
                        continue

                    data_lines = [
                        line[len("data: ") :]
                        for line in raw_event.splitlines()
                        if line.startswith("data:")
                    ]

                    for data in data_lines:
                        try:
                            evt = json.loads(data)
                        except json.JSONDecodeError:
                            print(f"[raw data] {data}")
                            continue

                        print(f"[event] {evt}")

                        etype = evt.get("type")
                        if etype == "log":
                            log_count += 1

                        if etype == "result":
                            last_result = evt.get("result") or evt
                        elif etype == "done":
                            # certains shims envoient un event "done" séparé
                            pass

                        # Heuristique de fin (comme ton v3_stream.py)
                        if (
                            etype in {"result", "done"}
                            or evt.get("status") == "done"
                            or evt.get("done") is True
                        ):
                            elapsed = time.time() - start
                            print("\n--- Fin reçue depuis le worker ---")
                            print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")
                            return {
                                "label": label,
                                "ok": True,
                                "http_status": resp.status_code,
                                "error": None,
                                "log_count": log_count,
                                "duration": elapsed,
                                "result": last_result,
                            }

    except Exception as e:
        elapsed = time.time() - start
        print(f"\n❌ Exception pendant le streaming du scénario '{label}': {e!r}")
        return {
            "label": label,
            "ok": False,
            "http_status": None,
            "error": f"stream error: {e!r}",
            "log_count": log_count,
            "duration": elapsed,
            "result": last_result,
        }

    # Si on sort de la boucle sans avoir vu de "done"
    elapsed = time.time() - start
    print("\n--- Fin du stream (connexion fermée sans 'done') ---")
    print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")
    return {
        "label": label,
        "ok": False,
        "http_status": 200,
        "error": "stream closed without done/result",
        "log_count": log_count,
        "duration": elapsed,
        "result": last_result,
    }


# =====================================================================
#  Récap global
# =====================================================================

def print_global_recap(results: List[Dict[str, Any]]) -> None:
    print("\n==============================")
    print("📊 RÉCAPITULATIF DES SCÉNARIOS")
    print("==============================\n")

    all_ok = True
    for r in results:
        label = r["label"]
        ok = r["ok"]
        status = r["http_status"]
        dur = r["duration"]
        err = r["error"]

        status_str = "✅ OK" if ok else "❌ KO"
        print(f"--- {label} ---")
        print(f"  Statut      : {status_str}")
        print(f"  HTTP status : {status}")
        print(f"  Durée       : {dur:.2f}s")
        print(f"  Logs        : {r['log_count']}")
        if err:
            print(f"  error       : {err}")
        print()

        if not ok:
            all_ok = False

    print("============== CONCLUSION ==============")
    if all_ok:
        print("🎉 Tous les scénarios ont tourné correctement (SSE OK + done/result reçu).")
    else:
        print("⚠️ Au moins un scénario a échoué — voir les détails ci-dessus.")
    print("========================================\n")


# =====================================================================
#  main
# =====================================================================

async def main_async() -> None:
    print(f"Utilisation de GATEWAY_URL={GATEWAY_URL}")
    print(f"Utilisation de FUNCTORY_API_KEY prefix={API_KEY.split('.', 1)[0] if API_KEY else 'None'}\n")

    results: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=None) as client:
        for scenario in TEST_SCENARIOS:
            res = await run_scenario_sse(client, scenario)
            results.append(res)
            print("\n" + "=" * 80 + "\n")

    print_global_recap(results)


if __name__ == "__main__":
    asyncio.run(main_async())
