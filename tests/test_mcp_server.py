# tests/test_mcp_server.py
"""
Tests for MCP server functionality.
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

# Configure pytest-asyncio
pytest_plugins = ('pytest_asyncio',)

from mcp.server import (
    MCPServer,
    MCPRequest,
    MCPResponse,
    MCPServerInfo,
    handle_jsonrpc_message,
)


class TestMCPServerInfo:
    """Tests for MCPServerInfo."""

    def test_default_capabilities(self):
        """Test default server capabilities."""
        info = MCPServerInfo()
        assert info.name == "Functory MCP Server"
        assert info.version == "1.0.0"
        assert "tools" in info.capabilities
        assert "resources" in info.capabilities

    def test_to_dict(self):
        """Test conversion to dictionary."""
        info = MCPServerInfo(name="Test", version="2.0.0")
        d = info.to_dict()
        assert d["name"] == "Test"
        assert d["version"] == "2.0.0"
        assert "protocolVersion" in d


class TestMCPRequest:
    """Tests for MCPRequest parsing."""

    def test_from_dict(self):
        """Test creating request from dict."""
        data = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "tools/list",
            "params": {"limit": 10},
        }
        req = MCPRequest.from_dict(data)
        assert req.id == "1"
        assert req.method == "tools/list"
        assert req.params == {"limit": 10}

    def test_from_dict_defaults(self):
        """Test defaults for missing fields."""
        data = {"method": "ping"}
        req = MCPRequest.from_dict(data)
        assert req.jsonrpc == "2.0"
        assert req.id is None
        assert req.params == {}


class TestMCPResponse:
    """Tests for MCPResponse."""

    def test_success_response(self):
        """Test creating success response."""
        resp = MCPResponse.success("1", {"tools": []})
        d = resp.to_dict()
        assert d["id"] == "1"
        assert d["result"] == {"tools": []}
        assert "error" not in d

    def test_error_response(self):
        """Test creating error response."""
        resp = MCPResponse.error("1", -32600, "Invalid request")
        d = resp.to_dict()
        assert d["id"] == "1"
        assert d["error"]["code"] == -32600
        assert d["error"]["message"] == "Invalid request"
        assert "result" not in d


class TestMCPServer:
    """Tests for MCPServer."""

    @pytest.fixture
    def server(self):
        """Create a test server instance."""
        return MCPServer(session_factory=MagicMock)

    @pytest.mark.asyncio
    async def test_initialize(self, server):
        """Test initialize handler."""
        req = MCPRequest(id="1", method="initialize", params={
            "protocolVersion": "2025-11-25",
            "clientInfo": {"name": "Test", "version": "1.0"},
        })

        auth = MagicMock()
        session = AsyncMock()

        resp = await server.handle_request(req, auth, session)
        assert resp.result is not None
        assert "protocolVersion" in resp.result
        assert "capabilities" in resp.result
        assert server._initialized

    @pytest.mark.asyncio
    async def test_method_not_found(self, server):
        """Test unknown method returns error."""
        server._initialized = True
        req = MCPRequest(id="1", method="unknown/method")

        auth = MagicMock()
        session = AsyncMock()

        resp = await server.handle_request(req, auth, session)
        assert resp.error_data is not None
        assert resp.error_data["code"] == MCPServer.METHOD_NOT_FOUND

    @pytest.mark.asyncio
    async def test_ping(self, server):
        """Test ping method."""
        server._initialized = True
        req = MCPRequest(id="1", method="ping")

        auth = MagicMock()
        session = AsyncMock()

        resp = await server.handle_request(req, auth, session)
        assert resp.result == {}

    @pytest.mark.asyncio
    async def test_not_initialized_error(self, server):
        """Test error when not initialized."""
        req = MCPRequest(id="1", method="tools/list")

        auth = MagicMock()
        session = AsyncMock()

        resp = await server.handle_request(req, auth, session)
        assert resp.error_data is not None
        assert "not initialized" in resp.error_data["message"].lower()


class TestJSONRPCMessage:
    """Tests for JSON-RPC message handling."""

    @pytest.mark.asyncio
    async def test_parse_error(self):
        """Test handling of invalid JSON."""
        auth = MagicMock()
        session = AsyncMock()

        result = await handle_jsonrpc_message("not valid json", auth, session)
        import json
        resp = json.loads(result)
        assert resp["error"]["code"] == -32700  # Parse error

    @pytest.mark.asyncio
    async def test_valid_message(self):
        """Test handling of valid JSON-RPC message."""
        import json

        auth = MagicMock()
        auth.has_scope = MagicMock(return_value=True)
        session = AsyncMock()

        message = json.dumps({
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {},
        })

        result = await handle_jsonrpc_message(message, auth, session)
        resp = json.loads(result)
        assert "result" in resp or "error" in resp
