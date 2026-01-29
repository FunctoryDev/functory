# mcp/resources.py
"""
MCP Resources Definitions.

Resources are data sources exposed by the MCP server that clients can read.
Each resource has a URI template, description, and read handler.

Functory MCP Resources:
- functory://functions/{id} - Function details and metadata
- functory://runs/{id} - Run details and result
- functory://datastore/{namespace}/{key} - Key-value datastore
- functory://files/{id} - File assets
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Pattern

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    Function,
    Run,
    FileAsset,
)
from mcp.auth import MCPAuthContext
from mcp.permissions import MCPPermissions


@dataclass
class MCPResource:
    """
    Definition of an MCP resource.

    Follows the MCP specification for resource definition.
    """
    uri_template: str
    name: str
    description: str
    mime_type: str = "application/json"
    handler: Optional[Callable] = None
    requires_auth: bool = True
    _uri_pattern: Optional[Pattern] = field(default=None, init=False, repr=False)

    def __post_init__(self):
        """Compile URI template into regex pattern."""
        # Convert URI template to regex
        # e.g., "functory://functions/{id}" -> "functory://functions/(?P<id>[^/]+)"
        pattern = self.uri_template
        pattern = re.sub(r'\{(\w+)\}', r'(?P<\1>[^/]+)', pattern)
        pattern = f"^{pattern}$"
        self._uri_pattern = re.compile(pattern)

    def matches(self, uri: str) -> Optional[Dict[str, str]]:
        """
        Check if a URI matches this resource template.

        Returns extracted parameters if match, None otherwise.
        """
        match = self._uri_pattern.match(uri)
        if match:
            return match.groupdict()
        return None

    def to_mcp_schema(self) -> Dict[str, Any]:
        """Convert to MCP resource schema format."""
        return {
            "uri": self.uri_template,
            "name": self.name,
            "description": self.description,
            "mimeType": self.mime_type,
        }


@dataclass
class ResourceContent:
    """Content returned from a resource read."""
    uri: str
    mime_type: str
    content: Any
    text: Optional[str] = None
    blob: Optional[bytes] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        result = {
            "uri": self.uri,
            "mimeType": self.mime_type,
        }
        if self.text is not None:
            result["text"] = self.text
        elif self.blob is not None:
            import base64
            result["blob"] = base64.b64encode(self.blob).decode("utf-8")
        elif self.content is not None:
            if isinstance(self.content, (dict, list)):
                result["text"] = json.dumps(self.content, ensure_ascii=False, indent=2)
            else:
                result["text"] = str(self.content)
        return result


# ============================= Resource Registry =============================

RESOURCES_REGISTRY: Dict[str, MCPResource] = {}


def register_resource(resource: MCPResource) -> MCPResource:
    """Register a resource in the global registry."""
    RESOURCES_REGISTRY[resource.uri_template] = resource
    return resource


def get_resource(uri_template: str) -> Optional[MCPResource]:
    """Get a resource by its URI template."""
    return RESOURCES_REGISTRY.get(uri_template)


def list_resources() -> List[MCPResource]:
    """List all registered resources."""
    return list(RESOURCES_REGISTRY.values())


def find_resource_for_uri(uri: str) -> Optional[tuple[MCPResource, Dict[str, str]]]:
    """
    Find the resource that matches a URI.

    Returns (resource, params) tuple or None.
    """
    for resource in RESOURCES_REGISTRY.values():
        params = resource.matches(uri)
        if params is not None:
            return resource, params
    return None


async def read_resource(
    uri: str,
    auth: MCPAuthContext,
    session: AsyncSession,
) -> ResourceContent:
    """
    Read a resource by URI.

    Returns ResourceContent or raises an error.
    """
    result = find_resource_for_uri(uri)
    if not result:
        raise ValueError(f"No resource found for URI: {uri}")

    resource, params = result

    # Check authentication
    if resource.requires_auth and not auth:
        raise PermissionError("Authentication required for this resource")

    # Call handler
    if resource.handler:
        content = await resource.handler(
            uri=uri,
            params=params,
            auth=auth,
            session=session,
        )
        return ResourceContent(
            uri=uri,
            mime_type=resource.mime_type,
            content=content,
        )
    else:
        raise NotImplementedError(f"Resource '{resource.name}' has no handler")


# ============================= Resource Handlers =============================


async def _function_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://functions/{id}"""
    function_id = params.get("id")

    if not function_id:
        raise ValueError("Function ID is required")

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
        "code_preview": func.code[:500] if func.code else None,  # Preview only
    }


async def _run_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://runs/{id}"""
    run_id = params.get("id")

    if not run_id:
        raise ValueError("Run ID is required")

    # Check permission
    if not await MCPPermissions.can_view_run(session, auth, run_id):
        raise PermissionError(f"Not authorized to view run {run_id}")

    run = await session.get(Run, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")

    result = {
        "run_id": run.id,
        "function_id": run.function_id,
        "status": run.status,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "billed_seconds": run.billed_seconds,
        "billed_tokens": run.billed_tokens,
        "error": run.error,
        "parameters": run.parameters,
    }

    # Include result if completed
    if run.status == "succeeded" and hasattr(run, "result"):
        result["result"] = run.result

    return result


async def _datastore_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://datastore/{namespace}/{key}"""
    namespace = params.get("namespace")
    key = params.get("key")

    if not namespace or not key:
        raise ValueError("Namespace and key are required")

    # Check permission
    if not await MCPPermissions.can_access_datastore(auth, namespace):
        raise PermissionError(f"Not authorized to access datastore namespace: {namespace}")

    # Import datastore and get value
    from mcp.datastore import MCPDatastore

    datastore = MCPDatastore(session)
    value = await datastore.get(namespace, key, auth.user_id)

    if value is None:
        raise ValueError(f"Key '{key}' not found in namespace '{namespace}'")

    return {
        "namespace": namespace,
        "key": key,
        "value": value,
    }


async def _file_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://files/{id}"""
    file_id = params.get("id")

    if not file_id:
        raise ValueError("File ID is required")

    # Check permission
    if not await MCPPermissions.can_access_file(session, auth, file_id):
        raise PermissionError(f"Not authorized to access file {file_id}")

    file = await session.get(FileAsset, file_id)
    if not file:
        raise ValueError(f"File {file_id} not found")

    return {
        "id": file.id,
        "name": file.name,
        "mime_type": file.mime_type,
        "size": file.size,
        "visibility": file.visibility,
        "created_at": file.created_at.isoformat() if file.created_at else None,
        "download_url": f"/gateway/files/{file.id}/download",
    }


async def _functions_list_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://functions (list all)"""
    from sqlalchemy import select, desc, func as sqlfunc

    visibility = params.get("visibility", "public")
    limit = min(int(params.get("limit", "50")), 100)

    query = select(Function).where(Function.visibility == visibility)

    if visibility != "public":
        query = query.where(Function.tenant_id == auth.tenant_id)

    query = query.order_by(desc(Function.updated_at)).limit(limit)

    result = await session.execute(query)
    functions = result.scalars().all()

    return {
        "functions": [
            {
                "id": f.id,
                "name": f.name,
                "description": f.description,
                "uri": f"functory://functions/{f.id}",
            }
            for f in functions
        ],
        "count": len(functions),
    }


async def _runs_list_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://runs (list user's runs)"""
    from sqlalchemy import select, desc

    limit = min(int(params.get("limit", "50")), 100)

    query = select(Run).where(Run.tenant_id == auth.tenant_id)

    if auth.api_key_id:
        query = query.where(Run.api_key_id == auth.api_key_id)

    query = query.order_by(desc(Run.created_at)).limit(limit)

    result = await session.execute(query)
    runs = result.scalars().all()

    return {
        "runs": [
            {
                "run_id": r.id,
                "function_id": r.function_id,
                "status": r.status,
                "uri": f"functory://runs/{r.id}",
            }
            for r in runs
        ],
        "count": len(runs),
    }


async def _datastore_list_resource_handler(
    uri: str,
    params: Dict[str, str],
    auth: MCPAuthContext,
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handler for functory://datastore/{namespace} (list keys)"""
    namespace = params.get("namespace")

    if not namespace:
        raise ValueError("Namespace is required")

    # Check permission
    if not await MCPPermissions.can_access_datastore(auth, namespace):
        raise PermissionError(f"Not authorized to access datastore namespace: {namespace}")

    # Import datastore and list keys
    from mcp.datastore import MCPDatastore

    datastore = MCPDatastore(session)
    keys = await datastore.list_keys(namespace, auth.user_id)

    return {
        "namespace": namespace,
        "keys": keys,
        "count": len(keys),
    }


# ============================= Register Resources =============================


# Single function
register_resource(MCPResource(
    uri_template="functory://functions/{id}",
    name="Function",
    description="Details of a Functory function including input/output schema",
    handler=_function_resource_handler,
))


# Functions list
register_resource(MCPResource(
    uri_template="functory://functions",
    name="Functions List",
    description="List of available Functory functions",
    handler=_functions_list_resource_handler,
))


# Single run
register_resource(MCPResource(
    uri_template="functory://runs/{id}",
    name="Run",
    description="Details of a function execution run including status and result",
    handler=_run_resource_handler,
))


# Runs list
register_resource(MCPResource(
    uri_template="functory://runs",
    name="Runs List",
    description="List of user's function execution runs",
    handler=_runs_list_resource_handler,
))


# Datastore key
register_resource(MCPResource(
    uri_template="functory://datastore/{namespace}/{key}",
    name="Datastore Entry",
    description="Read a key-value pair from the Functory datastore",
    handler=_datastore_resource_handler,
))


# Datastore namespace (list keys)
register_resource(MCPResource(
    uri_template="functory://datastore/{namespace}",
    name="Datastore Namespace",
    description="List keys in a Functory datastore namespace",
    handler=_datastore_list_resource_handler,
))


# File asset
register_resource(MCPResource(
    uri_template="functory://files/{id}",
    name="File",
    description="File asset metadata and download URL",
    handler=_file_resource_handler,
))
