# apis/modal_stream_handler.py
import json
import asyncio
import os
from typing import Any, Dict, Optional, Callable, AsyncGenerator

from fastapi import Request, HTTPException
from fastapi.responses import StreamingResponse
from apis import modal_bridge
# Import optionnel du SDK streaming direct
try:
    from scripts.modal_sdk_stream import modal_stream_events
except Exception:
    modal_stream_events = None

# --- 1. Handler pour la route dédiée /modal/run-stream ---
async def handle_modal_run_stream(
    request: Request,
    public_url: str,
    private_url: str
) -> StreamingResponse:
    async def event_generator():
        try:
            async for line in modal_bridge.stream_modal_job_logs(public_url, private_url):
                if await request.is_disconnected():
                    break
                yield f"data: {line}\n\n".encode("utf-8")
                await asyncio.sleep(0)
        except Exception as exc:
            err = json.dumps({"error": str(exc)})
            yield f"event: error\ndata: {err}\n\n".encode("utf-8")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )

# --- 2. Handler complexe pour l'injection dans /gateway/submit ---
async def execute_modal_submission_stream(
    *,
    run_id: str,
    modal_body: Dict[str, Any],
    upstream_api_key: str,
    server_base: str,
    xsk_headers: Dict[str, str],
    is_id_call: bool,
    # Callbacks pour éviter les dépendances circulaires avec gateway_api
    ingest_callback: Callable, 
    rewrite_callback: Callable,
    mark_finished_callback: Callable,
    mark_started_callback: Callable,
    # Options de configuration
    sdk_stream_enabled: bool = True,
    modal_endpoint_url: Optional[str] = None,
) -> StreamingResponse:
    
    # A. Configuration du contexte Modal (Tokens, Function Name)
    mid = modal_body.get("modal_token_id")
    msec = modal_body.get("modal_token_secret")
    
    # Injection dans l'env pour le SDK local
    if mid and msec:
        os.environ["MODAL_TOKEN_ID"] = str(mid)
        os.environ["MODAL_TOKEN_SECRET"] = str(msec)

    fn_name = (
        os.getenv("MODAL_SDK_FN_NAME")
        or os.getenv("MODAL_FUNCTION_NAME")
        or modal_body.get("fn_name")
        or ""
    ).strip()
    
    # B. Décision : Utiliser le SDK (vrai streaming) ou le Bridge ?
    use_sdk_stream = bool(
        sdk_stream_enabled
        and modal_stream_events is not None
        and mid and msec and fn_name
    )
    
    inputs = {
        "body": modal_body,
        "api_key": upstream_api_key,
        "server_base": server_base,
        "xsk_headers": xsk_headers,
    }

    # C. Le Générateur SSE (Le cœur de la logique extraite)
    async def _gen() -> AsyncGenerator[bytes, None]:
        ok = True
        error_msg = None
        
        # Signal de départ
        yield f'event: message\ndata: {{"stage":"starting","run_id":"{run_id}"}}\n\n'.encode("utf-8")
        
        try:
            # Marquer le run comme démarré
            await mark_started_callback()

            # 1. Sélection de la source d'événements
            source_iterator = None
            if use_sdk_stream:
                # Via SDK
                source_iterator = modal_stream_events(fn_name=fn_name, inputs=inputs, timeout_s=None)
            elif modal_bridge.run_modal_bundle: # Bridge local
                # Fallback sur le bridge historique (pseudo-stream via itérateur)
                # Note: ici on simplifie l'appel pour l'exemple, le bridge renvoie souvent un dict direct ou un iterateur
                pass 

            # Si aucun iterateur (cas du bridge historique synchrone simulé ou appel direct)
            # On garde la logique originale simplifiée : si pas de SDK, on suppose le bridge
            if not source_iterator:
                # Fallback Bridge (Code simplifié pour la lisibilité de l'extraction)
                # Dans ton code original, c'est _modal_stream_local
                from apis.modal_bridge import stream_modal_bundle as _bridge_stream
                if _bridge_stream:
                    source_iterator = _bridge_stream(
                        body=modal_body, api_key=upstream_api_key, server_base=server_base, xsk_headers=xsk_headers
                    )
            
            if not source_iterator:
                raise HTTPException(501, "No Modal streaming backend available (SDK or Bridge missing).")

            # 2. Boucle de traitement
            async for line in source_iterator:
                if not line: continue
                
                # Détection event final "done" pour ingestion
                if line.startswith("event: done"):
                    try:
                        _, data_part = line.split("data:", 1)
                        obj = json.loads(data_part.strip())
                        
                        # Ingestion des fichiers (via callback)
                        if ingest_callback:
                            reg = await ingest_callback(result=obj, default_visibility=("tmp" if is_id_call else "public"))
                            if reg: obj.setdefault("meta", {})["registered_file_ids"] = reg
                        
                        # Réécriture URLs (via callback)
                        if rewrite_callback:
                            obj = await rewrite_callback(payload=obj)
                            
                        ok = bool(obj.get("ok", True))
                        yield ("event: done\ndata: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8")
                    except Exception:
                        yield f"data: {line}\n\n".encode("utf-8")
                else:
                    # Ligne standard (log)
                    clean_line = line.strip()
                    if not (clean_line.startswith("event:") or clean_line.startswith("data:")):
                         yield f"event: message\ndata: {line}\n\n".encode("utf-8")
                    else:
                         yield f"{line}\n\n".encode("utf-8")
                
                await asyncio.sleep(0)

        except Exception as e:
            ok = False
            error_msg = str(e)
            err_json = json.dumps({"ok": False, "error": error_msg})
            yield f"event: error\ndata: {err_json}\n\n".encode("utf-8")
        finally:
            await mark_finished_callback(ok=ok, error=error_msg)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-cache", "Connection": "keep-alive"}
    )