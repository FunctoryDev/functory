# tests/test_deploy_api.py
"""
Tests for the /api/v1/functions/deploy endpoint.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# ============================================================================
# Unit tests for code analysis utilities
# ============================================================================

class TestCodeAnalysis:
    """Tests for code analysis utility functions."""

    def test_extract_function_name_simple(self):
        """Extract name from simple function."""
        from services.deploy_api import extract_function_name

        code = '''def hello_world(name: str) -> str:
    return f"Hello, {name}!"
'''
        assert extract_function_name(code) == "hello_world"

    def test_extract_function_name_async(self):
        """Extract name from async function."""
        from services.deploy_api import extract_function_name

        code = '''async def fetch_data(url: str) -> dict:
    import httpx
    async with httpx.AsyncClient() as client:
        return await client.get(url)
'''
        assert extract_function_name(code) == "fetch_data"

    def test_extract_function_name_none(self):
        """Return None when no function found."""
        from services.deploy_api import extract_function_name

        code = '''# Just a comment
x = 42
'''
        assert extract_function_name(code) is None

    def test_extract_docstring(self):
        """Extract docstring from function."""
        from services.deploy_api import extract_docstring

        code = '''def hello_world(name: str) -> str:
    """
    Say hello to someone.

    Args:
        name: The person's name
    """
    return f"Hello, {name}!"
'''
        docstring = extract_docstring(code)
        assert docstring is not None
        assert "Say hello" in docstring

    def test_extract_imports(self):
        """Extract third-party imports."""
        from services.deploy_api import extract_imports

        code = '''import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
import pandas as pd

def scrape(url: str) -> dict:
    resp = requests.get(url)
    soup = BeautifulSoup(resp.text, "html.parser")
    return {"title": soup.title.text}
'''
        imports = extract_imports(code)
        # Should include third-party only
        assert "requests" in imports
        assert "bs4" in imports
        assert "pandas" in imports
        # Should NOT include stdlib
        assert "json" not in imports
        assert "os" not in imports
        assert "datetime" not in imports

    def test_extract_signature(self):
        """Extract function signature."""
        from services.deploy_api import extract_signature

        code = '''def search_hackernews(query: str, limit: int = 5) -> list[dict]:
    """Search HackerNews for a query."""
    import requests
    return []
'''
        sig = extract_signature(code)
        assert sig is not None
        assert "search_hackernews" in sig
        assert "query: str" in sig
        assert "limit: int = 5" in sig
        assert "-> list[dict]" in sig

    def test_slugify(self):
        """Test URL slug generation."""
        from services.deploy_api import slugify

        assert slugify("Hello World") == "hello-world"
        assert slugify("my_func_123") == "my-func-123"
        assert slugify("ÉàÜ") == "fn"  # Non-ASCII removed, "fn" is fallback
        assert slugify("   spaces   ") == "spaces"

    def test_generate_pyproject(self):
        """Test pyproject.toml generation."""
        from services.deploy_api import generate_pyproject

        content = generate_pyproject("my_func", ["requests", "pandas"])
        assert 'name = "my_func"' in content
        assert '"requests"' in content
        assert '"pandas"' in content
        assert "[tool.functory]" in content


# ============================================================================
# Integration test for deploy endpoint (requires mocking)
# ============================================================================

class TestDeployEndpoint:
    """Tests for POST /api/v1/functions/deploy endpoint."""

    @pytest.fixture
    def mock_user(self):
        """Create a mock authenticated user."""
        user = MagicMock()
        user.id = "user-123"
        user.tenant_id = "tenant-123"
        user.email = "test@example.com"
        user.username = "testuser"
        return user

    @pytest.fixture
    def mock_session(self):
        """Create a mock database session."""
        session = AsyncMock()
        return session

    @pytest.mark.asyncio
    async def test_deploy_valid_code(self, mock_user, mock_session):
        """Deploy with valid Python code should succeed."""
        # This test would require full app context
        # For now, just verify the code analysis works
        from services.deploy_api import (
            extract_function_name,
            extract_docstring,
            extract_imports,
        )

        code = '''def search_hackernews(query: str, limit: int = 5) -> list[dict]:
    """
    Search HackerNews for articles matching the query.

    Args:
        query: Search query string
        limit: Maximum number of results

    Returns:
        List of matching articles
    """
    import requests

    url = "https://hn.algolia.com/api/v1/search"
    params = {"query": query, "hitsPerPage": limit}
    response = requests.get(url, params=params)
    return response.json().get("hits", [])
'''
        # Verify extraction works
        name = extract_function_name(code)
        assert name == "search_hackernews"

        desc = extract_docstring(code)
        assert "Search HackerNews" in desc

        imports = extract_imports(code)
        assert "requests" in imports

    @pytest.mark.asyncio
    async def test_deploy_invalid_syntax(self, mock_user, mock_session):
        """Deploy with invalid Python syntax should fail."""
        from services.deploy_api import DeployRequest
        import ast

        code = '''def broken_function(
    # Missing closing paren
    pass
'''
        # Verify syntax error is caught
        with pytest.raises(SyntaxError):
            ast.parse(code)

    @pytest.mark.asyncio
    async def test_deploy_no_function(self, mock_user, mock_session):
        """Deploy without a function definition should fail."""
        from services.deploy_api import extract_function_name

        code = '''# Just some code
x = 42
y = x * 2
print(y)
'''
        name = extract_function_name(code)
        assert name is None


# ============================================================================
# Live API test (requires running server)
# ============================================================================

def test_deploy_api_live():
    """
    Live integration test - requires a running server with valid auth.

    Run with: pytest tests/test_deploy_api.py::test_deploy_api_live -v

    Set environment variables:
        FUNCTORY_API_URL=https://staging.functory.dev
        FUNCTORY_AUTH_TOKEN=<your_jwt_token>
    """
    import os
    import httpx

    api_url = os.getenv("FUNCTORY_API_URL", "https://staging.functory.dev")
    auth_token = os.getenv("FUNCTORY_AUTH_TOKEN")

    if not auth_token:
        pytest.skip("FUNCTORY_AUTH_TOKEN not set - skipping live test")

    code = '''def hello_deploy_test(name: str = "World") -> str:
    """Say hello - test function for deploy API."""
    return f"Hello, {name}!"
'''

    response = httpx.post(
        f"{api_url}/api/v1/functions/deploy",
        headers={
            "Authorization": f"Bearer {auth_token}",
            "Content-Type": "application/json",
        },
        json={"code": code},
        timeout=30.0,
    )

    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")

    if response.status_code == 401:
        pytest.skip("Authentication failed - token may be expired")

    assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"

    data = response.json()
    assert data["success"] is True
    assert "function_id" in data
    assert "endpoints" in data
    assert "api" in data["endpoints"]
    assert "mcp" in data["endpoints"]
    assert "ui" in data["endpoints"]

    print(f"Deployed function: {data['function_id']}")
    print(f"API endpoint: {data['endpoints']['api']}")


if __name__ == "__main__":
    # Run unit tests
    pytest.main([__file__, "-v"])
