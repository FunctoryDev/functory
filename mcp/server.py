# mcp/server.py
"""
MCP Server Implementation.

Provides the main MCP server that handles tool calls, resource reads,
and event streaming according to the MCP specification.

This server can run in multiple transport modes:
- HTTP+SSE: For web clients (default)
- WebSocket: For real-time bidirectional communication
- stdio: For CLI integration (future)
"""
from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from mcp.auth import MCPAuthContext
from mcp.events import MCPEvent, MCPEventType
from mcp.tools import TOOLS_REGISTRY, call_tool, list_tools, MCPTool
from mcp.resources import (
    RESOURCES_REGISTRY,
    read_resource,
    list_resources,
    MCPResource,
    ResourceContent,
)


@dataclass
class MCPServerInfo:
    """Server information for MCP initialization."""
    name: str = "Functory MCP Server"
    version: str = "1.0.0"
    protocol_version: str = "2024-11-05"
    capabilities: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.capabilities:
            self.capabilities = {
                "tools": {"listChanged": True},
                "resources": {"subscribe": True, "listChanged": True},
                "prompts": {"listChanged": False},
                "logging": {},
            }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "protocolVersion": self.protocol_version,
            "capabilities": self.capabilities,
        }


@dataclass
class MCPRequest:
    """Incoming MCP request."""
    jsonrpc: str = "2.0"
    id: Optional[str] = None
    method: str = ""
    params: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MCPRequest":
        return cls(
            jsonrpc=d.get("jsonrpc", "2.0"),
            id=d.get("id"),
            method=d.get("method", ""),
            params=d.get("params", {}),
        )


@dataclass
class MCPResponse:
    """MCP response."""
    jsonrpc: str = "2.0"
    id: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error_data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        resp = {"jsonrpc": self.jsonrpc}
        if self.id is not None:
            resp["id"] = self.id
        if self.error_data is not None:
            resp["error"] = self.error_data
        elif self.result is not None:
            resp["result"] = self.result
        return resp

    @classmethod
    def success(cls, id: Optional[str], result: Any) -> "MCPResponse":
        return cls(id=id, result=result)

    @classmethod
    def error(
        cls,
        id: Optional[str],
        code: int,
        message: str,
        data: Optional[Any] = None,
    ) -> "MCPResponse":
        error_dict = {"code": code, "message": message}
        if data:
            error_dict["data"] = data
        return cls(id=id, error_data=error_dict)


class MCPServer:
    """
    MCP Server implementation.

    Handles MCP protocol messages and dispatches to appropriate handlers.
    """

    # MCP Error Codes
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603

    def __init__(
        self,
        session_factory: Callable[[], AsyncSession],
        name: str = "Functory MCP Server",
        version: str = "1.0.0",
    ):
        self.session_factory = session_factory
        self.info = MCPServerInfo(name=name, version=version)
        self._initialized = False

    async def handle_request(
        self,
        request: MCPRequest,
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """
        Handle an incoming MCP request.

        Dispatches to the appropriate handler based on method.
        """
        method = request.method
        params = request.params

        try:
            # Initialize
            if method == "initialize":
                return await self._handle_initialize(request, params)

            # Check if initialized
            if not self._initialized and method != "initialize":
                return MCPResponse.error(
                    request.id,
                    self.INVALID_REQUEST,
                    "Server not initialized. Call 'initialize' first.",
                )

            # Notifications (no response expected)
            if method == "notifications/initialized":
                return MCPResponse.success(request.id, {})

            # Tools
            if method == "tools/list":
                return await self._handle_tools_list(request, auth, session)
            if method == "tools/call":
                return await self._handle_tools_call(request, params, auth, session)

            # Resources
            if method == "resources/list":
                return await self._handle_resources_list(request, auth, session)
            if method == "resources/read":
                return await self._handle_resources_read(request, params, auth, session)
            if method == "resources/subscribe":
                return await self._handle_resources_subscribe(request, params, auth, session)

            # Prompts (minimal implementation)
            if method == "prompts/list":
                return MCPResponse.success(request.id, {"prompts": []})

            # Logging
            if method == "logging/setLevel":
                return MCPResponse.success(request.id, {})

            # Ping
            if method == "ping":
                return MCPResponse.success(request.id, {})

            # Unknown method
            return MCPResponse.error(
                request.id,
                self.METHOD_NOT_FOUND,
                f"Method not found: {method}",
            )

        except PermissionError as e:
            return MCPResponse.error(
                request.id,
                403,
                str(e),
            )
        except ValueError as e:
            return MCPResponse.error(
                request.id,
                self.INVALID_PARAMS,
                str(e),
            )
        except Exception as e:
            return MCPResponse.error(
                request.id,
                self.INTERNAL_ERROR,
                f"Internal error: {str(e)}",
            )

    async def _handle_initialize(
        self,
        request: MCPRequest,
        params: Dict[str, Any],
    ) -> MCPResponse:
        """Handle initialize request."""
        client_info = params.get("clientInfo", {})
        client_version = params.get("protocolVersion", "2024-11-05")

        # Accept any protocol version for now
        self._initialized = True

        return MCPResponse.success(request.id, {
            "protocolVersion": self.info.protocol_version,
            "capabilities": self.info.capabilities,
            "serverInfo": {
                "name": self.info.name,
                "version": self.info.version,
            },
        })

    async def _handle_tools_list(
        self,
        request: MCPRequest,
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """Handle tools/list request."""
        tools = list_tools()

        return MCPResponse.success(request.id, {
            "tools": [tool.to_mcp_schema() for tool in tools],
        })

    async def _handle_tools_call(
        self,
        request: MCPRequest,
        params: Dict[str, Any],
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """Handle tools/call request."""
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        if not tool_name:
            return MCPResponse.error(
                request.id,
                self.INVALID_PARAMS,
                "Tool name is required",
            )

        result = await call_tool(tool_name, arguments, auth, session)

        # MCP tools/call expects content array
        if result.get("ok"):
            return MCPResponse.success(request.id, {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result.get("result"), ensure_ascii=False, indent=2),
                    }
                ],
            })
        else:
            return MCPResponse.success(request.id, {
                "content": [
                    {
                        "type": "text",
                        "text": f"Error: {result.get('error')}",
                    }
                ],
                "isError": True,
            })

    async def _handle_resources_list(
        self,
        request: MCPRequest,
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """Handle resources/list request."""
        resources = list_resources()

        return MCPResponse.success(request.id, {
            "resources": [res.to_mcp_schema() for res in resources],
        })

    async def _handle_resources_read(
        self,
        request: MCPRequest,
        params: Dict[str, Any],
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """Handle resources/read request."""
        uri = params.get("uri")

        if not uri:
            return MCPResponse.error(
                request.id,
                self.INVALID_PARAMS,
                "Resource URI is required",
            )

        try:
            content = await read_resource(uri, auth, session)
            return MCPResponse.success(request.id, {
                "contents": [content.to_dict()],
            })
        except ValueError as e:
            return MCPResponse.error(
                request.id,
                self.INVALID_PARAMS,
                str(e),
            )

    async def _handle_resources_subscribe(
        self,
        request: MCPRequest,
        params: Dict[str, Any],
        auth: MCPAuthContext,
        session: AsyncSession,
    ) -> MCPResponse:
        """Handle resources/subscribe request."""
        uri = params.get("uri")

        # For now, just acknowledge the subscription
        # Real implementation would track subscriptions and emit notifications
        return MCPResponse.success(request.id, {})


# ============================= Global Server Instance =============================

_mcp_server: Optional[MCPServer] = None


def get_mcp_server() -> MCPServer:
    """Get the global MCP server instance."""
    global _mcp_server
    if _mcp_server is None:
        from core import SessionLocal
        _mcp_server = MCPServer(session_factory=SessionLocal)
    return _mcp_server


def mcp_server() -> MCPServer:
    """Alias for get_mcp_server()."""
    return get_mcp_server()


# ============================= JSON-RPC Helpers =============================


async def handle_jsonrpc_message(
    message: str,
    auth: MCPAuthContext,
    session: AsyncSession,
) -> str:
    """
    Handle a JSON-RPC message string.

    Returns JSON-RPC response string.
    """
    server = get_mcp_server()

    try:
        data = json.loads(message)
    except json.JSONDecodeError as e:
        return json.dumps(MCPResponse.error(
            None,
            MCPServer.PARSE_ERROR,
            f"Parse error: {str(e)}",
        ).to_dict())

    # Handle batch requests
    if isinstance(data, list):
        responses = []
        for item in data:
            request = MCPRequest.from_dict(item)
            response = await server.handle_request(request, auth, session)
            if request.id is not None:  # Don't include responses for notifications
                responses.append(response.to_dict())
        return json.dumps(responses)

    # Handle single request
    request = MCPRequest.from_dict(data)
    response = await server.handle_request(request, auth, session)
    return json.dumps(response.to_dict())


async def handle_jsonrpc_dict(
    data: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """
    Handle a JSON-RPC request dict.

    Returns response dict.
    """
    server = get_mcp_server()
    request = MCPRequest.from_dict(data)
    response = await server.handle_request(request, auth, session)
    return response.to_dict()
