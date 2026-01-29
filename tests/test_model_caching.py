# tests/test_model_caching.py
"""
Tests for Model Caching API endpoints and functionality.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
from decimal import Decimal
import json

# Test the API endpoints
from fastapi.testclient import TestClient
from httpx import AsyncClient


class TestModelCachingPricing:
    """Tests for pricing calculations."""

    def test_free_tier_under_1gb(self):
        """Test that usage under 1GB is free."""
        from services.model_caching_api import calculate_pricing

        pricing = calculate_pricing(0.5)
        assert pricing["is_free"] is True
        assert pricing["monthly_cost"] == 0.0
        assert pricing["billable_gb"] == 0.0

    def test_free_tier_exactly_1gb(self):
        """Test that exactly 1GB is free."""
        from services.model_caching_api import calculate_pricing

        pricing = calculate_pricing(1.0)
        assert pricing["is_free"] is True
        assert pricing["monthly_cost"] == 0.0
        assert pricing["billable_gb"] == 0.0

    def test_pricing_above_free_tier(self):
        """Test pricing for usage above 1GB."""
        from services.model_caching_api import calculate_pricing

        pricing = calculate_pricing(2.5)
        assert pricing["is_free"] is False
        assert pricing["total_size_gb"] == 2.5
        assert pricing["free_tier_gb"] == 1.0
        assert pricing["billable_gb"] == 1.5
        assert pricing["price_per_gb_month"] == 0.20
        assert pricing["monthly_cost"] == 0.30  # 1.5 * 0.20

    def test_pricing_large_model(self):
        """Test pricing for large models (e.g., Stable Diffusion)."""
        from services.model_caching_api import calculate_pricing

        pricing = calculate_pricing(4.0)
        assert pricing["billable_gb"] == 3.0
        assert pricing["monthly_cost"] == 0.60  # 3.0 * 0.20


class TestModelCachingModels:
    """Tests for database models."""

    def test_model_caching_settings_creation(self):
        """Test creating ModelCachingSettings with explicit values."""
        from core.models import ModelCachingSettings

        settings = ModelCachingSettings(
            tenant_id="test-tenant",
            user_id="test-user",
            project_id="test-project",
            enabled=False,
            status="inactive",
            estimated_size_gb=Decimal("0"),
        )
        assert settings.tenant_id == "test-tenant"
        assert settings.user_id == "test-user"
        assert settings.project_id == "test-project"
        # Note: SQLAlchemy defaults are applied on commit, not on instantiation

    def test_model_caching_usage_creation(self):
        """Test creating ModelCachingUsage with explicit values."""
        from core.models import ModelCachingUsage

        usage = ModelCachingUsage(
            settings_id="settings-123",
            tenant_id="test-tenant",
            user_id="test-user",
            billing_month=datetime(2025, 1, 1, tzinfo=timezone.utc),
            total_gb_cached=Decimal("0"),
            billable_gb=Decimal("0"),
            cost_usd=Decimal("0"),
            is_billed=False,
        )
        assert usage.settings_id == "settings-123"
        assert usage.tenant_id == "test-tenant"
        assert usage.billing_month == datetime(2025, 1, 1, tzinfo=timezone.utc)


class TestModelCachingAPI:
    """Tests for API endpoints (mock-based)."""

    @pytest.fixture
    def mock_user(self):
        """Create a mock authenticated user."""
        user = MagicMock()
        user.id = "user-123"
        user.tenant_id = "tenant-456"
        user.email = "test@example.com"
        return user

    @pytest.fixture
    def mock_session(self):
        """Create a mock database session."""
        session = AsyncMock()
        session.execute = AsyncMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()
        session.add = MagicMock()
        session.get = AsyncMock()
        return session

    @pytest.mark.asyncio
    async def test_enable_caching_new_project(self, mock_user, mock_session):
        """Test enabling caching for a new project."""
        from services.model_caching_api import enable_model_caching, ModelCachingEnableIn
        from fastapi import BackgroundTasks

        # Mock: no existing settings
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        # Mock the refresh to populate the created settings
        async def mock_refresh(obj):
            obj.id = "settings-new"
            obj.created_at = datetime.now(timezone.utc)
            obj.updated_at = datetime.now(timezone.utc)

        mock_session.refresh = mock_refresh

        body = ModelCachingEnableIn(
            project_id="project-789",
            detected_models=["openai/whisper-large-v3"],
            estimated_size_gb=2.9,
        )

        background_tasks = BackgroundTasks()

        with patch("services.model_caching_api.dep_jwt_user", return_value=mock_user):
            with patch("services.model_caching_api.get_session", return_value=mock_session):
                # Note: We can't easily test FastAPI dependency injection here,
                # so we test the core logic instead
                from services.model_caching_api import calculate_pricing, settings_to_dict

                pricing = calculate_pricing(2.9)
                assert pricing["is_free"] is False
                assert pricing["billable_gb"] == 1.9

    @pytest.mark.asyncio
    async def test_get_pricing_endpoint(self):
        """Test the public pricing endpoint."""
        from services.model_caching_api import get_pricing_info

        result = await get_pricing_info(size_gb=3.5)
        assert result.total_size_gb == 3.5
        assert result.free_tier_gb == 1.0
        assert result.billable_gb == 2.5
        assert result.monthly_cost == 0.50  # 2.5 * 0.20
        assert result.is_free is False

    @pytest.mark.asyncio
    async def test_settings_to_dict_conversion(self):
        """Test converting settings model to dict."""
        from services.model_caching_api import settings_to_dict
        from core.models import ModelCachingSettings

        settings = ModelCachingSettings(
            tenant_id="tenant-1",
            user_id="user-1",
            project_id="proj-1",
            enabled=True,
            status="active",
            detected_models=["model1", "model2"],
            estimated_size_gb=Decimal("2.5"),
            modal_volume_name="vol-test",
        )
        settings.id = "settings-id"
        settings.created_at = datetime(2025, 1, 1, tzinfo=timezone.utc)
        settings.updated_at = datetime(2025, 1, 2, tzinfo=timezone.utc)
        settings.enabled_at = datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc)
        settings.disabled_at = None

        result = settings_to_dict(settings)

        assert result["id"] == "settings-id"
        assert result["project_id"] == "proj-1"
        assert result["enabled"] is True
        assert result["status"] == "active"
        assert result["detected_models"] == ["model1", "model2"]
        assert result["estimated_size_gb"] == 2.5
        assert result["modal_volume_name"] == "vol-test"


class TestModelCachingHelpers:
    """Tests for helper functions."""

    def test_get_billing_month_start(self):
        """Test billing month calculation."""
        from services.model_caching_api import get_billing_month_start

        # Test with specific date
        dt = datetime(2025, 3, 15, 14, 30, tzinfo=timezone.utc)
        result = get_billing_month_start(dt)
        assert result.year == 2025
        assert result.month == 3
        assert result.day == 1
        assert result.hour == 0
        assert result.minute == 0

    def test_get_billing_month_start_first_day(self):
        """Test billing month for first day of month."""
        from services.model_caching_api import get_billing_month_start

        dt = datetime(2025, 6, 1, 0, 0, tzinfo=timezone.utc)
        result = get_billing_month_start(dt)
        assert result.year == 2025
        assert result.month == 6
        assert result.day == 1


class TestModelCachingIntegration:
    """Integration tests (require running backend)."""

    @pytest.mark.skip(reason="Requires running backend")
    @pytest.mark.asyncio
    async def test_full_enable_disable_flow(self):
        """Test complete enable/disable workflow."""
        async with AsyncClient(base_url="http://localhost:8000") as client:
            # Get auth token (would need real credentials)
            # ...

            # Enable caching
            response = await client.post(
                "/me/model-caching/enable",
                json={
                    "project_id": "test-project",
                    "detected_models": ["openai/whisper-large-v3"],
                    "estimated_size_gb": 2.9,
                },
                headers={"Authorization": "Bearer <token>"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["settings"]["enabled"] is True

            # Check status
            response = await client.get(
                "/me/model-caching/status?project_id=test-project",
                headers={"Authorization": "Bearer <token>"},
            )
            assert response.status_code == 200
            assert response.json()["enabled"] is True

            # Disable caching
            response = await client.post(
                "/me/model-caching/disable?project_id=test-project",
                headers={"Authorization": "Bearer <token>"},
            )
            assert response.status_code == 200
            assert response.json()["settings"]["enabled"] is False


# Run tests with: pytest tests/test_model_caching.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
