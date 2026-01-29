# scripts/modal_sdk_stream.py

from __future__ import annotations

import inspect
import json
import time
from typing import Any, Dict, Optional

import modal


def _sse_log(message: str) -> str:
    return "data: " + json.dumps(
        {"type": "log", "message": str(message)},
        ensure_ascii=False,
    ) + "\n\n"


def _sse_event(payload: Dict[str, Any], event: Optional[str] = None) -> str:
    prefix = f"event: {event}\n" if event else ""
    return prefix + "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


async def _maybe_await(obj):
    if inspect.isawaitable(obj):
        return await obj
    return obj


async def modal_stream_events(
    fn_name: str,
    inputs: Dict[str, Any],
    timeout_s: Optional[float] = None,
    requester_api_key: Optional[str] = None,
):
    """
    Async generator qui parle directement au SDK Modal et renvoie des lignes SSE (`str`).
    Adapté pour Modal v1.2+ (from_name explicite).
    """

    start = time.time()

    def timed_out() -> bool:
        return bool(timeout_s is not None and (time.time() - start) > timeout_s)

    try:
        # 1) Client / lookup / spawn
        # --- FIX: correct parsing of "app:function" ---
        target = (fn_name or "").strip()

        if ":" in target:
            app_name, func_handle = target.split(":", 1)
        else:
            # fallback ONLY if no function provided
            app_name = target
            func_handle = "main"

        app_name = app_name.strip()
        func_handle = func_handle.strip()

        # debug
        print(f"[modal-stream][lookup] app='{app_name}' fn='{func_handle}'")

        # lookup correct
        fn = modal.Function.from_name(app_name, func_handle)

        # ✅ Utilise remote_gen() si c’est une fonction génératrice, sinon spawn()
        call = fn.remote_gen(**(inputs or {}))

        # 2) Try `call.stream()` en priorité (nouveau SDK)
        stream_attr = getattr(call, "stream", None)
        if callable(stream_attr):
            stream_obj = stream_attr()
            stream_obj = await _maybe_await(stream_obj)

            if inspect.isasyncgen(stream_obj):
                async for chunk in stream_obj:
                    if timed_out():
                        await _cancel_call(call)
                        yield _sse_event({"message": "timeout"}, event="error")
                        return
                    if isinstance(chunk, (str, bytes)):
                        msg = chunk.decode() if isinstance(chunk, bytes) else chunk
                        yield _sse_log(msg)
                    else:
                        yield _sse_event({"type": "event", "payload": chunk})
            else:
                for chunk in stream_obj:
                    if timed_out():
                        await _cancel_call(call)
                        yield _sse_event({"message": "timeout"}, event="error")
                        return
                    if isinstance(chunk, (str, bytes)):
                        msg = chunk.decode() if isinstance(chunk, bytes) else chunk
                        yield _sse_log(msg)
                    else:
                        yield _sse_event({"type": "event", "payload": chunk})

        else:
            # 3) Fallback sur log_lines / iter_logs
            log_iter_attr = getattr(call, "log_lines", None) or getattr(call, "iter_logs", None)
            if callable(log_iter_attr):
                logs_obj = log_iter_attr()
                logs_obj = await _maybe_await(logs_obj)

                if inspect.isasyncgen(logs_obj):
                    async for line in logs_obj:
                        if timed_out():
                            await _cancel_call(call)
                            yield _sse_event({"message": "timeout"}, event="error")
                            return
                        yield _sse_log(line)
                else:
                    for line in logs_obj:
                        if timed_out():
                            await _cancel_call(call)
                            yield _sse_event({"message": "timeout"}, event="error")
                            return
                        yield _sse_log(line)

        # 4) Résultat final
        get_result = getattr(call, "get", None)
        if callable(get_result):
            result = get_result()
            result = await _maybe_await(result)
            yield _sse_event({"result": result}, event="done")

    except Exception as e:
        yield _sse_event({"message": str(e)}, event="error")

async def _cancel_call(call):
    cancel = getattr(call, "cancel", None)
    if callable(cancel):
        await _maybe_await(cancel())