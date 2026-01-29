# tests/test_mcp_tools.py
"""
Tests for MCP tools functionality.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from mcp.tools import (
    MCPTool,
    ToolParameter,
    ToolInputType,
    TOOLS_REGISTRY,
    register_tool,
    get_tool,
    list_tools,
    call_tool,
)


class TestToolParameter:
    """Tests for ToolParameter."""

    def test_to_json_schema(self):
        """Test conversion to JSON Schema."""
        param = ToolParameter(
            name="limit",
            type=ToolInputType.INTEGER,
            description="Maximum items",
            default=50,
        )
        schema = param.to_json_schema()
        assert schema["type"] == "integer"
        assert schema["description"] == "Maximum items"
        assert schema["default"] == 50

    def test_to_json_schema_with_enum(self):
        """Test JSON Schema with enum values."""
        param = ToolParameter(
            name="visibility",
            type=ToolInputType.STRING,
            description="Visibility level",
            enum=["public", "private", "tenant"],
        )
        schema = param.to_json_schema()
        assert schema["enum"] == ["public", "private", "tenant"]


class TestMCPTool:
    """Tests for MCPTool."""

    def test_to_mcp_schema(self):
        """Test conversion to MCP schema format."""
        tool = MCPTool(
            name="test_tool",
            description="A test tool",
            parameters=[
                ToolParameter(
                    name="input",
                    type=ToolInputType.STRING,
                    description="Input text",
                    required=True,
                ),
                ToolParameter(
                    name="count",
                    type=ToolInputType.INTEGER,
                    description="Count",
                    required=False,
                    default=10,
                ),
            ],
        )
        schema = tool.to_mcp_schema()

        assert schema["name"] == "test_tool"
        assert schema["description"] == "A test tool"
        assert "inputSchema" in schema
        assert schema["inputSchema"]["type"] == "object"
        assert "input" in schema["inputSchema"]["properties"]
        assert "count" in schema["inputSchema"]["properties"]
        assert "input" in schema["inputSchema"]["required"]
        assert "count" not in schema["inputSchema"]["required"]


class TestToolRegistry:
    """Tests for tool registry functions."""

    def test_list_tools(self):
        """Test listing registered tools."""
        tools = list_tools()
        assert len(tools) > 0
        # Should have standard tools
        tool_names = [t.name for t in tools]
        assert "execute_function" in tool_names
        assert "list_functions" in tool_names

    def test_get_tool(self):
        """Test getting tool by name."""
        tool = get_tool("list_functions")
        assert tool is not None
        assert tool.name == "list_functions"

    def test_get_nonexistent_tool(self):
        """Test getting non-existent tool."""
        tool = get_tool("nonexistent_tool")
        assert tool is None


class TestCallTool:
    """Tests for call_tool function."""

    @pytest.mark.asyncio
    async def test_call_nonexistent_tool(self):
        """Test calling non-existent tool."""
        auth = MagicMock()
        session = AsyncMock()

        result = await call_tool("nonexistent_tool", {}, auth, session)
        assert result["ok"] is False
        assert "not found" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_call_without_auth(self):
        """Test calling tool without auth when required."""
        session = AsyncMock()

        result = await call_tool("execute_function", {}, None, session)
        assert result["ok"] is False
        assert "authentication" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_call_with_missing_param(self):
        """Test calling tool with missing required parameter."""
        auth = MagicMock()
        auth.has_scope = MagicMock(return_value=True)
        session = AsyncMock()

        result = await call_tool("execute_function", {}, auth, session)
        assert result["ok"] is False
        assert "required" in result["error"].lower() or "function_id" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_call_with_insufficient_scope(self):
        """Test calling tool without required scope."""
        auth = MagicMock()
        auth.has_scope = MagicMock(return_value=False)
        session = AsyncMock()

        result = await call_tool("execute_function", {"function_id": "test"}, auth, session)
        assert result["ok"] is False
        assert "scope" in result["error"].lower()


class TestBuiltInTools:
    """Tests for built-in tools."""

    def test_execute_function_schema(self):
        """Test execute_function tool schema."""
        tool = get_tool("execute_function")
        assert tool is not None
        schema = tool.to_mcp_schema()

        params = schema["inputSchema"]["properties"]
        assert "function_id" in params
        assert "inputs" in params
        assert "stream" in params

    def test_list_functions_schema(self):
        """Test list_functions tool schema."""
        tool = get_tool("list_functions")
        assert tool is not None
        schema = tool.to_mcp_schema()

        params = schema["inputSchema"]["properties"]
        assert "limit" in params
        assert "offset" in params
        assert "visibility" in params

    def test_get_function_details_schema(self):
        """Test get_function_details tool schema."""
        tool = get_tool("get_function_details")
        assert tool is not None
        schema = tool.to_mcp_schema()

        params = schema["inputSchema"]["properties"]
        assert "function_id" in params

    def test_get_run_status_schema(self):
        """Test get_run_status tool schema."""
        tool = get_tool("get_run_status")
        assert tool is not None
        schema = tool.to_mcp_schema()

        params = schema["inputSchema"]["properties"]
        assert "run_id" in params
