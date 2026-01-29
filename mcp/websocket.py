# mcp/websocket.py
"""
MCP WebSocket Transport.

Provides bidirectional WebSocket communication for MCP protocol.
This is an alternative transport to HTTP+SSE for clients that need
real-time bidirectional communication.

Features:
- Full JSON-RPC 2.0 over WebSocket
- Server-initiated notifications
- Connection management with heartbeat
- Resource subscriptions
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, SessionLocal
from mcp.auth import MCPAuthContext, authenticate_websocket
from mcp.server import (
    MCPRequest,
    MCPResponse,
    get_mcp_server,
    handle_jsonrpc_dict,
)
from mcp.events import MCPEvent


router = APIRouter(prefix="/mcp", tags=["mcp-websocket"])


class MCPWebSocketConnection:
    """
    Manages a single WebSocket connection for MCP.

    Handles:
    - Message routing
    - Subscription management
    - Heartbeat/keepalive
    """

    def __init__(
        self,
        websocket: WebSocket,
        auth: MCPAuthContext,
        connection_id: str,
    ):
        self.websocket = websocket
        self.auth = auth
        self.connection_id = connection_id
        self.subscriptions: Set[str] = set()
        self.created_at = datetime.now(timezone.utc)
        self._closed = False

    async def send_json(self, data: Dict[str, Any]) -> bool:
        """Send JSON message to client."""
        if self._closed:
            return False
        try:
            await self.websocket.send_json(data)
            return True
        except Exception:
            self._closed = True
            return False

    async def send_response(self, response: MCPResponse) -> bool:
        """Send MCP response to client."""
        return await self.send_json(response.to_dict())

    async def send_notification(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Send a server-initiated notification.

        Notifications don't have an id and don't expect a response.
        """
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
        }
        return await self.send_json(notification)

    async def send_event(self, event: MCPEvent) -> bool:
        """Send an MCP event as a notification."""
        return await self.send_notification(
            "notifications/message",
            {
                "type": event.type.value if hasattr(event.type, "value") else event.type,
                "data": event.data,
                "timestamp": event.timestamp,
            },
        )

    def subscribe(self, uri: str) -> None:
        """Add a resource subscription."""
        self.subscriptions.add(uri)

    def unsubscribe(self, uri: str) -> None:
        """Remove a resource subscription."""
        self.subscriptions.discard(uri)

    def is_subscribed(self, uri: str) -> bool:
        """Check if subscribed to a resource."""
        return uri in self.subscriptions

    def close(self) -> None:
        """Mark connection as closed."""
        self._closed = True

    @property
    def is_closed(self) -> bool:
        """Check if connection is closed."""
        return self._closed


class MCPConnectionManager:
    """
    Manages all active WebSocket connections.

    Provides:
    - Connection tracking
    - Broadcast capabilities
    - Subscription-based notifications
    """

    def __init__(self):
        self.connections: Dict[str, MCPWebSocketConnection] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self,
        websocket: WebSocket,
        auth: MCPAuthContext,
    ) -> MCPWebSocketConnection:
        """Accept and register a new connection."""
        await websocket.accept()

        connection_id = str(uuid.uuid4())
        connection = MCPWebSocketConnection(websocket, auth, connection_id)

        async with self._lock:
            self.connections[connection_id] = connection

        return connection

    async def disconnect(self, connection_id: str) -> None:
        """Remove a connection."""
        async with self._lock:
            if connection_id in self.connections:
                self.connections[connection_id].close()
                del self.connections[connection_id]

    async def broadcast(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None,
        tenant_id: Optional[str] = None,
    ) -> int:
        """
        Broadcast a notification to all connections.

        If tenant_id is provided, only broadcast to that tenant.

        Returns number of connections notified.
        """
        count = 0
        async with self._lock:
            for conn in list(self.connections.values()):
                if tenant_id and conn.auth.tenant_id != tenant_id:
                    continue
                if await conn.send_notification(method, params):
                    count += 1
        return count

    async def notify_resource_change(
        self,
        uri: str,
        tenant_id: Optional[str] = None,
    ) -> int:
        """
        Notify subscribers of a resource change.

        Returns number of connections notified.
        """
        count = 0
        async with self._lock:
            for conn in list(self.connections.values()):
                if tenant_id and conn.auth.tenant_id != tenant_id:
                    continue
                if conn.is_subscribed(uri):
                    if await conn.send_notification(
                        "notifications/resources/updated",
                        {"uri": uri},
                    ):
                        count += 1
        return count

    def get_connection_count(self, tenant_id: Optional[str] = None) -> int:
        """Get number of active connections."""
        if tenant_id:
            return sum(
                1 for c in self.connections.values()
                if c.auth.tenant_id == tenant_id and not c.is_closed
            )
        return sum(1 for c in self.connections.values() if not c.is_closed)


# Global connection manager
connection_manager = MCPConnectionManager()


@router.websocket("/ws")
async def mcp_websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    api_key: Optional[str] = Query(None),
):
    """
    WebSocket endpoint for MCP protocol.

    Authentication via query parameters:
    - ?token=<jwt>
    - ?api_key=<api_key>

    Or via headers during handshake (if supported by client).
    """
    # Authenticate
    async with SessionLocal() as session:
        auth = await authenticate_websocket(websocket, session)

        if not auth:
            await websocket.close(code=4001, reason="Authentication required")
            return

        # Connect
        connection = await connection_manager.connect(websocket, auth)

        try:
            # Send connection confirmation
            await connection.send_notification(
                "notifications/connected",
                {
                    "connection_id": connection.connection_id,
                    "user_id": auth.user_id,
                    "tenant_id": auth.tenant_id,
                },
            )

            # Message loop
            while True:
                try:
                    # Receive message
                    data = await websocket.receive_json()

                    # Handle message
                    async with SessionLocal() as msg_session:
                        response = await handle_jsonrpc_dict(data, auth, msg_session)
                        await msg_session.commit()

                        # Handle subscriptions
                        if data.get("method") == "resources/subscribe":
                            uri = data.get("params", {}).get("uri")
                            if uri:
                                connection.subscribe(uri)
                        elif data.get("method") == "resources/unsubscribe":
                            uri = data.get("params", {}).get("uri")
                            if uri:
                                connection.unsubscribe(uri)

                        # Send response (only if request has id)
                        if data.get("id") is not None:
                            await connection.send_json(response)

                except WebSocketDisconnect:
                    break
                except json.JSONDecodeError:
                    await connection.send_response(
                        MCPResponse.error(None, -32700, "Parse error")
                    )
                except Exception as e:
                    await connection.send_response(
                        MCPResponse.error(None, -32603, str(e))
                    )

        finally:
            await connection_manager.disconnect(connection.connection_id)


@router.websocket("/stream")
async def mcp_stream_websocket(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
    api_key: Optional[str] = Query(None),
):
    """
    Simplified WebSocket for event streaming.

    This is a lighter-weight alternative to the full MCP WebSocket
    that only streams events (no request/response).
    """
    async with SessionLocal() as session:
        auth = await authenticate_websocket(websocket, session)

        if not auth:
            await websocket.close(code=4001, reason="Authentication required")
            return

        await websocket.accept()

        try:
            # Send confirmation
            await websocket.send_json({
                "type": "connected",
                "user_id": auth.user_id,
                "tenant_id": auth.tenant_id,
            })

            # Keep connection alive and forward events
            while True:
                try:
                    # Wait for commands from client
                    data = await asyncio.wait_for(
                        websocket.receive_json(),
                        timeout=30.0,  # Heartbeat interval
                    )

                    # Handle subscribe/unsubscribe commands
                    cmd = data.get("command")
                    if cmd == "subscribe":
                        resource_uri = data.get("uri")
                        # Handle subscription...
                        await websocket.send_json({
                            "type": "subscribed",
                            "uri": resource_uri,
                        })
                    elif cmd == "unsubscribe":
                        resource_uri = data.get("uri")
                        await websocket.send_json({
                            "type": "unsubscribed",
                            "uri": resource_uri,
                        })
                    elif cmd == "ping":
                        await websocket.send_json({"type": "pong"})

                except asyncio.TimeoutError:
                    # Send heartbeat
                    await websocket.send_json({"type": "heartbeat"})

                except WebSocketDisconnect:
                    break

        except Exception as e:
            try:
                await websocket.send_json({
                    "type": "error",
                    "error": str(e),
                })
            except Exception:
                pass


# ============================= Utility Functions =============================


async def notify_run_event(
    run_id: str,
    event: MCPEvent,
    tenant_id: str,
) -> int:
    """
    Notify all subscribers of a run event.

    Called from executors when run status changes.
    """
    uri = f"functory://runs/{run_id}"
    count = 0

    async with connection_manager._lock:
        for conn in list(connection_manager.connections.values()):
            if conn.auth.tenant_id != tenant_id:
                continue
            if conn.is_subscribed(uri):
                if await conn.send_event(event):
                    count += 1

    return count


async def notify_datastore_change(
    namespace: str,
    key: str,
    tenant_id: str,
    action: str = "updated",
) -> int:
    """
    Notify all subscribers of a datastore change.
    """
    uri = f"functory://datastore/{namespace}/{key}"
    return await connection_manager.notify_resource_change(uri, tenant_id)


def get_connection_stats() -> Dict[str, Any]:
    """Get WebSocket connection statistics."""
    return {
        "total_connections": len(connection_manager.connections),
        "active_connections": connection_manager.get_connection_count(),
    }
