# apis/gateway/routes/modal.py
"""
Modal streaming routes for gateway API.
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse


router = APIRouter()


@router.get("/modal/run-stream")
async def modal_run_stream(
    request: Request,
    public_url: str = Query(..., description="Public link (share_link/content) to the file"),
    private_url: str = Query(..., description="Private link /files/{fid}/download with X-API-Key"),
):
    """
    SSE endpoint that streams Modal execution logs.

    - Frontend opens an EventSource on this URL
    - Each yield becomes a `message` event
    """
    # Import here to avoid circular imports
    try:
        from apis import modal_bridge
    except ImportError:
        modal_bridge = None

    async def event_generator():
        if modal_bridge is None:
            yield (
                "event: error\n"
                'data: {"error": "modal_bridge not available"}\n\n'
            ).encode("utf-8")
            return

        try:
            async for line in modal_bridge.stream_modal_job_logs(
                public_url=public_url,
                private_url=private_url,
            ):
                print(f"[debug][modal-run-stream][bridge→gateway] raw_line={line!r}")

                if await request.is_disconnected():
                    print("[debug][modal-run-stream] client disconnected, stop streaming")
                    break

                payload = f"data: {line}\n\n".encode("utf-8")
                print(
                    "[debug][modal-run-stream][gateway→client] "
                    f"bytes={len(payload)} preview={payload[:120]!r}"
                )
                yield payload
                await asyncio.sleep(0)

        except Exception as exc:
            payload = json.dumps({"error": str(exc)})
            print(f"[debug][modal-run-stream] exception while streaming: {payload}")
            yield (
                "event: error\n"
                f"data: {payload}\n\n"
            ).encode("utf-8")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
