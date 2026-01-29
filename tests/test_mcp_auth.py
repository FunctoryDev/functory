# tests/test_mcp_auth.py
"""
Tests for MCP authentication functionality.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from mcp.auth import (
    MCPAuthContext,
    require_scope,
)


class TestMCPAuthContext:
    """Tests for MCPAuthContext."""

    def test_default_scopes(self):
        """Test default scopes are set."""
        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
        )
        assert "mcp:read" in ctx.scopes
        assert "mcp:execute" in ctx.scopes

    def test_has_scope(self):
        """Test scope checking."""
        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read", "mcp:execute"],
        )

        assert ctx.has_scope("mcp:read") is True
        assert ctx.has_scope("mcp:execute") is True
        assert ctx.has_scope("mcp:admin") is False

    def test_admin_has_all_scopes(self):
        """Test admin scope grants all permissions."""
        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:admin"],
        )

        # Admin scope should grant any scope
        assert ctx.has_scope("mcp:read") is True
        assert ctx.has_scope("mcp:execute") is True
        assert ctx.has_scope("mcp:write") is True
        assert ctx.has_scope("mcp:admin") is True

    def test_can_execute(self):
        """Test execute permission check."""
        ctx_with_execute = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:execute"],
        )
        ctx_without_execute = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read"],
        )

        assert ctx_with_execute.can_execute() is True
        assert ctx_without_execute.can_execute() is False

    def test_can_read(self):
        """Test read permission check."""
        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read"],
        )

        assert ctx.can_read() is True

    def test_can_write(self):
        """Test write permission check."""
        ctx_with_write = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:write"],
        )
        ctx_without_write = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read"],
        )

        assert ctx_with_write.can_write() is True
        assert ctx_without_write.can_write() is False

    def test_with_api_key(self):
        """Test context with API key."""
        api_key = MagicMock()
        api_key.id = "key123"

        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            api_key_id="key123",
            api_key=api_key,
        )

        assert ctx.api_key_id == "key123"
        assert ctx.api_key is api_key

    def test_with_user(self):
        """Test context with user object."""
        user = MagicMock()
        user.id = "user123"
        user.is_admin = True

        ctx = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            user=user,
            is_admin=True,
        )

        assert ctx.user is user
        assert ctx.is_admin is True


class TestRequireScope:
    """Tests for require_scope dependency factory."""

    @pytest.mark.asyncio
    async def test_scope_granted(self):
        """Test when required scope is granted."""
        from fastapi import HTTPException

        # Create the dependency
        check_read = require_scope("mcp:read")

        # Create auth context with the scope
        auth = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read"],
        )

        # Should not raise
        result = await check_read(auth=auth)
        assert result is auth

    @pytest.mark.asyncio
    async def test_scope_denied(self):
        """Test when required scope is not granted."""
        from fastapi import HTTPException

        # Create the dependency
        check_admin = require_scope("mcp:admin")

        # Create auth context without the scope
        auth = MCPAuthContext(
            user_id="user123",
            tenant_id="tenant456",
            scopes=["mcp:read"],
        )

        # Should raise HTTPException
        with pytest.raises(HTTPException) as exc_info:
            await check_admin(auth=auth)

        assert exc_info.value.status_code == 403
        assert "mcp:admin" in str(exc_info.value.detail)
