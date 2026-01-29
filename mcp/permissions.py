# mcp/permissions.py
"""
MCP Permissions System.

Defines fine-grained access control for MCP resources and tools.
Integrates with Functory's multi-tenant architecture.
"""
from __future__ import annotations

from typing import Optional, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    Function,
    Run,
    FileAsset,
    User,
    ApiKey,
)
from mcp.auth import MCPAuthContext


class MCPPermissions:
    """
    Permission checker for MCP operations.

    All methods are static and async for use in FastAPI dependencies.
    """

    # ============================= Functions =============================

    @staticmethod
    async def can_execute_function(
        session: AsyncSession,
        auth: MCPAuthContext,
        function_id: str,
    ) -> bool:
        """
        Check if user can execute a function.

        Allowed if:
        - Function is public
        - User is the function creator
        - User has admin rights
        """
        if auth.is_admin:
            return True

        func = await session.get(Function, function_id)
        if not func:
            return False

        # Public functions are executable by anyone
        if func.visibility == "public":
            return True

        # Creator can always execute their own functions
        if func.created_by == auth.user_id:
            return True

        # Same tenant with visibility "tenant"
        if func.visibility == "tenant" and func.tenant_id == auth.tenant_id:
            return True

        return False

    @staticmethod
    async def can_view_function(
        session: AsyncSession,
        auth: MCPAuthContext,
        function_id: str,
    ) -> bool:
        """
        Check if user can view function details.

        Similar to can_execute but slightly more permissive.
        """
        if auth.is_admin:
            return True

        func = await session.get(Function, function_id)
        if not func:
            return False

        # Public functions
        if func.visibility == "public":
            return True

        # Creator
        if func.created_by == auth.user_id:
            return True

        # Same tenant
        if func.tenant_id == auth.tenant_id:
            return True

        return False

    @staticmethod
    async def can_modify_function(
        session: AsyncSession,
        auth: MCPAuthContext,
        function_id: str,
    ) -> bool:
        """
        Check if user can modify a function.

        Only creator or admin can modify.
        """
        if auth.is_admin:
            return True

        func = await session.get(Function, function_id)
        if not func:
            return False

        return func.created_by == auth.user_id

    # ============================= Runs =============================

    @staticmethod
    async def can_view_run(
        session: AsyncSession,
        auth: MCPAuthContext,
        run_id: str,
    ) -> bool:
        """
        Check if user can view run details.

        Allowed if:
        - User initiated the run (via their API key)
        - User owns the function being run
        - Admin
        """
        if auth.is_admin:
            return True

        run = await session.get(Run, run_id)
        if not run:
            return False

        # Check if user's API key was used
        if run.api_key_id == auth.api_key_id:
            return True

        # Check if user owns the API key used
        if run.api_key_id and auth.user_id:
            api_key = await session.get(ApiKey, run.api_key_id)
            if api_key and api_key.user_id == auth.user_id:
                return True

        # Check if user owns the function
        if run.function_id:
            func = await session.get(Function, run.function_id)
            if func and func.created_by == auth.user_id:
                return True

        # Same tenant
        if run.tenant_id == auth.tenant_id:
            return True

        return False

    @staticmethod
    async def can_list_runs(
        auth: MCPAuthContext,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Check if user can list runs.

        - Users can list their own runs
        - Admins can list any user's runs
        """
        if auth.is_admin:
            return True

        # If no user_id specified, can list own runs
        if not user_id:
            return True

        # Can only list own runs
        return user_id == auth.user_id

    # ============================= Datastore =============================

    @staticmethod
    async def can_access_datastore(
        auth: MCPAuthContext,
        namespace: str,
    ) -> bool:
        """
        Check if user can access a datastore namespace.

        Namespace format:
        - "user:{user_id}:*" - User's private namespace
        - "function:{function_id}:*" - Function's namespace
        - "public:*" - Public namespace (read-only for non-owners)
        """
        if auth.is_admin:
            return True

        # User's own namespace
        if namespace.startswith(f"user:{auth.user_id}:"):
            return True

        # Public namespace (read access)
        if namespace.startswith("public:"):
            return True

        # Function namespace - need to check function ownership
        # This requires a session, so we return True here and check in the actual operation
        if namespace.startswith("function:"):
            return True  # Will be checked with session in actual operation

        return False

    @staticmethod
    async def can_write_datastore(
        session: AsyncSession,
        auth: MCPAuthContext,
        namespace: str,
    ) -> bool:
        """
        Check if user can write to a datastore namespace.
        """
        if auth.is_admin:
            return True

        # User's own namespace
        if namespace.startswith(f"user:{auth.user_id}:"):
            return auth.can_write()

        # Function namespace - check if user owns the function
        if namespace.startswith("function:"):
            parts = namespace.split(":")
            if len(parts) >= 2:
                function_id = parts[1]
                func = await session.get(Function, function_id)
                if func and func.created_by == auth.user_id:
                    return auth.can_write()

        return False

    @staticmethod
    async def can_delete_datastore(
        session: AsyncSession,
        auth: MCPAuthContext,
        namespace: str,
    ) -> bool:
        """
        Check if user can delete from a datastore namespace.
        Same rules as write.
        """
        return await MCPPermissions.can_write_datastore(session, auth, namespace)

    # ============================= Files =============================

    @staticmethod
    async def can_access_file(
        session: AsyncSession,
        auth: MCPAuthContext,
        file_id: str,
    ) -> bool:
        """
        Check if user can access a file.
        """
        if auth.is_admin:
            return True

        file = await session.get(FileAsset, file_id)
        if not file:
            return False

        # Public files
        if file.visibility == "public":
            return True

        # User's own files
        if file.user_id == auth.user_id:
            return True

        # Same tenant
        if file.tenant_id == auth.tenant_id:
            return True

        return False

    # ============================= SaaS =============================

    @staticmethod
    async def can_manage_saas(
        session: AsyncSession,
        auth: MCPAuthContext,
        function_id: str,
    ) -> bool:
        """
        Check if user can create/manage SaaS for a function.

        Only function owner can create SaaS.
        """
        return await MCPPermissions.can_modify_function(session, auth, function_id)

    # ============================= Utility Methods =============================

    @staticmethod
    def get_user_namespaces(auth: MCPAuthContext) -> List[str]:
        """
        Get all namespaces a user has access to.
        """
        namespaces = [
            f"user:{auth.user_id}:*",
            "public:*",
        ]

        if auth.is_admin:
            namespaces.append("*")

        return namespaces

    @staticmethod
    async def filter_functions_for_user(
        session: AsyncSession,
        auth: MCPAuthContext,
        function_ids: List[str],
    ) -> List[str]:
        """
        Filter a list of function IDs to only those the user can access.
        """
        if auth.is_admin:
            return function_ids

        accessible = []
        for fid in function_ids:
            if await MCPPermissions.can_view_function(session, auth, fid):
                accessible.append(fid)

        return accessible

    @staticmethod
    async def filter_runs_for_user(
        session: AsyncSession,
        auth: MCPAuthContext,
        run_ids: List[str],
    ) -> List[str]:
        """
        Filter a list of run IDs to only those the user can access.
        """
        if auth.is_admin:
            return run_ids

        accessible = []
        for rid in run_ids:
            if await MCPPermissions.can_view_run(session, auth, rid):
                accessible.append(rid)

        return accessible
