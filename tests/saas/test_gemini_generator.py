# tests/saas/test_gemini_generator.py
"""
Unit tests for Gemini template generator.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestBuildFunctionSpec:
    """Tests for _build_function_spec function."""

    def test_builds_spec_with_alias(self):
        """Should use alias when provided."""
        from services.saas.gemini_generator import _build_function_spec

        func_info = {
            "id": "func-123",
            "alias": "my-alias",
            "name": "test-func",
            "description": "A test function",
            "inputs": {"param": "value"},
            "outputs": {"result": "string"},
        }

        result = _build_function_spec(func_info)

        assert result["id"] == "my-alias"
        assert result["name"] == "test-func"
        assert result["description"] == "A test function"

    def test_builds_spec_without_alias(self):
        """Should use id when no alias provided."""
        from services.saas.gemini_generator import _build_function_spec

        func_info = {
            "id": "func-123",
            "name": "test-func",
        }

        result = _build_function_spec(func_info)

        assert result["id"] == "func-123"


class TestInjectRuntimeHelpers:
    """Tests for inject_runtime_helpers function."""

    def test_replaces_login_helper_placeholder(self):
        """Should replace {{FUNCTORY_LOGIN_HELPER}} placeholder."""
        from services.saas.gemini_generator import inject_runtime_helpers

        template = """
        <html>
        <head>{{FUNCTORY_LOGIN_HELPER}}</head>
        <body>Content</body>
        </html>
        """

        result = inject_runtime_helpers(
            template_html=template,
            saas_id="saas-123",
            saas_name="Test SaaS",
            functions=[{"id": "func-1", "alias": "func1"}],
            api_base_url="https://api.example.com",
            login_url="https://example.com/login",
        )

        assert "{{FUNCTORY_LOGIN_HELPER}}" not in result
        assert "window.functoryLogin" in result
        assert "https://example.com/login" in result

    def test_replaces_call_helper_placeholder(self):
        """Should replace {{SAAS_CALL_HELPER}} placeholder."""
        from services.saas.gemini_generator import inject_runtime_helpers

        template = """
        <html>
        <body>
        {{SAAS_CALL_HELPER}}
        </body>
        </html>
        """

        result = inject_runtime_helpers(
            template_html=template,
            saas_id="saas-123",
            saas_name="Test SaaS",
            functions=[{"id": "func-1", "alias": "func1"}],
            api_base_url="https://api.example.com",
            login_url="https://example.com/login",
        )

        assert "{{SAAS_CALL_HELPER}}" not in result
        assert "window.saasCall" in result
        assert "saas-123" in result

    def test_replaces_plan_info_placeholder(self):
        """Should replace {{SAAS_PLAN_INFO}} placeholder."""
        from services.saas.gemini_generator import inject_runtime_helpers

        template = """
        <html>
        <body>
        {{SAAS_PLAN_INFO}}
        </body>
        </html>
        """

        result = inject_runtime_helpers(
            template_html=template,
            saas_id="saas-123",
            saas_name="Test SaaS",
            functions=[],
            api_base_url="https://api.example.com",
            login_url="https://example.com/login",
        )

        assert "{{SAAS_PLAN_INFO}}" not in result
        assert "window.saasUser" in result


class TestInjectUserContext:
    """Tests for inject_user_context function."""

    def test_injects_logged_in_user_context(self):
        """Should inject user context for logged in users."""
        from services.saas.gemini_generator import inject_user_context

        html = """
        <script>
        // SaaS User Info (populated at runtime)
        window.saasUser = window.saasUser || {
            isLoggedIn: false,
            userId: null,
            planName: null,
            limits: {}
        };
        </script>
        """

        result = inject_user_context(
            html=html,
            is_logged_in=True,
            user_id="user-123",
            plan_name="Pro Plan",
            limits={"func-1": 1000},
            usage={"func-1": 50},
        )

        assert "isLoggedIn: true" in result
        assert '"user-123"' in result
        assert '"Pro Plan"' in result

    def test_injects_logged_out_user_context(self):
        """Should inject context for non-authenticated users."""
        from services.saas.gemini_generator import inject_user_context

        html = """
        <script>
        // SaaS User Info (populated at runtime)
        window.saasUser = window.saasUser || {
            isLoggedIn: false,
            userId: null,
            planName: null,
            limits: {}
        };
        </script>
        """

        result = inject_user_context(
            html=html,
            is_logged_in=False,
            user_id=None,
            plan_name=None,
            limits={},
            usage={},
        )

        assert "isLoggedIn: false" in result


class TestGenerateSaasTemplate:
    """Tests for generate_saas_template function."""

    @pytest.mark.asyncio
    async def test_raises_when_api_key_not_configured(self):
        """Should raise ValueError when GEMINI_API_KEY is not set."""
        from services.saas.gemini_generator import generate_saas_template

        with patch("services.saas.gemini_generator.GEMINI_API_KEY", ""):
            with pytest.raises(ValueError, match="GEMINI_API_KEY"):
                await generate_saas_template(
                    saas_name="Test",
                    description="Test",
                    branding={},
                    functions=[],
                    plans=[],
                    gemini_prompt="Test prompt",
                )

    @pytest.mark.asyncio
    async def test_calls_gemini_api(self):
        """Should call Gemini API with correct payload."""
        from services.saas.gemini_generator import generate_saas_template

        mock_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "<!DOCTYPE html><html></html>"}
                        ]
                    }
                }
            ]
        }

        with patch("services.saas.gemini_generator.GEMINI_API_KEY", "test-key"):
            with patch("httpx.AsyncClient") as mock_client:
                mock_client_instance = AsyncMock()
                mock_client.return_value.__aenter__.return_value = mock_client_instance

                mock_http_response = MagicMock()
                mock_http_response.json.return_value = mock_response
                mock_http_response.raise_for_status = MagicMock()
                mock_client_instance.post.return_value = mock_http_response

                result = await generate_saas_template(
                    saas_name="Test SaaS",
                    description="A test SaaS",
                    branding={"primary_color": "#6366f1"},
                    functions=[{"id": "func-1", "name": "test"}],
                    plans=[{"name": "Free", "price_monthly_cents": 0}],
                    gemini_prompt="Make it beautiful",
                )

                assert result == "<!DOCTYPE html><html></html>"
                assert mock_client_instance.post.called

    @pytest.mark.asyncio
    async def test_strips_markdown_code_blocks(self):
        """Should strip markdown code blocks from response."""
        from services.saas.gemini_generator import generate_saas_template

        mock_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "```html\n<!DOCTYPE html><html></html>\n```"}
                        ]
                    }
                }
            ]
        }

        with patch("services.saas.gemini_generator.GEMINI_API_KEY", "test-key"):
            with patch("httpx.AsyncClient") as mock_client:
                mock_client_instance = AsyncMock()
                mock_client.return_value.__aenter__.return_value = mock_client_instance

                mock_http_response = MagicMock()
                mock_http_response.json.return_value = mock_response
                mock_http_response.raise_for_status = MagicMock()
                mock_client_instance.post.return_value = mock_http_response

                result = await generate_saas_template(
                    saas_name="Test",
                    description="Test",
                    branding={},
                    functions=[],
                    plans=[],
                    gemini_prompt="",
                )

                assert result == "<!DOCTYPE html><html></html>"
                assert "```" not in result

    @pytest.mark.asyncio
    async def test_raises_on_empty_response(self):
        """Should raise ValueError on empty API response."""
        from services.saas.gemini_generator import generate_saas_template

        mock_response = {"candidates": []}

        with patch("services.saas.gemini_generator.GEMINI_API_KEY", "test-key"):
            with patch("httpx.AsyncClient") as mock_client:
                mock_client_instance = AsyncMock()
                mock_client.return_value.__aenter__.return_value = mock_client_instance

                mock_http_response = MagicMock()
                mock_http_response.json.return_value = mock_response
                mock_http_response.raise_for_status = MagicMock()
                mock_client_instance.post.return_value = mock_http_response

                with pytest.raises(ValueError, match="No response"):
                    await generate_saas_template(
                        saas_name="Test",
                        description="Test",
                        branding={},
                        functions=[],
                        plans=[],
                        gemini_prompt="",
                    )
