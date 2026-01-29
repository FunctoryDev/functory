# scripts/modal_sdk_stream.py

from __future__ import annotations

import inspect
import json
import os
import time
from typing import Any, Dict, Optional, AsyncIterator

import modal


# =====================================================
# Parsing & résolution de la fonction Modal
# =====================================================

def _parse_fn_name(raw: str) -> tuple[str, str]:
    """
    Décode fn_name pour Modal.

    Formats supportés :
      - "app_name:function_name"
      - "app_name/function_name"
      - "app_name.function_name"
      - "app_name,function_name"

    Si aucun séparateur n'est trouvé :
      - on prend l'app dans MODAL_APP_NAME ou MODAL_STUB_NAME
      - et `raw` est pris comme nom de fonction.

    Exemples :
      - "functory-bundle-executor:entrypoint"
      - "functory-bundle-executor-cpu-tiny:entrypoint"
      - "functory-bundle-executor-gpu-b200:entrypoint"
    """
    raw = (raw or "").strip()
    if not raw:
        raise RuntimeError(
            "modal_stream_events: fn_name vide (aucune fonction Modal configurée). "
            "Configure MODAL_SDK_FN_NAME / MODAL_FUNCTION_NAME."
        )

    # DEBUG pour vérifier ce que reçoit réellement le SDK
    print(f"[modal-stream][parse] raw fn_name='{raw}'")

    # Séparateurs supportés ("app:function" recommandé)
    for sep in (":", "/", ",", "."):
        if sep in raw:
            app, fn = raw.split(sep, 1)
            app = app.strip()
            fn = fn.strip()
            print(
                f"[modal-stream][parse] detected app='{app}' fn='{fn}' via sep='{sep}'"
            )
            return app, fn

    # Pas de séparateur → on récupère l'app depuis l'ENV
    app_env = (os.getenv("MODAL_APP_NAME") or os.getenv("MODAL_STUB_NAME") or "").strip()
    if not app_env:
        raise RuntimeError(
            "modal_stream_events: impossible de déterminer l'app Modal. "
            "Configure MODAL_APP_NAME (ou MODAL_STUB_NAME), ou bien passe fn_name "
            "au format 'app_name:function_name'."
        )

    print(f"[modal-stream][parse] using env app='{app_env}' fn='{raw}'")
    return app_env, raw


def _resolve_modal_function(fn_name: str) -> "modal.Function":
    """
    Récupère une Function Modal en étant compatible avec plusieurs versions du SDK.

    On privilégie Function.from_name(app, fn), et on fallback sur Function.lookup(app, fn)
    si disponible.
    """
    app_name, fn = _parse_fn_name(fn_name)

    # Nouveau chemin recommandé par la doc
    if hasattr(modal.Function, "from_name"):
        print(f"[modal-stream][lookup] using from_name app='{app_name}' fn='{fn}'")
        return modal.Function.from_name(app_name, fn)

    # Ancien SDK → lookup
    if hasattr(modal.Function, "lookup"):
        print(f"[modal-stream][lookup] using lookup app='{app_name}' fn='{fn}'")
        return modal.Function.lookup(app_name, fn)

    raise RuntimeError(
        "modal_stream_events: ni Function.from_name ni Function.lookup "
        "ne sont disponibles dans ce SDK Modal."
    )


# =====================================================
# Helpers SSE
# =====================================================

def _sse_log(message: str) -> str:
    """Formate une ligne SSE pour un log simple."""
    return (
        "data: "
        + json.dumps({"type": "log", "message": str(message)}, ensure_ascii=False)
        + "\n\n"
    )


def _sse_event(payload: Dict[str, Any], event: Optional[str] = None) -> str:
    """Formate une ligne SSE générique (avec ou sans `event:`)."""
    prefix = f"event: {event}\n" if event else ""
    return prefix + "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


async def _maybe_await(obj):
    """Compat: accepte une valeur sync ou awaitable."""
    if inspect.isawaitable(obj):
        return await obj
    return obj


# =====================================================
# Générateur principal: stream Modal → SSE
# =====================================================

async def modal_stream_events(
    fn_name: str,
    inputs: Dict[str, Any],
    timeout_s: Optional[float] = None,
    requester_api_key: Optional[str] = None,  # gardé pour compat' / future use
) -> AsyncIterator[str]:
    """
    Async generator qui parle directement au SDK Modal et renvoie des lignes SSE (`str`).

    Il gère à la fois :
    - les anciennes versions du SDK (stream/log_lines synchrones)
    - les nouvelles versions qui renvoient des async generators.

    Attendu :
      - fn_name: "app:function"
        ex: "functory-bundle-executor-cpu-0_125-256mb:entrypoint"
      - inputs: dict des kwargs passés à la fonction Modal
    """

    start = time.time()

    def timed_out() -> bool:
        return bool(timeout_s is not None and (time.time() - start) > timeout_s)

    try:
        # 1) Lookup / spawn via SDK Modal
        # Le SDK lit MODAL_TOKEN_ID / MODAL_TOKEN_SECRET dans l'env du process.
        print(f"[modal-stream][resolve] resolving fn_name='{fn_name}'")
        fn = _resolve_modal_function(fn_name)

        print(f"[modal-stream][spawn] spawning call with inputs keys={list((inputs or {}).keys())}")
        call = fn.spawn(**(inputs or {}))

        # 2) Try `call.stream()` en priorité (nouveau SDK)
        stream_attr = getattr(call, "stream", None)
        if callable(stream_attr):
            print("[modal-stream][stream] using call.stream()")
            stream_obj = stream_attr()

            # Peut être un awaitable ou direct
            stream_obj = await _maybe_await(stream_obj)

            # Cas async generator
            if inspect.isasyncgen(stream_obj):
                async for chunk in stream_obj:
                    if timed_out():
                        print("[modal-stream][timeout] during async stream()")
                        cancel = getattr(call, "cancel", None)
                        if callable(cancel):
                            await _maybe_await(cancel())
                        yield _sse_event({"message": "timeout"}, event="error")
                        return

                    if isinstance(chunk, (str, bytes)):
                        msg = chunk.decode() if isinstance(chunk, bytes) else chunk
                        yield _sse_log(msg)
                    else:
                        # on passe le payload brut
                        yield _sse_event({"type": "event", "payload": chunk})

            else:
                # Ancien comportement: stream() renvoie un itérable sync
                for chunk in stream_obj:
                    if timed_out():
                        print("[modal-stream][timeout] during sync stream()")
                        cancel = getattr(call, "cancel", None)
                        if callable(cancel):
                            await _maybe_await(cancel())
                        yield _sse_event({"message": "timeout"}, event="error")
                        return

                    if isinstance(chunk, (str, bytes)):
                        msg = chunk.decode() if isinstance(chunk, bytes) else chunk
                        yield _sse_log(msg)
                    else:
                        yield _sse_event({"type": "event", "payload": chunk})

        else:
            # 3) Fallback sur log_lines / iter_logs (sync ou async)
            log_iter_attr = getattr(call, "log_lines", None) or getattr(
                call, "iter_logs", None
            )
            if callable(log_iter_attr):
                print("[modal-stream][logs] using log_lines/iter_logs fallback")
                logs_obj = log_iter_attr()
                logs_obj = await _maybe_await(logs_obj)

                if inspect.isasyncgen(logs_obj):
                    async for line in logs_obj:
                        if timed_out():
                            print("[modal-stream][timeout] during async logs()")
                            cancel = getattr(call, "cancel", None)
                            if callable(cancel):
                                await _maybe_await(cancel())
                            yield _sse_event({"message": "timeout"}, event="error")
                            return
                        yield _sse_log(line)
                else:
                    for line in logs_obj:
                        if timed_out():
                            print("[modal-stream][timeout] during sync logs()")
                            cancel = getattr(call, "cancel", None)
                            if callable(cancel):
                                await _maybe_await(cancel())
                            yield _sse_event({"message": "timeout"}, event="error")
                            return
                        yield _sse_log(line)

        # 4) Résultat final (sync ou async)
        get_result = getattr(call, "get", None)
        if callable(get_result):
            print("[modal-stream][result] fetching final result via call.get()")
            result = get_result()
            result = await _maybe_await(result)

            # On renvoie le dict tel quel → ta gateway peut lire result["ok"], etc.
            # Event "done" pour que le frontend sache que c'est terminé.
            yield _sse_event(result, event="done")
        else:
            print("[modal-stream][result] no call.get() available, emitting done=empty")
            yield _sse_event({"ok": True, "result": None}, event="done")

    except Exception as e:
        # On encapsule proprement dans un event SSE `error`
        print(f"[modal-stream][error] {type(e).__name__}: {e}")
        yield _sse_event({"message": str(e)}, event="error")
