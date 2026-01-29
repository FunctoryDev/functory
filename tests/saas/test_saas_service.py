# tests/saas/test_saas_service.py
"""
Unit tests for SaaS service logic.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestSlugify:
    """Tests for slugify function."""

    def test_basic_slugification(self):
        """Should convert text to lowercase slug."""
        from services.saas.saas_service import slugify

        assert slugify("My Cool SaaS") == "my-cool-saas"

    def test_removes_special_characters(self):
        """Should remove special characters."""
        from services.saas.saas_service import slugify

        assert slugify("My SaaS! @#$%") == "my-saas"

    def test_handles_underscores(self):
        """Should convert underscores to hyphens."""
        from services.saas.saas_service import slugify

        assert slugify("my_saas_app") == "my-saas-app"

    def test_handles_multiple_spaces(self):
        """Should collapse multiple spaces into single hyphen."""
        from services.saas.saas_service import slugify

        assert slugify("my   saas   app") == "my-saas-app"

    def test_handles_leading_trailing_hyphens(self):
        """Should remove leading and trailing hyphens."""
        from services.saas.saas_service import slugify

        assert slugify("--my-saas--") == "my-saas"

    def test_truncates_long_slugs(self):
        """Should truncate slugs longer than 100 characters."""
        from services.saas.saas_service import slugify

        long_name = "a" * 150
        result = slugify(long_name)
        assert len(result) == 100


class TestCheckSlugAvailable:
    """Tests for check_slug_available function."""

    @pytest.mark.asyncio
    async def test_returns_true_when_slug_available(self):
        """Should return True when slug is not taken."""
        from services.saas.saas_service import check_slug_available

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        session.execute.return_value = mock_result

        result = await check_slug_available(session, "new-slug")
        assert result is True

    @pytest.mark.asyncio
    async def test_returns_false_when_slug_taken(self):
        """Should return False when slug is taken."""
        from services.saas.saas_service import check_slug_available

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = "existing-id"
        session.execute.return_value = mock_result

        result = await check_slug_available(session, "existing-slug")
        assert result is False

    @pytest.mark.asyncio
    async def test_excludes_id_for_updates(self):
        """Should exclude specified ID when checking availability."""
        from services.saas.saas_service import check_slug_available

        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        session.execute.return_value = mock_result

        result = await check_slug_available(session, "existing-slug", exclude_id="self-id")
        assert result is True


class TestGenerateUniqueSlug:
    """Tests for generate_unique_slug function."""

    @pytest.mark.asyncio
    async def test_returns_base_slug_when_available(self):
        """Should return base slug when it's available."""
        from services.saas.saas_service import generate_unique_slug

        session = AsyncMock()

        with patch(
            "services.saas.saas_service.check_slug_available",
            new_callable=AsyncMock,
            return_value=True
        ):
            result = await generate_unique_slug(session, "My SaaS")
            assert result == "my-saas"

    @pytest.mark.asyncio
    async def test_appends_counter_when_slug_taken(self):
        """Should append counter when base slug is taken."""
        from services.saas.saas_service import generate_unique_slug

        session = AsyncMock()

        # First call returns False (taken), second returns True
        with patch(
            "services.saas.saas_service.check_slug_available",
            new_callable=AsyncMock,
            side_effect=[False, True]
        ):
            result = await generate_unique_slug(session, "My SaaS")
            assert result == "my-saas-1"

    @pytest.mark.asyncio
    async def test_uses_default_when_empty_name(self):
        """Should use 'saas' as default when name produces empty slug."""
        from services.saas.saas_service import generate_unique_slug

        session = AsyncMock()

        with patch(
            "services.saas.saas_service.check_slug_available",
            new_callable=AsyncMock,
            return_value=True
        ):
            result = await generate_unique_slug(session, "!@#$%")
            assert result == "saas"


class TestGetFunctionInfo:
    """Tests for get_function_info function."""

    @pytest.mark.asyncio
    async def test_returns_none_for_nonexistent_function(self):
        """Should return None when function doesn't exist."""
        from services.saas.saas_service import get_function_info

        session = AsyncMock()
        session.get.return_value = None

        result = await get_function_info(session, "nonexistent-id")
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_function_info(self):
        """Should return function info dict."""
        from services.saas.saas_service import get_function_info

        session = AsyncMock()

        # Mock function
        func = MagicMock()
        func.id = "func-123"
        func.name = "test-function"
        func.namespace = "test"
        func.description = "A test function"
        session.get.return_value = func

        # Mock version
        version = MagicMock()
        version.manifest = {
            "inputs": {"param1": {"type": "string"}},
            "outputs": {"result": {"type": "string"}},
        }

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = version
        session.execute.return_value = mock_result

        result = await get_function_info(session, "func-123")

        assert result["id"] == "func-123"
        assert result["name"] == "test-function"
        assert result["namespace"] == "test"
        assert result["description"] == "A test function"
        assert "inputs" in result
        assert "outputs" in result


class TestCreateSaasProduct:
    """Tests for create_saas_product function."""

    @pytest.mark.asyncio
    async def test_validates_function_ownership(self):
        """Should raise ValueError if user doesn't own function."""
        from services.saas.saas_service import create_saas_product

        session = AsyncMock()

        # Mock function with different owner
        func = MagicMock()
        func.created_by = "other-user"
        session.get.return_value = func

        with pytest.raises(ValueError, match="don't own"):
            await create_saas_product(
                session=session,
                owner_id="current-user",
                name="My SaaS",
                description="Test",
                function_ids=["func-123"],
                branding={},
                gemini_prompt="",
                plans=[],
            )

    @pytest.mark.asyncio
    async def test_raises_for_nonexistent_function(self):
        """Should raise ValueError if function doesn't exist."""
        from services.saas.saas_service import create_saas_product

        session = AsyncMock()
        session.get.return_value = None

        with pytest.raises(ValueError, match="not found"):
            await create_saas_product(
                session=session,
                owner_id="current-user",
                name="My SaaS",
                description="Test",
                function_ids=["nonexistent"],
                branding={},
                gemini_prompt="",
                plans=[],
            )


class TestUpdateSaasProduct:
    """Tests for update_saas_product function."""

    @pytest.mark.asyncio
    async def test_returns_none_for_nonexistent_saas(self):
        """Should return None when SaaS doesn't exist."""
        from services.saas.saas_service import update_saas_product

        session = AsyncMock()

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=None
        ):
            result = await update_saas_product(
                session=session,
                saas_id="nonexistent",
                owner_id="user-123",
                name="New Name",
            )
            assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_for_wrong_owner(self):
        """Should return None when user is not the owner."""
        from services.saas.saas_service import update_saas_product

        session = AsyncMock()

        saas = MagicMock()
        saas.owner_id = "other-user"

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=saas
        ):
            result = await update_saas_product(
                session=session,
                saas_id="saas-123",
                owner_id="current-user",
                name="New Name",
            )
            assert result is None

    @pytest.mark.asyncio
    async def test_updates_name_and_slug(self):
        """Should update name and regenerate slug."""
        from services.saas.saas_service import update_saas_product

        session = AsyncMock()

        saas = MagicMock()
        saas.owner_id = "current-user"
        saas.name = "Old Name"
        saas.slug = "old-name"

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=saas
        ), patch(
            "services.saas.saas_service.generate_unique_slug",
            new_callable=AsyncMock,
            return_value="new-name"
        ):
            result = await update_saas_product(
                session=session,
                saas_id="saas-123",
                owner_id="current-user",
                name="New Name",
            )

            assert result.name == "New Name"
            assert result.slug == "new-name"


class TestDeleteSaasProduct:
    """Tests for delete_saas_product function."""

    @pytest.mark.asyncio
    async def test_returns_false_for_nonexistent_saas(self):
        """Should return False when SaaS doesn't exist."""
        from services.saas.saas_service import delete_saas_product

        session = AsyncMock()

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=None
        ):
            result = await delete_saas_product(session, "nonexistent", "user-123")
            assert result is False

    @pytest.mark.asyncio
    async def test_returns_false_for_wrong_owner(self):
        """Should return False when user is not the owner."""
        from services.saas.saas_service import delete_saas_product

        session = AsyncMock()

        saas = MagicMock()
        saas.owner_id = "other-user"

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=saas
        ):
            result = await delete_saas_product(session, "saas-123", "current-user")
            assert result is False

    @pytest.mark.asyncio
    async def test_deletes_and_returns_true(self):
        """Should delete SaaS and return True."""
        from services.saas.saas_service import delete_saas_product

        session = AsyncMock()

        saas = MagicMock()
        saas.owner_id = "current-user"

        with patch(
            "services.saas.saas_service.get_saas_by_id",
            new_callable=AsyncMock,
            return_value=saas
        ):
            result = await delete_saas_product(session, "saas-123", "current-user")

            assert result is True
            session.delete.assert_called_once_with(saas)
