# v3_stream.py
from __future__ import annotations

import asyncio
import json
import time

import httpx

API_KEY = "8a59e29b.WJ2kCXswESjUQ2vIf4bI2xlM3wtLBjEJ1FVZdr3k_pk"
GATEWAY_URL = "http://localhost:8000/gateway/submit"

CODE_SNIPPET = r"""
import time
import sys

def main():
    start = time.time()
    i = 0
    while time.time() - start < 5.0:
        print(f"tick {i}", flush=True)
        i += 1
        time.sleep(0.1)
    return {"ticks": i, "status": "done"}

if __name__ == "__main__":
    main()
"""

# ⚠️ On enlève "stream" du body : le serveur a l’air de le prendre en query (?stream=1)
PAYLOAD = {
    "provider": "modal",
    "executor": "modal",   # 👈 force _resolve_executor à choisir l'executor 'modal'
    "code": CODE_SNIPPET,
}


async def read_sse_stream():
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "X-API-Key": API_KEY,
    }

    buffer = ""
    log_count = 0
    start = time.time()

    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream(
            "POST",
            GATEWAY_URL,
            params={"stream": "1"},  # 👈 param query qui active le mode stream côté FastAPI
            headers=headers,
            json=PAYLOAD,
        ) as resp:
            print(f"HTTP {resp.status_code}")
            print("Response headers:", dict(resp.headers))

            if resp.status_code != 200:
                body = await resp.aread()
                print("Body (error):", body.decode("utf-8", errors="ignore"))
                return

            content_type = resp.headers.get("content-type", "")
            print(f"Detected content-type: {content_type}")

            # Si jamais ça renvoie encore du JSON, on le dump et on sort.
            if not content_type.startswith("text/event-stream"):
                body = await resp.aread()
                print("\n--- Réponse NON-stream (JSON) ---")
                print(body.decode("utf-8", errors="ignore"))
                return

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
                            payload = json.loads(data)
                        except json.JSONDecodeError:
                            print(f"[raw data] {data}")
                            continue

                        print("[event]", payload)

                        if payload.get("type") == "log":
                            log_count += 1

                        if (
                            payload.get("type") in {"result", "done"}
                            or payload.get("status") == "done"
                            or payload.get("done") is True
                        ):
                            print("\n--- Fin reçue depuis le worker ---")
                            elapsed = time.time() - start
                            print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")
                            return

    elapsed = time.time() - start
    print("\n--- Fin du stream (connexion fermée) ---")
    print(f"Logs reçus: {log_count}, durée ~{elapsed:.2f}s")


if __name__ == "__main__":
    asyncio.run(read_sse_stream())
