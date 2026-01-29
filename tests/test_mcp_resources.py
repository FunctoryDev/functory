# tests/test_mcp_resources.py
"""
Tests for MCP resources functionality.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from mcp.resources import (
    MCPResource,
    ResourceContent,
    RESOURCES_REGISTRY,
    register_resource,
    get_resource,
    list_resources,
    find_resource_for_uri,
    read_resource,
)


class TestMCPResource:
    """Tests for MCPResource."""

    def test_uri_pattern_matching(self):
        """Test URI pattern matching."""
        resource = MCPResource(
            uri_template="functory://functions/{id}",
            name="Function",
            description="A function",
        )

        # Should match
        params = resource.matches("functory://functions/abc123")
        assert params is not None
        assert params["id"] == "abc123"

        # Should not match
        params = resource.matches("functory://runs/abc123")
        assert params is None

    def test_uri_pattern_multiple_params(self):
        """Test URI pattern with multiple parameters."""
        resource = MCPResource(
            uri_template="functory://datastore/{namespace}/{key}",
            name="Datastore",
            description="Datastore entry",
        )

        params = resource.matches("functory://datastore/user:123/settings")
        assert params is not None
        assert params["namespace"] == "user:123"
        assert params["key"] == "settings"

    def test_to_mcp_schema(self):
        """Test conversion to MCP schema format."""
        resource = MCPResource(
            uri_template="functory://functions/{id}",
            name="Function",
            description="Function details",
            mime_type="application/json",
        )
        schema = resource.to_mcp_schema()

        assert schema["uri"] == "functory://functions/{id}"
        assert schema["name"] == "Function"
        assert schema["description"] == "Function details"
        assert schema["mimeType"] == "application/json"


class TestResourceContent:
    """Tests for ResourceContent."""

    def test_to_dict_with_text(self):
        """Test conversion with text content."""
        content = ResourceContent(
            uri="functory://test",
            mime_type="text/plain",
            content="Hello World",
            text="Hello World",
        )
        d = content.to_dict()

        assert d["uri"] == "functory://test"
        assert d["mimeType"] == "text/plain"
        assert d["text"] == "Hello World"

    def test_to_dict_with_json(self):
        """Test conversion with JSON content."""
        content = ResourceContent(
            uri="functory://test",
            mime_type="application/json",
            content={"key": "value"},
        )
        d = content.to_dict()

        assert d["uri"] == "functory://test"
        assert d["mimeType"] == "application/json"
        assert "key" in d["text"]

    def test_to_dict_with_blob(self):
        """Test conversion with binary content."""
        content = ResourceContent(
            uri="functory://test",
            mime_type="application/octet-stream",
            content=None,
            blob=b"binary data",
        )
        d = content.to_dict()

        assert d["uri"] == "functory://test"
        assert "blob" in d
        # Should be base64 encoded
        import base64
        decoded = base64.b64decode(d["blob"])
        assert decoded == b"binary data"


class TestResourceRegistry:
    """Tests for resource registry functions."""

    def test_list_resources(self):
        """Test listing registered resources."""
        resources = list_resources()
        assert len(resources) > 0

        # Should have standard resources
        uris = [r.uri_template for r in resources]
        assert "functory://functions/{id}" in uris
        assert "functory://runs/{id}" in uris
        assert "functory://datastore/{namespace}/{key}" in uris

    def test_get_resource(self):
        """Test getting resource by URI template."""
        resource = get_resource("functory://functions/{id}")
        assert resource is not None
        assert resource.name == "Function"

    def test_get_nonexistent_resource(self):
        """Test getting non-existent resource."""
        resource = get_resource("functory://nonexistent/{id}")
        assert resource is None


class TestFindResourceForUri:
    """Tests for find_resource_for_uri function."""

    def test_find_function_resource(self):
        """Test finding function resource."""
        result = find_resource_for_uri("functory://functions/abc123")
        assert result is not None

        resource, params = result
        assert resource.name == "Function"
        assert params["id"] == "abc123"

    def test_find_run_resource(self):
        """Test finding run resource."""
        result = find_resource_for_uri("functory://runs/xyz789")
        assert result is not None

        resource, params = result
        assert resource.name == "Run"
        assert params["id"] == "xyz789"

    def test_find_datastore_resource(self):
        """Test finding datastore resource."""
        result = find_resource_for_uri("functory://datastore/user:123/settings")
        assert result is not None

        resource, params = result
        assert resource.name == "Datastore Entry"
        assert params["namespace"] == "user:123"
        assert params["key"] == "settings"

    def test_find_nonexistent_resource(self):
        """Test finding non-existent resource."""
        result = find_resource_for_uri("functory://nonexistent/abc")
        assert result is None


class TestReadResource:
    """Tests for read_resource function."""

    @pytest.mark.asyncio
    async def test_read_nonexistent_uri(self):
        """Test reading non-existent URI."""
        auth = MagicMock()
        session = AsyncMock()

        with pytest.raises(ValueError) as exc_info:
            await read_resource("functory://nonexistent/abc", auth, session)
        assert "No resource found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_read_without_auth(self):
        """Test reading resource without auth when required."""
        session = AsyncMock()

        # Most resources require auth
        with pytest.raises(PermissionError):
            await read_resource("functory://functions/abc123", None, session)
