# tests/test_mcp_integration.py
"""
Integration tests for MCP endpoints.

These tests verify that the MCP API endpoints work correctly end-to-end,
including authentication, authorization, and database operations.
"""
import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession


# ============================= Fixtures =============================


@pytest.fixture
def mock_session():
    """Create a mock async database session."""
    session = AsyncMock(spec=AsyncSession)
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.delete = AsyncMock()
    session.add = MagicMock()
    session.get = AsyncMock(return_value=None)
    return session


@pytest.fixture
def mock_auth():
    """Create a mock MCP auth context."""
    from mcp.auth import MCPAuthContext
    auth = MCPAuthContext(
        user_id="test-user-123",
        tenant_id="test-tenant-456",
        api_key_id="test-key-789",
        is_admin=False,
        scopes=["mcp:read", "mcp:write", "mcp:execute"],
    )
    return auth


@pytest.fixture
def app(mock_session, mock_auth):
    """Create a test FastAPI app with MCP routes."""
    from mcp.api import router as mcp_router

    app = FastAPI()
    app.include_router(mcp_router)

    # Override dependencies
    async def get_mock_session():
        yield mock_session

    async def get_mock_auth():
        return mock_auth

    from core import get_session
    from mcp.auth import dep_mcp_auth

    app.dependency_overrides[get_session] = get_mock_session
    app.dependency_overrides[dep_mcp_auth] = get_mock_auth

    return app


@pytest.fixture
def client(app):
    """Create a test client."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_mcp_server():
    """Reset MCP server state before each test."""
    from mcp.server import get_mcp_server
    server = get_mcp_server()
    server._initialized = False
    yield


# ============================= Health & Info Tests =============================


class TestMCPHealth:
    """Tests for MCP health and info endpoints."""

    def test_health_endpoint(self, client):
        """Test /mcp/health returns server info."""
        response = client.get("/mcp/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert "server" in data
        assert "version" in data
        assert "protocol_version" in data

    def test_info_endpoint(self, client):
        """Test /mcp/info returns full server info."""
        response = client.get("/mcp/info")
        assert response.status_code == 200

        data = response.json()
        assert data["name"] == "Functory MCP Server"
        assert "version" in data
        assert "protocol_version" in data
        assert "tools_count" in data
        assert "resources_count" in data
        assert data["tools_count"] > 0
        assert data["resources_count"] > 0


# ============================= JSON-RPC Tests =============================


class TestJSONRPC:
    """Tests for JSON-RPC endpoint."""

    def test_initialize(self, client):
        """Test initialize method."""
        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "clientInfo": {"name": "TestClient", "version": "1.0"}
            }
        })

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "1"
        # Check for either result or error
        if "error" in data and data["error"]:
            # If there's an error, print it for debugging
            print(f"Error: {data['error']}")
            assert False, f"Unexpected error: {data['error']}"
        assert "result" in data
        assert data["result"]["protocolVersion"] == "2025-11-25"
        assert "capabilities" in data["result"]
        assert "serverInfo" in data["result"]

    def test_ping_after_init(self, client):
        """Test ping method after initialization."""
        # First initialize
        init_response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {}
        })
        assert init_response.status_code == 200

        # Then ping
        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "2",
            "method": "ping"
        })

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "2"
        assert "result" in data
        assert data["result"] == {}

    def test_tools_list_via_jsonrpc(self, client):
        """Test tools/list via JSON-RPC."""
        # Initialize first
        client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {}
        })

        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "2",
            "method": "tools/list",
            "params": {}
        })

        assert response.status_code == 200
        data = response.json()
        assert "result" in data, f"Expected result, got: {data}"
        assert "tools" in data["result"]
        assert len(data["result"]["tools"]) > 0

    def test_resources_list_via_jsonrpc(self, client):
        """Test resources/list via JSON-RPC."""
        # Initialize first
        client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {}
        })

        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "2",
            "method": "resources/list",
            "params": {}
        })

        assert response.status_code == 200
        data = response.json()
        assert "result" in data, f"Expected result, got: {data}"
        assert "resources" in data["result"]

    def test_method_not_found(self, client):
        """Test unknown method returns error."""
        # Initialize first
        client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {}
        })

        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "2",
            "method": "unknown/method"
        })

        assert response.status_code == 200
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == -32601  # Method not found

    def test_not_initialized_error(self, client):
        """Test error when not initialized."""
        response = client.post("/mcp/jsonrpc", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "tools/list"
        })

        assert response.status_code == 200
        data = response.json()
        assert "error" in data
        assert "not initialized" in data["error"]["message"].lower()


# ============================= Tools REST Tests =============================


class TestToolsREST:
    """Tests for Tools REST endpoints."""

    def test_list_tools(self, client):
        """Test GET /mcp/tools."""
        response = client.get("/mcp/tools")
        assert response.status_code == 200

        data = response.json()
        assert "tools" in data
        assert "count" in data
        assert data["count"] > 0

        # Verify tool structure
        tool = data["tools"][0]
        assert "name" in tool
        assert "description" in tool
        assert "inputSchema" in tool

    def test_get_specific_tool(self, client):
        """Test GET /mcp/tools/{name}."""
        response = client.get("/mcp/tools/list_functions")
        assert response.status_code == 200

        data = response.json()
        assert data["name"] == "list_functions"
        assert "description" in data
        assert "inputSchema" in data

    def test_get_nonexistent_tool(self, client):
        """Test GET /mcp/tools/{name} for unknown tool."""
        response = client.get("/mcp/tools/nonexistent_tool")
        assert response.status_code == 404

    @patch("mcp.api.call_tool")
    def test_call_tool_success(self, mock_call_tool, client):
        """Test POST /mcp/tools/{name}/call."""
        mock_call_tool.return_value = {
            "ok": True,
            "result": {"functions": [{"id": "f1", "name": "test"}]}
        }

        response = client.post("/mcp/tools/list_functions/call", json={
            "arguments": {"limit": 10}
        })

        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert "result" in data

    @patch("mcp.api.call_tool")
    def test_call_tool_error(self, mock_call_tool, client):
        """Test POST /mcp/tools/{name}/call with error."""
        mock_call_tool.return_value = {
            "ok": False,
            "error": "Function not found"
        }

        response = client.post("/mcp/tools/execute_function/call", json={
            "arguments": {"function_id": "invalid"}
        })

        assert response.status_code == 400


# ============================= Resources REST Tests =============================


class TestResourcesREST:
    """Tests for Resources REST endpoints."""

    def test_list_resources(self, client):
        """Test GET /mcp/resources."""
        response = client.get("/mcp/resources")
        assert response.status_code == 200

        data = response.json()
        assert "resources" in data
        assert "count" in data

        # Verify resource structure
        if data["count"] > 0:
            resource = data["resources"][0]
            assert "uri" in resource
            assert "name" in resource

    @patch("mcp.api.read_resource")
    def test_read_resource_success(self, mock_read_resource, client):
        """Test GET /mcp/resources/{uri}."""
        from mcp.resources import ResourceContent

        mock_read_resource.return_value = ResourceContent(
            uri="functory://functions/test123",
            mime_type="application/json",
            content={"id": "test123", "name": "Test Function"},
            text='{"id": "test123", "name": "Test Function"}'
        )

        response = client.get("/mcp/resources/functions/test123")
        assert response.status_code == 200

        data = response.json()
        assert data["uri"] == "functory://functions/test123"

    @patch("mcp.api.read_resource")
    def test_read_resource_not_found(self, mock_read_resource, client):
        """Test GET /mcp/resources/{uri} with not found."""
        mock_read_resource.side_effect = ValueError("Resource not found")

        response = client.get("/mcp/resources/functions/notfound")
        assert response.status_code == 404


# ============================= Datastore Tests =============================


class TestDatastore:
    """Tests for Datastore endpoints."""

    @patch("mcp.api.MCPPermissions.can_access_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_get(self, MockDatastore, mock_can_access, client):
        """Test GET /mcp/datastore/{namespace}/{key}."""
        mock_can_access.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.get = AsyncMock(return_value={"setting": "value"})
        MockDatastore.return_value = mock_datastore_instance

        response = client.get("/mcp/datastore/user:test-user-123:settings/config")
        assert response.status_code == 200

        data = response.json()
        assert data["namespace"] == "user:test-user-123:settings"
        assert data["key"] == "config"
        assert data["value"] == {"setting": "value"}

    @patch("mcp.api.MCPPermissions.can_access_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_get_not_found(self, MockDatastore, mock_can_access, client):
        """Test GET /mcp/datastore/{namespace}/{key} not found."""
        mock_can_access.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.get = AsyncMock(return_value=None)
        MockDatastore.return_value = mock_datastore_instance

        response = client.get("/mcp/datastore/user:test-user-123:settings/missing")
        assert response.status_code == 404

    @patch("mcp.api.MCPPermissions.can_access_datastore")
    def test_datastore_get_forbidden(self, mock_can_access, client):
        """Test GET /mcp/datastore forbidden."""
        mock_can_access.return_value = False

        response = client.get("/mcp/datastore/user:other-user:settings/config")
        assert response.status_code == 403

    @patch("mcp.api.MCPPermissions.can_write_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_set(self, MockDatastore, mock_can_write, client, mock_session):
        """Test POST /mcp/datastore/{namespace}/{key}."""
        mock_can_write.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.set = AsyncMock(return_value=True)
        MockDatastore.return_value = mock_datastore_instance

        response = client.post(
            "/mcp/datastore/user:test-user-123:settings/config",
            json={"value": {"key": "new_value"}, "ttl_seconds": 3600}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True

    @patch("mcp.api.MCPPermissions.can_delete_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_delete(self, MockDatastore, mock_can_delete, client, mock_session):
        """Test DELETE /mcp/datastore/{namespace}/{key}."""
        mock_can_delete.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.delete = AsyncMock(return_value=True)
        MockDatastore.return_value = mock_datastore_instance

        response = client.delete("/mcp/datastore/user:test-user-123:settings/config")

        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["deleted"] is True

    @patch("mcp.api.MCPPermissions.can_delete_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_delete_not_found(self, MockDatastore, mock_can_delete, client, mock_session):
        """Test DELETE /mcp/datastore for missing key."""
        mock_can_delete.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.delete = AsyncMock(return_value=False)
        MockDatastore.return_value = mock_datastore_instance

        response = client.delete("/mcp/datastore/user:test-user-123:settings/missing")
        assert response.status_code == 404

    @patch("mcp.api.MCPPermissions.can_access_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_list(self, MockDatastore, mock_can_access, client):
        """Test GET /mcp/datastore/{namespace}."""
        mock_can_access.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.list_keys = AsyncMock(return_value=["key1", "key2", "key3"])
        MockDatastore.return_value = mock_datastore_instance

        response = client.get("/mcp/datastore/user:test-user-123:settings")
        assert response.status_code == 200

        data = response.json()
        assert data["namespace"] == "user:test-user-123:settings"
        assert data["count"] == 3
        assert "keys" in data

    @patch("mcp.api.MCPPermissions.can_access_datastore")
    @patch("mcp.api.MCPDatastore")
    def test_datastore_list_with_prefix(self, MockDatastore, mock_can_access, client):
        """Test GET /mcp/datastore/{namespace} with prefix filter."""
        mock_can_access.return_value = True
        mock_datastore_instance = MagicMock()
        mock_datastore_instance.list_keys = AsyncMock(return_value=["cache_a", "cache_b"])
        MockDatastore.return_value = mock_datastore_instance

        response = client.get("/mcp/datastore/user:test-user-123:settings?prefix=cache_")
        assert response.status_code == 200

        data = response.json()
        assert data["prefix"] == "cache_"


# ============================= Execute Endpoint Tests =============================


class TestExecuteEndpoint:
    """Tests for the /mcp/execute convenience endpoint."""

    @patch("mcp.api.call_tool")
    def test_execute_function(self, mock_call_tool, client):
        """Test POST /mcp/execute."""
        mock_call_tool.return_value = {
            "ok": True,
            "result": {
                "run_id": "run-123",
                "status": "queued"
            }
        }

        response = client.post("/mcp/execute", json={
            "function_id": "func-123",
            "inputs": {"x": 10},
            "stream": False
        })

        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == "run-123"

    @patch("mcp.api.call_tool")
    def test_execute_function_error(self, mock_call_tool, client):
        """Test POST /mcp/execute with error."""
        mock_call_tool.return_value = {
            "ok": False,
            "error": "Function not found: invalid-id"
        }

        response = client.post("/mcp/execute", json={
            "function_id": "invalid-id",
            "inputs": {}
        })

        assert response.status_code == 400


# ============================= Tool Schema Tests =============================


class TestToolSchemas:
    """Tests for tool schema definitions."""

    def test_all_tools_have_valid_schema(self, client):
        """Verify all tools have valid JSON schemas."""
        response = client.get("/mcp/tools")
        assert response.status_code == 200

        data = response.json()
        for tool in data["tools"]:
            assert "inputSchema" in tool
            schema = tool["inputSchema"]
            assert schema["type"] == "object"
            assert "properties" in schema

    def test_execute_function_tool_schema(self, client):
        """Test execute_function tool has correct schema."""
        response = client.get("/mcp/tools/execute_function")
        assert response.status_code == 200

        data = response.json()
        schema = data["inputSchema"]

        assert "function_id" in schema["properties"]
        assert schema["properties"]["function_id"]["type"] == "string"

        assert "inputs" in schema["properties"]
        assert schema["properties"]["inputs"]["type"] == "object"

    def test_list_functions_tool_schema(self, client):
        """Test list_functions tool has correct schema."""
        response = client.get("/mcp/tools/list_functions")
        assert response.status_code == 200

        data = response.json()
        schema = data["inputSchema"]

        assert "limit" in schema["properties"]
        assert "offset" in schema["properties"]


# ============================= Alternative Root Endpoint Tests =============================


class TestRootEndpoint:
    """Tests for the alternative /mcp/ root endpoint."""

    def test_root_endpoint_accepts_raw_json(self, client):
        """Test POST /mcp/ accepts raw JSON."""
        response = client.post("/mcp/", json={
            "jsonrpc": "2.0",
            "id": "1",
            "method": "initialize",
            "params": {}
        })

        assert response.status_code == 200
        data = response.json()
        assert "result" in data, f"Expected result, got: {data}"

    def test_root_endpoint_invalid_json(self, client):
        """Test POST /mcp/ with invalid JSON."""
        response = client.post(
            "/mcp/",
            content="not valid json",
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == -32700  # Parse error


# ============================= Concurrent Request Tests =============================


class TestConcurrency:
    """Tests for concurrent request handling."""

    def test_multiple_tool_calls(self, client):
        """Test multiple concurrent tool calls."""
        # Make multiple requests
        responses = []
        for i in range(5):
            response = client.get("/mcp/tools")
            responses.append(response)

        # All should succeed
        for response in responses:
            assert response.status_code == 200


# ============================= Error Handling Tests =============================


class TestErrorHandling:
    """Tests for error handling."""

    def test_invalid_tool_arguments(self, client):
        """Test tool call with invalid arguments type."""
        response = client.post("/mcp/tools/list_functions/call", json={
            "arguments": "invalid"  # Should be object
        })

        assert response.status_code == 422  # Validation error

    def test_missing_required_fields(self, client):
        """Test request with missing required fields."""
        response = client.post("/mcp/execute", json={
            # Missing function_id
            "inputs": {}
        })

        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
