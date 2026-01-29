# mcp/api.py
"""
MCP HTTP API Routes.

Provides REST/HTTP endpoints for MCP functionality:
- POST /mcp/jsonrpc - JSON-RPC endpoint
- GET /mcp/tools - List tools
- POST /mcp/tools/{name}/call - Call a tool
- GET /mcp/resources - List resources
- GET /mcp/resources/{uri} - Read a resource
- GET /mcp/stream/runs/{run_id} - SSE stream for run events
- POST /mcp/datastore/{namespace}/{key} - Write to datastore
- GET /mcp/datastore/{namespace}/{key} - Read from datastore
- DELETE /mcp/datastore/{namespace}/{key} - Delete from datastore
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session
from mcp.auth import MCPAuthContext, dep_mcp_auth, dep_mcp_auth_optional
from mcp.permissions import MCPPermissions
from mcp.tools import list_tools as get_all_tools, call_tool, MCPTool
from mcp.resources import list_resources as get_all_resources, read_resource
from mcp.datastore import MCPDatastore
from mcp.server import (
    MCPRequest,
    MCPResponse,
    handle_jsonrpc_dict,
    get_mcp_server,
)
from mcp.events import (
    MCPEvent,
    create_status_event,
    create_error_event,
)


router = APIRouter(prefix="/mcp", tags=["mcp"])


# ============================= Pydantic Models =============================


class JSONRPCRequest(BaseModel):
    """JSON-RPC request model."""
    jsonrpc: str = "2.0"
    id: Optional[str] = None
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)


class ToolCallRequest(BaseModel):
    """Request body for tool call."""
    arguments: Dict[str, Any] = Field(default_factory=dict)


class DatastoreWriteRequest(BaseModel):
    """Request body for datastore write."""
    value: Any
    ttl_seconds: Optional[int] = None
    content_type: Optional[str] = None


class MCPInfo(BaseModel):
    """MCP server info response."""
    name: str
    version: str
    protocol_version: str
    tools_count: int
    resources_count: int


# ============================= Server Info =============================


@router.get("", response_model=MCPInfo)
@router.get("/", response_model=MCPInfo)
@router.get("/info", response_model=MCPInfo)
async def get_mcp_info():
    """Get MCP server information."""
    server = get_mcp_server()
    return MCPInfo(
        name=server.info.name,
        version=server.info.version,
        protocol_version=server.info.protocol_version,
        tools_count=len(get_all_tools()),
        resources_count=len(get_all_resources()),
    )


# ============================= JSON-RPC Endpoint =============================


@router.post("/jsonrpc")
async def jsonrpc_endpoint(
    request: JSONRPCRequest,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    JSON-RPC 2.0 endpoint for MCP protocol.

    This is the primary MCP endpoint supporting the full protocol.
    """
    response = await handle_jsonrpc_dict(request.model_dump(), auth, session)
    return response


@router.post("")
@router.post("/")
async def mcp_root_endpoint(
    request: Request,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    Alternative JSON-RPC endpoint at root path.

    Accepts raw JSON body for maximum compatibility.
    Supports both /mcp and /mcp/ for compatibility.
    """
    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse(
            MCPResponse.error(None, -32700, f"Parse error: {str(e)}").to_dict(),
            status_code=400,
        )

    response = await handle_jsonrpc_dict(body, auth, session)
    return response


# ============================= Tools Endpoints =============================


@router.get("/tools")
async def list_tools_endpoint(
    auth: MCPAuthContext = Depends(dep_mcp_auth),
):
    """
    List all available MCP tools.

    Returns tools in MCP schema format.
    """
    tools = get_all_tools()
    return {
        "tools": [tool.to_mcp_schema() for tool in tools],
        "count": len(tools),
    }


@router.get("/tools/{tool_name}")
async def get_tool_endpoint(
    tool_name: str,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
):
    """Get details of a specific tool."""
    from mcp.tools import get_tool

    tool = get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")

    return tool.to_mcp_schema()


@router.post("/tools/{tool_name}/call")
async def call_tool_endpoint(
    tool_name: str,
    request: ToolCallRequest,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    Call a tool with the given arguments.

    Returns the tool result.
    """
    result = await call_tool(tool_name, request.arguments, auth, session)

    if not result.get("ok"):
        raise HTTPException(
            status_code=400,
            detail={
                "error": result.get("error"),
                "available_tools": result.get("available_tools"),
            },
        )

    return result


# ============================= Resources Endpoints =============================


@router.get("/resources")
async def list_resources_endpoint(
    auth: MCPAuthContext = Depends(dep_mcp_auth),
):
    """
    List all available MCP resources.

    Returns resources in MCP schema format.
    """
    resources = get_all_resources()
    return {
        "resources": [res.to_mcp_schema() for res in resources],
        "count": len(resources),
    }


@router.get("/resources/{uri:path}")
async def read_resource_endpoint(
    uri: str,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    Read a resource by URI.

    URI format: functory://type/id
    Examples:
    - functory://functions/abc123
    - functory://runs/xyz789
    - functory://datastore/user:abc/settings
    """
    # Add protocol if missing
    if not uri.startswith("functory://"):
        uri = f"functory://{uri}"

    try:
        content = await read_resource(uri, auth, session)
        return content.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


# ============================= Datastore Endpoints =============================


@router.get("/datastore/{namespace}/{key}")
async def datastore_get(
    namespace: str,
    key: str,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """Read a value from the datastore."""
    # Check permission
    if not await MCPPermissions.can_access_datastore(auth, namespace):
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to access namespace: {namespace}",
        )

    datastore = MCPDatastore(session)
    value = await datastore.get(namespace, key, auth.user_id)

    if value is None:
        raise HTTPException(
            status_code=404,
            detail=f"Key '{key}' not found in namespace '{namespace}'",
        )

    return {
        "namespace": namespace,
        "key": key,
        "value": value,
    }


@router.post("/datastore/{namespace}/{key}")
async def datastore_set(
    namespace: str,
    key: str,
    request: DatastoreWriteRequest,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """Write a value to the datastore."""
    # Check permission
    if not await MCPPermissions.can_write_datastore(session, auth, namespace):
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to write to namespace: {namespace}",
        )

    datastore = MCPDatastore(session)
    await datastore.set(
        namespace,
        key,
        request.value,
        auth.user_id,
        auth.tenant_id,
        ttl_seconds=request.ttl_seconds,
        content_type=request.content_type,
    )

    await session.commit()

    return {
        "ok": True,
        "namespace": namespace,
        "key": key,
    }


@router.delete("/datastore/{namespace}/{key}")
async def datastore_delete(
    namespace: str,
    key: str,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """Delete a value from the datastore."""
    # Check permission
    if not await MCPPermissions.can_delete_datastore(session, auth, namespace):
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to delete from namespace: {namespace}",
        )

    datastore = MCPDatastore(session)
    deleted = await datastore.delete(namespace, key, auth.user_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Key '{key}' not found in namespace '{namespace}'",
        )

    await session.commit()

    return {
        "ok": True,
        "deleted": True,
        "namespace": namespace,
        "key": key,
    }


@router.get("/datastore/{namespace}")
async def datastore_list(
    namespace: str,
    prefix: Optional[str] = Query(None),
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """List keys in a datastore namespace."""
    # Check permission
    if not await MCPPermissions.can_access_datastore(auth, namespace):
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to access namespace: {namespace}",
        )

    datastore = MCPDatastore(session)
    keys = await datastore.list_keys(
        namespace,
        auth.user_id,
        prefix=prefix,
        limit=limit,
        offset=offset,
    )

    return {
        "namespace": namespace,
        "keys": keys,
        "count": len(keys),
        "prefix": prefix,
    }


# ============================= SSE Stream Endpoints =============================


@router.get("/stream/runs/{run_id}")
async def stream_run_events(
    run_id: str,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    SSE stream for run execution events.

    Streams events as the run executes:
    - status: Execution status changes
    - progress: Progress updates
    - log: Log output
    - result: Final result
    - error: Error information
    """
    from core import Run

    # Check permission
    if not await MCPPermissions.can_view_run(session, auth, run_id):
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to view run {run_id}",
        )

    # Get run
    run = await session.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    async def event_generator():
        """Generate SSE events for the run."""
        # Send initial status
        status_event = create_status_event(
            run.status,
            message=f"Run {run_id} status",
            run_id=run_id,
        )
        yield status_event.to_sse()

        # If already completed, send result
        if run.status in ("succeeded", "failed"):
            if run.status == "succeeded":
                from mcp.events import create_result_event
                result_event = create_result_event(
                    result={"status": "completed"},
                    ok=True,
                    run_id=run_id,
                )
                yield result_event.to_sse()
            else:
                error_event = create_error_event(
                    error=run.error or "Run failed",
                    run_id=run_id,
                )
                yield error_event.to_sse()
            return

        # For ongoing runs, poll for updates
        # This is a simplified implementation
        # Real implementation would use Redis pub/sub or similar
        max_wait = 300  # 5 minutes max
        poll_interval = 1
        waited = 0

        while waited < max_wait:
            await asyncio.sleep(poll_interval)
            waited += poll_interval

            # Refresh run status
            await session.refresh(run)

            if run.status in ("succeeded", "failed"):
                if run.status == "succeeded":
                    from mcp.events import create_result_event
                    result_event = create_result_event(
                        result={"status": "completed"},
                        ok=True,
                        run_id=run_id,
                    )
                    yield result_event.to_sse()
                else:
                    error_event = create_error_event(
                        error=run.error or "Run failed",
                        run_id=run_id,
                    )
                    yield error_event.to_sse()
                return

            # Send heartbeat/status update
            if waited % 10 == 0:  # Every 10 seconds
                status_event = create_status_event(
                    run.status,
                    message=f"Run {run_id} still running...",
                    run_id=run_id,
                )
                yield status_event.to_sse()

        # Timeout
        error_event = create_error_event(
            error="Stream timeout - run is still executing",
            code="STREAM_TIMEOUT",
            run_id=run_id,
        )
        yield error_event.to_sse()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============================= Execute Function (MCP Style) =============================


class ExecuteFunctionRequest(BaseModel):
    """Request to execute a function via MCP."""
    function_id: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    stream: bool = False


@router.post("/execute")
async def execute_function(
    request: ExecuteFunctionRequest,
    auth: MCPAuthContext = Depends(dep_mcp_auth),
    session: AsyncSession = Depends(get_session),
):
    """
    Execute a Functory function via MCP.

    This is a convenience endpoint that wraps the execute_function tool.
    For streaming execution, set stream=true and connect to the returned stream_url.
    """
    result = await call_tool(
        "execute_function",
        {
            "function_id": request.function_id,
            "inputs": request.inputs,
            "stream": request.stream,
        },
        auth,
        session,
    )

    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error"))

    return result.get("result")


# ============================= Health Check =============================


@router.get("/health")
async def mcp_health():
    """MCP server health check."""
    server = get_mcp_server()
    return {
        "status": "healthy",
        "server": server.info.name,
        "version": server.info.version,
        "protocol_version": server.info.protocol_version,
    }
