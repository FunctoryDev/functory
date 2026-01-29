# mcp/tools.py
"""
MCP Tools Definitions.

Tools are callable functions exposed by the MCP server that clients can invoke.
Each tool has a name, description, input schema, and execution handler.

Functory MCP Tools:
- execute_function: Execute a Functory function
- list_functions: List available functions
- get_function_details: Get details of a specific function
- get_run_status: Get status of a run
- get_run_logs: Get logs from a run
- list_user_runs: List user's run history
- create_saas: Create a SaaS from a function
- datastore_get: Read from datastore
- datastore_set: Write to datastore
- datastore_delete: Delete from datastore
- datastore_list: List keys in datastore
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Union
from enum import Enum

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    Function,
    Run,
    SessionLocal,
)
from mcp.auth import MCPAuthContext
from mcp.permissions import MCPPermissions
from mcp.events import MCPEvent, create_result_event, create_error_event


class ToolInputType(str, Enum):
    """Input parameter types for MCP tools."""
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    OBJECT = "object"
    ARRAY = "array"


@dataclass
class ToolParameter:
    """Definition of a tool input parameter."""
    name: str
    type: ToolInputType
    description: str
    required: bool = True
    default: Any = None
    enum: Optional[List[Any]] = None

    def to_json_schema(self) -> Dict[str, Any]:
        """Convert to JSON Schema format."""
        schema = {
            "type": self.type.value,
            "description": self.description,
        }
        if self.default is not None:
            schema["default"] = self.default
        if self.enum:
            schema["enum"] = self.enum
        return schema


@dataclass
class MCPTool:
    """
    Definition of an MCP tool.

    Follows the MCP specification for tool definition.
    """
    name: str
    description: str
    parameters: List[ToolParameter] = field(default_factory=list)
    handler: Optional[Callable] = None
    requires_auth: bool = True
    required_scope: Optional[str] = None

    def to_mcp_schema(self) -> Dict[str, Any]:
        """Convert to MCP tool schema format."""
        properties = {}
        required = []

        for param in self.parameters:
            properties[param.name] = param.to_json_schema()
            if param.required:
                required.append(param.name)

        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        }


# ============================= Tool Registry =============================

TOOLS_REGISTRY: Dict[str, MCPTool] = {}


def register_tool(tool: MCPTool) -> MCPTool:
    """Register a tool in the global registry."""
    TOOLS_REGISTRY[tool.name] = tool
    return tool


def get_tool(name: str) -> Optional[MCPTool]:
    """Get a tool by name."""
    return TOOLS_REGISTRY.get(name)


def list_tools() -> List[MCPTool]:
    """List all registered tools."""
    return list(TOOLS_REGISTRY.values())


async def call_tool(
    name: str,
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """
    Call a tool by name with the given arguments.

    Returns the tool result or error.
    """
    tool = get_tool(name)
    if not tool:
        return {
            "ok": False,
            "error": f"Tool '{name}' not found",
            "available_tools": [t.name for t in list_tools()],
        }

    # Check authentication
    if tool.requires_auth and not auth:
        return {
            "ok": False,
            "error": "Authentication required for this tool",
        }

    # Check scope
    if tool.required_scope and not auth.has_scope(tool.required_scope):
        return {
            "ok": False,
            "error": f"Required scope '{tool.required_scope}' not granted",
        }

    # Validate required parameters
    for param in tool.parameters:
        if param.required and param.name not in arguments:
            if param.default is None:
                return {
                    "ok": False,
                    "error": f"Missing required parameter: {param.name}",
                }
            arguments[param.name] = param.default

    # Call handler
    try:
        if tool.handler:
            result = await tool.handler(
                arguments=arguments,
                auth=auth,
                session=session,
            )
            return {"ok": True, "result": result}
        else:
            return {
                "ok": False,
                "error": f"Tool '{name}' has no handler implemented",
            }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
        }


# ============================= Tool Handlers =============================


async def _execute_function_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """
    Execute a Functory function.

    This creates a run and executes it through the standard Functory pipeline.
    Includes billing checks for quota and token balance.
    """
    from core import User, ApiKey
    from core.billing import check_quota, ensure_expected_tokens
    from core.config import SETTINGS
    from core.security import generate_api_key, hash_api_key

    function_id = arguments.get("function_id")
    inputs = arguments.get("inputs", {})
    stream = arguments.get("stream", False)
    expected_seconds = arguments.get("expected_seconds", 5)  # Default 5 seconds

    if not function_id:
        raise ValueError("function_id is required")

    # Check permission
    if not await MCPPermissions.can_execute_function(session, auth, function_id):
        raise PermissionError(f"Not authorized to execute function {function_id}")

    # Get function
    func = await session.get(Function, function_id)
    if not func:
        raise ValueError(f"Function {function_id} not found")

    # ===== Billing Checks =====
    # Get or create an API key for the MCP user
    api_key = auth.api_key
    if not api_key and auth.user_id:
        # For OAuth users without an API key, get or create a dedicated MCP key
        result = await session.execute(
            select(ApiKey).where(
                ApiKey.user_id == auth.user_id,
                ApiKey.name == "mcp",
                ApiKey.active == True,
            )
        )
        api_key = result.scalars().first()

        if not api_key:
            # Create a new MCP API key for this user
            user = await session.get(User, auth.user_id)
            if user:
                raw_key = generate_api_key()
                prefix = raw_key[:8] if len(raw_key) >= 8 else raw_key

                api_key = ApiKey(
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    name="mcp",
                    prefix=prefix,
                    hash=hash_api_key(raw_key),
                    last4=raw_key[-4:],
                    monthly_seconds=SETTINGS.default_monthly_seconds,
                )
                session.add(api_key)
                await session.flush()

    # Check quota and tokens if we have an API key
    if api_key:
        # Check monthly quota
        ok, used, allowed = await check_quota(session, api_key, expected_seconds)
        if not ok:
            return {
                "error": "quota_exceeded",
                "message": f"Monthly quota exceeded: {used}/{allowed} seconds used this month",
                "used_seconds": used,
                "allowed_seconds": allowed,
            }

        # Check token balance
        try:
            await ensure_expected_tokens(session, api_key, expected_seconds)
        except Exception as e:
            return {
                "error": "insufficient_tokens",
                "message": str(e),
            }

    # Create run through the standard gateway
    # This imports here to avoid circular imports
    from apis.gateway_api import create_run_for_function

    run = await create_run_for_function(
        session=session,
        function=func,
        inputs=inputs,
        api_key=api_key,
        source="mcp",
    )

    # If streaming is requested, return run_id for client to connect to stream
    if stream:
        return {
            "run_id": run.id,
            "status": "created",
            "stream_url": f"/mcp/stream/runs/{run.id}",
            "message": "Connect to stream_url for live updates",
        }

    # For non-streaming, wait for completion (with timeout)
    # This is a simplified version - real implementation would poll or use events
    return {
        "run_id": run.id,
        "status": "created",
        "message": "Run created. Use get_run_status to check progress.",
    }


async def _list_functions_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """List available functions."""
    from sqlalchemy import or_

    limit = min(arguments.get("limit", 50), 100)
    offset = arguments.get("offset", 0)
    visibility = arguments.get("visibility", "public")
    search = arguments.get("search", "")

    # "public" visibility includes: public, monetized, unlisted (all publicly accessible)
    PUBLIC_VISIBILITIES = ["public", "monetized", "unlisted"]

    if visibility == "public":
        query = select(Function).where(Function.visibility.in_(PUBLIC_VISIBILITIES))
        count_query = select(func.count(Function.id)).where(Function.visibility.in_(PUBLIC_VISIBILITIES))
    else:
        query = select(Function).where(Function.visibility == visibility)
        count_query = select(func.count(Function.id)).where(Function.visibility == visibility)
        # For non-public, filter by tenant
        query = query.where(Function.tenant_id == auth.tenant_id)
        count_query = count_query.where(Function.tenant_id == auth.tenant_id)

    # Add search filter
    if search:
        search_filter = or_(
            Function.name.ilike(f"%{search}%"),
            Function.description.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    # Order and paginate
    query = query.order_by(desc(Function.created_at)).offset(offset).limit(limit)

    result = await session.execute(query)
    functions = result.scalars().all()

    total = (await session.execute(count_query)).scalar_one()

    return {
        "functions": [
            {
                "id": f.id,
                "name": f.name,
                "slug": getattr(f, 'slug', None) or getattr(f, 'public_slug', None),
                "description": f.description,
                "visibility": f.visibility,
                "keywords": f.keywords if f.keywords else [],
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in functions
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


async def _get_function_details_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Get details of a specific function."""
    function_id = arguments.get("function_id")

    if not function_id:
        raise ValueError("function_id is required")

    # Check permission
    if not await MCPPermissions.can_view_function(session, auth, function_id):
        raise PermissionError(f"Not authorized to view function {function_id}")

    func = await session.get(Function, function_id)
    if not func:
        raise ValueError(f"Function {function_id} not found")

    return {
        "id": func.id,
        "name": func.name,
        "description": func.description,
        "visibility": func.visibility,
        "input_schema": func.input_schema,
        "output_schema": func.output_schema,
        "created_by": func.created_by,
        "created_at": func.created_at.isoformat() if func.created_at else None,
        "updated_at": func.updated_at.isoformat() if func.updated_at else None,
        "version": func.version,
        "tags": func.tags or [],
    }


async def _get_run_status_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Get status of a run."""
    run_id = arguments.get("run_id")

    if not run_id:
        raise ValueError("run_id is required")

    # Check permission
    if not await MCPPermissions.can_view_run(session, auth, run_id):
        raise PermissionError(f"Not authorized to view run {run_id}")

    run = await session.get(Run, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")

    return {
        "run_id": run.id,
        "status": run.status,
        "function_id": run.function_id,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "billed_seconds": run.billed_seconds,
        "billed_tokens": run.billed_tokens,
        "error": run.error,
    }


async def _get_run_logs_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Get logs from a run."""
    run_id = arguments.get("run_id")
    limit = min(arguments.get("limit", 1000), 10000)
    offset = arguments.get("offset", 0)

    if not run_id:
        raise ValueError("run_id is required")

    # Check permission
    if not await MCPPermissions.can_view_run(session, auth, run_id):
        raise PermissionError(f"Not authorized to view run {run_id}")

    run = await session.get(Run, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")

    # Get logs from storage (S3 or local)
    # This is a placeholder - actual implementation depends on log storage
    from apis.gateway_api import _get_run_logs

    try:
        logs = await _get_run_logs(run_id, auth.tenant_id, auth.user_id)
        return {
            "run_id": run_id,
            "logs": logs[offset:offset + limit] if isinstance(logs, list) else logs,
            "total": len(logs) if isinstance(logs, list) else None,
        }
    except Exception as e:
        return {
            "run_id": run_id,
            "logs": [],
            "error": str(e),
        }


async def _list_user_runs_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """List user's run history."""
    limit = min(arguments.get("limit", 50), 100)
    offset = arguments.get("offset", 0)
    status = arguments.get("status")
    function_id = arguments.get("function_id")

    # Build query for user's runs
    query = select(Run).where(Run.tenant_id == auth.tenant_id)

    # Filter by API key if available
    if auth.api_key_id:
        query = query.where(Run.api_key_id == auth.api_key_id)

    if status:
        query = query.where(Run.status == status)

    if function_id:
        query = query.where(Run.function_id == function_id)

    query = query.order_by(desc(Run.submitted_at)).offset(offset).limit(limit)

    result = await session.execute(query)
    runs = result.scalars().all()

    return {
        "runs": [
            {
                "run_id": r.id,
                "function_id": r.function_id,
                "status": r.status,
                "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "billed_seconds": r.billed_seconds,
                "billed_tokens": r.billed_tokens,
            }
            for r in runs
        ],
        "limit": limit,
        "offset": offset,
    }


# ============================= Register Tools =============================


# execute_function
register_tool(MCPTool(
    name="execute_function",
    description="Execute a Functory function with the given inputs. Returns a run_id to track execution. Charges tokens based on execution time.",
    parameters=[
        ToolParameter(
            name="function_id",
            type=ToolInputType.STRING,
            description="The ID of the function to execute",
        ),
        ToolParameter(
            name="inputs",
            type=ToolInputType.OBJECT,
            description="Input parameters for the function",
            required=False,
            default={},
        ),
        ToolParameter(
            name="stream",
            type=ToolInputType.BOOLEAN,
            description="Whether to stream the execution output",
            required=False,
            default=False,
        ),
        ToolParameter(
            name="expected_seconds",
            type=ToolInputType.INTEGER,
            description="Expected execution time in seconds (for quota/token pre-check). Default: 5",
            required=False,
            default=5,
        ),
    ],
    handler=_execute_function_handler,
    required_scope="mcp:execute",
))


# list_functions
register_tool(MCPTool(
    name="list_functions",
    description="List available Functory functions. Can filter by visibility and search term.",
    parameters=[
        ToolParameter(
            name="limit",
            type=ToolInputType.INTEGER,
            description="Maximum number of functions to return (max 100)",
            required=False,
            default=50,
        ),
        ToolParameter(
            name="offset",
            type=ToolInputType.INTEGER,
            description="Number of functions to skip",
            required=False,
            default=0,
        ),
        ToolParameter(
            name="visibility",
            type=ToolInputType.STRING,
            description="Filter by visibility",
            required=False,
            default="public",
            enum=["public", "private", "tenant"],
        ),
        ToolParameter(
            name="search",
            type=ToolInputType.STRING,
            description="Search term to filter functions by name or description",
            required=False,
        ),
    ],
    handler=_list_functions_handler,
    required_scope="mcp:read",
))


# get_function_details
register_tool(MCPTool(
    name="get_function_details",
    description="Get detailed information about a specific function including its input/output schema.",
    parameters=[
        ToolParameter(
            name="function_id",
            type=ToolInputType.STRING,
            description="The ID of the function",
        ),
    ],
    handler=_get_function_details_handler,
    required_scope="mcp:read",
))


# get_run_status
register_tool(MCPTool(
    name="get_run_status",
    description="Get the current status of a function execution run.",
    parameters=[
        ToolParameter(
            name="run_id",
            type=ToolInputType.STRING,
            description="The ID of the run",
        ),
    ],
    handler=_get_run_status_handler,
    required_scope="mcp:read",
))


# get_run_logs
register_tool(MCPTool(
    name="get_run_logs",
    description="Get the execution logs from a run.",
    parameters=[
        ToolParameter(
            name="run_id",
            type=ToolInputType.STRING,
            description="The ID of the run",
        ),
        ToolParameter(
            name="limit",
            type=ToolInputType.INTEGER,
            description="Maximum number of log lines to return",
            required=False,
            default=1000,
        ),
        ToolParameter(
            name="offset",
            type=ToolInputType.INTEGER,
            description="Number of log lines to skip",
            required=False,
            default=0,
        ),
    ],
    handler=_get_run_logs_handler,
    required_scope="mcp:read",
))


# list_user_runs
register_tool(MCPTool(
    name="list_user_runs",
    description="List the authenticated user's function execution history.",
    parameters=[
        ToolParameter(
            name="limit",
            type=ToolInputType.INTEGER,
            description="Maximum number of runs to return",
            required=False,
            default=50,
        ),
        ToolParameter(
            name="offset",
            type=ToolInputType.INTEGER,
            description="Number of runs to skip",
            required=False,
            default=0,
        ),
        ToolParameter(
            name="status",
            type=ToolInputType.STRING,
            description="Filter by run status",
            required=False,
            enum=["pending", "running", "succeeded", "failed"],
        ),
        ToolParameter(
            name="function_id",
            type=ToolInputType.STRING,
            description="Filter by function ID",
            required=False,
        ),
    ],
    handler=_list_user_runs_handler,
    required_scope="mcp:read",
))


# ============================= Search Functions Tool =============================


async def _search_functions_handler(
    arguments: Dict[str, Any],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """
    Search for Functory functions using a text query.

    Searches across multiple fields: name, title, slug, description, keywords.
    Returns functions that match the query, ordered by relevance.
    """
    from sqlalchemy import or_

    query_text = arguments.get("query", "").strip()
    limit = min(arguments.get("limit", 20), 100)

    if not query_text:
        return {
            "error": "Query parameter is required",
            "functions": [],
            "total": 0,
        }

    ilike = f"%{query_text}%"

    # Build search conditions across multiple fields
    conditions = []

    # Search in name
    conditions.append(Function.name.ilike(ilike))

    # Search in description
    conditions.append(Function.description.ilike(ilike))

    # Search in slug if it exists
    if hasattr(Function, 'slug'):
        conditions.append(Function.slug.ilike(ilike))

    # Search in public_slug if it exists
    if hasattr(Function, 'public_slug'):
        conditions.append(Function.public_slug.ilike(ilike))

    # Search in title if it exists
    if hasattr(Function, 'title'):
        conditions.append(Function.title.ilike(ilike))

    # Search in display_name if it exists
    if hasattr(Function, 'display_name'):
        conditions.append(Function.display_name.ilike(ilike))

    # Build query - search public functions (includes monetized and unlisted)
    PUBLIC_VISIBILITIES = ["public", "monetized", "unlisted"]

    stmt = (
        select(Function)
        .where(Function.visibility.in_(PUBLIC_VISIBILITIES))
        .where(or_(*conditions))
        .order_by(desc(Function.created_at))
        .limit(limit)
    )

    result = await session.execute(stmt)
    functions = result.scalars().all()

    # Get total count
    count_stmt = (
        select(func.count(Function.id))
        .where(Function.visibility.in_(PUBLIC_VISIBILITIES))
        .where(or_(*conditions))
    )
    total = (await session.execute(count_stmt)).scalar_one()

    return {
        "query": query_text,
        "functions": [
            {
                "id": f.id,
                "name": f.name,
                "slug": getattr(f, 'slug', None) or getattr(f, 'public_slug', None),
                "description": f.description,
                "visibility": f.visibility,
                "keywords": f.keywords if f.keywords else [],
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in functions
        ],
        "total": total,
        "limit": limit,
    }


# search_functions - dedicated search tool for Claude
register_tool(MCPTool(
    name="search_functions",
    description="Search for Functory functions by name, description, or keywords. Use this tool to find functions that can help accomplish a task. Returns a list of matching public functions with their details and input schemas.",
    parameters=[
        ToolParameter(
            name="query",
            type=ToolInputType.STRING,
            description="Search query - can be a keyword, function name, or description of what you're looking for (e.g., 'image processing', 'text analysis', 'data conversion')",
        ),
        ToolParameter(
            name="limit",
            type=ToolInputType.INTEGER,
            description="Maximum number of results to return (max 100)",
            required=False,
            default=20,
        ),
    ],
    handler=_search_functions_handler,
    required_scope="mcp:read",
))
