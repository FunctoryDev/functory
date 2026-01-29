# apis/gateway/helpers/http.py
"""
HTTP forwarding and request helpers for gateway API.
"""
from __future__ import annotations

import asyncio
import json as _json
import re
import time
from typing import Any, Dict, Optional, Callable, Awaitable

import httpx
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from apis.filter_rules import filter_text_async, filter_json_async
from core import SessionLocal, Run

from ..config import (
    SERVER_BASE,
    HTTP_TIMEOUT,
    HTTP_RETRIES,
    MODAL_AUTH_HEADER,
    MODAL_AUTH_VALUE,
    MODAL_HEADERS_JSON,
    STREAM_FILTER_ENABLED,
    STREAM_PARSE_SSE_ENABLED,
    STREAM_CHUNK_SIZE,
    STREAM_DROP_ON_BACKPRESSURE,
    STREAM_YIELD_EVERY_BYTES,
    STREAM_ASYNC_LOGS_ENABLED,
)

# Balance check interval in seconds
BALANCE_CHECK_INTERVAL = 5.0


def _extract_job_id_from_sse(block: str) -> Optional[str]:
    """Extract job_id from SSE data block if present."""
    # Look for meta.job_id in the SSE event data
    # Format: data: {"meta": {"job_id": "abc123..."}, ...}
    try:
        if "data:" not in block:
            return None
        # Extract the JSON part after "data:"
        match = re.search(r'data:\s*(\{.+\})', block)
        if not match:
            return None
        data = _json.loads(match.group(1))
        # Job ID can be in meta.job_id or directly in job_id
        job_id = None
        if isinstance(data.get("meta"), dict):
            job_id = data["meta"].get("job_id")
        if not job_id:
            job_id = data.get("job_id")
        return job_id
    except Exception:
        return None


async def _update_run_job_id(run_id: str, job_id: str) -> bool:
    """Store the cluster job ID for a run."""
    try:
        async with SessionLocal() as session:
            run = await session.get(Run, run_id)
            if run and not run.cluster_job_id:
                run.cluster_job_id = job_id
                await session.commit()
                return True
    except Exception as e:
        print(f"[http] Failed to update run {run_id} with job_id {job_id}: {e}")
    return False


async def _balance_monitor_task(
    run_id: str,
    user_id: str,
    price_fixed: int,
    price_per_sec: int,
    start_time: float,
    stop_event: asyncio.Event,
    cancel_callback: Optional[Callable[[], Awaitable[bool]]] = None,
) -> None:
    """
    Background task that monitors user balance during run execution.
    Cancels the run if balance becomes negative.
    """
    from ..services.cancel import get_user_balance, cancel_run

    if not user_id or (price_fixed == 0 and price_per_sec == 0):
        return

    print(f"[balance_monitor] Started for run {run_id}, user {user_id}, "
          f"fixed={price_fixed}, per_sec={price_per_sec}")

    try:
        while not stop_event.is_set():
            await asyncio.sleep(BALANCE_CHECK_INTERVAL)

            if stop_event.is_set():
                break

            elapsed = int(time.time() - start_time)
            variable_cost = price_per_sec * elapsed
            total_cost = price_fixed + variable_cost

            try:
                async with SessionLocal() as session:
                    balance = await get_user_balance(session, user_id)
                    projected = balance - total_cost

                    if projected < 0:
                        print(f"[balance_monitor] Run {run_id} - insufficient balance: "
                              f"balance={balance}, cost={total_cost}, elapsed={elapsed}s")

                        # Cancel the run
                        success, error = await cancel_run(
                            session,
                            run_id,
                            reason="insufficient_balance",
                            user_id=user_id,
                            force=True,
                        )

                        if success:
                            print(f"[balance_monitor] Run {run_id} cancelled successfully")
                            # Signal to stop streaming
                            stop_event.set()
                            if cancel_callback:
                                try:
                                    await cancel_callback()
                                except Exception:
                                    pass
                        else:
                            print(f"[balance_monitor] Failed to cancel run {run_id}: {error}")

                        return
            except Exception as e:
                print(f"[balance_monitor] Error checking balance for run {run_id}: {e}")

    except asyncio.CancelledError:
        pass
    except Exception as e:
        print(f"[balance_monitor] Unexpected error for run {run_id}: {e}")

    print(f"[balance_monitor] Stopped for run {run_id}")


def modal_headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Build Modal-specific headers."""
    h: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if MODAL_AUTH_VALUE:
        h[MODAL_AUTH_HEADER] = MODAL_AUTH_VALUE
    if MODAL_HEADERS_JSON:
        try:
            h.update(_json.loads(MODAL_HEADERS_JSON))
        except Exception:
            pass
    if extra:
        h.update(extra)
    return h


async def http_request(
    method: str,
    url: str,
    *,
    headers: Dict[str, str],
    json_body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> httpx.Response:
    """Make an HTTP request with retries."""
    last_exc: Optional[Exception] = None
    for attempt in range(HTTP_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
                r = await c.request(method, url, headers=headers, json=json_body, params=params)
                return r
        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            last_exc = e
            if attempt >= HTTP_RETRIES:
                break
    raise HTTPException(status_code=502, detail=f"Upstream error: {str(last_exc) if last_exc else 'Unknown'}")


async def forward_json(
    method: str,
    path: str,
    *,
    api_key: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    parent_run: Optional[str] = None,
    affinity: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Forward a JSON request to the upstream server."""
    headers = {
        "X-API-Key": api_key,
        "X-Parent-Run-Id": parent_run or "",
        "X-Affinity-Group": affinity or "",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    url = f"{SERVER_BASE}{path}"
    r = await http_request(method, url, headers=headers, json_body=body or {}, params=params)
    ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= r.status_code < 300:
        if ct == "application/json":
            return await filter_json_async(r.json())
        return {"ok": True, "value": await filter_text_async(r.text)}
    try:
        detail = r.json()
    except Exception:
        detail = r.text
    if isinstance(detail, dict):
        detail = await filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await filter_text_async(detail)
    raise HTTPException(status_code=r.status_code, detail=detail)


async def forward_stream(
    method: str,
    path: str,
    *,
    api_key: str,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    parent_run: Optional[str] = None,
    affinity: Optional[str] = None,
    run_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    key_auth: Optional[Any] = None,
    request: Optional[Any] = None,
    mark_started_fn: Optional[Any] = None,
    mark_finished_fn: Optional[Any] = None,
    rewrite_sse_block_fn: Optional[Any] = None,
    run_log_recorder_class: Optional[Any] = None,
    price_fixed_tokens: int = 0,
    price_per_second_tokens: int = 0,
    enable_balance_monitor: bool = True,
) -> StreamingResponse:
    """Forward a streaming request to the upstream server."""
    headers = {
        "X-API-Key": api_key,
        "X-Parent-Run-Id": parent_run or "",
        "X-Affinity-Group": affinity or "",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }
    if extra_headers:
        headers.update(extra_headers)
    url = f"{SERVER_BASE}{path}"
    timeout = httpx.Timeout(connect=30.0, write=30.0, pool=30.0, read=None)
    do_filter = STREAM_FILTER_ENABLED
    parse_sse = STREAM_PARSE_SSE_ENABLED

    async def _gen():
        first_byte = True
        saw_failed_event = False
        sse_buf = ""
        recorder = None
        job_id_captured = False
        cluster_job_id = None
        balance_monitor = None
        stop_event = asyncio.Event()
        start_time = time.time()
        client_disconnected = False

        async def check_client_connected():
            """Check if client is still connected."""
            if request and hasattr(request, "is_disconnected"):
                try:
                    return not await request.is_disconnected()
                except Exception:
                    pass
            return True

        async def handle_cancellation(reason: str = "user"):
            """Handle run cancellation due to client disconnect or other reason."""
            nonlocal client_disconnected
            client_disconnected = True

            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception:
                    pass

            if run_id and cluster_job_id:
                try:
                    from ..services.cancel import cancel_run as do_cancel
                    async with SessionLocal() as s:
                        success, error = await do_cancel(
                            s,
                            run_id,
                            reason=reason,
                            user_id=user_id,
                            force=True,
                        )
                        if success:
                            print(f"[stream] Run {run_id} cancelled ({reason})")
                        else:
                            print(f"[stream] Failed to cancel run {run_id}: {error}")
                except Exception as e:
                    print(f"[stream] Error cancelling run {run_id}: {e}")
            elif run_id and tenant_id and mark_finished_fn:
                try:
                    async with SessionLocal() as s:
                        await mark_finished_fn(s, run_id, tenant_id, ok=False, error=f"Cancelled: {reason}")
                except Exception:
                    pass

        if run_log_recorder_class and run_id:
            recorder = run_log_recorder_class(run_id, tenant_id=tenant_id, user_id=user_id)

        # Start balance monitor if pricing is set
        should_monitor = (
            enable_balance_monitor and
            run_id and
            user_id and
            (price_fixed_tokens > 0 or price_per_second_tokens > 0)
        )
        if should_monitor:
            balance_monitor = asyncio.create_task(
                _balance_monitor_task(
                    run_id=run_id,
                    user_id=user_id,
                    price_fixed=price_fixed_tokens,
                    price_per_sec=price_per_second_tokens,
                    start_time=start_time,
                    stop_event=stop_event,
                )
            )

        try:
            # Send initial event with run_id so frontend can track it
            if run_id:
                init_event = f'data: {{"type":"init","run_id":"{run_id}"}}\n\n'
                yield init_event.encode("utf-8")

            async with httpx.AsyncClient(timeout=timeout, http2=False) as client:
                async with client.stream(method, url, headers=headers, json=(body or {}), params=params) as r:
                    async for chunk in r.aiter_raw():
                        # Check if cancelled by balance monitor
                        if stop_event.is_set():
                            # Send cancellation event to client
                            cancel_msg = 'data: {"stage":"cancelled","msg":"Run cancelled due to insufficient balance"}\n\n'
                            yield cancel_msg.encode("utf-8")
                            break

                        if first_byte and run_id and tenant_id and mark_started_fn:
                            first_byte = False
                            try:
                                async with SessionLocal() as s:
                                    await mark_started_fn(s, run_id, tenant_id)
                            except Exception as e:
                                print(f"[run] _mark_started error for run {run_id}: {e}")

                        if not chunk:
                            continue

                        if parse_sse:
                            try:
                                sse_buf += chunk.decode("utf-8", "ignore").replace("\r\n", "\n")
                                while "\n\n" in sse_buf:
                                    block, sse_buf = sse_buf.split("\n\n", 1)
                                    if "data:" in block:
                                        if '"stage":"error"' in block and '"msg":"[run] failed"' in block:
                                            saw_failed_event = True

                                        # Try to extract job_id from the first event
                                        if not job_id_captured and run_id:
                                            extracted_job_id = _extract_job_id_from_sse(block)
                                            if extracted_job_id:
                                                cluster_job_id = extracted_job_id
                                                job_id_captured = True
                                                # Store job_id in run record
                                                asyncio.create_task(
                                                    _update_run_job_id(run_id, cluster_job_id)
                                                )
                                                print(f"[stream] Captured job_id {cluster_job_id} for run {run_id}")

                                        rewritten = None
                                        if rewrite_sse_block_fn:
                                            rewritten = await rewrite_sse_block_fn(block)
                                        emit_txt = (rewritten if rewritten is not None else block) + "\n\n"
                                    else:
                                        emit_txt = block + "\n\n"
                                    if do_filter:
                                        try:
                                            emit_txt = await filter_text_async(emit_txt)
                                        except Exception:
                                            pass
                                    out_chunk = emit_txt.encode("utf-8")
                                    if recorder:
                                        try:
                                            recorder.write(out_chunk)
                                            recorder.maybe_checkpoint()
                                        except Exception as e:
                                            print(f"[logs] recorder write/checkpoint error for run {run_id}: {e}")
                                    yield out_chunk
                                continue
                            except Exception:
                                pass

                        out_chunk = chunk
                        if do_filter:
                            try:
                                txt = chunk.decode("utf-8", "ignore")
                                if txt:
                                    out_chunk = (await filter_text_async(txt)).encode("utf-8")
                            except Exception:
                                out_chunk = chunk
                        if recorder:
                            try:
                                recorder.write(out_chunk)
                                recorder.maybe_checkpoint()
                            except Exception as e:
                                print(f"[logs] recorder write/checkpoint error for run {run_id}: {e}")
                        yield out_chunk

            if parse_sse and sse_buf:
                try:
                    tail = sse_buf
                    rewritten = None
                    if rewrite_sse_block_fn:
                        rewritten = await rewrite_sse_block_fn(tail)
                    emit_txt = (rewritten if rewritten is not None else tail)
                    if do_filter:
                        try:
                            emit_txt = await filter_text_async(emit_txt)
                        except Exception:
                            pass
                    out_chunk = emit_txt.encode("utf-8")
                    if recorder:
                        try:
                            recorder.write(out_chunk)
                            recorder.maybe_checkpoint()
                        except Exception as e:
                            print(f"[logs] recorder write/checkpoint error (tail) for run {run_id}: {e}")
                    yield out_chunk
                except Exception:
                    pass

            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception as e:
                    print(f"[logs] finalize error for run {run_id}: {e}")

            # Only mark finished if not already cancelled by balance monitor or client disconnect
            if run_id and tenant_id and mark_finished_fn and not stop_event.is_set() and not client_disconnected:
                try:
                    async with SessionLocal() as s:
                        ok_final = not saw_failed_event
                        await mark_finished_fn(
                            s, run_id, tenant_id,
                            ok=ok_final,
                            error=(None if ok_final else "[run] failed"),
                        )
                except Exception as e:
                    print(f"[run] _mark_finished error for run {run_id}: {e}")

        except (asyncio.CancelledError, GeneratorExit):
            # Client disconnected - cancel the cluster job and bill for elapsed time
            print(f"[stream] Client disconnected for run {run_id}")
            await handle_cancellation("user")
            raise

        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception as e2:
                    print(f"[logs] finalize (on error) for run {run_id}: {e2}")

            if run_id and tenant_id and mark_finished_fn:
                try:
                    async with SessionLocal() as s:
                        await mark_finished_fn(s, run_id, tenant_id, ok=False, error=str(e))
                except Exception as e3:
                    print(f"[run] _mark_finished (on error) for run {run_id}: {e3}")

            raise HTTPException(status_code=502, detail=f"Upstream stream error: {e}")

        finally:
            # Stop balance monitor
            stop_event.set()
            if balance_monitor:
                balance_monitor.cancel()
                try:
                    await balance_monitor
                except asyncio.CancelledError:
                    pass

    headers_out = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Pragma": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return StreamingResponse(_gen(), media_type="text/event-stream", headers=headers_out)


async def forward_external_json(
    method: str,
    url: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Forward a JSON request to an external URL (e.g., Modal)."""
    hdrs = modal_headers()
    if extra_headers:
        hdrs.update(extra_headers)
    r = await http_request(method, url, headers=hdrs, json_body=body or {}, params=params)
    ct = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= r.status_code < 300:
        if ct == "application/json":
            return await filter_json_async(r.json())
        return {"ok": True, "value": await filter_text_async(r.text)}
    try:
        detail = r.json()
    except Exception:
        detail = r.text
    if isinstance(detail, dict):
        detail = await filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await filter_text_async(detail)
    raise HTTPException(status_code=r.status_code, detail=detail)


async def forward_external_stream(
    method: str,
    url: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    user_id: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    key_auth: Optional[Any] = None,
    request: Optional[Any] = None,
    mark_started_fn: Optional[Any] = None,
    mark_finished_fn: Optional[Any] = None,
    run_log_recorder_class: Optional[Any] = None,
) -> StreamingResponse:
    """Forward a streaming request to an external URL (e.g., Modal)."""
    timeout = httpx.Timeout(connect=30.0, write=30.0, pool=30.0, read=None)
    do_filter = STREAM_FILTER_ENABLED
    parse_sse = True
    headers = modal_headers({
        "Accept": "text/event-stream",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    })
    if extra_headers:
        headers.update(extra_headers)

    async def _gen():
        first = True
        sse_buf = ""
        saw_failed = False
        recorder = None
        if run_log_recorder_class and run_id:
            recorder = run_log_recorder_class(
                run_id, tenant_id=tenant_id, user_id=user_id,
                async_writer=STREAM_ASYNC_LOGS_ENABLED
            )
        bytes_since_yield = 0

        try:
            limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
            async with httpx.AsyncClient(timeout=timeout, http2=False, limits=limits) as client:
                async with client.stream(method, url, headers=headers, json=body or {}, params=params) as r:
                    if r.status_code >= 400:
                        try:
                            detail = await r.json()
                        except Exception:
                            detail = await r.text()
                        raise HTTPException(status_code=r.status_code, detail=detail)

                    async for chunk in r.aiter_bytes(chunk_size=STREAM_CHUNK_SIZE):
                        if first and run_id and tenant_id and mark_started_fn:
                            first = False
                            async with SessionLocal() as s:
                                await mark_started_fn(s, run_id, tenant_id)

                        if not chunk:
                            continue

                        if parse_sse:
                            try:
                                sse_buf += chunk.decode("utf-8", "ignore")
                                while "\n\n" in sse_buf:
                                    block, sse_buf = sse_buf.split("\n\n", 1)
                                    if "data:" not in block:
                                        continue
                                    if '"stage":"error"' in block and '"msg":"[run] failed"' in block:
                                        saw_failed = True
                            except Exception:
                                pass

                        out_chunk = chunk
                        if do_filter:
                            try:
                                txt = chunk.decode("utf-8", "ignore")
                                if txt:
                                    out_chunk = (await filter_text_async(txt)).encode("utf-8")
                            except Exception:
                                out_chunk = chunk

                        if recorder:
                            try:
                                recorder.enqueue(out_chunk)
                                recorder.maybe_checkpoint()
                            except Exception:
                                pass

                        yield out_chunk

                        bytes_since_yield += len(out_chunk)
                        if bytes_since_yield >= STREAM_YIELD_EVERY_BYTES:
                            bytes_since_yield = 0
                            await asyncio.sleep(0)

            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception:
                    pass

            if run_id and tenant_id and mark_finished_fn:
                async with SessionLocal() as s:
                    await mark_finished_fn(
                        s, run_id, tenant_id,
                        ok=not saw_failed,
                        error=(None if not saw_failed else "[run] failed")
                    )

        except (httpx.ConnectError, httpx.ReadTimeout) as e:
            if recorder:
                try:
                    await recorder.finalize(tenant_id=tenant_id or "", user_id=user_id)
                except Exception:
                    pass
            if run_id and tenant_id and mark_finished_fn:
                async with SessionLocal() as s:
                    await mark_finished_fn(s, run_id, tenant_id, ok=False, error=str(e))
            raise HTTPException(status_code=502, detail=f"External stream error: {e}")

    headers_out = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Pragma": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return StreamingResponse(_gen(), media_type="text/event-stream", headers=headers_out)
