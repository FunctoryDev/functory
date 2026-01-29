# tests/saas/test_subscription_service.py
"""
Unit tests for SaaS subscription service logic.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone


class TestCheckUsageLimit:
    """Tests for check_usage_limit function."""

    @pytest.mark.asyncio
    async def test_unlimited_returns_allowed(self):
        """Should return allowed=True when limit is -1 (unlimited)."""
        from services.saas.subscription_service import check_usage_limit

        session = AsyncMock()
        subscription = MagicMock()
        subscription.plan_id = "plan-123"
        subscription.id = "sub-123"

        # Mock get_plan_limit to return -1 (unlimited)
        with patch(
            "services.saas.subscription_service.get_plan_limit",
            new_callable=AsyncMock,
            return_value=-1
        ):
            allowed, current, limit = await check_usage_limit(
                session, subscription, "func-123"
            )

            assert allowed is True
            assert limit == -1

    @pytest.mark.asyncio
    async def test_under_limit_returns_allowed(self):
        """Should return allowed=True when usage is under limit."""
        from services.saas.subscription_service import check_usage_limit

        session = AsyncMock()
        subscription = MagicMock()
        subscription.plan_id = "plan-123"
        subscription.id = "sub-123"

        # Mock get_plan_limit to return 100
        # Mock get_current_usage to return 50
        with patch(
            "services.saas.subscription_service.get_plan_limit",
            new_callable=AsyncMock,
            return_value=100
        ), patch(
            "services.saas.subscription_service.get_current_usage",
            new_callable=AsyncMock,
            return_value=50
        ):
            allowed, current, limit = await check_usage_limit(
                session, subscription, "func-123"
            )

            assert allowed is True
            assert current == 50
            assert limit == 100

    @pytest.mark.asyncio
    async def test_at_limit_returns_not_allowed(self):
        """Should return allowed=False when usage equals limit."""
        from services.saas.subscription_service import check_usage_limit

        session = AsyncMock()
        subscription = MagicMock()
        subscription.plan_id = "plan-123"
        subscription.id = "sub-123"

        with patch(
            "services.saas.subscription_service.get_plan_limit",
            new_callable=AsyncMock,
            return_value=100
        ), patch(
            "services.saas.subscription_service.get_current_usage",
            new_callable=AsyncMock,
            return_value=100
        ):
            allowed, current, limit = await check_usage_limit(
                session, subscription, "func-123"
            )

            assert allowed is False
            assert current == 100
            assert limit == 100

    @pytest.mark.asyncio
    async def test_over_limit_returns_not_allowed(self):
        """Should return allowed=False when usage exceeds limit."""
        from services.saas.subscription_service import check_usage_limit

        session = AsyncMock()
        subscription = MagicMock()
        subscription.plan_id = "plan-123"
        subscription.id = "sub-123"

        with patch(
            "services.saas.subscription_service.get_plan_limit",
            new_callable=AsyncMock,
            return_value=100
        ), patch(
            "services.saas.subscription_service.get_current_usage",
            new_callable=AsyncMock,
            return_value=150
        ):
            allowed, current, limit = await check_usage_limit(
                session, subscription, "func-123"
            )

            assert allowed is False
            assert current == 150
            assert limit == 100

    @pytest.mark.asyncio
    async def test_default_limit_when_none_defined(self):
        """Should use default limit of 100 when no limit is defined."""
        from services.saas.subscription_service import check_usage_limit

        session = AsyncMock()
        subscription = MagicMock()
        subscription.plan_id = "plan-123"
        subscription.id = "sub-123"

        # Mock get_plan_limit to return None (no limit defined)
        with patch(
            "services.saas.subscription_service.get_plan_limit",
            new_callable=AsyncMock,
            return_value=None
        ), patch(
            "services.saas.subscription_service.get_current_usage",
            new_callable=AsyncMock,
            return_value=50
        ):
            allowed, current, limit = await check_usage_limit(
                session, subscription, "func-123"
            )

            assert allowed is True
            assert limit == 100  # Default


class TestIncrementUsage:
    """Tests for increment_usage function."""

    @pytest.mark.asyncio
    async def test_creates_new_usage_record(self):
        """Should create new usage record when none exists."""
        from services.saas.subscription_service import increment_usage

        session = AsyncMock()

        # Mock no existing usage record
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        session.execute.return_value = mock_result

        with patch("services.saas.subscription_service.utcnow") as mock_utcnow:
            mock_now = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
            mock_utcnow.return_value = mock_now

            with patch("services.saas.subscription_service.new_uuid", return_value="new-uuid"):
                usage = await increment_usage(session, "sub-123", "func-123")

                # Verify session.add was called
                assert session.add.called
                added_usage = session.add.call_args[0][0]
                assert added_usage.subscription_id == "sub-123"
                assert added_usage.function_id == "func-123"
                assert added_usage.call_count == 1

    @pytest.mark.asyncio
    async def test_increments_existing_usage_record(self):
        """Should increment existing usage record."""
        from services.saas.subscription_service import increment_usage

        session = AsyncMock()

        # Mock existing usage record
        existing_usage = MagicMock()
        existing_usage.call_count = 5

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = existing_usage
        session.execute.return_value = mock_result

        with patch("services.saas.subscription_service.utcnow") as mock_utcnow:
            mock_now = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
            mock_utcnow.return_value = mock_now

            usage = await increment_usage(session, "sub-123", "func-123")

            assert usage.call_count == 6
            assert usage.last_call_at == mock_now


class TestGetUsageStats:
    """Tests for get_usage_stats function."""

    @pytest.mark.asyncio
    async def test_returns_empty_for_no_subscription(self):
        """Should return empty dict when subscription not found."""
        from services.saas.subscription_service import get_usage_stats

        session = AsyncMock()

        # Mock no subscription found
        mock_usage_result = MagicMock()
        mock_usage_result.scalars.return_value.all.return_value = []
        mock_sub_result = MagicMock()
        mock_sub_result.scalars.return_value.first.return_value = None

        session.execute.side_effect = [mock_usage_result, mock_sub_result]

        stats = await get_usage_stats(session, "sub-123")

        assert stats == {}

    @pytest.mark.asyncio
    async def test_calculates_percentage_correctly(self):
        """Should calculate usage percentage correctly."""
        from services.saas.subscription_service import get_usage_stats

        session = AsyncMock()

        # Mock usage record
        usage = MagicMock()
        usage.function_id = "func-123"
        usage.call_count = 25
        usage.last_call_at = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)

        # Mock subscription
        subscription = MagicMock()
        subscription.plan_id = "plan-123"

        # Mock limit
        limit = MagicMock()
        limit.function_id = "func-123"
        limit.max_calls_per_month = 100

        # Setup mocks
        mock_usage_result = MagicMock()
        mock_usage_result.scalars.return_value.all.return_value = [usage]
        mock_sub_result = MagicMock()
        mock_sub_result.scalars.return_value.first.return_value = subscription
        mock_limits_result = MagicMock()
        mock_limits_result.scalars.return_value.all.return_value = [limit]

        session.execute.side_effect = [mock_usage_result, mock_sub_result, mock_limits_result]

        with patch("services.saas.subscription_service.utcnow") as mock_utcnow:
            mock_now = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
            mock_utcnow.return_value = mock_now

            stats = await get_usage_stats(session, "sub-123")

            assert "func-123" in stats
            assert stats["func-123"]["current"] == 25
            assert stats["func-123"]["limit"] == 100
            assert stats["func-123"]["percentage"] == 25.0
