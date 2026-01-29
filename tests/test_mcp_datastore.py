# tests/test_mcp_datastore.py
"""
Tests for MCP datastore functionality.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone, timedelta

from mcp.datastore import MCPDatastore


class TestMCPDatastore:
    """Tests for MCPDatastore."""

    @pytest.fixture
    def mock_session(self):
        """Create a mock database session."""
        session = AsyncMock()
        session.execute = AsyncMock()
        session.flush = AsyncMock()
        session.delete = AsyncMock()
        session.add = MagicMock()
        return session

    @pytest.fixture
    def datastore(self, mock_session):
        """Create a datastore instance with mock session."""
        return MCPDatastore(mock_session)

    @pytest.mark.asyncio
    async def test_get_nonexistent_key(self, datastore, mock_session):
        """Test getting a key that doesn't exist."""
        # Mock empty result
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        value = await datastore.get("test:namespace", "missing_key", "user123")
        assert value is None

    @pytest.mark.asyncio
    async def test_get_with_default(self, datastore, mock_session):
        """Test getting a key with default value."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        value = await datastore.get(
            "test:namespace",
            "missing_key",
            "user123",
            default="default_value",
        )
        assert value == "default_value"

    @pytest.mark.asyncio
    async def test_get_existing_key(self, datastore, mock_session):
        """Test getting an existing key."""
        # Mock entry
        mock_entry = MagicMock()
        mock_entry.value = '{"key": "value"}'
        mock_entry.content_type = "application/json"
        mock_entry.is_expired = False

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = mock_entry
        mock_session.execute.return_value = mock_result

        value = await datastore.get("test:namespace", "existing_key", "user123")
        assert value == {"key": "value"}

    @pytest.mark.asyncio
    async def test_get_expired_key(self, datastore, mock_session):
        """Test getting an expired key returns default."""
        mock_entry = MagicMock()
        mock_entry.is_expired = True

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = mock_entry
        mock_session.execute.return_value = mock_result

        value = await datastore.get("test:namespace", "expired_key", "user123")
        assert value is None

        # Should delete expired entry
        mock_session.delete.assert_called_once_with(mock_entry)

    @pytest.mark.asyncio
    async def test_set_new_key(self, datastore, mock_session):
        """Test setting a new key."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        result = await datastore.set(
            "test:namespace",
            "new_key",
            {"data": "value"},
            "user123",
            "tenant456",
        )

        assert result is True
        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_with_ttl(self, datastore, mock_session):
        """Test setting a key with TTL."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        result = await datastore.set(
            "test:namespace",
            "ttl_key",
            "value",
            "user123",
            "tenant456",
            ttl_seconds=3600,
        )

        assert result is True
        # Verify the entry was created with expires_at
        call_args = mock_session.add.call_args[0][0]
        assert call_args.expires_at is not None

    @pytest.mark.asyncio
    async def test_delete_existing_key(self, datastore, mock_session):
        """Test deleting an existing key."""
        mock_entry = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = mock_entry
        mock_session.execute.return_value = mock_result

        result = await datastore.delete("test:namespace", "existing_key", "user123")

        assert result is True
        mock_session.delete.assert_called_once_with(mock_entry)

    @pytest.mark.asyncio
    async def test_delete_nonexistent_key(self, datastore, mock_session):
        """Test deleting a non-existent key."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result

        result = await datastore.delete("test:namespace", "missing_key", "user123")

        assert result is False

    @pytest.mark.asyncio
    async def test_exists(self, datastore, mock_session):
        """Test checking if key exists."""
        mock_entry = MagicMock()
        mock_entry.is_expired = False

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = mock_entry
        mock_session.execute.return_value = mock_result

        result = await datastore.exists("test:namespace", "existing_key")
        assert result is True

    @pytest.mark.asyncio
    async def test_list_keys(self, datastore, mock_session):
        """Test listing keys in namespace."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("key1",), ("key2",), ("key3",)]
        mock_session.execute.return_value = mock_result

        keys = await datastore.list_keys("test:namespace", "user123")

        assert len(keys) == 3
        assert "key1" in keys
        assert "key2" in keys
        assert "key3" in keys

    @pytest.mark.asyncio
    async def test_list_keys_with_prefix(self, datastore, mock_session):
        """Test listing keys with prefix filter."""
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("config_a",), ("config_b",)]
        mock_session.execute.return_value = mock_result

        keys = await datastore.list_keys(
            "test:namespace",
            "user123",
            prefix="config_",
        )

        assert len(keys) == 2

    @pytest.mark.asyncio
    async def test_count(self, datastore, mock_session):
        """Test counting entries in namespace."""
        mock_result = MagicMock()
        mock_result.scalar_one.return_value = 42
        mock_session.execute.return_value = mock_result

        count = await datastore.count("test:namespace")
        assert count == 42


class TestDatastoreNamespaces:
    """Tests for datastore namespace handling."""

    def test_user_namespace_format(self):
        """Test user namespace format."""
        from core.models.datastore import DatastoreEntry

        namespace = DatastoreEntry.make_user_namespace("user123", "settings")
        assert namespace == "user:user123:settings"

    def test_function_namespace_format(self):
        """Test function namespace format."""
        from core.models.datastore import DatastoreEntry

        namespace = DatastoreEntry.make_function_namespace("func456", "cache")
        assert namespace == "function:func456:cache"

    def test_public_namespace_format(self):
        """Test public namespace format."""
        from core.models.datastore import DatastoreEntry

        namespace = DatastoreEntry.make_public_namespace("shared")
        assert namespace == "public:shared"

    def test_parse_namespace(self):
        """Test parsing namespace."""
        from core.models.datastore import DatastoreEntry

        # User namespace
        ns_type, ns_id, scope = DatastoreEntry.parse_namespace("user:abc123:settings")
        assert ns_type == "user"
        assert ns_id == "abc123"
        assert scope == "settings"

        # Function namespace
        ns_type, ns_id, scope = DatastoreEntry.parse_namespace("function:xyz:cache")
        assert ns_type == "function"
        assert ns_id == "xyz"
        assert scope == "cache"

        # Public namespace
        ns_type, ns_id, scope = DatastoreEntry.parse_namespace("public:shared")
        assert ns_type == "public"
        assert ns_id == "shared"
        assert scope is None
