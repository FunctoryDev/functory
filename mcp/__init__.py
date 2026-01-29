# mcp/__init__.py
"""
Functory MCP (Model Context Protocol) Module.

This module provides MCP server functionality for Functory, enabling:
- Tool execution (execute functions, list functions, manage runs)
- Resource access (datastore, functions, runs, files)
- Event streaming (SSE and WebSocket)
- Multi-tenant authentication and permissions

MCP Specification: https://modelcontextprotocol.io/specification/2025-11-25
"""
from __future__ import annotations

__version__ = "1.0.0"
__mcp_version__ = "2025-11-25"


def __getattr__(name):
    """Lazy import to avoid circular dependencies."""

    # Events
    if name in (
        "MCPEvent",
        "MCPEventType",
        "create_status_event",
        "create_progress_event",
        "create_log_event",
        "create_result_event",
        "create_error_event",
    ):
        from mcp import events
        return getattr(events, name)

    # Auth
    if name in ("MCPAuthContext", "dep_mcp_auth", "dep_mcp_auth_optional"):
        from mcp import auth
        return getattr(auth, name)

    # Permissions
    if name == "MCPPermissions":
        from mcp.permissions import MCPPermissions
        return MCPPermissions

    # Tools
    if name in ("TOOLS_REGISTRY", "get_tool", "list_tools", "call_tool"):
        from mcp import tools
        return getattr(tools, name)

    # Resources
    if name in ("RESOURCES_REGISTRY", "get_resource", "list_resources", "read_resource"):
        from mcp import resources
        return getattr(resources, name)

    # Datastore
    if name == "MCPDatastore":
        from mcp.datastore import MCPDatastore
        return MCPDatastore

    # Server
    if name in ("mcp_server", "get_mcp_server"):
        from mcp import server
        return getattr(server, name)

    # API Router
    if name == "mcp_router":
        from mcp.api import router
        return router

    raise AttributeError(f"module 'mcp' has no attribute '{name}'")


__all__ = [
    # Version
    "__version__",
    "__mcp_version__",
    # Events
    "MCPEvent",
    "MCPEventType",
    "create_status_event",
    "create_progress_event",
    "create_log_event",
    "create_result_event",
    "create_error_event",
    # Auth
    "MCPAuthContext",
    "dep_mcp_auth",
    "dep_mcp_auth_optional",
    # Permissions
    "MCPPermissions",
    # Tools
    "TOOLS_REGISTRY",
    "get_tool",
    "list_tools",
    "call_tool",
    # Resources
    "RESOURCES_REGISTRY",
    "get_resource",
    "list_resources",
    "read_resource",
    # Datastore
    "MCPDatastore",
    # Server
    "mcp_server",
    "get_mcp_server",
    # API
    "mcp_router",
]
