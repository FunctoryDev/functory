#!/usr/bin/env python3
"""
Test suite for the Functory Python SDK.
Uses pytest with respx for HTTP mocking.
"""

import sys
from pathlib import Path

# Add SDK to path
sdk_path = Path(__file__).parent.parent / "sdks" / "python"
sys.path.insert(0, str(sdk_path))

import pytest
import httpx
import respx
from functory_sdk import FunctoryClient, FunctoryError
from functory_sdk.models import (
    Visibility,
    RunStatus,
    TokensBalanceResponse,
    SearchResponse,
    FunctionSummary,
    FunctionInfo,
    RunResult,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def client():
    """Create a test client."""
    return FunctoryClient(
        api_key="test-api-key",
        base_url="https://api.test.functory.ai"
    )


# =============================================================================
# MODEL TESTS
# =============================================================================

class TestModels:
    """Test model serialization and deserialization."""

    def test_visibility_enum(self):
        """Test Visibility enum values."""
        assert Visibility.PRIVATE == "private"
        assert Visibility.MONETIZED == "monetized"
        assert Visibility.OPEN_SOURCE == "open_source"
        assert Visibility.SOURCE_AVAILABLE == "source_available"

    def test_run_status_enum(self):
        """Test RunStatus enum values."""
        assert RunStatus.QUEUED == "queued"
        assert RunStatus.RUNNING == "running"
        assert RunStatus.COMPLETED == "completed"
        assert RunStatus.FAILED == "failed"
        assert RunStatus.CANCELED == "canceled"

    def test_tokens_balance_response(self):
        """Test TokensBalanceResponse model."""
        response = TokensBalanceResponse(balance=12345)
        assert response.balance == 12345

    def test_function_summary(self):
        """Test FunctionSummary model."""
        summary = FunctionSummary(
            id="55d0e7d3-2680-459c-b6bf-0f4c4e4a8a73",
            namespace="demo",
            name="hello-world",
            visibility=Visibility.PRIVATE,
            created_at="2025-09-03T16:16:28Z",
            tenant_id="26c10c4a-8c36-4ce2-8330-a4570da5b49f",
            description="Test function",
            keywords=["test", "hello"],
        )
        assert summary.namespace == "demo"
        assert summary.name == "hello-world"
        assert summary.visibility == Visibility.PRIVATE

    def test_run_result(self):
        """Test RunResult model."""
        result = RunResult(
            run_id="abc123",
            status=RunStatus.COMPLETED,
            result={"output": "hello"},
            billed_seconds=1.5,
        )
        assert result.run_id == "abc123"
        assert result.status == RunStatus.COMPLETED
        assert result.result == {"output": "hello"}


# =============================================================================
# CLIENT TESTS
# =============================================================================

class TestClient:
    """Test FunctoryClient methods."""

    @respx.mock
    def test_get_tokens_balance(self, client):
        """Test getTokensBalance endpoint."""
        respx.get("https://api.test.functory.ai/api/v0/tokens").mock(
            return_value=httpx.Response(200, json={"balance": 5000})
        )

        result = client.get_tokens_balance()
        assert isinstance(result, TokensBalanceResponse)
        assert result.balance == 5000

    @respx.mock
    def test_search_functions(self, client):
        """Test searchFunctions endpoint."""
        respx.get("https://api.test.functory.ai/api/v0/search").mock(
            return_value=httpx.Response(200, json={
                "items": [
                    {
                        "id": "123e4567-e89b-12d3-a456-426614174000",
                        "namespace": "test",
                        "name": "test-func",
                        "visibility": "private",
                        "created_at": "2025-01-01T00:00:00Z",
                        "tenant_id": "123e4567-e89b-12d3-a456-426614174001",
                    }
                ]
            })
        )

        result = client.search_functions(q="test")
        assert isinstance(result, SearchResponse)
        assert len(result.items) == 1
        assert result.items[0].name == "test-func"

    @respx.mock
    def test_get_function_info_by_name(self, client):
        """Test getFunctionInfoByName endpoint."""
        respx.get("https://api.test.functory.ai/api/v0/func/demo/hello/infos").mock(
            return_value=httpx.Response(200, json={
                "function_id": "123e4567-e89b-12d3-a456-426614174000",
                "namespace": "demo",
                "name": "hello",
                "visibility": "open_source",
                "description": "Hello world function",
                "manifest": {"runtime": "python"},
            })
        )

        result = client.get_function_info_by_name(namespace="demo", name="hello")
        assert isinstance(result, FunctionInfo)
        assert result.namespace == "demo"
        assert result.name == "hello"

    @respx.mock
    def test_run_function_by_name(self, client):
        """Test runFunctionByName endpoint."""
        respx.post("https://api.test.functory.ai/api/v0/func/demo/hello/run").mock(
            return_value=httpx.Response(200, json={
                "run_id": "run-123",
                "status": "completed",
                "result": {"message": "Hello, World!"},
                "billed_seconds": 0.5,
            })
        )

        result = client.run_function_by_name(
            namespace="demo",
            name="hello",
            inputs={"name": "World"},
        )
        assert isinstance(result, RunResult)
        assert result.status == RunStatus.COMPLETED
        assert result.result == {"message": "Hello, World!"}

    @respx.mock
    def test_error_handling(self, client):
        """Test error handling for 4xx/5xx responses."""
        respx.get("https://api.test.functory.ai/api/v0/tokens").mock(
            return_value=httpx.Response(401, json={"detail": "Invalid API key"})
        )

        with pytest.raises(FunctoryError) as exc_info:
            client.get_tokens_balance()

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid API key"

    @respx.mock
    def test_not_found_error(self, client):
        """Test 404 error handling."""
        respx.get("https://api.test.functory.ai/api/v0/func/nonexistent/func/infos").mock(
            return_value=httpx.Response(404, json={"detail": "Not found"})
        )

        with pytest.raises(FunctoryError) as exc_info:
            client.get_function_info_by_name(namespace="nonexistent", name="func")

        assert exc_info.value.status_code == 404


# =============================================================================
# CONTEXT MANAGER TESTS
# =============================================================================

class TestContextManager:
    """Test context manager functionality."""

    def test_context_manager(self):
        """Test using client as context manager."""
        with FunctoryClient(api_key="test") as client:
            assert client is not None
            assert client.api_key == "test"


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
